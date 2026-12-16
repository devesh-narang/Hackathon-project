"""shield.logfilter: personal data never reaches a log file. All values are made up."""

import io
import logging
import re

import pytest

from shield import logfilter

AADHAAR = "2341 2341 2346"
PAN = "ABCPE1234F"
PHONE = "9876543210"
DECOY = "234123412346"


@pytest.fixture
def log():
    """A logger writing to a string through a handler that has the filter attached."""
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    handler.addFilter(logfilter.RedactingFilter())
    logger = logging.getLogger(f"test.logfilter.{id(stream)}")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    logger.addHandler(handler)
    return logger, stream


def test_message_is_masked(log):
    logger, stream = log
    logger.info("KYC for aadhaar %s and PAN %s", AADHAAR, PAN)
    out = stream.getvalue()
    assert "2341" not in out and PAN not in out
    assert re.search(r"aadhaar \[AADHAAR:[0-9a-f]{4}\]", out)
    assert re.search(r"PAN \[PAN:[0-9a-f]{4}\]", out)


def test_f_string_message_is_masked(log):
    logger, stream = log
    logger.warning(f"call {PHONE} failed")
    assert PHONE not in stream.getvalue() and "[PHONE:" in stream.getvalue()


def test_same_value_gives_the_same_tag(log):
    logger, stream = log
    logger.info(f"first {PAN}")
    logger.info(f"second {PAN}")
    tags = re.findall(r"\[PAN:([0-9a-f]{4})\]", stream.getvalue())
    assert len(tags) == 2 and tags[0] == tags[1]


def test_exception_text_is_masked_too(log):
    logger, stream = log
    try:
        raise ValueError(f"bad aadhaar {AADHAAR}")
    except ValueError:
        logger.exception("lookup failed")
    out = stream.getvalue()
    assert "Traceback" in out and "ValueError" in out  # the traceback is still there
    assert "2341" not in out


def test_lines_without_personal_data_are_unchanged(log):
    logger, stream = log
    logger.info("served /health in 12 ms at 2026-12-16 10:11:12")
    assert stream.getvalue() == "INFO served /health in 12 ms at 2026-12-16 10:11:12\n"


def test_a_log_field_decoy_is_kept(log):
    logger, stream = log
    logger.info(f"request_id={DECOY} done")
    assert DECOY in stream.getvalue()


def test_a_bad_format_string_does_not_lose_the_line_or_leak_arguments(log):
    logger, stream = log
    logger.info("value %d", f"x{PAN}")  # wrong type for %d
    out = stream.getvalue()
    assert "value %d" in out and PAN not in out


def test_the_filter_never_drops_a_record():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "plain", None, None)
    assert logfilter.RedactingFilter().filter(record) is True


def test_install_puts_the_filter_on_a_handler_and_returns_it():
    handler = logging.StreamHandler(io.StringIO())
    flt = logfilter.install(handler)
    assert flt in handler.filters
    handler.removeFilter(flt)
    assert flt not in handler.filters


def test_install_on_a_logger_covers_its_handlers():
    logger = logging.Logger("test.logfilter.install")
    first, second = logging.StreamHandler(io.StringIO()), logging.StreamHandler(io.StringIO())
    logger.addHandler(first)
    logger.addHandler(second)
    flt = logfilter.install(logger)
    assert flt in first.filters and flt in second.filters


# --- structlog processor (a plain function, structlog itself is not needed) ---


def test_structlog_processor_masks_nested_values_and_leaves_keys_alone():
    event = {
        "event": f"paid by {PAN}",
        "level": "info",
        "user": {"phone": PHONE, "tags": ["vip", f"aadhaar {AADHAAR}"]},
        "retries": 3,
        "ok": True,
    }
    out = logfilter.structlog_processor(None, "info", event)
    flat = repr(out)
    assert PAN not in flat and PHONE not in flat and "2341" not in flat
    assert out["level"] == "info" and out["retries"] == 3 and out["ok"] is True
    assert out["user"]["tags"][0] == "vip" and isinstance(out["user"]["tags"], list)
    assert "[PAN:" in out["event"] and "[PHONE:" in out["user"]["phone"]
    assert event["event"] == f"paid by {PAN}"  # the input event is not changed


def test_structlog_processor_masks_a_phone_logged_as_an_integer():
    out = logfilter.structlog_processor(None, "info", {"phone": int(PHONE), "count": 12})
    assert isinstance(out["phone"], str) and "[PHONE:" in out["phone"]
    assert out["count"] == 12


def test_the_missing_key_warning_does_not_loop_through_the_filter(monkeypatch):
    """policy logs one warning the first time it runs without SHIELD_HMAC_KEY. If that warning
    goes through this same filter (the root logger), it must not recurse."""
    from shield import policy

    monkeypatch.delenv("SHIELD_HMAC_KEY", raising=False)
    monkeypatch.setattr(policy, "_warned_dev_key", False)
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(logfilter.RedactingFilter())
    root = logging.getLogger()
    root.addHandler(handler)
    old_level = root.level
    root.setLevel(logging.INFO)
    try:
        logging.getLogger("app").warning(f"pan {PAN}")
    finally:
        root.removeHandler(handler)
        root.setLevel(old_level)
    out = stream.getvalue()
    assert "[PAN:" in out and PAN not in out
    assert "development default key" in out  # the warning itself was logged, once
