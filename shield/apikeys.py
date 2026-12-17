"""API keys and secret tokens, found by rules only: no model, no network, nothing to train.

Secrets have fixed shapes, which is why scanners such as gitleaks and TruffleHog find them with
patterns instead of a model. Three layers, from most to least certain:

1. Provider formats: a distinctive prefix with a fixed alphabet and length (AWS, GitHub, GitLab,
   Slack, Google, OpenAI, Anthropic, Stripe secret keys, Razorpay, SendGrid, Hugging Face, npm,
   PyPI, Twilio, Telegram, Discord, Mailchimp, Square, Azure storage). A match is enough; only
   obvious placeholders (one character repeated, almost no variety) are dropped.
2. Structures that can be checked: a JWT must decode to a JSON header, a private-key block must
   start with its BEGIN line, a Basic credential must decode to ``user:password``.
3. A value next to a secret-ish name (``api_key = "..."``, ``X-API-Key: ...``,
   ``Authorization: Bearer ...``): only if it looks random (length, mix of characters, entropy)
   and is not a placeholder (``your_api_key_here``, ``${API_KEY}``, ``os.environ[...]``).

Look-alikes stay visible: git SHAs, file hashes, UUIDs, base64 data and request ids have no
secret-ish name next to them, so layers 1 and 2 never match them and layer 3 never looks at them.
Stripe *publishable* keys (``pk_``) are meant to be public and are left alone.

Only the secret itself is reported (the name in ``api_key = "..."`` stays readable), except for a
private-key block, which is reported whole. Nothing here stores or prints a value.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import re

CONF_FORMAT = 0.99  # a provider prefix and shape
CONF_STRUCTURE = 0.97  # a JWT, private key block or Basic credential that checks out
CONF_CONTEXT = 0.9  # random-looking value next to a secret-ish name

# Not in the middle of a longer word: "task-..." must not start a match at "sk-".
_B = r"(?<![A-Za-z0-9_\-])"
_END = r"(?![A-Za-z0-9])"

_PROVIDER_PATTERNS = [
    re.compile(p)
    for p in (
        # AWS access key id (the secret half has no prefix; see the context layer). AIDA, AROA
        # and AGPA are user, role and group ids, not credentials, so they are not listed.
        rf"{_B}(?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{{16}}{_END}",
        # GitHub: classic personal, OAuth, user-to-server, server-to-server and refresh tokens.
        rf"{_B}gh[pousr]_[A-Za-z0-9]{{36,255}}",
        rf"{_B}github_pat_[A-Za-z0-9]{{22}}_[A-Za-z0-9]{{59}}",
        rf"{_B}glpat-[A-Za-z0-9_\-]{{20}}(?![A-Za-z0-9_\-])",
        # Slack tokens and incoming-webhook URLs.
        rf"{_B}xox[abposr]-[A-Za-z0-9\-]{{10,200}}",
        rf"{_B}xapp-[0-9]-[A-Z0-9]+-[0-9]+-[a-z0-9]+",
        r"https://hooks\.slack\.com/services/T[A-Z0-9]{8,}/B[A-Z0-9]{8,}/[A-Za-z0-9]{20,}",
        # Google API key.
        rf"{_B}AIza[0-9A-Za-z_\-]{{35}}(?![0-9A-Za-z_\-])",
        # Anthropic, then OpenAI (project / service-account / admin keys, then the older shapes).
        rf"{_B}sk-ant-[a-z]{{3,5}}[0-9]{{2}}-[A-Za-z0-9_\-]{{60,}}",
        rf"{_B}sk-(?:proj|svcacct|admin)-[A-Za-z0-9_\-]{{40,}}",
        rf"{_B}sk-[A-Za-z0-9]{{20}}T3BlbkFJ[A-Za-z0-9]{{20}}",  # "T3BlbkFJ" is base64 of "OpenAI"
        rf"{_B}sk-[A-Za-z0-9]{{48}}{_END}",
        # Stripe secret and restricted keys, webhook secrets. (pk_ publishable keys are public.)
        rf"{_B}(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{{16,}}",
        rf"{_B}whsec_[A-Za-z0-9]{{32,}}",
        # Razorpay key id, SendGrid, Hugging Face, npm, PyPI, Twilio API key, Telegram bot token.
        rf"{_B}rzp_(?:live|test)_[A-Za-z0-9]{{14}}{_END}",
        rf"{_B}SG\.[A-Za-z0-9_\-]{{22}}\.[A-Za-z0-9_\-]{{43}}",
        rf"{_B}hf_[A-Za-z0-9]{{34}}{_END}",
        rf"{_B}npm_[A-Za-z0-9]{{36}}{_END}",
        rf"{_B}pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_\-]{{50,}}",
        rf"{_B}SK[0-9a-f]{{32}}{_END}",
        rf"{_B}[0-9]{{8,10}}:[A-Za-z0-9_\-]{{35}}(?![A-Za-z0-9_\-])",
        # Discord bot token (three dot-separated parts: user id, timestamp, hmac), Mailchimp API
        # key (32 hex characters, then the data centre such as "-us21") and Square access token
        # or OAuth secret.
        rf"{_B}[MNO][A-Za-z0-9_\-]{{23,25}}\.[A-Za-z0-9_\-]{{6}}\.[A-Za-z0-9_\-]{{27,}}",
        rf"{_B}[0-9a-f]{{32}}-us[0-9]{{1,2}}{_END}",
        rf"{_B}sq0(?:atp-[A-Za-z0-9_\-]{{22}}|csp-[A-Za-z0-9_\-]{{43}})(?![A-Za-z0-9_\-])",
        # Azure storage account key: only the 88-character value after "AccountKey=".
        r"(?i)(?<=AccountKey=)[A-Za-z0-9+/]{86}==",
    )
]

# One cheap pass that says whether ANY provider pattern could match: every pattern above starts
# with one of these literals. Most text has none, so the provider patterns are then skipped (about a
# quarter of the time of a 4,000-character scan). Keep this in step with the list above; the tests
# check that every provider format passes it.
_PROVIDER_HINT = re.compile(
    r"AKIA|ASIA|ABIA|ACCA|gh[pousr]_|github_pat_|glpat-|xox|xapp-|hooks\.slack\.com|AIza|sk-|"
    r"sk_|rk_|whsec_|rzp_|SG\.|hf_|npm_|pypi-AgEI|SK[0-9a-f]{32}|[0-9]{8,10}:|(?i:accountkey=)|"
    # Discord's token has no fixed prefix, so its hint is the shape of the last two parts; Mailchimp
    # ends in the data centre; Square starts with "sq0".
    r"\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27}|-us[0-9]|sq0"
)

_JWT = re.compile(rf"{_B}eyJ[A-Za-z0-9_\-]{{6,}}\.[A-Za-z0-9_\-]{{6,}}\.[A-Za-z0-9_\-]*")
_PEM = re.compile(
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----"
    r"[\s\S]{0,40000}?"
    r"(?:-----END (?:[A-Z]+ )*PRIVATE KEY(?: BLOCK)?-----|\Z)"
)
_BASIC = re.compile(r"(?i)\bauthorization\s*[:=]\s*['\"]?basic\s+([A-Za-z0-9+/]{8,}={0,2})")
_BEARER = re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/\-]{20,}={0,2})")

# A name that says "this is a secret", then ":" or "=", then the value. The bare words "key" and
# "id" are deliberately absent: primary_key, cache_key and request_id are not secrets.
_SECRET_NAME = (
    r"(?:api[_\-]?key|apikey|api[_\-]?secret|api[_\-]?token|secret[_\-]?key|secret[_\-]?token"
    r"|client[_\-]?secret|access[_\-]?key|access[_\-]?token|auth[_\-]?token|refresh[_\-]?token"
    r"|private[_\-]?key|signing[_\-]?key|secret|token)"
)
# The longest value matched in one go (bounds the work on huge minified files). A value that hits
# this limit is extended to the end of its run, so a very long key is never hidden in part.
_MAX_VALUE = 8192
_RUN_TAIL = re.compile(r"[^\s'\"`]*")
# quoted: anything but spaces and quotes (symbols are common in keys); bare: the usual alphabet
_VALUE = (
    r"(?:(['\"`])([^\s'\"`]{16," + str(_MAX_VALUE) + r"})\2"
    r"|['\"`]?([A-Za-z0-9_\-+/=.~]{16," + str(_MAX_VALUE) + r"}))"
)
_ASSIGNMENT = re.compile(
    r"(?<![A-Za-z0-9])([A-Za-z0-9_\-]{0,40}?" + _SECRET_NAME + r"[A-Za-z0-9_\-]{0,20})"
    r"(?=['\"`]?\s*(?::=|=>|:|=))"
    r"['\"`]?\s*(?::=|=>|:|=)\s*" + _VALUE,
    re.IGNORECASE,
)
# A name that ends like this holds a file, a url or a setting about the secret, not the secret.
_NOT_SECRET_SUFFIXES = (
    "_file", "_path", "_dir", "_url", "_uri", "_endpoint", "_name", "_id", "_env", "_var", "_type",
    "_header", "_prefix", "_length", "_size", "_ttl", "_expires", "_expiry", "_location",
)  # fmt: skip
_FILE_EXTENSIONS = (
    ".json",
    ".pem",
    ".key",
    ".crt",
    ".cer",
    ".pub",
    ".txt",
    ".yaml",
    ".yml",
    ".env",
)
# Names that contain one of these are tokens that are not secrets (CSRF, pagination, sync).
_NOT_SECRET_NAMES = ("csrf", "xsrf", "page", "cursor", "next", "sync", "nonce", "idempotency")
_PLACEHOLDER_WORDS = (
    "your", "example", "placeholder", "changeme", "change_me", "change-me", "dummy", "sample",
    "redacted", "xxxx", "****", "todo", "insert", "replace", "<", ">", "{{", "}}", "${", "%s",
)  # fmt: skip
_ATTRIBUTE_PATH = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+")


def _entropy(value: str) -> float:
    """Shannon entropy in bits per character."""
    counts: dict[str, int] = {}
    for ch in value:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def _plausible_token(token: str) -> bool:
    """A provider-shaped token that is not an obvious placeholder (``sk-xxxxxxxx...``)."""
    # Eight identical characters in a row ("sk-xxxxxxxx...") is a placeholder; six can happen by
    # chance in a hex key about once in 30,000.
    return len(set(token)) >= 8 and re.search(r"(.)\1{7,}", token) is None


def _random_enough(value: str, min_len: int = 20) -> bool:
    """True if a value next to a secret-ish name looks like a key, not a word or a variable."""
    if len(value) < min_len:
        return False
    low = value.lower()
    if any(word in low for word in _PLACEHOLDER_WORDS):
        return False
    if value.startswith(("/", "./", "../", "~")) or _ATTRIBUTE_PATH.fullmatch(value):
        return False  # a file path or process.env.NAME, not a literal secret
    # A URL or a piece of code ("a.b=c", "this.state.tokenStart") is not a key. Base64 padding
    # ("==") only ever sits at the end.
    if "://" in value or "=" in value.rstrip("=") or re.search(r"[a-z]{3,}\.[a-z]{3,}", value):
        return False
    # A random key almost always has a digit (a 32-character base62 key has none about 1 time in
    # 250); a code identifier like "cancellationToken" or "tokenIsKeyword" never does. Symbols
    # (Django-style keys) count too.
    has_symbol = any(c in "!@#$%^&*()+/~" for c in value)
    if not (any(c.isdigit() for c in value) or has_symbol):
        return False
    # camelCase words with one number ("tokensAndCommentsInt32") are identifiers; a random key
    # has several separate digits.
    if (
        re.search(r"[a-z]{3,}[A-Z][a-z]{2,}", value)
        and len(re.findall(r"\d+", value)) < 2
        and not has_symbol
    ):
        return False
    words = [w for w in re.split(r"[-_.]", value) if not w.isdigit()]
    if len(words) >= 3 and all(re.fullmatch(r"[a-z]{3,}", w) for w in words):
        return False  # "prod-database-credentials-2024" is a name, not a key
    classes = sum(
        (
            any(c.islower() for c in value),
            any(c.isupper() for c in value),
            any(c.isdigit() for c in value),
        )
    )
    # Hex has only 16 symbols, so a random hex key scores lower than a base62 one.
    floor = 3.0 if re.fullmatch(r"[0-9a-fA-F]+", value) else 3.3
    return classes >= 2 and len(set(value)) >= 10 and _entropy(value) >= floor


def _b64url_json(part: str) -> dict | None:
    try:
        data = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (binascii.Error, ValueError):  # bad base64, bad UTF-8 or bad JSON
        return None
    return data if isinstance(data, dict) else None


def _is_jwt(token: str) -> bool:
    header = _b64url_json(token.split(".")[0])
    return header is not None and "alg" in header


def _is_basic_credential(encoded: str) -> bool:
    try:
        raw = base64.b64decode(encoded + "=" * (-len(encoded) % 4), validate=True).decode("utf-8")
    except (binascii.Error, ValueError):
        return False
    user, sep, password = raw.partition(":")
    return bool(sep and user and password and raw.isprintable())


def find_api_keys(text: str) -> list[tuple[int, int, float]]:
    """(start, end, confidence) of every API key or secret token in ``text``, sorted.

    Offsets index ``text``. Only the secret itself is reported, not the name next to it.
    """
    found: dict[tuple[int, int], float] = {}

    def add(start: int, end: int, conf: float) -> None:
        found[(start, end)] = max(found.get((start, end), 0.0), conf)

    if _PROVIDER_HINT.search(text):
        for pattern in _PROVIDER_PATTERNS:
            for m in pattern.finditer(text):
                if _plausible_token(m.group()):
                    add(m.start(), m.end(), CONF_FORMAT)
    for m in _JWT.finditer(text):
        if _is_jwt(m.group()):
            add(m.start(), m.end(), CONF_STRUCTURE)
    for m in _PEM.finditer(text):
        add(m.start(), m.end(), CONF_FORMAT)
    for m in _BASIC.finditer(text):
        if _is_basic_credential(m.group(1)):
            add(m.start(1), m.end(1), CONF_STRUCTURE)
    for m in _BEARER.finditer(text):
        if _random_enough(m.group(1)):
            add(m.start(1), m.end(1), CONF_CONTEXT)
    for m in _ASSIGNMENT.finditer(text):
        name = m.group(1).lower().replace("-", "_")
        if m.group(3) is not None:  # quoted
            value, start = m.group(3), m.start(3)
        else:
            value, start = m.group(4).rstrip("."), m.start(4)  # a full stop ends the sentence
        if (
            any(bad in name for bad in _NOT_SECRET_NAMES)
            or name.endswith(_NOT_SECRET_SUFFIXES)
            or value.lower().endswith(_FILE_EXTENSIONS)
            or not _random_enough(value)
        ):
            continue
        end = start + len(value)
        if len(value) >= _MAX_VALUE:
            end = _RUN_TAIL.match(text, end).end()  # the rest of a very long value
        add(start, end, CONF_CONTEXT)
    return sorted((s, e, c) for (s, e), c in found.items())
