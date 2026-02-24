"""
Standalone Redis stream consumer.

Run with:
    python -m budget.entrypoints.consumer

Reads domain events published to the Redis stream and feeds them back into
the message bus so async handlers (email, threshold checks) execute outside
the HTTP request cycle.
"""
import logging

from budget import config
from budget.adapters.redis_eventpublisher import (
    STREAM,
    create_redis_client,
    deserialize,
)
from budget.bootstrap import bootstrap

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

CONSUMER_GROUP = "budget-workers"
CONSUMER_NAME = "worker-1"


def _ensure_group(r, stream: str, group: str):
    try:
        r.xgroup_create(stream, group, id="0", mkstream=True)
    except Exception:
        pass  # group already exists


def main():
    r = create_redis_client(config.get_redis_url())
    bus = bootstrap(start_orm=True)

    _ensure_group(r, STREAM, CONSUMER_GROUP)
    log.info("Consumer started — stream=%s group=%s", STREAM, CONSUMER_GROUP)

    while True:
        entries = r.xreadgroup(
            CONSUMER_GROUP,
            CONSUMER_NAME,
            {STREAM: ">"},
            count=10,
            block=1000,
        )
        if not entries:
            continue
        for _stream, messages in entries:
            for msg_id, data in messages:
                try:
                    event = deserialize(data)
                    bus.handle(event)
                    r.xack(STREAM, CONSUMER_GROUP, msg_id)
                    log.info("Handled %s id=%s", type(event).__name__, msg_id)
                except Exception:
                    log.exception("Failed to handle message id=%s", msg_id)


if __name__ == "__main__":
    main()
