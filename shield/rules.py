"""Rule-based detectors: regex, checksum validators and context words.

``find_spans(text)`` returns non-overlapping spans with offsets into the ORIGINAL text.

How numbers are found
---------------------
Digit groups joined by a single space, dash or dot (``2341 2341 2346``, ``98765-43210``)
form a *digit run*. ``normalise`` records, for every normalised digit, its offset in the
original text, so a match on the clean digits maps back to the exact original characters.
Each contiguous sub-run of groups is tried against the number detectors (Aadhaar, card,
phone), so two numbers written side by side are not fused into one.

Context words (+-30 characters) decide what a checksum-valid Aadhaar-like number is:
the NEAREST word wins. Aadhaar word -> ``masked``; decoy word (order, UTR, ...) -> ``kept``;
neither (or a tie) -> ``ask``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import validators

CONTEXT_WINDOW = 30  # characters either side of a number searched for context words
_MAX_RUN_DIGITS = 19  # longest number we look for (card); also bounds the sub-run search
_SEPARATORS = " -."
_ASCII_DIGITS = "0123456789"
# Devanagari digits are rewritten to ASCII for scanning only. 1:1, so offsets are unchanged.
_DIGIT_TRANSLATION = str.maketrans("०१२३४५६७८९", _ASCII_DIGITS)

# Confidence = how sure the rule is that the value really is of this label. These are fixed
# heuristics, not measured results.
CONF_CHECKSUM_CONTEXT = 0.99
CONF_PATTERN = 0.95
CONF_PHONE = 0.9
CONF_ASK = 0.5
CONF_DECOY = 0.2

# When two candidates overlap, the higher priority wins (then the longer one).
_PRIORITY = {
    "OTP": 100, "CVV": 95, "EXPIRY": 95, "ACCOUNT": 90, "EMAIL": 85, "UPI": 85,
    "PAN": 80, "IFSC": 75, "PHONE+": 72, "CARD": 70, "AADHAAR": 60, "PHONE": 50,
}  # fmt: skip


@dataclass(frozen=True)
class Span:
    """A detected value. ``start``/``end`` index the original text (Python characters)."""

    start: int
    end: int
    label: str
    confidence: float
    action: str  # "masked" | "kept" | "ask"
    source: str = "rule"  # "rule" | "model"

    def to_dict(self) -> dict:
        """The API's span shape (see shared/contract.md)."""
        return {
            "start": self.start,
            "end": self.end,
            "label": self.label,
            "source": self.source,
            "confidence": self.confidence,
            "action": self.action,
        }


@dataclass(frozen=True)
class _Candidate:
    span: Span
    priority: int


# --- Digit runs and the offset map ----------------------------------------------------------


@dataclass(frozen=True)
class DigitRun:
    """Digit groups joined by single separators, with a map back to the original text."""

    digits: str  # all groups concatenated, separators removed
    offsets: tuple[int, ...]  # offsets[i] = index in the original text of digits[i]
    group_ends: tuple[int, ...]  # cumulative digit count at the end of each group

    def group_start(self, g: int) -> int:
        return 0 if g == 0 else self.group_ends[g - 1]

    def shape(self, i: int, j: int) -> tuple[int, ...]:
        """Digit counts of groups i..j, e.g. (4, 4, 4) for ``2341 2341 2346``."""
        return tuple(self.group_ends[g] - self.group_start(g) for g in range(i, j + 1))

    def digit_range(self, i: int, j: int) -> tuple[int, int]:
        return self.group_start(i), self.group_ends[j]

    def span(self, i: int, j: int) -> tuple[int, int]:
        """Original-text (start, end) covering groups i..j, separators included."""
        a, b = self.digit_range(i, j)
        return self.offsets[a], self.offsets[b - 1] + 1


_DIGIT_GROUP = re.compile(r"[0-9]+")


def normalise(scan: str) -> list[DigitRun]:
    """Split text into digit runs. ``scan`` must have ASCII digits (see _DIGIT_TRANSLATION)."""
    runs: list[DigitRun] = []
    digits: list[str] = []
    offsets: list[int] = []
    ends: list[int] = []
    prev_end = -2

    def flush() -> None:
        if digits:
            runs.append(DigitRun("".join(digits), tuple(offsets), tuple(ends)))
            digits.clear()
            offsets.clear()
            ends.clear()

    for m in _DIGIT_GROUP.finditer(scan):
        # Same run only when exactly one separator character sits between two groups.
        if not (m.start() - prev_end == 1 and scan[prev_end] in _SEPARATORS):
            flush()
        digits.append(m.group())
        offsets.extend(range(m.start(), m.end()))
        ends.append(len(offsets))
        prev_end = m.end()
    flush()
    return runs


# --- Context words --------------------------------------------------------------------------

_AADHAAR_WORDS = re.compile(
    r"(?<![a-z])(?:a{1,2}dha{1,2}r|uid(?:ai)?|kyc)(?![a-z])|आधार", re.IGNORECASE
)
_DECOY_WORDS = re.compile(
    # Also the field-name forms in logs and JSON: orderRef, order_id, txnId, invoice_no.
    r"(?<![a-z])(?:orders?|utr|txn|ref|invoices?|tracking|awb|uan|pf|tickets?"
    # Travel, insurance and courier references (added 12 Dec, measured with ml/decoy_check.py).
    r"|bookings?|trips?|rides?|pnr|claims?|polic(?:y|ies)|shipments?|consignments?"
    r"|reservations?)"
    r"(?:_?(?:id|ref|no|num|number))?(?![a-z])",
    re.IGNORECASE,
)
_PHONE_WORDS = re.compile(
    r"(?<![a-z])(?:phone|mobile|mob|ph|call|contact|whatsapp)(?![a-z])|फ़ोन|फोन|मोबाइल",
    re.IGNORECASE,
)
_CARD_WORDS = re.compile(
    r"(?<![a-z])(?:cards?|credit|debit|visa|mastercard|rupay|amex|cvv|cvc)(?![a-z])", re.IGNORECASE
)


def _nearest_distance(pattern: re.Pattern[str], text: str, start: int, end: int) -> float:
    """Characters between the span and the closest match within the context window."""
    margin = 12  # extra text so a word cut by the window edge is still seen whole
    lo = max(0, start - CONTEXT_WINDOW - margin)
    hi = min(len(text), end + CONTEXT_WINDOW + margin)
    best = float("inf")
    for m in pattern.finditer(text, lo, hi):
        ms, me = m.span()
        if me <= start:
            distance = start - me
        elif ms >= end:
            distance = ms - end
        else:
            continue
        if distance <= CONTEXT_WINDOW:
            best = min(best, distance)
    return best


def _aadhaar_action(text: str, start: int, end: int) -> tuple[str, float]:
    """masked / kept / ask for a checksum-valid Aadhaar-like number."""
    near_aadhaar = _nearest_distance(_AADHAAR_WORDS, text, start, end)
    near_decoy = _nearest_distance(_DECOY_WORDS, text, start, end)
    if near_aadhaar < near_decoy:
        return "masked", CONF_CHECKSUM_CONTEXT
    if near_decoy < near_aadhaar:
        return "kept", CONF_DECOY
    return "ask", CONF_ASK  # no context word, or an exact tie


def _card_action(text: str, start: int, end: int) -> tuple[str, float]:
    """A Luhn-valid number is a card unless a decoy word is nearer than any card word."""
    if _nearest_distance(_DECOY_WORDS, text, start, end) < _nearest_distance(
        _CARD_WORDS, text, start, end
    ):
        return "kept", CONF_DECOY
    return "masked", CONF_PATTERN


# --- Candidate detectors --------------------------------------------------------------------

_AADHAAR_SHAPES = {(12,), (4, 4, 4), (4, 8)}
_PHONE_SHAPES = {(10,), (5, 5), (12,), (2, 10), (2, 5, 5)}  # the 12/2-digit ones carry "91"
_CARD_SHAPES = {(4, 4, 4, 4), (4, 6, 5), (4, 4, 4, 4, 3)}

_NO_ALNUM = re.compile(r"[A-Za-z0-9_]")


def _bounded(scan: str, start: int, end: int) -> bool:
    """Not glued to letters, digits or underscores, so ``TXN4839...`` is skipped."""
    before = scan[start - 1] if start > 0 else ""
    after = scan[end] if end < len(scan) else ""
    return not (_NO_ALNUM.match(before) or _NO_ALNUM.match(after))


def _number_candidates(text: str, scan: str, runs: list[DigitRun]) -> list[_Candidate]:
    """Aadhaar, card and phone candidates from every contiguous sub-run of every digit run."""
    out: list[_Candidate] = []
    for run in runs:
        n = len(run.group_ends)
        for i in range(n):
            for j in range(i, n):
                a, b = run.digit_range(i, j)
                if b - a > _MAX_RUN_DIGITS:
                    break
                shape = run.shape(i, j)
                digits = run.digits[a:b]
                start, end = run.span(i, j)

                if shape in _AADHAAR_SHAPES and _bounded(scan, start, end):
                    if validators.is_aadhaar(digits):
                        action, conf = _aadhaar_action(text, start, end)
                        out.append(
                            _Candidate(
                                Span(start, end, "AADHAAR", conf, action),
                                _PRIORITY["AADHAAR"],
                            )
                        )
                    elif _aadhaar_action(text, start, end)[0] == "masked" and digits[0] not in "01":
                        # Fails Verhoeff (a typo, or a made-up number) but someone called it an
                        # Aadhaar: hide it as "ask" rather than leak it. Real Aadhaar numbers
                        # never start with 0 or 1, so those stay with the other detectors.
                        out.append(
                            _Candidate(
                                Span(start, end, "AADHAAR", CONF_ASK, "ask"), _PRIORITY["AADHAAR"]
                            )
                        )

                is_single = len(shape) == 1 and 13 <= shape[0] <= 19
                if (is_single or shape in _CARD_SHAPES) and _bounded(scan, start, end):
                    if validators.is_card_number(digits):
                        action, conf = _card_action(text, start, end)
                        out.append(
                            _Candidate(Span(start, end, "CARD", conf, action), _PRIORITY["CARD"])
                        )

                if shape in _PHONE_SHAPES and validators.is_indian_mobile(digits):
                    # A leading "+" makes it unambiguous and beats an Aadhaar-lookalike.
                    plus = start > 0 and scan[start - 1] == "+"
                    if plus:
                        start -= 1
                    if _bounded(scan, start, end):
                        conf = CONF_CHECKSUM_CONTEXT if plus else CONF_PHONE
                        priority = _PRIORITY["PHONE+" if plus else "PHONE"]
                        action = "masked"
                        # A bare 12-digit "91..." number is as often a UTR or reference number
                        # as a phone; a nearer decoy word than phone word decides it is not one.
                        if (
                            not plus
                            and shape in {(12,), (2, 10)}
                            and _nearest_distance(_DECOY_WORDS, text, start, end)
                            < _nearest_distance(_PHONE_WORDS, text, start, end)
                        ):
                            action, conf = "kept", CONF_DECOY
                        out.append(_Candidate(Span(start, end, "PHONE", conf, action), priority))
    return out


_OTP_KEYWORD = re.compile(
    r"(?<![a-z])(?:otp|one[\s\-]*time[\s\-]*password)(?![a-z])|ओटीपी", re.IGNORECASE
)
_CVV_KEYWORD = re.compile(r"(?<![a-z])(?:cvv|cvc)2?(?![a-z])", re.IGNORECASE)
_EXPIRY_KEYWORD = re.compile(
    r"(?<![a-z])(?:exp(?:iry|ires|iration)?\.?|valid\s*(?:thru|through|till|upto))(?![a-z])",
    re.IGNORECASE,
)
_ACCOUNT_KEYWORD = re.compile(r"(?<![a-z])(?:a/c|acct|account)(?![a-z])|खाता", re.IGNORECASE)
_EXPIRY_VALUE = re.compile(r"(0[1-9]|1[0-2])\s?[/\-]\s?(?:[0-9]{4}|[0-9]{2})(?![0-9]|[/\-][0-9])")


def _first_digit_after(scan: str, pos: int, max_gap: int) -> int | None:
    """Index of the first digit within ``max_gap`` characters after ``pos`` (same line)."""
    for k in range(pos, min(len(scan), pos + max_gap + 1)):
        if scan[k] in _ASCII_DIGITS:
            return k
        if scan[k] == "\n":
            return None
    return None


def _keyword_candidates(scan: str, runs: list[DigitRun]) -> list[_Candidate]:
    """OTP, CVV, card expiry and account numbers: a keyword followed by the value."""
    group_at: dict[int, tuple[DigitRun, int]] = {}
    for run in runs:
        for g in range(len(run.group_ends)):
            group_at[run.offsets[run.group_start(g)]] = (run, g)

    out: list[_Candidate] = []

    def single_group(keyword: re.Pattern[str], gap: int, lengths: range, label: str, conf: float):
        for m in keyword.finditer(scan):
            k = _first_digit_after(scan, m.end(), gap)
            if k is None or k not in group_at:
                continue
            run, g = group_at[k]
            # Must be the last group of its run, so "OTP 2341 2341 2346" (an Aadhaar) is not an
            # OTP. A group before it can only be the "2" of "CVV2", which joins the run.
            if g == len(run.group_ends) - 1 and run.shape(g, g)[0] in lengths:
                start, end = run.span(g, g)
                # Whole tokens only: in "OTP for OWFTJ0630D" the digits belong to a PAN.
                if _bounded(scan, start, end):
                    out.append(
                        _Candidate(Span(start, end, label, conf, "masked"), _PRIORITY[label])
                    )

    single_group(_OTP_KEYWORD, 20, range(4, 7), "OTP", CONF_PATTERN)
    single_group(_CVV_KEYWORD, 12, range(3, 5), "CVV", CONF_PATTERN)

    for m in _EXPIRY_KEYWORD.finditer(scan):
        k = _first_digit_after(scan, m.end(), 12)
        value = _EXPIRY_VALUE.match(scan, k) if k is not None else None
        if value:
            out.append(
                _Candidate(
                    Span(value.start(), value.end(), "EXPIRY", CONF_PATTERN, "masked"),
                    _PRIORITY["EXPIRY"],
                )
            )

    for m in _ACCOUNT_KEYWORD.finditer(scan):
        k = _first_digit_after(scan, m.end(), 18)
        if k is None or k not in group_at:
            continue
        # "account is linked to UAN 1048..." : a decoy word in between owns the number.
        if _DECOY_WORDS.search(scan, m.end(), k):
            continue
        run, i = group_at[k]
        # One long group is the account number. If it is split ("1234 5678 9012"), join
        # groups while the total stays within 18 digits.
        j = i
        if run.shape(i, i)[0] < 9:
            while (
                j + 1 < len(run.group_ends)
                and run.digit_range(i, j + 1)[1] - run.digit_range(i, i)[0] <= 18
            ):
                j += 1
        a, b = run.digit_range(i, j)
        start, end = run.span(i, j)
        # "+91 98765 43210" after the word "account" is a phone, and digits glued to letters
        # belong to some other token.
        plus = start > 0 and scan[start - 1] == "+"
        if 9 <= b - a <= 18 and not plus and _bounded(scan, start, end):
            out.append(
                _Candidate(
                    Span(start, end, "ACCOUNT", CONF_PATTERN, "masked"), _PRIORITY["ACCOUNT"]
                )
            )
    return out


# Lookbehinds stop a match starting in the middle of a longer token, which also keeps
# scanning linear on long inputs.
_EMAIL = re.compile(
    r"(?<![A-Za-z0-9._%+\-@])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*"
    r"\.[A-Za-z]{2,}(?![A-Za-z0-9\-])"
)
_UPI = re.compile(
    r"(?<![A-Za-z0-9._%+\-@])[A-Za-z0-9._\-]{2,}@[A-Za-z][A-Za-z0-9]*(?![A-Za-z0-9@\-])(?!\.[A-Za-z0-9])"
)
_PAN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}[0-9]{4}[A-Za-z](?![A-Za-z0-9])")
_IFSC = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])")


def _pattern_candidates(text: str) -> list[_Candidate]:
    """Email, UPI, PAN and IFSC: fixed formats, no context needed."""
    out: list[_Candidate] = []
    for pattern, validator, label, action, conf in (
        (_EMAIL, validators.is_email, "EMAIL", "masked", CONF_CHECKSUM_CONTEXT),
        (_UPI, validators.is_upi, "UPI", "masked", 0.98),
        (_PAN, validators.is_pan, "PAN", "masked", CONF_CHECKSUM_CONTEXT),
        # IFSC identifies a bank branch, not a person, so it is let through by default.
        (_IFSC, validators.is_ifsc, "IFSC", "kept", CONF_PATTERN),
    ):
        for m in pattern.finditer(text):
            if validator(m.group()):
                out.append(
                    _Candidate(Span(m.start(), m.end(), label, conf, action), _PRIORITY[label])
                )
            elif label == "UPI" and validators.looks_like_upi(m.group()):
                out.append(
                    _Candidate(Span(m.start(), m.end(), "UPI", CONF_ASK, "ask"), _PRIORITY["UPI"])
                )
    return out


# --- Public entry point ---------------------------------------------------------------------


def find_spans(text: str) -> list[Span]:
    """Detect personal data in ``text``. Returns non-overlapping spans sorted by start."""
    if not text:
        return []
    scan = text.translate(_DIGIT_TRANSLATION)  # same length as text
    runs = normalise(scan)
    candidates = (
        _keyword_candidates(scan, runs)
        + _pattern_candidates(scan)
        + _number_candidates(text, scan, runs)
    )
    # Greedy overlap resolution: highest priority first, then longest, then earliest.
    candidates.sort(key=lambda c: (-c.priority, -(c.span.end - c.span.start), c.span.start))
    accepted: list[Span] = []
    for c in candidates:
        if all(c.span.end <= s.start or c.span.start >= s.end for s in accepted):
            accepted.append(c.span)
    return sorted(accepted, key=lambda s: s.start)
