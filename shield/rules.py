"""Rule-based detectors: regex, checksum validators and context words.

``find_spans(text)`` returns non-overlapping spans with offsets into the ORIGINAL text.

How numbers are found
---------------------
Digit groups joined by a short separator (one to three of space, tab, dash, dot, slash or
underscore, or a single line break) such as ``2341 2341 2346``, ``2341  2341  2346``,
``2341 - 2341 - 2346`` or ``98765-43210`` form a *digit run*. ``normalise`` records, for every
normalised digit, its offset in the original text, so a match on the clean digits maps back to
the exact original characters.
Each contiguous sub-run of groups is tried against the number detectors (Aadhaar, card,
phone), so two numbers written side by side are not fused into one.

Context words (+-30 characters) decide what a checksum-valid Aadhaar-like number is:
the NEAREST word wins. Aadhaar word -> ``masked``; decoy word (order, UTR, ...) -> ``kept``;
neither (or a tie) -> ``ask``.
"""

from __future__ import annotations

import bisect
import datetime
import re
from dataclasses import dataclass

from . import apikeys, validators

CONTEXT_WINDOW = 30  # characters either side of a number searched for context words
_MAX_RUN_DIGITS = 19  # longest number we look for (card); also bounds the sub-run search
# What may sit between two digit groups of one number: " ", "  ", " - ", "/", "_", or a line break.
_GROUP_GAP = re.compile(r"[ \t\-./_]{1,3}|\r?\n")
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
    "OTP": 100, "API_KEY": 98, "CVV": 95, "EXPIRY": 95, "ACCOUNT": 90, "EMAIL": 85, "UPI": 85,
    "GSTIN": 82, "PAN": 80, "PASSPORT": 78, "VOTER_ID": 78, "DL": 76, "IFSC": 75, "VEHICLE": 74,
    "DOB": 66, "PHONE+": 72, "CARD": 70, "AADHAAR": 60, "PHONE": 50,
}  # fmt: skip


# Every label the rules can produce (PHONE+ is an internal priority tier, not a label).
LABELS = frozenset(_PRIORITY) - {"PHONE+"} | {"NAME", "ADDRESS"}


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
    prev_end: int | None = None

    def flush() -> None:
        if digits:
            runs.append(DigitRun("".join(digits), tuple(offsets), tuple(ends)))
            digits.clear()
            offsets.clear()
            ends.clear()

    for m in _DIGIT_GROUP.finditer(scan):
        # Same run only when a short separator (see _GROUP_GAP) sits between two groups.
        if prev_end is None or not _GROUP_GAP.fullmatch(scan[prev_end : m.start()]):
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
    r"|reservations?"
    # Receipts and payment references (added 16 Dec).
    r"|transactions?|receipts?|challans?)"
    r"(?:_?(?:id|ref|no|num|number))?(?![a-z])"
    # Log and JSON field names only count with their id suffix: a bare "request" or "session"
    # is ordinary prose, but request_id=... is an identifier.
    r"|(?<![a-z])(?:request|trace|session|correlation|serial|batch|lot)_?(?:id|ref|no|num|number)(?![a-z])"
    # The same words in Devanagari (Hindi and Hinglish written in Devanagari), no word-boundary
    # test: Python's \w skips the vowel signs, so a boundary check would misfire.
    r"|ऑर्डर|ऑडर|लेन-?देन|ट्रांज़ैक्शन|ट्रांजैक्शन|रेफरेंस|संदर्भ\s?(?:संख्या|नंबर)|बुकिंग"
    r"|पॉलिसी|शिपमेंट|ट्रैकिंग|टिकट|रसीद|चालान|यूटीआर",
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


def _has_keyword_near(pattern: re.Pattern[str], text: str, start: int, end: int) -> bool:
    """True if a word from ``pattern`` sits within the context window of the span."""
    return _nearest_distance(pattern, text, start, end) <= CONTEXT_WINDOW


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
# The 12/2-digit shapes carry "91"; the 11-digit ones carry a trunk "0" (09876543210).
_PHONE_SHAPES = {
    (10,), (5, 5), (12,), (2, 10), (2, 5, 5), (11,), (6, 5), (3, 3, 4), (4, 3, 3), (3, 4, 3),
}  # fmt: skip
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
_GSTIN = re.compile(r"(?<![A-Za-z0-9])[0-9]{2}[A-Za-z0-9]{13}(?![A-Za-z0-9])")


def _pattern_candidates(text: str) -> list[_Candidate]:
    """Email, UPI, PAN, IFSC and GSTIN: fixed formats, no context needed."""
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
    # GSTIN: with a correct check character it is masked; with a typo it is still hidden ("ask"),
    # because the PAN of a sole proprietor sits inside it.
    for m in _GSTIN.finditer(text):
        if validators.is_gstin(m.group()):
            span = Span(m.start(), m.end(), "GSTIN", CONF_CHECKSUM_CONTEXT, "masked")
        elif validators.looks_like_gstin(m.group()):
            span = Span(m.start(), m.end(), "GSTIN", CONF_ASK, "ask")
        else:
            continue
        out.append(_Candidate(span, _PRIORITY["GSTIN"]))
    return out


def _api_key_candidates(scan: str) -> list[_Candidate]:
    """API keys and secret tokens (shield/apikeys.py). They outrank every number rule, so a run of
    digits inside a key is never reported on its own."""
    return [
        _Candidate(Span(start, end, "API_KEY", conf, "masked"), _PRIORITY["API_KEY"])
        for start, end, conf in apikeys.find_api_keys(scan)
    ]


# --- Passport, voter ID, driving licence, vehicle plate, date of birth -----------------------

_PASSPORT_WORDS = re.compile(r"(?<![a-z])passport(?![a-z])|पासपोर्ट", re.IGNORECASE)
_VOTER_WORDS = re.compile(r"(?<![a-z])(?:voter|epic|election)(?![a-z])|मतदाता|वोटर", re.IGNORECASE)
_DOB_WORDS = re.compile(
    r"(?<![a-z])(?:dob|d\.o\.b\.?|date\s+of\s+birth|birth\s*(?:date|day)|born)(?![a-z])"
    r"|जन्म\s?(?:तिथि|तारीख|दिनांक)?",
    re.IGNORECASE,
)
_PASSPORT = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][0-9]{7}(?![A-Za-z0-9])")
_VOTER_ID = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{3}[0-9]{7}(?![A-Za-z0-9])")
_LICENCE = re.compile(
    r"(?<![A-Za-z0-9])[A-Za-z]{2}[ \-]?[0-9]{2}[ \-]?(?:19|20)[0-9]{2}[ \-]?[0-9]{7}(?![A-Za-z0-9])"
)
_VEHICLE = re.compile(
    r"(?<![A-Za-z0-9])(?:[A-Za-z]{2}[ \-]?[0-9]{1,2}[ \-]?[A-Za-z]{1,3}[ \-]?[0-9]{4}"
    r"|[0-9]{2}[ \-]?BH[ \-]?[0-9]{4}[ \-]?[A-Za-z]{1,2})(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_DATE_NUMERIC = re.compile(
    r"(?<![0-9/\-.])([0-9]{1,2})([/\-.])([0-9]{1,2})\2([0-9]{4}|[0-9]{2})(?![0-9])"
)
_DATE_ISO = re.compile(r"(?<![0-9])([0-9]{4})-([0-9]{2})-([0-9]{2})(?![0-9])")
_DATE_WORDS = re.compile(
    r"(?<![0-9])([0-9]{1,2})(?:st|nd|rd|th)?[ \-]+(" + "|".join(_MONTHS) + r")[a-z]*\.?,?[ \-]+"
    r"([0-9]{4})(?![0-9])",
    re.IGNORECASE,
)


def _this_year() -> int:
    """The current year (its own function so a test can move the clock)."""
    return datetime.date.today().year


def _plausible_date(day: int, month: int, year: int) -> bool:
    """A real calendar date from 1900 up to this year (days checked loosely: up to 31)."""
    return 1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= _this_year()


def _date_matches(scan: str) -> list[tuple[int, int]]:
    """(start, end) of every plausible date in ``scan``, in any of the common written forms."""
    found = []
    for m in _DATE_NUMERIC.finditer(scan):
        a, b, y = int(m.group(1)), int(m.group(3)), m.group(4)
        year = int(y) if len(y) == 4 else 1900 + int(y)  # two-digit years only next to "DOB"
        # Day-month or month-day order: either reading must be a real date.
        if _plausible_date(a, b, year) or _plausible_date(b, a, year):
            found.append(m.span())
    for m in _DATE_ISO.finditer(scan):
        if _plausible_date(int(m.group(3)), int(m.group(2)), int(m.group(1))):
            found.append(m.span())
    for m in _DATE_WORDS.finditer(scan):
        if _plausible_date(int(m.group(1)), 1, int(m.group(3))):
            found.append(m.span())
    return found


def _id_candidates(scan: str) -> list[_Candidate]:
    """Passport and voter ID (only next to their keyword), driving licence and vehicle plate
    (a real state code is enough) and date of birth (only next to a birth word).

    A bare ``A1234567`` or ``ABC1234567`` is too common a code shape to hide on its own."""
    out: list[_Candidate] = []

    def add(label: str, start: int, end: int, conf: float) -> None:
        out.append(_Candidate(Span(start, end, label, conf, "masked"), _PRIORITY[label]))

    for pattern, validator, words, label in (
        (_PASSPORT, validators.is_passport, _PASSPORT_WORDS, "PASSPORT"),
        (_VOTER_ID, validators.is_voter_id, _VOTER_WORDS, "VOTER_ID"),
    ):
        for m in pattern.finditer(scan):
            if validator(m.group()) and _has_keyword_near(words, scan, m.start(), m.end()):
                add(label, m.start(), m.end(), CONF_CHECKSUM_CONTEXT)
    for m in _LICENCE.finditer(scan):
        if validators.is_driving_licence(m.group()):
            add("DL", m.start(), m.end(), CONF_PATTERN)
    for m in _VEHICLE.finditer(scan):
        if validators.is_vehicle_number(m.group()):
            add("VEHICLE", m.start(), m.end(), CONF_PATTERN)
    # Each birth word claims the ONE date nearest to it (within the window), so "DOB 12/05/1990,
    # order dated 12/05/2026" hides only the first date.
    dates = _date_matches(scan)
    for word in _DOB_WORDS.finditer(scan):

        def gap(d: tuple[int, int], w: re.Match[str] = word) -> int:
            return w.start() - d[1] if d[1] <= w.start() else max(0, d[0] - w.end())

        near = [d for d in dates if gap(d) <= CONTEXT_WINDOW]
        if near:
            start, end = min(near, key=gap)
            add("DOB", start, end, CONF_PATTERN)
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
        + _id_candidates(scan)
        + _api_key_candidates(scan)
        + _number_candidates(text, scan, runs)
    )
    # Greedy overlap resolution: highest priority first, then longest, then earliest.
    candidates.sort(key=lambda c: (-c.priority, -(c.span.end - c.span.start), c.span.start))
    # ``accepted`` stays sorted by start and never overlaps, so a new span can only collide with
    # its two neighbours: bisect finds them in O(log n) instead of comparing with every span
    # (the old check took seconds on 100k-character gateway prompts).
    accepted: list[Span] = []
    starts: list[int] = []
    for c in candidates:
        span = c.span
        i = bisect.bisect_left(starts, span.start)
        clear_before = i == 0 or accepted[i - 1].end <= span.start
        clear_after = i == len(starts) or span.end <= starts[i]
        if clear_before and clear_after:
            accepted.insert(i, span)
            starts.insert(i, span.start)
    return accepted
