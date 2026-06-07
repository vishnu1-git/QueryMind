import time
from typing import Dict, Any, Optional
import asyncio
from app.cache.base import BaseCacheProvider

class InMemoryCache(BaseCacheProvider):
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        async with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            
            # Check if expired
            if time.time() > entry["expires_at"]:
                del self._cache[key]
                return None
                
            return entry["value"]

    async def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        async with self._lock:
            self._cache[key] = {
                "value": value,
                "expires_at": time.time() + ttl_seconds
            }

    async def delete(self, key: str) -> None:
        async with self._lock:
            if key in self._cache:
                del self._cache[key]

    async def clear(self) -> None:
        async with self._lock:
            self._cache.clear()
