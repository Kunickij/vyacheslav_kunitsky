import json
import logging
import os
import socket
import time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.models import ProcessedEvent
from app.queue import redis_client, STREAM_NAME
from app.services.category_summary import calculate_categories_summary


GROUP_NAME = "summary_workers"
CONSUMER_NAME = f"{socket.gethostname()}-{os.getpid()}"
SUMMARY_KEY = "category_summary"
REFRESH_INTERVAL = 60

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def refresh_summary() -> None:
    db = SessionLocal()
    try:
        summary = calculate_categories_summary(db)

        payload = {
            "calculated_at": time.time(),
            "data": summary,
        }

        redis_client.set(SUMMARY_KEY, json.dumps(payload))
        logger.info("Category summary refreshed: %s categories", len(summary))
    finally:
        db.close()


def process_event(event_id: str, fields: dict) -> None:
    db = SessionLocal()

    try:
        existing = db.scalar(
            select(ProcessedEvent).where(
                ProcessedEvent.event_id == event_id
            )
        )

        if existing is not None:
            redis_client.xack(STREAM_NAME, GROUP_NAME, event_id)
            logger.info("Duplicate event skipped: %s", event_id)
            return

        refresh_summary()

        db.add(
            ProcessedEvent(
                event_id=event_id,
                event_type=fields.get("event_type", "unknown"),
            )
        )
        db.commit()

        redis_client.xack(STREAM_NAME, GROUP_NAME, event_id)
        logger.info("Event processed: %s", event_id)

    except IntegrityError:
        db.rollback()
        redis_client.xack(STREAM_NAME, GROUP_NAME, event_id)
        logger.info("Duplicate event skipped: %s", event_id)

    except Exception:
        db.rollback()
        logger.exception("Failed to process event %s", event_id)

    finally:
        db.close()


def main() -> None:
    try:
        redis_client.xgroup_create(
            STREAM_NAME,
            GROUP_NAME,
            id="0",
            mkstream=True,
        )
    except Exception as exc:
        if "BUSYGROUP" not in str(exc):
            raise

    refresh_summary()
    last_refresh = time.monotonic()
    last_claim = 0.0

    logger.info("Worker started: %s", CONSUMER_NAME)

    while True:
        now = time.monotonic()

        # Восстанавливаем сообщения, оставшиеся без подтверждения.
        if now - last_claim >= 10:
            claimed = redis_client.xautoclaim(
                STREAM_NAME,
                GROUP_NAME,
                CONSUMER_NAME,
                min_idle_time=30000,
                start_id="0-0",
                count=10,
            )

            for event_id, fields in claimed[1]:
                process_event(event_id, fields)

            last_claim = now

        messages = redis_client.xreadgroup(
            GROUP_NAME,
            CONSUMER_NAME,
            {STREAM_NAME: ">"},
            count=10,
            block=5000,
        )

        for _, entries in messages:
            for event_id, fields in entries:
                process_event(event_id, fields)

        if time.monotonic() - last_refresh >= REFRESH_INTERVAL:
            refresh_summary()
            last_refresh = time.monotonic()

if __name__ == "__main__":
    main()
