"""
Integration tests for the Redis event pipeline:
  serialize → xadd → xread → deserialize → correct event type and fields.
"""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import fakeredis
import pytest

from budget.adapters.redis_eventpublisher import (
    STREAM,
    RedisEventPublisher,
    deserialize,
    serialize,
)
from budget.domain.events import (
    BudgetThresholdBreached,
    TransactionRecorded,
    UserRegistered,
)


@pytest.fixture
def fake_redis():
    return fakeredis.FakeRedis()


# ── Serialization round-trips ─────────────────────────────────────────────────

def test_user_registered_round_trip():
    uid = uuid4()
    event = UserRegistered(user_id=uid, email="a@b.com")
    raw = serialize(event)
    restored = deserialize({b"type": raw["type"].encode(), b"data": raw["data"].encode()})
    assert isinstance(restored, UserRegistered)
    assert restored.user_id == uid
    assert restored.email == "a@b.com"


def test_transaction_recorded_round_trip():
    event = TransactionRecorded(
        transaction_id=uuid4(),
        user_id=uuid4(),
        amount=Decimal("99.50"),
        category="food",
        type="expense",
        date=date(2026, 4, 20),
    )
    raw = serialize(event)
    restored = deserialize({b"type": raw["type"].encode(), b"data": raw["data"].encode()})
    assert isinstance(restored, TransactionRecorded)
    assert restored.amount == Decimal("99.50")
    assert restored.date == date(2026, 4, 20)


def test_budget_threshold_breached_round_trip():
    event = BudgetThresholdBreached(
        budget_id=uuid4(),
        user_id=uuid4(),
        category="transport",
        limit=Decimal("100"),
        spent=Decimal("85"),
        percent=Decimal("85"),
    )
    raw = serialize(event)
    restored = deserialize({b"type": raw["type"].encode(), b"data": raw["data"].encode()})
    assert isinstance(restored, BudgetThresholdBreached)
    assert restored.percent == Decimal("85")


# ── Publisher → Redis stream ──────────────────────────────────────────────────

def test_publisher_writes_to_stream(fake_redis):
    publisher = RedisEventPublisher(fake_redis)
    event = UserRegistered(user_id=uuid4(), email="x@y.com")
    publisher.publish(event)

    entries = fake_redis.xread({STREAM: "0"})
    assert len(entries) == 1
    _stream, messages = entries[0]
    assert len(messages) == 1


def test_publisher_writes_correct_type(fake_redis):
    publisher = RedisEventPublisher(fake_redis)
    event = TransactionRecorded(
        transaction_id=uuid4(), user_id=uuid4(),
        amount=Decimal("30"), category="food",
        type="expense", date=date(2026, 4, 10),
    )
    publisher.publish(event)

    _stream, messages = fake_redis.xread({STREAM: "0"})[0]
    _, data = messages[0]
    assert data[b"type"] == b"TransactionRecorded"


def test_publisher_multiple_events(fake_redis):
    publisher = RedisEventPublisher(fake_redis)
    for i in range(3):
        publisher.publish(UserRegistered(user_id=uuid4(), email=f"u{i}@b.com"))

    _stream, messages = fake_redis.xread({STREAM: "0"})[0]
    assert len(messages) == 3


# ── Full pipeline: publish then deserialize from stream ───────────────────────

def test_full_pipeline_end_to_end(fake_redis):
    uid = uuid4()
    publisher = RedisEventPublisher(fake_redis)
    original = TransactionRecorded(
        transaction_id=uuid4(), user_id=uid,
        amount=Decimal("55.00"), category="health",
        type="expense", date=date(2026, 4, 15),
    )
    publisher.publish(original)

    _stream, messages = fake_redis.xread({STREAM: "0"})[0]
    _, raw = messages[0]
    restored = deserialize(raw)

    assert isinstance(restored, TransactionRecorded)
    assert restored.user_id == uid
    assert restored.amount == Decimal("55.00")
    assert restored.category == "health"
