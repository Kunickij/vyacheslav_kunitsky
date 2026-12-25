import os

import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
STREAM_NAME = "ticket_events"

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
)


def publish_event(event_type: str, ticket_id: int) -> str:
    """Publish a ticket event to Redis Stream."""
    event_id = redis_client.xadd(
        STREAM_NAME,
        {
            "event_type": event_type,
            "ticket_id": str(ticket_id),
        },
    )
    return event_id
