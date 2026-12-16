"""In-memory vault: placeholder <-> real value.

Memory only. Nothing here is written to disk or logged, and a vault is dropped
``TTL_SECONDS`` after it was created. Values come back only through ``Vault.restore``.
"""

from __future__ import annotations

import re
import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable

TTL_SECONDS = 30 * 60
MAX_VAULTS = 10_000  # hard cap so the process cannot be filled with vaults; oldest go first

# What an AI may send back instead of "[AADHAAR_1]": any case, a space or dash for the underscore,
# markdown-escaped brackets, or no brackets at all (then only "AADHAAR_1", so that ordinary words
# like "pan 1" are left alone). Only placeholders that really are in the vault are swapped.
_LOOSE_PLACEHOLDER = re.compile(
    r"\\?\[\s*([A-Za-z]+(?:_[A-Za-z]+)*)[\s_\\\-]*([0-9]+)\s*\\?\]"  # bracketed
    r"|(?<![A-Za-z0-9_])([A-Za-z]+(?:_[A-Za-z]+)*)_([0-9]+)(?![A-Za-z0-9_])"  # bare LABEL_N
)
_NUMERIC_LABELS = {"AADHAAR", "CARD", "ACCOUNT", "OTP", "CVV"}


class VaultNotFound(KeyError):
    """The vault id is unknown or has expired."""


def canonical_value(label: str, value: str) -> str:
    """Normal form of a value, so one real value always maps to one placeholder.

    ``2341 2341 2346`` and ``234123412346`` are the same Aadhaar; ``+91 98765 43210`` and
    ``9876543210`` are the same phone; PAN, UPI and email ignore case.
    """
    if label in _NUMERIC_LABELS:
        return re.sub(r"[^0-9]", "", value)
    if label == "PHONE":
        return re.sub(r"[^0-9]", "", value)[-10:]
    if label in {"PAN", "UPI", "EMAIL", "IFSC", "GSTIN", "PASSPORT", "VOTER_ID"}:
        return value.strip().lower()
    if label == "API_KEY":
        return value.strip()  # keys are case-sensitive: "AbC" and "aBc" are two different keys
    if label in {"VEHICLE", "DL"}:
        return re.sub(r"[\s\-]", "", value).lower()  # "MH 12 AB 1234" is "MH12AB1234"
    return " ".join(value.split()).casefold()


class Vault:
    """Placeholder map for one redact call."""

    def __init__(self, vault_id: str, created_at: float) -> None:
        self.vault_id = vault_id
        self.created_at = created_at
        self._placeholder_by_key: dict[tuple[str, str], str] = {}
        self._value_by_placeholder: dict[str, str] = {}
        self._counts: dict[str, int] = {}

    def add(self, label: str, value: str) -> str:
        """Placeholder for ``value``: ``[LABEL_N]``. The same value gets the same one."""
        key = (label, canonical_value(label, value))
        placeholder = self._placeholder_by_key.get(key)
        if placeholder is None:
            n = self._counts.get(label, 0) + 1
            self._counts[label] = n
            placeholder = f"[{label}_{n}]"
            self._placeholder_by_key[key] = placeholder
            # The first spelling seen is what restore() puts back.
            self._value_by_placeholder[placeholder] = value
        return placeholder

    def restore(self, text: str) -> tuple[str, int]:
        """Replace known placeholders with their values. Returns (text, replacements)."""
        count = 0

        def swap(m: re.Match[str]) -> str:
            nonlocal count
            label, number = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            value = self._value_by_placeholder.get(f"[{label.upper()}_{int(number)}]")
            if value is None:
                return m.group(0)  # not ours: leave it alone
            count += 1
            return value

        return _LOOSE_PLACEHOLDER.sub(swap, text), count

    def placeholders(self) -> list[str]:
        """Every placeholder this vault issued, such as ``[AADHAAR_1]``. Names only."""
        return list(self._value_by_placeholder)

    def placeholder_use(self, text: str, labels: frozenset[str]) -> tuple[set[str], list[str]]:
        """Which placeholders ``text`` uses: (the ones this vault issued, the ones it did not).

        A placeholder that is not in this vault counts only if its label is a real label
        (``labels``): ``[AADHAAR_9]`` is a made-up locker number, while ``option_2`` is just text.
        Placeholder names only; no value is returned or looked at.
        """
        used: set[str] = set()
        unknown: list[str] = []
        for m in _LOOSE_PLACEHOLDER.finditer(text):
            label, number = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            name = f"[{label.upper()}_{int(number)}]"
            if name in self._value_by_placeholder:
                used.add(name)
            elif label.upper() in labels and name not in unknown:
                unknown.append(name)
        return used, unknown

    def __len__(self) -> int:
        return len(self._value_by_placeholder)

    def __repr__(self) -> str:  # never show the values
        return f"Vault({self.vault_id!r}, entries={len(self)})"


class VaultStore:
    """Holds vaults in memory with a TTL. Thread-safe."""

    def __init__(
        self,
        ttl: float = TTL_SECONDS,
        max_vaults: int = MAX_VAULTS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl
        self._max = max_vaults
        self._clock = clock
        self._vaults: OrderedDict[str, Vault] = OrderedDict()  # oldest first
        self._lock = threading.Lock()

    def _purge(self, now: float) -> None:
        while self._vaults:
            oldest = next(iter(self._vaults.values()))
            if now - oldest.created_at < self._ttl:
                break
            del self._vaults[oldest.vault_id]

    def create(self) -> Vault:
        with self._lock:
            now = self._clock()
            self._purge(now)
            while len(self._vaults) >= self._max:
                self._vaults.popitem(last=False)
            vault = Vault(f"vault_{secrets.token_hex(12)}", now)
            self._vaults[vault.vault_id] = vault
            return vault

    def get(self, vault_id: str) -> Vault:
        """The vault, or ``VaultNotFound`` if unknown or older than the TTL."""
        with self._lock:
            self._purge(self._clock())
            vault = self._vaults.get(vault_id)
        if vault is None:
            raise VaultNotFound("unknown or expired vault_id")
        return vault

    def __len__(self) -> int:
        return len(self._vaults)


# The process-wide store used by shield.engine.
STORE = VaultStore()
