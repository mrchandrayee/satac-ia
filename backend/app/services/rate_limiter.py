"""
Rate limiting service for API endpoints.
Implements token bucket algorithm with Redis backend.
"""

import asyncio
import time
from typing import Optional
from redis import Redis
from app.core.config import settings
from app.core.logging import get_logger
from app.db.redis import get_redis

logger = get_logger("edg.services.rate_limiter")


class RateLimiter:
    """
    Token bucket rate limiter with Redis backend.
    Provides rate limiting for meter data submissions.
    """
    
    def __init__(self):
        self.redis: Optional[Redis] = None
    
    async def _get_redis(self) -> Redis:
        """Get Redis connection."""
        if self.redis is None:
            self.redis = await get_redis()
        return self.redis
    
    async def check_rate_limit(
        self, 
        key: str, 
        client_ip: str, 
        limit: int = 60, 
        window: int = 60
    ) -> bool:
        """
        Check if request is within rate limit.
        
        Args:
            key: Unique identifier for rate limiting (e.g., meter_id)
            client_ip: Client IP address
            limit: Maximum requests per window
            window: Time window in seconds
            
        Returns:
            True if request is allowed, False if rate limited
        """
        try:
            redis = await self._get_redis()
            current_time = int(time.time())
            
            # Create composite key including IP for additional security
            rate_key = f"rate_limit:{key}:{client_ip}"
            
            # Use sliding window log approach
            pipe = redis.pipeline()
            
            # Remove expired entries
            pipe.zremrangebyscore(rate_key, 0, current_time - window)
            
            # Count current requests in window
            pipe.zcard(rate_key)
            
            # Add current request
            pipe.zadd(rate_key, {str(current_time): current_time})
            
            # Set expiration
            pipe.expire(rate_key, window)
            
            results = pipe.execute()
            current_requests = results[1]
            
            if current_requests >= limit:
                logger.warning(f"Rate limit exceeded for {key} from {client_ip}: {current_requests}/{limit}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Rate limiter error for {key}: {str(e)}")
            # Fail open - allow request if rate limiter fails
            return True
    
    async def get_rate_limit_status(self, key: str, client_ip: str, window: int = 60) -> dict:
        """
        Get current rate limit status for a key.
        
        Returns:
            Dictionary with current usage and remaining capacity
        """
        try:
            redis = await self._get_redis()
            current_time = int(time.time())
            rate_key = f"rate_limit:{key}:{client_ip}"
            
            # Clean expired entries and count current
            pipe = redis.pipeline()
            pipe.zremrangebyscore(rate_key, 0, current_time - window)
            pipe.zcard(rate_key)
            results = pipe.execute()
            
            current_requests = results[1]
            
            return {
                'current_requests': current_requests,
                'window_seconds': window,
                'reset_time': current_time + window
            }
            
        except Exception as e:
            logger.error(f"Error getting rate limit status for {key}: {str(e)}")
            return {
                'current_requests': 0,
                'window_seconds': window,
                'reset_time': int(time.time()) + window
            }
    
    async def reset_rate_limit(self, key: str, client_ip: str) -> bool:
        """
        Reset rate limit for a specific key (admin function).
        
        Returns:
            True if reset successful, False otherwise
        """
        try:
            redis = await self._get_redis()
            rate_key = f"rate_limit:{key}:{client_ip}"
            
            result = redis.delete(rate_key)
            logger.info(f"Rate limit reset for {key} from {client_ip}")
            return bool(result)
            
        except Exception as e:
            logger.error(f"Error resetting rate limit for {key}: {str(e)}")
            return False