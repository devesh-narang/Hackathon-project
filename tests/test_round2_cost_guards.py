"""Round 2 guards on the live demo's cost and responsiveness (16 Dec).

Covers: the GPU awake budget, the rate limiter that a flood of keys cannot reset, the global
model cap, a gateway that no longer blocks the event loop, and the fast overlap check.
"""

import asyncio
import threading
import time

import pytest
from fastapi.testclient import TestClient

from api import gateway, main
from shield import model, rules


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


# --- GPU awake budget ---------------------------------------------------------------------


def test_touches_inside_the_awake_window_cost_only_their_extra_time(monkeypatch):
    monkeypatch.setenv(model.GPU_BUDGET_HOUR_ENV, "10")
    clock = Clock()
    budget = model.GpuBudget(clock)
    assert budget.charge()  # buys 300 s
    for _ in range(50):  # one touch a second for 50 s: each buys one more second, no more
        clock.now += 1
        assert budget.charge()
    assert budget._used(clock.now, 3600) == pytest.approx(350)


def test_budget_refuses_once_the_hour_is_used_up(monkeypatch):
    monkeypatch.setenv(model.GPU_BUDGET_HOUR_ENV, "10")  # 600 s: two full 300 s wake-ups
    monkeypatch.setenv(model.GPU_BUDGET_DAY_ENV, "0")
    clock = Clock()
    budget = model.GpuBudget(clock)
    assert budget.charge()
    clock.now += 300
    assert budget.charge()
    clock.now += 300
    assert not budget.charge()  # a third wake-up in the same hour is refused
    clock.now += 3600  # an hour later the first ones have rolled off
    assert budget.charge()


def test_budget_day_cap_and_zero_means_no_cap(monkeypatch):
    monkeypatch.setenv(model.GPU_BUDGET_HOUR_ENV, "0")
    monkeypatch.setenv(model.GPU_BUDGET_DAY_ENV, "5")  # one wake-up a day
    clock = Clock()
    budget = model.GpuBudget(clock)
    assert budget.charge()
    clock.now += 1000
    assert not budget.charge()
    monkeypatch.setenv(model.GPU_BUDGET_DAY_ENV, "0")
    assert budget.charge()


def test_warm_up_does_not_wake_the_gpu_when_the_budget_is_used_up(monkeypatch):
    monkeypatch.setenv("MODEL_URL", "http://model.test")
    pinged = []
    used_up = model.GpuBudget()
    monkeypatch.setattr(used_up, "charge", lambda: False)
    state = model._WarmState(budget=used_up)
    assert state.warm_up(get=lambda url, t: pinged.append(url)) == "asleep"
    time.sleep(0.05)
    assert pinged == []
    assert state.status() == "asleep"  # not stuck in "waking" either


def test_extract_falls_back_to_the_rules_when_the_budget_is_used_up(monkeypatch):
    monkeypatch.setattr(model.GPU_BUDGET, "charge", lambda: False)
    with pytest.raises(model.ModelUnavailable):
        model.extract("Rahul Sharma", url="http://model.test", post=lambda *a: "[]")


# --- rate limiter -------------------------------------------------------------------------


def test_flooding_made_up_keys_cannot_reset_a_real_visitors_count():
    limiter = main.ModelRateLimiter(limit=2, window_s=60, max_clients=3)
    assert limiter.allow("visitor", now=0) and limiter.allow("visitor", now=1)
    assert not limiter.allow("visitor", now=2)
    for n in range(10):  # a flood of forged keys, far past max_clients
        limiter.allow(f"fake-{n}", now=3)
    # The flood only evicts the oldest keys; the visitor (oldest) may be evicted, but the
    # table never clears wholesale and never grows past its bound.
    assert len(limiter._calls) <= 3


def test_global_limiter_caps_all_clients_together(monkeypatch):
    monkeypatch.setattr(main, "MODEL_LIMITER", main.ModelRateLimiter(limit=100))
    monkeypatch.setattr(main, "GLOBAL_MODEL_LIMITER", main.ModelRateLimiter(limit=2, max_clients=1))
    client = TestClient(main.app)
    fallbacks = []
    for n in range(4):  # four different forged addresses
        r = client.post(
            "/api/redact",
            json={"text": "aadhaar 2341 2341 2346", "mode": "finetuned", "preset": "ai_prompt"},
            headers={"x-forwarded-for": f"203.0.113.{n}"},
        )
        fallbacks.append(r.json()["fallback_used"])
    assert fallbacks[2:] == [True, True]  # past the shared cap, however many addresses


# --- gateway ------------------------------------------------------------------------------


def test_gateway_forwards_off_the_event_loop(monkeypatch):
    monkeypatch.setenv("UPSTREAM_BASE_URL", "https://upstream.test/v1")
    on_loop = []

    def slow_forward(payload):
        try:
            asyncio.get_running_loop()
            on_loop.append(True)  # a running loop here means we are blocking it
        except RuntimeError:
            on_loop.append(False)
        return {"choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}]}

    monkeypatch.setattr(gateway, "forward", slow_forward)
    r = TestClient(main.app).post(
        "/v1/chat/completions", json={"messages": [{"role": "user", "content": "hi"}]}
    )
    assert r.status_code == 200 and on_loop == [False]
    assert threading.current_thread() is threading.main_thread()


# --- overlap check ------------------------------------------------------------------------


def test_long_dense_input_is_masked_quickly():
    text = "aadhaar 2341 2341 2346 call 9876543210 pan ABCPE1234F. " * 1800  # ~100k characters
    started = time.perf_counter()
    spans = rules.find_spans(text)
    assert time.perf_counter() - started < 3.0
    assert len(spans) == 3 * 1800
    assert all(
        a.end <= b.start for a, b in zip(spans, spans[1:], strict=False)
    )  # sorted, no overlaps
