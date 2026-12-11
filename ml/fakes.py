"""Synthetic value generators for training and test data.

Every value is made up: IDs are built from random digits plus the correct check digit, so
they pass the validators in ``shield.validators`` without belonging to anyone. (A random
10-digit mobile or 16-digit card could by chance be someone's; nothing here is taken from a
real person.) Names come from a CC0 corpus and a hand-written list, see ``NamePools``.

Slots
-----
A template refers to a generated value as ``{SLOT}``. ``Faker.value("AADHAAR")`` returns a
``Value`` that says whether it is real personal data (``is_decoy=False``, ``type`` is the
label the model must output) or a decoy (``is_decoy=True``: it looks like an ID but must
never be listed).

Everything is driven by one seeded ``random.Random``: the same seed gives the same values.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import random
import string
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from shield import validators

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEVANAGARI_NAMES_PATH = DATA_DIR / "names_devanagari.json"

# --- Names ----------------------------------------------------------------------------------

# About 200 common romanised Indian names, written by hand (North, South, East, West;
# Hindu, Muslim, Sikh and Christian). Common names only, so no combination points at one person.
ROMAN_FIRST_NAMES = (
    # male
    "Aarav", "Rahul", "Amit", "Rohit", "Vikram", "Suresh", "Ramesh", "Mahesh", "Arjun", "Karan",
    "Sanjay", "Deepak", "Manoj", "Ajay", "Vijay", "Anil", "Sunil", "Rajesh", "Pankaj", "Naveen",
    "Harish", "Gaurav", "Nitin", "Sachin", "Vivek", "Ashok", "Prakash", "Dinesh", "Kishore",
    "Mohan", "Venkatesh", "Srinivas", "Karthik", "Arvind", "Balaji", "Ganesh", "Imran", "Faisal",
    "Salman", "Irfan", "Harpreet", "Gurpreet", "Jaspreet", "Manpreet", "Tarun", "Yash", "Kunal",
    "Mayank", "Abhishek", "Siddharth", "Aditya", "Nikhil", "Varun", "Pranav", "Ishaan", "Rakesh",
    "Mukesh", "Sandeep", "Anand", "Girish", "Hemant", "Jatin", "Lokesh",
    # female
    "Priya", "Anjali", "Sunita", "Neha", "Pooja", "Kavita", "Meena", "Sneha", "Divya", "Shweta",
    "Rekha", "Anita", "Lakshmi", "Sangeeta", "Swati", "Nisha", "Ritu", "Pallavi", "Radha", "Geeta",
    "Savita", "Seema", "Madhuri", "Jyoti", "Komal", "Aarti", "Deepika", "Shilpa", "Preeti",
    "Rashmi", "Fatima", "Ayesha", "Zainab", "Simran", "Harleen", "Mary", "Sarita", "Usha",
    "Vandana", "Bhavna", "Nandini", "Aishwarya", "Ishita", "Kritika", "Tanvi", "Aditi", "Shruti",
    "Payal", "Mamta", "Varsha", "Kiran", "Lata", "Manisha", "Poonam", "Renu", "Sonal",
)  # fmt: skip
ROMAN_LAST_NAMES = (
    "Sharma", "Verma", "Gupta", "Singh", "Kumar", "Patel", "Shah", "Mehta", "Joshi", "Desai",
    "Iyer", "Iyengar", "Nair", "Menon", "Pillai", "Reddy", "Naidu", "Rao", "Das", "Dutta",
    "Banerjee", "Chatterjee", "Mukherjee", "Ghosh", "Bose", "Sen", "Roy", "Kapoor", "Khanna",
    "Malhotra", "Chopra", "Arora", "Bhatia", "Sethi", "Grover", "Mishra", "Pandey", "Tiwari",
    "Dubey", "Shukla", "Yadav", "Chauhan", "Rathore", "Thakur", "Jain", "Agarwal", "Bansal",
    "Goyal", "Mittal", "Saxena", "Srivastava", "Kulkarni", "Deshpande", "Patil", "Pawar",
    "Jadhav", "Shinde", "Gaikwad", "More", "Naik", "Kamath", "Shetty", "Hegde", "Bhat", "Gowda",
    "Khan", "Ansari", "Qureshi", "Siddiqui", "Sheikh", "Mirza", "Fernandes", "Pereira", "Gill",
    "Sandhu", "Dhillon", "Bajwa", "Borah", "Hazarika", "Saikia", "Bhattacharya", "Choudhury",
    "Tripathi", "Awasthi", "Garg", "Singhal", "Kohli", "Nambiar", "Rastogi", "Trivedi",
)  # fmt: skip

_HELDOUT_SHARE = 5  # one name in five is reserved for the frozen test set


def _partition(token: str) -> str:
    """'heldout' for about 20% of names, decided by a stable hash, else 'train'."""
    bucket = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16) % _HELDOUT_SHARE
    return "heldout" if bucket == 0 else "train"


@dataclass(frozen=True)
class NamePools:
    """Names for one partition. Train and held-out partitions never share a name."""

    first: tuple[str, ...]
    last: tuple[str, ...]
    devanagari: tuple[str, ...]


@cache
def name_pools(partition: str) -> NamePools:
    """Name pools for ``partition`` ('train' or 'heldout'). Needs data/names_devanagari.json."""
    if partition not in {"train", "heldout"}:
        raise ValueError(f"unknown partition: {partition!r}")
    if not DEVANAGARI_NAMES_PATH.exists():
        raise FileNotFoundError(
            f"{DEVANAGARI_NAMES_PATH} is missing. Run: python ml/extract_names.py"
        )
    devanagari = json.loads(DEVANAGARI_NAMES_PATH.read_text(encoding="utf-8"))["names"]
    pick = lambda items: tuple(x for x in items if _partition(x) == partition)  # noqa: E731
    return NamePools(pick(ROMAN_FIRST_NAMES), pick(ROMAN_LAST_NAMES), pick(devanagari))


# --- Addresses ------------------------------------------------------------------------------

# (Latin, Devanagari) pairs, so an address can be written in either script.
_BUILDINGS = (
    ("Gulmohar Apartments", "गुलमोहर अपार्टमेंट"), ("Sai Residency", "साईं रेज़िडेंसी"),
    ("Shanti Niwas", "शांति निवास"), ("Lakshmi Nivas", "लक्ष्मी निवास"),
    ("Krishna Heights", "कृष्णा हाइट्स"), ("Green Park Society", "ग्रीन पार्क सोसाइटी"),
    ("Rose Villa", "रोज़ विला"), ("Ganesh Chawl", "गणेश चाल"),
    ("Shree Residency", "श्री रेज़िडेंसी"), ("Maple Court", "मेपल कोर्ट"),
    ("Sunrise Towers", "सनराइज़ टावर्स"), ("Anand Bhavan", "आनंद भवन"),
)  # fmt: skip
# city: (Devanagari city, pincode prefix, [(area, area in Devanagari), ...])
_CITIES = {
    "Mumbai": ("मुंबई", "400", [("Andheri East", "अंधेरी पूर्व"), ("Borivali West", "बोरीवली पश्चिम"), ("Dadar", "दादर"), ("Powai", "पवई")]),
    "Delhi": ("दिल्ली", "110", [("Rohini Sector 7", "रोहिणी सेक्टर 7"), ("Dwarka", "द्वारका"), ("Lajpat Nagar", "लाजपत नगर"), ("Janakpuri", "जनकपुरी")]),
    "Bengaluru": ("बेंगलुरु", "560", [("Koramangala", "कोरमंगला"), ("Indiranagar", "इंदिरानगर"), ("Whitefield", "व्हाइटफ़ील्ड"), ("Jayanagar", "जयनगर")]),
    "Chennai": ("चेन्नई", "600", [("Adyar", "अडयार"), ("T. Nagar", "टी. नगर"), ("Velachery", "वेलाचेरी")]),
    "Kolkata": ("कोलकाता", "700", [("Salt Lake", "सॉल्ट लेक"), ("Behala", "बेहाला"), ("Dum Dum", "दमदम")]),
    "Hyderabad": ("हैदराबाद", "500", [("Madhapur", "माधापुर"), ("Kukatpally", "कूकटपल्ली"), ("Banjara Hills", "बंजारा हिल्स")]),
    "Pune": ("पुणे", "411", [("Kothrud", "कोथरूड"), ("Hadapsar", "हडपसर"), ("Wakad", "वाकड")]),
    "Ahmedabad": ("अहमदाबाद", "380", [("Navrangpura", "नवरंगपुरा"), ("Maninagar", "मणिनगर"), ("Satellite", "सैटेलाइट")]),
    "Jaipur": ("जयपुर", "302", [("Malviya Nagar", "मालवीय नगर"), ("Vaishali Nagar", "वैशाली नगर"), ("Mansarovar", "मानसरोवर")]),
    "Lucknow": ("लखनऊ", "226", [("Gomti Nagar", "गोमती नगर"), ("Aliganj", "अलीगंज"), ("Indira Nagar", "इंदिरा नगर")]),
    "Indore": ("इंदौर", "452", [("Vijay Nagar", "विजय नगर"), ("Palasia", "पलासिया"), ("Bhawarkuan", "भंवरकुआं")]),
    "Bhopal": ("भोपाल", "462", [("Arera Colony", "अरेरा कॉलोनी"), ("Kolar Road", "कोलार रोड"), ("MP Nagar", "एमपी नगर")]),
    "Patna": ("पटना", "800", [("Boring Road", "बोरिंग रोड"), ("Kankarbagh", "कंकड़बाग"), ("Rajendra Nagar", "राजेंद्र नगर")]),
    "Chandigarh": ("चंडीगढ़", "160", [("Sector 22", "सेक्टर 22"), ("Sector 35", "सेक्टर 35"), ("Manimajra", "मनीमाजरा")]),
    "Noida": ("नोएडा", "201", [("Sector 62", "सेक्टर 62"), ("Sector 18", "सेक्टर 18"), ("Sector 137", "सेक्टर 137")]),
    "Nagpur": ("नागपुर", "440", [("Dharampeth", "धरमपेठ"), ("Sitabuldi", "सीताबर्डी"), ("Manish Nagar", "मनीष नगर")]),
    "Kochi": ("कोच्चि", "682", [("Edappally", "एडापल्ली"), ("Kakkanad", "काकनाड"), ("Fort Kochi", "फ़ोर्ट कोच्चि")]),
}  # fmt: skip

# --- Formats --------------------------------------------------------------------------------

# UPI handles that are really used, all in validators.KNOWN_UPI_HANDLES.
UPI_HANDLES = ("okaxis", "oksbi", "okhdfcbank", "okicici", "ybl", "paytm", "ibl", "axl", "apl")
EMAIL_DOMAINS = (
    "gmail.com", "gmail.com", "gmail.com", "yahoo.co.in", "yahoo.com", "outlook.com",
    "hotmail.com", "rediffmail.com", "example.com", "example.in",
)  # fmt: skip
_PAN_HOLDER_TYPES = "ABCFGHJLPT"
_MONTHS = (
    "January", "February", "March", "April", "May", "June", "July", "August", "September",
    "October", "November", "December",
)  # fmt: skip


# --- Value type -----------------------------------------------------------------------------


@dataclass(frozen=True)
class Value:
    """One generated value. ``type`` is the model label, or the decoy kind for a decoy."""

    text: str
    type: str
    is_decoy: bool = False


# slot name -> (method name, label or decoy kind, is_decoy)
SLOTS: dict[str, tuple[str, str, bool]] = {
    # Real personal data: the model must list these.
    "AADHAAR": ("aadhaar", "AADHAAR", False),
    "AADHAAR_PLAIN": ("aadhaar_plain", "AADHAAR", False),
    "PAN": ("pan", "PAN", False),
    "PHONE": ("phone", "PHONE", False),
    "PHONE_PLAIN": ("phone_plain", "PHONE", False),
    "EMAIL": ("email", "EMAIL", False),
    "UPI": ("upi", "UPI", False),
    "ACCOUNT": ("account", "ACCOUNT", False),
    "CARD": ("card", "CARD", False),
    "CARD_PLAIN": ("card_plain", "CARD", False),
    "CVV": ("cvv", "CVV", False),
    "EXPIRY": ("expiry", "EXPIRY", False),
    "OTP": ("otp", "OTP", False),
    "DOB": ("dob", "DOB", False),
    "NAME": ("name_latin", "NAME", False),
    "FIRST_NAME": ("first_name", "NAME", False),
    "NAME_DEV": ("name_devanagari", "NAME", False),
    "ADDRESS": ("address_latin", "ADDRESS", False),
    "ADDRESS_DEV": ("address_devanagari", "ADDRESS", False),
    # Decoys: look like IDs, are never listed.
    "ORDER_ID": ("order_id", "ORDER_ID", True),
    "UTR": ("utr", "UTR", True),
    "UAN": ("uan", "UAN", True),
    "INVOICE": ("invoice", "INVOICE", True),
    "PINCODE": ("pincode", "PINCODE", True),
}


class Faker:
    """Seeded generator of synthetic values. ``partition`` picks the name pool."""

    def __init__(self, seed: int | random.Random = 0, partition: str = "train") -> None:
        self.rng = seed if isinstance(seed, random.Random) else random.Random(seed)
        self.partition = partition
        self.names = name_pools(partition)

    def value(self, slot: str) -> Value:
        """Generate one value for ``slot`` (see ``SLOTS``)."""
        try:
            method, label, is_decoy = SLOTS[slot]
        except KeyError:
            raise ValueError(f"unknown slot: {slot!r}") from None
        return Value(getattr(self, method)(), label, is_decoy)

    # -- helpers --

    def _digits(self, n: int, first: str = string.digits) -> str:
        return self.rng.choice(first) + "".join(self.rng.choices(string.digits, k=n - 1))

    def _pick(self, options, weights):
        return self.rng.choices(options, weights=weights)[0]

    # -- Aadhaar --

    def aadhaar_digits(self) -> str:
        """12 digits: first 2-9, valid Verhoeff check digit, not a palindrome."""
        while True:
            prefix = self._digits(11, "23456789")
            number = prefix + validators.verhoeff_check_digit(prefix)
            if validators.is_aadhaar(number):
                return number

    @staticmethod
    def format_aadhaar(digits: str, fmt: str) -> str:
        return {
            "spaced": f"{digits[:4]} {digits[4:8]} {digits[8:]}",
            "plain": digits,
            "dashed": f"{digits[:4]}-{digits[4:8]}-{digits[8:]}",
            "split48": f"{digits[:4]} {digits[4:]}",
        }[fmt]

    def aadhaar(self, fmt: str | None = None) -> str:
        """An Aadhaar in one of 4 formats: XXXX XXXX XXXX, unspaced, dashed, XXXX XXXXXXXX."""
        fmt = fmt or self._pick(["spaced", "plain", "dashed", "split48"], [50, 25, 15, 10])
        return self.format_aadhaar(self.aadhaar_digits(), fmt)

    def aadhaar_plain(self) -> str:
        return self.aadhaar("plain")

    # -- PAN, phone, email, UPI --

    def pan(self) -> str:
        holder = self._pick(list(_PAN_HOLDER_TYPES), [1, 1, 1, 1, 1, 1, 1, 1, 24, 1])  # mostly 'P'
        letters = lambda n: "".join(self.rng.choices(string.ascii_uppercase, k=n))  # noqa: E731
        pan = letters(3) + holder + letters(1) + self._digits(4) + letters(1)
        return pan.lower() if self.rng.random() < 0.08 else pan

    def phone_digits(self) -> str:
        return self._digits(10, "6789")

    def phone(self, fmt: str | None = None) -> str:
        """An Indian mobile: plain, spaced, dashed, +91 with spaces/dash, or +91 unspaced."""
        d = self.phone_digits()
        fmt = fmt or self._pick(
            ["plain", "spaced", "dashed", "plus_spaced", "plus_dashed", "plus_plain"],
            [20, 25, 15, 20, 10, 10],
        )
        return {
            "plain": d,
            "spaced": f"{d[:5]} {d[5:]}",
            "dashed": f"{d[:5]}-{d[5:]}",
            "plus_spaced": f"+91 {d[:5]} {d[5:]}",
            "plus_dashed": f"+91-{d}",
            "plus_plain": f"+91{d}",
        }[fmt]

    def phone_plain(self) -> str:
        return self.phone("plain")

    def _local_part(self) -> str:
        first = self.rng.choice(self.names.first).lower()
        last = self.rng.choice(self.names.last).lower()
        year = self.rng.randint(1965, 2006)
        return self._pick(
            [f"{first}.{last}", f"{first}{year}", f"{first}.{last[0]}", f"{first}_{last}",
             f"{first}{last}{self.rng.randint(1, 99)}", f"{first[0]}{last}"],
            [25, 20, 15, 10, 15, 15],
        )  # fmt: skip

    def email(self) -> str:
        return f"{self._local_part()}@{self.rng.choice(EMAIL_DOMAINS)}"

    def upi(self) -> str:
        local = self._pick([self._local_part(), self.phone_digits()], [75, 25])
        return f"{local}@{self.rng.choice(UPI_HANDLES)}"

    # -- Bank account and card --

    def account(self) -> str:
        """9-18 digits. Never passes Luhn or the Aadhaar check, so it is not mistaken for those."""
        while True:
            length = self._pick(list(range(9, 19)), [3, 8, 12, 12, 10, 14, 14, 10, 4, 3])
            # A 10-digit account starting 6-9 would look like a mobile number.
            number = self._digits(length, "12345" if length == 10 else "123456789")
            if length == 12 and validators.verhoeff_valid(number):
                continue
            if 13 <= length <= 19 and validators.luhn_valid(number):
                continue
            return number

    @staticmethod
    def _luhn_check_digit(body: str) -> str:
        total = 0
        for i, ch in enumerate(reversed(body)):
            n = int(ch)
            if i % 2 == 0:  # these digits get doubled once the check digit is appended
                n = n * 2 - 9 if n * 2 > 9 else n * 2
            total += n
        return str((10 - total % 10) % 10)

    def card_digits(self) -> str:
        """A Luhn-valid number: Visa, Mastercard or RuPay (16 digits), or Amex (15)."""
        network = self._pick(["visa", "mastercard", "rupay", "amex"], [40, 25, 25, 10])
        if network == "amex":
            body = self.rng.choice(["34", "37"]) + self._digits(12)
        elif network == "visa":
            body = "4" + self._digits(14)
        elif network == "mastercard":
            body = "5" + self.rng.choice("12345") + self._digits(13)
        else:
            body = self.rng.choice(["60", "65", "81", "82"]) + self._digits(13)
        return body + self._luhn_check_digit(body)

    def card(self, fmt: str | None = None) -> str:
        d = self.card_digits()
        fmt = fmt or self._pick(["spaced", "plain", "dashed"], [60, 25, 15])
        if fmt == "plain":
            return d
        sep = " " if fmt == "spaced" else "-"
        if len(d) == 15:  # Amex is written 4-6-5
            return sep.join([d[:4], d[4:10], d[10:]])
        return sep.join(d[i : i + 4] for i in range(0, 16, 4))

    def card_plain(self) -> str:
        return self.card("plain")

    def cvv(self) -> str:
        return f"{self.rng.randint(0, 999):03d}"

    def expiry(self) -> str:
        """MM/YY (sometimes MM/YYYY), always a month 01-12 and a year 2027-2033."""
        month, year = self.rng.randint(1, 12), self.rng.randint(2027, 2033)
        return (
            f"{month:02d}/{year}" if self.rng.random() < 0.15 else f"{month:02d}/{year % 100:02d}"
        )

    def otp(self) -> str:
        return str(self.rng.randint(100000, 999999))

    def dob(self) -> str:
        """A real calendar date between 1950 and 2007, in one of several formats."""
        day = datetime.date(1950, 1, 1) + datetime.timedelta(days=self.rng.randint(0, 20000))
        fmt = self._pick(["slash", "dash", "dot", "long", "short", "iso"], [30, 20, 10, 15, 15, 10])
        return {
            "slash": f"{day:%d/%m/%Y}",
            "dash": f"{day:%d-%m-%Y}",
            "dot": f"{day:%d.%m.%Y}",
            "long": f"{day.day} {_MONTHS[day.month - 1]} {day.year}",
            "short": f"{day:%d} {_MONTHS[day.month - 1][:3]} {day.year}",
            "iso": f"{day:%Y-%m-%d}",
        }[fmt]

    # -- Names and addresses --

    def first_name(self) -> str:
        return self.rng.choice(self.names.first)

    def name_latin(self) -> str:
        first, last = self.rng.choice(self.names.first), self.rng.choice(self.names.last)
        style = self._pick(["plain", "upper", "initial"], [75, 10, 15])
        if style == "upper":
            return f"{first} {last}".upper()
        if style == "initial":
            return f"{first} {self.rng.choice(string.ascii_uppercase)}. {last}"
        return f"{first} {last}"

    def name_devanagari(self) -> str:
        return self.rng.choice(self.names.devanagari)

    def _address_parts(self) -> tuple[str, int, int, str, str]:
        city = self.rng.choice(list(_CITIES))
        _, prefix, areas = _CITIES[city]
        area_idx = self.rng.randrange(len(areas))
        building_idx = self.rng.randrange(len(_BUILDINGS))
        pin = prefix + self._digits(3)
        return city, area_idx, building_idx, pin, self._house_number()

    def _house_number(self) -> str:
        n = self.rng.randint(1, 999)
        return self._pick(
            [f"{n}{self.rng.choice('ABCD')}", f"{n}", f"{n}/{self.rng.randint(1, 20)}"],
            [30, 40, 30],
        )

    def address_latin(self) -> str:
        city, a, b, pin, num = self._address_parts()
        area, building = _CITIES[city][2][a][0], _BUILDINGS[b][0]
        house = self._pick(
            [f"Flat {num}", f"Flat No. {num}", f"H.No. {num}", f"House No {num}", f"Plot {num}",
             f"Room {num}"],
            [30, 15, 15, 15, 15, 10],
        )  # fmt: skip
        return self._pick(
            [f"{house}, {building}, {area}, {city} {pin}",
             f"{house}, {building}, {area}, {city} - {pin}",
             f"{house}, {area}, {city}, {pin}",
             f"{house}, {building}, {area}, {city}, PIN {pin}"],
            [35, 25, 20, 20],
        )  # fmt: skip

    def address_devanagari(self) -> str:
        city, a, b, pin, num = self._address_parts()
        city_dev, _, areas = _CITIES[city]
        area, building = areas[a][1], _BUILDINGS[b][1]
        house = self._pick(
            [f"फ्लैट {num}", f"फ्लैट नं. {num}", f"मकान नं. {num}", f"प्लॉट {num}", f"कमरा {num}"],
            [30, 20, 25, 15, 10],
        )
        return self._pick(
            [f"{house}, {building}, {area}, {city_dev} {pin}",
             f"{house}, {building}, {area}, {city_dev} - {pin}",
             f"{house}, {area}, {city_dev}, {pin}"],
            [45, 30, 25],
        )  # fmt: skip

    # -- Decoys: IDs that must NOT be listed --

    def _twelve_digits(self, p_aadhaar_like: float) -> str:
        """12 digits; with probability ``p_aadhaar_like`` they pass the Aadhaar checks on purpose."""
        if self.rng.random() < p_aadhaar_like:
            return self.aadhaar_digits()
        while True:
            number = self._digits(12)
            if not validators.is_aadhaar(number):
                return number

    def order_id(self) -> str:
        """12 digits, about half of them checksum-valid, sometimes grouped like an Aadhaar."""
        digits = self._twelve_digits(0.5)
        return self.format_aadhaar(digits, self._pick(["plain", "spaced"], [70, 30]))

    def utr(self) -> str:
        """A 12-digit bank transaction reference; some pass the Aadhaar check on purpose."""
        return self._twelve_digits(0.4)

    def uan(self) -> str:
        """A 12-digit PF Universal Account Number (they start 10...); some pass Verhoeff."""
        if self.rng.random() < 0.5:
            prefix = "10" + self._digits(9)
            return prefix + validators.verhoeff_check_digit(prefix)
        return "10" + self._digits(10)

    def invoice(self) -> str:
        year = self.rng.randint(2024, 2026)
        n = self.rng.randint(1, 99999)
        return self._pick(
            [f"INV-{year}-{n:06d}", f"INV/{year % 100}-{year % 100 + 1}/{n}", f"BILL-{n}",
             f"GST/{year}/{n:05d}", f"RCPT{n:07d}"],
            [30, 20, 15, 20, 15],
        )  # fmt: skip

    def pincode(self) -> str:
        return self._digits(6, "12345678")
