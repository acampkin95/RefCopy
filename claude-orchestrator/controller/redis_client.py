# redis_client.py - Redis connection wrapper
import redis.asyncio as redis
import os
from typing import Optional

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

class RedisClient:
    def __init__(self):
        self._client: Optional[redis.Redis] = None
    
    async def connect(self):
        self._client = redis.from_url(REDIS_URL, decode_responses=True)
    
    async def disconnect(self):
        if self._client:
            await self._client.close()
    
    async def get(self, key: str) -> Optional[str]:
        if self._client:
            return await self._client.get(key)
        return None
    
    async def set(self, key: str, value: str):
        if self._client:
            await self._client.set(key, value)
    
    async def setex(self, key: str, seconds: int, value: str):
        if self._client:
            await self._client.setex(key, seconds, value)
    
    async def lpush(self, key: str, value: str):
        if self._client:
            await self._client.lpush(key, value)
    
    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        if self._client:
            return await self._client.lrange(key, start, end)
        return []
    
    async def ltrim(self, key: str, start: int, end: int):
        if self._client:
            await self._client.ltrim(key, start, end)
    
    async def expire(self, key: str, seconds: int):
        if self._client:
            await self._client.expire(key, seconds)
    
    async def publish(self, channel: str, message: str):
        if self._client:
            await self._client.publish(channel, message)

redis_client = RedisClient()
