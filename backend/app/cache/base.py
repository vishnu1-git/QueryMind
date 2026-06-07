from abc import ABC, abstractmethod
from typing import Optional, Any

class BaseCacheProvider(ABC):
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """Fetches value from the cache. Returns None if key is missing or expired."""
        pass

    @abstractmethod
    async def set(self, key: str, value: Any, ttl_seconds: int = 3600) -> None:
        """Stores value in the cache with a Time-To-Live (TTL)."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Removes a key from the cache."""
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clears all cached entries."""
        pass
