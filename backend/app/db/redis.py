import redis.asyncio as redis
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger("satac.database.redis")

# Redis connection pool
redis_pool = None


async def connect_to_redis():
    """Create Redis connection pool."""
    global redis_pool
    try:
        redis_pool = redis.ConnectionPool.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True
        )
        # Test connection
        r = redis.Redis(connection_pool=redis_pool)
        await r.ping()
        logger.info("Connected to Redis successfully")
    except Exception as e:
        logger.error("Failed to connect to Redis", error=str(e))
        raise


async def close_redis_connection():
    """Close Redis connection."""
    if redis_pool:
        await redis_pool.disconnect()
        logger.info("Disconnected from Redis")


async def get_redis():
    """Get Redis client."""
    return redis.Redis(connection_pool=redis_pool)