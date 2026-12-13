"""Tests for shield.model (the model client and exact-match guard) and the finetuned merge.

The model endpoint is mocked: most tests inject a fake ``post`` function, and a few run a
real local HTTP server so the urllib path and the timeout are exercised too.
All values are synthetic. 2341 2341 2346 and 483917250263 are Verhoeff-valid fakes.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shield import engine, model
from shield.model import ModelUnavailable, guard, parse_items
from shield.rules import Span
from shield.vault import VaultStore

AADHAAR = "2341 2341 2346"


def fake_post(answer):
    """A ``post`` that returns ``answer`` and records what it was sent."""
    calls = []

    def post(url, payload, timeout):
        calls.append((url, payload, timeout))
        return answer(payload["text"]) if callable(answer) else answer

    post.calls = calls
    return post


def model_from(answer):
    """An engine ``model_extract`` backed by a fake endpoint."""
    post = fake_post(answer)
    return lambda text: model.extract(text, url="http://model.test", post=post)


def redact(text, extract, preset="ai_prompt"):
    return engine.redact(text, "finetuned", preset, store=VaultStore(), model_extract=extract)


# --- parsing ---


def test_parse_plain_list():
    raw = [{"type": "NAME", "text": "Ramesh Kumar"}, {"type": "aadhaar", "text": AADHAAR}]
    assert parse_items(raw) == [
        {"type": "NAME", "text": "Ramesh Kumar"},
        {"type": "AADHAAR", "text": AADHAAR},
    ]


@pytest.mark.parametrize(
    "raw",
    [
        "not json at all",
        "[{bad json",
        '{"type": "NAME"}',
        42,
        None,
        {"something": []},
    ],
)
def test_parse_bad_output_gives_empty_list(raw):
    assert parse_items(raw) == []


def test_parse_json_string_inside_a_code_fence():
    raw = 'Here you go:\n```json\n[{"type":"NAME","text":"Sita"}]\n```'
    assert parse_items(raw) == [{"type": "NAME", "text": "Sita"}]


def test_parse_drops_bad_items():
    raw = [
        {"type": "NAME"},
        {"type": "WEIRD", "text": "x"},
        {"type": "NAME", "text": "   "},
        {"type": 5, "text": "x"},
        "string",
        {"type": "PAN", "text": "ABCPE1234F"},
    ]
    assert parse_items(raw) == [{"type": "PAN", "text": "ABCPE1234F"}]


def test_parse_wrapped_dict():
    assert parse_items({"items": [{"type": "NAME", "text": "Sita"}]}) == [
        {"type": "NAME", "text": "Sita"}
    ]


# --- exact-match guard ---


def test_guard_maps_every_occurrence():
    text = "Ramesh ne kaha, Ramesh ka PAN ABCPE1234F"
    spans = guard(text, [{"type": "NAME", "text": "Ramesh"}])
    assert [(s.start, s.end) for s in spans] == [(0, 6), (16, 22)]
    assert all(s.source == "model" and s.label == "NAME" for s in spans)


def test_guard_drops_hallucinated_text():
    text = "Mera naam Sita hai"
    assert guard(text, [{"type": "NAME", "text": "Gita Sharma"}]) == []


def test_guard_drops_invalid_aadhaar():
    text = "number 2345 6789 0123 hai"  # fails Verhoeff
    assert guard(text, [{"type": "AADHAAR", "text": "2345 6789 0123"}]) == []


def test_guard_keeps_valid_aadhaar():
    text = f"number {AADHAAR} hai"
    [span] = guard(text, [{"type": "AADHAAR", "text": AADHAAR}])
    assert text[span.start : span.end] == AADHAAR


def test_guard_ignores_matches_inside_longer_words():
    text = "Program by Ram"
    spans = guard(text, [{"type": "NAME", "text": "Ram"}])
    assert [(s.start, s.end) for s in spans] == [(11, 14)]


def test_guard_devanagari_name():
    text = "शिकायत: रमेश कुमार का खाता"
    [span] = guard(text, [{"type": "NAME", "text": "रमेश कुमार"}])
    assert text[span.start : span.end] == "रमेश कुमार"


def test_guard_drops_bad_structured_ids():
    text = "pan ABCZE1234F upi abc@notabank card 4111 1111 1111 1112"
    items = [
        {"type": "PAN", "text": "ABCZE1234F"},  # Z is not a holder type
        {"type": "UPI", "text": "abc@notabank"},  # unknown handle
        {"type": "CARD", "text": "4111 1111 1111 1112"},  # fails Luhn
    ]
    assert guard(text, items) == []


# --- HTTP client ---


def test_no_model_url_is_unavailable(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    with pytest.raises(ModelUnavailable):
        model.extract("text")


def test_endpoint_url():
    assert model.endpoint_url("https://x.modal.run") == "https://x.modal.run/extract"
    assert model.endpoint_url("https://x.modal.run/") == "https://x.modal.run/extract"
    assert model.endpoint_url("https://x.modal.run/extract") == "https://x.modal.run/extract"


def test_request_body_is_the_text():
    post = fake_post([])
    model.extract("hello", url="http://model.test", post=post)
    [(url, payload, timeout)] = post.calls
    assert url == "http://model.test/extract"
    assert payload == {"text": "hello"}
    assert timeout == model.TIMEOUT_S == 8.0


def test_slow_model_times_out():
    def slow(url, payload, timeout):
        time.sleep(1)
        return []

    started = time.perf_counter()
    with pytest.raises(ModelUnavailable):
        model.extract("x", url="http://model.test", timeout=0.1, post=slow)
    assert time.perf_counter() - started < 0.9


def test_unusable_output_is_unavailable():
    with pytest.raises(ModelUnavailable):
        model.extract("x", url="http://model.test", post=fake_post("garbage"))


def test_post_error_is_unavailable():
    def broken(url, payload, timeout):
        raise ConnectionError("refused")

    with pytest.raises(ModelUnavailable):
        model.extract("x", url="http://model.test", post=broken)


# --- engine merge (finetuned mode) ---


def test_happy_path_names_and_ids():
    text = f"Mera aadhaar {AADHAAR} hai, naam रमेश कुमार"
    answer = [{"type": "AADHAAR", "text": AADHAAR}, {"type": "NAME", "text": "रमेश कुमार"}]
    r = redact(text, model_from(answer))
    assert r.fallback_used is False
    assert r.masked_text == "Mera aadhaar [AADHAAR_1] hai, naam [NAME_1]"
    sources = {s.label: s.source for s in r.spans}
    assert sources == {"AADHAAR": "rule", "NAME": "model"}


def test_names_masked_with_presets():
    text = "Customer Sita Sharma called"
    extract = model_from([{"type": "NAME", "text": "Sita Sharma"}])
    assert redact(text, extract).masked_text == "Customer [NAME_1] called"
    assert redact(text, extract, "support_screen").masked_text == "Customer [NAME] called"


def test_hallucinated_text_is_dropped_in_merge():
    text = "Customer called about a refund"
    r = redact(text, model_from([{"type": "NAME", "text": "Rahul Verma"}]))
    assert r.masked_text == text
    assert r.spans == [] and r.fallback_used is False


def test_invalid_aadhaar_from_model_is_dropped():
    text = "ref 2345 6789 0123 dekho"
    r = redact(text, model_from([{"type": "AADHAAR", "text": "2345 6789 0123"}]))
    assert r.masked_text == text


def test_ask_settled_by_model():
    text = f"number {AADHAAR} note"
    regex = engine.redact(text, "regex", store=VaultStore())
    assert [s.action for s in regex.spans] == ["ask"]
    r = redact(text, model_from([{"type": "AADHAAR", "text": AADHAAR}]))
    [span] = r.spans
    assert span.action == "masked" and span.source == "model" and span.label == "AADHAAR"


def test_ask_stays_ask_when_model_does_not_list_it():
    # Fail safe: a missed Aadhaar is worse than a hidden order number.
    text = f"number {AADHAAR} note"
    r = redact(text, model_from([]))
    [span] = r.spans
    assert span.action == "ask" and span.source == "rule"
    assert AADHAAR not in r.masked_text  # ask is masked (fail safe)


def test_ask_stays_masked_when_the_model_is_unavailable():
    def down(text):
        raise ModelUnavailable("down")

    text = f"number {AADHAAR} note"
    r = engine.redact(text, "finetuned", "ai_prompt", store=VaultStore(), model_extract=down)
    [span] = r.spans
    assert r.fallback_used and span.action == "ask" and span.source == "rule"
    assert AADHAAR not in r.masked_text  # ask is masked (fail safe)


def test_rules_win_on_kept_decoy():
    text = "Order ID 483917250263 shipped"
    r = redact(text, model_from([{"type": "AADHAAR", "text": "483917250263"}]))
    [span] = r.spans
    assert span.action == "kept" and span.source == "rule"
    assert r.masked_text == text


def test_address_containing_a_phone_replaces_it():
    address = "Flat 12, MG Road, Pune 411001, ph 9876543210"
    text = f"Deliver to {address} today"
    r = redact(text, model_from([{"type": "ADDRESS", "text": address}]))
    assert r.masked_text == "Deliver to [ADDRESS_1] today"


def test_longest_name_wins():
    text = "Ramesh Kumar ne call kiya"
    answer = [{"type": "NAME", "text": "Ramesh"}, {"type": "NAME", "text": "Ramesh Kumar"}]
    assert redact(text, model_from(answer)).masked_text == "[NAME_1] ne call kiya"


def test_model_structured_id_missed_by_rules_is_added():
    text = "mobile no. 98765 432 10 pe call karo"  # odd grouping the rules do not join
    rules_only = engine.redact(text, "regex", store=VaultStore())
    assert not any(s.label == "PHONE" for s in rules_only.spans)
    r = redact(text, model_from([{"type": "PHONE", "text": "98765 432 10"}]))
    assert r.masked_text == "mobile no. [PHONE_1] pe call karo"


def test_timeout_falls_back_to_rules():
    def slow(url, payload, timeout):
        time.sleep(1)
        return []

    text = f"aadhaar {AADHAAR}"
    extract = lambda t: model.extract(t, url="http://model.test", timeout=0.1, post=slow)  # noqa: E731
    r = redact(text, extract)
    assert r.fallback_used is True
    assert r.masked_text == "aadhaar [AADHAAR_1]"


def test_no_model_url_falls_back(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    r = engine.redact(f"aadhaar {AADHAAR}", "finetuned", store=VaultStore())
    assert r.fallback_used is True
    assert r.masked_text == "aadhaar [AADHAAR_1]"


def test_regex_mode_never_calls_the_model():
    def boom(text):
        raise AssertionError("model called in regex mode")

    r = engine.redact("Sita", "regex", store=VaultStore(), model_extract=boom)
    assert r.fallback_used is False


def test_restore_round_trip_with_model_spans():
    store = VaultStore()
    text = "Sita Sharma ka PAN ABCPE1234F"
    extract = model_from([{"type": "NAME", "text": "Sita Sharma"}])
    r = engine.redact(text, "finetuned", store=store, model_extract=extract)
    assert r.masked_text == "[NAME_1] ka PAN [PAN_1]"
    assert engine.restore(r.masked_text, r.vault_id, store=store).restored_text == text


def test_merge_output_is_sorted_and_non_overlapping():
    rule = [Span(0, 4, "PAN", 0.9, "masked"), Span(10, 14, "AADHAAR", 0.5, "ask")]
    mdl = [
        Span(2, 6, "NAME", 0.85, "masked", "model"),
        Span(20, 25, "NAME", 0.85, "masked", "model"),
    ]
    merged = engine.merge(rule, mdl)
    assert [(s.start, s.end) for s in merged] == [(0, 4), (10, 14), (20, 25)]
    assert merged[1].action == "ask"


# --- a real local HTTP server ---


class _Handler(BaseHTTPRequestHandler):
    answer = b"[]"
    delay = 0.0

    def do_POST(self):  # noqa: N802 - http.server naming
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        time.sleep(self.delay)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(self.answer)

    def log_message(self, *args):  # keep test output (and any text) out of stderr
        pass


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()
    _Handler.answer, _Handler.delay = b"[]", 0.0


def test_real_http_happy_path(server, monkeypatch):
    _Handler.answer = json.dumps([{"type": "NAME", "text": "Sita"}]).encode()
    monkeypatch.setenv("MODEL_URL", f"http://127.0.0.1:{server.server_address[1]}")
    r = engine.redact("Sita ka order", "finetuned", store=VaultStore())
    assert r.fallback_used is False
    assert r.masked_text == "[NAME_1] ka order"


def test_real_http_timeout(server, monkeypatch):
    _Handler.delay = 1.0
    monkeypatch.setenv("MODEL_URL", f"http://127.0.0.1:{server.server_address[1]}")
    monkeypatch.setattr(model, "TIMEOUT_S", 0.2)
    r = engine.redact("Sita ka order", "finetuned", store=VaultStore())
    assert r.fallback_used is True
    assert r.masked_text == "Sita ka order"


def test_real_http_server_down(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://127.0.0.1:9")  # nothing listens on the discard port
    r = engine.redact("Sita", "finetuned", store=VaultStore())
    assert r.fallback_used is True


# ---- warm-up state (the endpoint scales to zero; /api/health wakes it) ----


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_warm_state_off_without_model_url(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    state = model._WarmState()
    assert state.status() == "off"
    assert state.warm_up(get=lambda url, t: None) == "off"


def test_warm_up_wakes_once_then_ready(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://model.test")
    clock, release, calls = _Clock(), threading.Event(), []

    def slow_get(url, timeout):
        calls.append(url)
        release.wait(5)

    state = model._WarmState(clock)
    assert state.status() == "asleep"
    assert state.warm_up(get=slow_get) == "waking"
    assert state.warm_up(get=slow_get) == "waking"  # no second call while one is in flight
    release.set()
    for _ in range(100):
        if state.status() == "ready":
            break
        time.sleep(0.01)
    assert state.status() == "ready"
    assert calls == ["http://model.test"]
    clock.now += model.READY_FOR_S + 1  # the endpoint has scaled down again by now
    assert state.status() == "asleep"


def test_failed_warm_up_goes_back_to_asleep(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://model.test")
    state = model._WarmState()

    def broken(url, timeout):
        raise OSError("down")

    state.warm_up(get=broken)
    for _ in range(100):
        if state.status() != "waking":
            break
        time.sleep(0.01)
    assert state.status() == "asleep"


def _wait_until_not_waking(state) -> None:
    for _ in range(100):
        if not state._waking:
            return
        time.sleep(0.01)


def test_keep_alive_pings_a_ready_endpoint_only_when_stale(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://model.test")
    clock, calls = _Clock(), []
    state = model._WarmState(clock)
    state.mark_ok()

    def get(url, timeout):
        calls.append(url)

    # Fresh answer: nothing to do, and a plain warm_up never pings a ready endpoint.
    assert state.warm_up(get=get, refresh_after=80) == "ready"
    assert state.warm_up(get=get) == "ready"
    clock.now += 100  # still "ready" (under 240 s) but older than the keep-alive age
    assert state.warm_up(get=get) == "ready"
    assert calls == []
    assert state.warm_up(get=get, refresh_after=80) == "ready"
    _wait_until_not_waking(state)
    assert calls == ["http://model.test"]
    # The ping restarted the clock, so the next keep-alive right after it does nothing.
    assert state.warm_up(get=get, refresh_after=80) == "ready"
    assert calls == ["http://model.test"]


def test_keep_alive_does_not_wake_a_model_that_is_off(monkeypatch):
    monkeypatch.delenv("MODEL_URL", raising=False)
    state = model._WarmState()
    assert state.warm_up(get=lambda url, t: None, refresh_after=80) == "off"


def test_engine_skips_the_model_while_it_wakes(monkeypatch):

    monkeypatch.setattr(model, "status", lambda: "waking")

    def must_not_call(text, *a, **k):
        raise AssertionError("the model must not be called while it is waking")

    monkeypatch.setattr(model, "extract", must_not_call)
    r = engine.redact("Mera aadhaar 2341 2341 2346 hai", "finetuned", "ai_prompt")
    assert r.fallback_used is True
    assert "[AADHAAR_1]" in r.masked_text


# --- keep-alive HTTP client (12 Dec) ----------------------------------------------------------


def _local_server(close_after_first: bool = False):
    import json as _json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    seen = {"connections": set(), "requests": 0}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_POST(self):  # noqa: N802
            length = int(self.headers["Content-Length"])
            self.rfile.read(length)
            seen["connections"].add(self.client_address)
            seen["requests"] += 1
            body = _json.dumps([{"type": "PAN", "text": "ABCPE1234F"}]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            if close_after_first:
                self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
            if close_after_first:
                self.close_connection = True

        def log_message(self, *args):  # silence
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, seen


@pytest.mark.parametrize("close_after_first", [False, True])
def test_post_json_reuses_or_recovers_connections(close_after_first):
    from shield import model as m

    server, seen = _local_server(close_after_first)
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/extract"
        for _ in range(3):
            assert m._post_json(url, {"text": "PAN ABCPE1234F"}, 5.0) == [
                {"type": "PAN", "text": "ABCPE1234F"}
            ]
        assert seen["requests"] == 3
        # Kept alive: one connection; server closing each time: a new one per request.
        assert len(seen["connections"]) == (3 if close_after_first else 1)
    finally:
        server.shutdown()
        m._drop_connection("http", f"127.0.0.1:{server.server_address[1]}")
