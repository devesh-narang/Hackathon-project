"""Keep personal data out of log files.

``RedactingFilter`` plugs into the standard ``logging`` module and ``structlog_processor`` into a
structlog chain. Both run the ``log_file`` preset of the rules engine on the log line: every
Aadhaar, PAN, card, phone, email and UPI ID becomes ``[TYPE:abcd]``, where ``abcd`` is a keyed
hash, so the same value always gives the same tag (you can still follow one customer through a
log without seeing who they are). Nothing is stored and nothing is sent anywhere; the rules
run on this machine. Set ``SHIELD_HMAC_KEY`` so the tags are not the public development ones.

Standard logging, four lines::

    import logging
    from shield.logfilter import RedactingFilter

    handler = logging.FileHandler("app.log")
    handler.addFilter(RedactingFilter())          # attach it to the handler that writes the file
    logging.getLogger().addHandler(handler)

A filter on a *logger* only sees records logged through that exact logger, not its children, so
attach it to the handler. It rewrites the record in place, so handlers that run after it see the
masked text too. Names and addresses are not found by the rules (they need the AI model), so
this stops identity and payment numbers, not every personal detail.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, MutableMapping
from typing import Any

from . import engine

_MAX_DEPTH = 4  # how deep into nested dicts and lists the structlog processor looks


def _worth_scanning(text: str) -> bool:
    """Every value the rules find has a digit or an @ in it (Devanagari digits count), so a line
    without either is passed through untouched. This keeps the common log line almost free."""
    return any(ch.isdigit() or ch == "@" for ch in text)


def scrub(text: str) -> str:
    """``text`` with personal data replaced by ``[TYPE:abcd]`` tags (``log_file`` preset)."""
    if not _worth_scanning(text):
        return text
    return engine.redact(text, "regex", "log_file").masked_text


class RedactingFilter(logging.Filter):
    """Masks personal data in each record's message, exception text and stack text.

    It never drops a record: ``filter`` always returns True.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - a bad format string must not lose the line
            message = str(record.msg)  # the arguments are dropped, so they cannot leak
        record.msg = scrub(message)
        record.args = None
        if record.exc_info and record.exc_info[0] is not None and not record.exc_text:
            record.exc_text = scrub(logging.Formatter().formatException(record.exc_info))
        elif record.exc_text:
            record.exc_text = scrub(record.exc_text)
        if record.stack_info:
            record.stack_info = scrub(record.stack_info)
        return True


def install(target: logging.Logger | logging.Handler | None = None) -> RedactingFilter:
    """Attach one ``RedactingFilter`` and return it (call ``removeFilter`` to undo).

    With a handler, it goes on that handler. With a logger, on every handler that logger has now.
    With nothing, on every handler of the root logger. Call it after the handlers are set up.
    """
    flt = RedactingFilter()
    if isinstance(target, logging.Handler):
        target.addFilter(flt)
        return flt
    logger = target if target is not None else logging.getLogger()
    for handler in logger.handlers:
        handler.addFilter(flt)
    return flt


def _scrub_value(value: Any, depth: int) -> Any:
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):  # a phone number or an account number logged as an integer
        text = scrub(str(value))
        return text if text != str(value) else value
    if depth >= _MAX_DEPTH:
        return value
    if isinstance(value, Mapping):
        return {k: _scrub_value(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_scrub_value(v, depth + 1) for v in value)
    return value


def structlog_processor(
    logger: Any, method_name: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    """A structlog processor: masks every string (and big integer) value of the event.

    Add it before the renderer::

        structlog.configure(
            processors=[..., structlog_processor, structlog.processors.JSONRenderer()]
        )

    Keys are left alone; only values are scrubbed. structlog does not need to be installed here.
    """
    return {key: _scrub_value(value, 0) for key, value in event_dict.items()}
