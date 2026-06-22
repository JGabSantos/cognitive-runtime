import json
import redis
import redis.asyncio as aioredis
from app.core.config import settings


def get_sync_redis() -> redis.Redis:
    return redis.from_url(settings.redis_url, decode_responses=True)


def get_async_redis() -> aioredis.Redis:
    return aioredis.from_url(settings.redis_url, decode_responses=True)


def publish_sync(project_id: str, event: dict) -> None:
    r = get_sync_redis()
    r.publish(f"project:{project_id}", json.dumps(event))
