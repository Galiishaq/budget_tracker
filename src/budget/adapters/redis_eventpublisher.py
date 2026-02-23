import dataclasses
import json
from datetime import date
from decimal import Decimal
from uuid import UUID

import redis as redis_lib

from budget.domain import events as domain_events

STREAM = "budget:events"

_EVENT_REGISTRY: dict[str, type] = {
    cls.__name__: cls
    for cls in (
        domain_events.UserRegistered,
        domain_events.TransactionRecorded,
        domain_events.BudgetThresholdBreached,
        domain_events.UserNotified,
    )
}


def _encode(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    return value


def serialize(event: domain_events.Event) -> dict:
    payload = {k: _encode(v) for k, v in dataclasses.asdict(event).items()}
    return {"type": type(event).__name__, "data": json.dumps(payload)}


def deserialize(raw: dict) -> domain_events.Event:
    event_type = raw[b"type"].decode()
    payload = json.loads(raw[b"data"])
    cls = _EVENT_REGISTRY[event_type]
    hints = cls.__dataclass_fields__
    coerced = {}
    for field_name, value in payload.items():
        hint = hints[field_name].type
        if hint in ("UUID", UUID):
            coerced[field_name] = UUID(value)
        elif hint in ("Decimal", Decimal):
            coerced[field_name] = Decimal(value)
        elif hint in ("date", date):
            coerced[field_name] = date.fromisoformat(value)
        else:
            coerced[field_name] = value
    return cls(**coerced)


class RedisEventPublisher:
    def __init__(self, client: redis_lib.Redis):
        self._r = client

    def publish(self, event: domain_events.Event) -> None:
        self._r.xadd(STREAM, serialize(event))


def create_redis_client(url: str) -> redis_lib.Redis:
    return redis_lib.from_url(url)
