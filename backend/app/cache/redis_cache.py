import json
import logging
from typing import Optional, Any
from app.cache.base import BaseCacheProvider

logger = logging.getLogger(__name__)

class RedisCache(BaseCacheProvider):
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._client = None

    def _get_client(self):
        if not self._client:
            import redis
            # Decode responses ensures we work with strings instead of raw bytes
            self._client = redis.from_url(self.redis_url, decode_responses=True)
        return self._client

    async def get(self, key: str) -> Optional[Any]:
        try:
            client = self._get_client()
            value = client.get(key)
            if value:
                return json.loads(value)
        except Exception as e:
            logger.error(f"Redis GET failed for key {key}: {e}")
        return None

    async def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        try:
            client = self._get_client()
            serialized = json.dumps(value)
            client.set(key, serialized, ex=ttl_seconds)
        except Exception as e:
            logger.error(f"Redis SET failed for key {key}: {e}")

    async def delete(self, key: str) -> None:
        try:
            client = self._get_client()
            client.delete(key)
        except Exception as e:
            logger.error(f"Redis DELETE failed for key {key}: {e}")

    async def clear(self) -> None:
        try:
            client = self._get_client()
            client.flushdb()
        except Exception as e:
            logger.error(f"Redis FLUSHDB failed: {e}")
