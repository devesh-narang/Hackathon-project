"""Unit tests for shield/validators.py. All numbers here are synthetic."""

import pytest

from shield import validators as v


def with_check(prefix: str) -> str:
    """A number whose last digit is the correct Verhoeff check digit."""
    return prefix + v.verhoeff_check_digit(prefix)


# --- Aadhaar / Verhoeff ---


@pytest.mark.parametrize(
    "value", ["2341 2341 2346", "234123412346", "2341-2341-2346", "2341 23412346", "2341.2341.2346"]
)
def test_aadhaar_valid_in_every_format(value):
    assert v.is_aadhaar(value)


def test_aadhaar_fails_verhoeff():
    # The docs warn about this one: it looks right but the check digit is wrong.
    assert not v.is_aadhaar("2345 6789 0123")


@pytest.mark.parametrize("first", ["0", "1"])
def test_aadhaar_first_digit_must_be_2_to_9(first):
    number = with_check(first + "2341234123")  # checksum-valid, wrong first digit
    assert len(number) == 12 and v.verhoeff_valid(number)
    assert not v.is_aadhaar(number)


def test_aadhaar_rejects_palindromes_even_with_valid_checksum():
    # Find a 12-digit palindrome that passes Verhoeff, then check it is still refused.
    for half in range(200000, 300000):
        number = f"{half}{str(half)[::-1]}"
        if v.verhoeff_valid(number):
            assert not v.is_aadhaar(number)
            return
    pytest.fail("no palindrome found")  # pragma: no cover


@pytest.mark.parametrize("value", ["", "2341 2341 234", "2341 2341 2346 7", "2341 2341 234A"])
def test_aadhaar_rejects_wrong_length_or_letters(value):
    assert not v.is_aadhaar(value)


@pytest.mark.parametrize("prefix", ["2341234123", "4839172502", "1001234567", "9"])
def test_verhoeff_check_digit_round_trip(prefix):
    assert v.verhoeff_valid(with_check(prefix))


# --- Luhn / cards ---


@pytest.mark.parametrize(
    "value", ["4111111111111111", "4111 1111 1111 1111", "3782 822463 10005", "4111-1111-1111-1111"]
)
def test_card_valid(value):
    assert v.is_card_number(value)


@pytest.mark.parametrize(
    "value",
    ["4111111111111112", "4111 1111 1111", "0000000000000000", "41111111111111111111", "abcd"],
)
def test_card_invalid(value):
    assert not v.is_card_number(value)


def test_luhn_valid_basic():
    assert v.luhn_valid("79927398713")
    assert not v.luhn_valid("79927398710")


# --- PAN / IFSC ---


@pytest.mark.parametrize("value", ["ABCPE1234F", "abcpe1234f", "AAACB1234C"])
def test_pan_valid(value):
    assert v.is_pan(value)


@pytest.mark.parametrize("value", ["ABCDE1234F", "ABCPE12345", "ABCP1234F", "ABCPE1234FG"])
def test_pan_invalid(value):
    assert not v.is_pan(value)


@pytest.mark.parametrize("value", ["HDFC0001234", "hdfc0001234", "SBIN0ABC123"])
def test_ifsc_valid(value):
    assert v.is_ifsc(value)


@pytest.mark.parametrize("value", ["HDFC1001234", "HDF00001234", "HDFC000123"])
def test_ifsc_invalid(value):
    assert not v.is_ifsc(value)


# --- Phone ---


@pytest.mark.parametrize(
    "value",
    [
        "9876543210",
        "98765 43210",
        "98765-43210",
        "+91 98765 43210",
        "+91-9876543210",
        "919876543210",
    ],
)
def test_mobile_valid(value):
    assert v.is_indian_mobile(value)


@pytest.mark.parametrize("value", ["5876543210", "98765 4321", "12345", "+1 98765 43210"])
def test_mobile_invalid(value):
    assert not v.is_indian_mobile(value)


# --- UPI / email ---


@pytest.mark.parametrize(
    "value", ["rahul.s@okaxis", "RAHUL@YBL", "9876543210@paytm", "a-b_c@oksbi"]
)
def test_upi_valid(value):
    assert v.is_upi(value)


@pytest.mark.parametrize(
    "value", ["a@okaxis", "rahul@unknownbank", "rahul.okaxis", "rahul@gmail.com"]
)
def test_upi_invalid(value):
    assert not v.is_upi(value)


@pytest.mark.parametrize("value", ["sunita.v@example.com", "a+b@mail.co.in"])
def test_email_valid(value):
    assert v.is_email(value)


@pytest.mark.parametrize("value", ["no-at-sign.com", "a@b", "@example.com", "a@.com"])
def test_email_invalid(value):
    assert not v.is_email(value)
