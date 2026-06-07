import asyncio
import time
import pytest
from unittest.mock import patch
from app.cache.in_memory import InMemoryCache
from app.cache.redis_cache import RedisCache
from app.cache import get_cache_provider, _cache_instance
from app.config import settings

@pytest.mark.asyncio
async def test_in_memory_cache_get_set():
    cache = InMemoryCache()
    await cache.set("key1", {"data": "value1"}, ttl_seconds=60)
    res = await cache.get("key1")
    assert res == {"data": "value1"}

@pytest.mark.asyncio
async def test_in_memory_cache_ttl():
    cache = InMemoryCache()
    # Store with TTL of 0 seconds (expires immediately)
    await cache.set("key_ttl", "expired", ttl_seconds=-1)
    res = await cache.get("key_ttl")
    assert res is None

@pytest.mark.asyncio
async def test_in_memory_cache_delete():
    cache = InMemoryCache()
    await cache.set("key_del", "val", ttl_seconds=60)
    await cache.delete("key_del")
    res = await cache.get("key_del")
    assert res is None

@pytest.mark.asyncio
async def test_in_memory_cache_clear():
    cache = InMemoryCache()
    await cache.set("k1", "v1", ttl_seconds=60)
    await cache.set("k2", "v2", ttl_seconds=60)
    await cache.clear()
    
    assert await cache.get("k1") is None
    assert await cache.get("k2") is None

@pytest.mark.asyncio
async def test_redis_cache_mocked():
    # Use fakeredis to mock the redis server
    import fakeredis
    server = fakeredis.FakeServer()
    
    with patch("redis.from_url") as mock_from_url:
        mock_from_url.return_value = fakeredis.FakeRedis(server=server, decode_responses=True)
        
        cache = RedisCache("redis://localhost:6379")
        await cache.set("redis_key", {"msg": "hello"}, ttl_seconds=100)
        res = await cache.get("redis_key")
        
        assert res == {"msg": "hello"}
        await cache.delete("redis_key")
        assert await cache.get("redis_key") is None

def test_cache_factory_resolution():
    # Force blank redis url to test in-memory fallback
    with patch.object(settings, "REDIS_URL", ""):
        # Reset the singleton instance to test initialization path
        global _cache_instance
        with patch("app.cache._cache_instance", None):
            cache = get_cache_provider()
            assert isinstance(cache, InMemoryCache)
            
    # Test Redis config path
    with patch.object(settings, "REDIS_URL", "redis://localhost:6379"):
        with patch("app.cache._cache_instance", None):
            cache = get_cache_provider()
            assert isinstance(cache, RedisCache)
