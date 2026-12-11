"""Unit tests for shield/vault.py."""

import pytest

from shield.vault import MAX_VAULTS, TTL_SECONDS, VaultNotFound, VaultStore, canonical_value


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def store(clock):
    return VaultStore(clock=clock)


def test_same_value_gets_the_same_placeholder(store):
    vault = store.create()
    assert vault.add("AADHAAR", "2341 2341 2346") == "[AADHAAR_1]"
    assert vault.add("AADHAAR", "2341 2341 2346") == "[AADHAAR_1]"
    assert len(vault) == 1


def test_different_formats_of_one_value_share_a_placeholder(store):
    vault = store.create()
    first = vault.add("AADHAAR", "2341 2341 2346")
    assert vault.add("AADHAAR", "234123412346") == first
    assert vault.add("AADHAAR", "2341-2341-2346") == first
    assert vault.add("PHONE", "+91 98765 43210") == vault.add("PHONE", "98765-43210")
    assert vault.add("UPI", "Rahul.S@okaxis") == vault.add("UPI", "rahul.s@okaxis")


def test_counters_are_per_label(store):
    vault = store.create()
    assert vault.add("AADHAAR", "2341 2341 2346") == "[AADHAAR_1]"
    assert vault.add("PAN", "ABCPE1234F") == "[PAN_1]"
    assert vault.add("PHONE", "98765 43210") == "[PHONE_1]"
    assert vault.add("PHONE", "87654 32109") == "[PHONE_2]"


def test_restore_puts_values_back_and_counts_them(store):
    vault = store.create()
    p1 = vault.add("AADHAAR", "2341 2341 2346")
    p2 = vault.add("UPI", "rahul.s@okaxis")
    text, count = vault.restore(f"{p1} / {p2} / {p1}")
    assert text == "2341 2341 2346 / rahul.s@okaxis / 2341 2341 2346"
    assert count == 3


def test_restore_leaves_unknown_placeholders_alone(store):
    vault = store.create()
    vault.add("AADHAAR", "2341 2341 2346")
    assert vault.restore("[AADHAAR_9] and [PAN_1] and [x]") == (
        "[AADHAAR_9] and [PAN_1] and [x]",
        0,
    )


def test_restore_uses_the_first_spelling_seen(store):
    vault = store.create()
    vault.add("AADHAAR", "2341 2341 2346")
    vault.add("AADHAAR", "234123412346")
    assert vault.restore("[AADHAAR_1]")[0] == "2341 2341 2346"


def test_vault_expires_after_30_minutes(store, clock):
    vault = store.create()
    assert TTL_SECONDS == 30 * 60
    clock.now += TTL_SECONDS - 1
    assert store.get(vault.vault_id) is vault
    clock.now += 1
    with pytest.raises(VaultNotFound):
        store.get(vault.vault_id)
    assert len(store) == 0


def test_expired_vaults_are_dropped_when_a_new_one_is_made(store, clock):
    store.create()
    clock.now += TTL_SECONDS + 1
    store.create()
    assert len(store) == 1


def test_unknown_vault_id_raises(store):
    with pytest.raises(VaultNotFound):
        store.get("vault_nope")


def test_vault_ids_are_unique_and_unguessable_looking(store):
    ids = {store.create().vault_id for _ in range(50)}
    assert len(ids) == 50
    assert all(i.startswith("vault_") and len(i) > 20 for i in ids)


def test_store_is_capped_and_drops_the_oldest(clock):
    small = VaultStore(max_vaults=3, clock=clock)
    first = small.create()
    for _ in range(3):
        small.create()
    assert len(small) == 3
    with pytest.raises(VaultNotFound):
        small.get(first.vault_id)
    assert MAX_VAULTS >= 1000


def test_repr_never_shows_values(store):
    vault = store.create()
    vault.add("AADHAAR", "2341 2341 2346")
    assert "2341" not in repr(vault) and "2346" not in repr(vault)


@pytest.mark.parametrize(
    "label, a, b",
    [
        ("AADHAAR", "2341 2341 2346", "234123412346"),
        ("CARD", "4111-1111-1111-1111", "4111 1111 1111 1111"),
        ("PHONE", "+91 98765 43210", "9876543210"),
        ("PAN", "ABCPE1234F", "abcpe1234f"),
        ("NAME", "Rahul   Sharma", "rahul sharma"),
    ],
)
def test_canonical_value_ignores_formatting(label, a, b):
    assert canonical_value(label, a) == canonical_value(label, b)
