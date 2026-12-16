"""Checksum and format validators for Indian personal data.

Each function takes a string and returns a bool. Digit-based checks accept spaces,
dashes and dots as separators (``2341 2341 2346``, ``2341-2341-2346``). No web or
third-party dependencies.
"""

from __future__ import annotations

import re

# --- Verhoeff (Aadhaar check digit) ---------------------------------------------------------

# Multiplication, permutation and inverse tables of the Verhoeff algorithm.
_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)

_SEPARATORS = re.compile(r"[ \-.]")


def _digits_only(value: str) -> str | None:
    """Strip space/dash/dot separators; None if anything but ASCII digits remains."""
    stripped = _SEPARATORS.sub("", value)
    return stripped if re.fullmatch(r"[0-9]+", stripped) else None


def verhoeff_valid(number: str) -> bool:
    """True if the last digit of ``number`` is the correct Verhoeff check digit."""
    if not re.fullmatch(r"[0-9]+", number):
        return False
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(prefix: str) -> str:
    """The check digit to append to ``prefix`` so the result passes ``verhoeff_valid``."""
    c = 0
    for i, ch in enumerate(reversed(prefix)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return str(_INV[c])


def is_aadhaar(value: str) -> bool:
    """12 digits, first digit 2-9, not a palindrome, valid Verhoeff check digit."""
    digits = _digits_only(value)
    return (
        digits is not None
        and len(digits) == 12
        and digits[0] in "23456789"
        and digits != digits[::-1]
        and verhoeff_valid(digits)
    )


# --- Cards ----------------------------------------------------------------------------------


def luhn_valid(number: str) -> bool:
    """True if ``number`` (digits only) passes the Luhn checksum."""
    if not re.fullmatch(r"[0-9]{2,}", number):
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def is_card_number(value: str) -> bool:
    """13-19 digits, not starting with 0, passing Luhn."""
    digits = _digits_only(value)
    return (
        digits is not None and 13 <= len(digits) <= 19 and digits[0] != "0" and luhn_valid(digits)
    )


# --- Letters-and-digits IDs -----------------------------------------------------------------

# 4th character of a PAN is the holder type: Company, Person, HUF, Firm, AOP, Trust, ...
_PAN = re.compile(r"[A-Z]{3}[ABCFGHJLPT][A-Z][0-9]{4}[A-Z]")
_IFSC = re.compile(r"[A-Z]{4}0[A-Z0-9]{6}")


def is_pan(value: str) -> bool:
    """AAAPA9999A pattern with a valid holder-type letter. Case-insensitive."""
    return _PAN.fullmatch(value.upper()) is not None


_GSTIN = re.compile(r"([0-9]{2})([A-Z]{3}[ABCFGHJLPT][A-Z][0-9]{4}[A-Z])[1-9A-Z]Z[0-9A-Z]")
_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    """The mod-36 check character for the first 14 characters of a GSTIN."""
    total = 0
    for i, ch in enumerate(first14):
        value = _GSTIN_CHARS.index(ch) * (2 if i % 2 else 1)  # weights alternate 1, 2
        total += value // 36 + value % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36]


def looks_like_gstin(value: str) -> bool:
    """GSTIN shape with a real state code and a valid PAN inside, ignoring the check character.

    A GSTIN of a sole proprietor embeds the owner's PAN, so a mistyped one must not leak it.
    """
    m = _GSTIN.fullmatch(value.upper())
    return m is not None and (1 <= int(m.group(1)) <= 38 or m.group(1) in {"97", "99"})


def is_gstin(value: str) -> bool:
    """``looks_like_gstin`` plus a correct check character."""
    return looks_like_gstin(value) and value.upper()[14] == gstin_check_char(value.upper()[:14])


# RTO / state codes used at the start of vehicle numbers and driving licences.
STATE_CODES = frozenset(
    "AN AP AR AS BR CG CH DD DL DN GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD OR PB PY RJ "
    "SK TN TR TS UK UA UP WB".split()
)  # fmt: skip
_VEHICLE = re.compile(r"([A-Z]{2})([0-9]{1,2})([A-Z]{1,3})([0-9]{4})")
_VEHICLE_BH = re.compile(r"[0-9]{2}BH[0-9]{4}[A-Z]{1,2}")  # the all-India "BH" series
_LICENCE = re.compile(r"([A-Z]{2})([0-9]{2})((?:19|20)[0-9]{2})([0-9]{7})")
_PASSPORT = re.compile(r"[A-PR-WY][1-9][0-9]{6}")  # one letter (not Q, X or Z) and 7 digits
_VOTER_ID = re.compile(r"[A-Z]{3}[0-9]{7}")  # the EPIC number on a voter card


def _squash(value: str) -> str:
    """Upper-case with spaces and dashes removed: ``mh 12-ab 1234`` -> ``MH12AB1234``."""
    return re.sub(r"[\s\-]", "", value).upper()


def is_vehicle_number(value: str) -> bool:
    """A registration plate such as ``MH 12 AB 1234`` (real state code) or a ``22 BH 1234 AA``."""
    v = _squash(value)
    m = _VEHICLE.fullmatch(v)
    return (m is not None and m.group(1) in STATE_CODES) or _VEHICLE_BH.fullmatch(v) is not None


def is_driving_licence(value: str) -> bool:
    """State code, 2-digit RTO, 4-digit year (19xx/20xx), 7-digit serial: 15 characters."""
    m = _LICENCE.fullmatch(_squash(value))
    return m is not None and m.group(1) in STATE_CODES


def is_passport(value: str) -> bool:
    """One letter and 7 digits, as on an Indian passport. Case-insensitive."""
    return _PASSPORT.fullmatch(_squash(value)) is not None


def is_voter_id(value: str) -> bool:
    """Three letters and 7 digits (EPIC). Case-insensitive."""
    return _VOTER_ID.fullmatch(_squash(value)) is not None


def is_ifsc(value: str) -> bool:
    """4 letters, a zero, then 6 letters or digits. Case-insensitive."""
    return _IFSC.fullmatch(value.upper()) is not None


# --- Phone ----------------------------------------------------------------------------------

_PHONE = re.compile(r"(?:\+?91|0)?([6-9][0-9]{9})")


def is_indian_mobile(value: str) -> bool:
    """10-digit mobile starting 6-9, with an optional +91 / 91 / 0 prefix and separators."""
    cleaned = re.sub(r"[\s\-.()]", "", value)
    return _PHONE.fullmatch(cleaned) is not None


# --- UPI and email --------------------------------------------------------------------------

# Starter list of UPI handles (the part after "@"). Not exhaustive: unknown handles are
# not treated as UPI, so a plain email-like string is not masked as one.
KNOWN_UPI_HANDLES = frozenset(
    {
        # Google Pay, PhonePe, Paytm, Amazon Pay, WhatsApp, CRED and other third-party apps
        "okaxis", "oksbi", "okhdfcbank", "okicici", "okbizaxis", "ybl", "ibl", "axl",
        "paytm", "ptyes", "ptaxis", "pthdfc", "ptsbi", "apl", "yapl", "rapl",
        "waaxis", "wahdfcbank", "waicici", "wasbi", "axisb", "superyes", "fam", "slc",
        "jupiteraxis", "naviaxis", "kmbl", "ikwik", "freecharge", "timecosmos",
        # Bank handles (BHIM and bank apps)
        "upi", "sbi", "icici", "hdfcbank", "axisbank", "pnb", "kotak", "yesbank", "yespay",
        "idfcbank", "idfcfirst", "indus", "aubank", "fbl", "federal", "rbl", "idbi",
        "barodampay", "boi", "uboi", "unionbank", "cnrb", "centralbank", "mahb", "iob",
        "indianbank", "ucobank", "psb", "kbl", "kvb", "dbs", "hsbc", "sc", "citi",
        "equitas", "jkb", "dlb", "tjsb", "abfspay", "airtel", "jio", "postbank",
    }
)  # fmt: skip

_UPI = re.compile(r"[A-Za-z0-9._\-]{2,}@([A-Za-z][A-Za-z0-9]*)")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")


def is_upi(value: str) -> bool:
    """``name@handle`` where the handle is in the known list."""
    m = _UPI.fullmatch(value)
    return m is not None and m.group(1).lower() in KNOWN_UPI_HANDLES


def looks_like_upi(value: str) -> bool:
    """``name@handle`` with a handle we do not know (new apps and banks keep adding them).

    The rules mark these ``ask`` (hidden by default) instead of letting them through: a
    missing handle in the list above must not leak a payment address.
    """
    m = _UPI.fullmatch(value)
    return m is not None and 2 <= len(m.group(1)) <= 20 and not is_upi(value)


def is_email(value: str) -> bool:
    """``name@domain.tld`` with a dotted domain."""
    return _EMAIL.fullmatch(value) is not None
