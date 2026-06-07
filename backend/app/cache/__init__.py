from app.config import settings
from app.cache.base import BaseCacheProvider
from app.cache.in_memory import InMemoryCache
from app.cache.redis_cache import RedisCache

_cache_instance = None

def get_cache_provider() -> BaseCacheProvider:
    """Returns a singleton cache provider instance based on settings.
    
    If REDIS_URL is configured, attempts to use RedisCache, otherwise defaults to InMemoryCache.
    """
    global _cache_instance
    if _cache_instance is None:
        if settings.REDIS_URL:
            _cache_instance = RedisCache(settings.REDIS_URL)
        else:
            _cache_instance = InMemoryCache()
    return _cache_instance
