"""
Comprehensive health check system for SATAC-IA.
Implements detailed health monitoring for all system components.
"""

import asyncio
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from enum import Enum
import redis.asyncio as aioredis
import asyncpg
from motor.motor_asyncio import AsyncIOMotorClient
import aiohttp
import psutil

from .config import settings
from .logging import get_logger
from .monitoring import update_system_health, record_error

logger = get_logger("satac.health")


class HealthStatus(Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class ComponentHealth:
    """Health status for a system component."""
    
    def __init__(self, name: str, status: HealthStatus = HealthStatus.UNKNOWN, 
                 message: str = "", details: Dict[str, Any] = None, 
                 response_time: float = 0.0):
        self.name = name
        self.status = status
        self.message = message
        self.details = details or {}
        self.response_time = response_time
        self.last_check = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "name": self.name,
            "status": self.status.value,
            "message": self.message,
            "details": self.details,
            "response_time_ms": round(self.response_time * 1000, 2),
            "last_check": self.last_check.isoformat()
        }


class HealthChecker:
    """Comprehensive health checking system."""
    
    def __init__(self):
        self.component_health: Dict[str, ComponentHealth] = {}
        self.check_interval = 30  # seconds
        self.running = False
        self._task: Optional[asyncio.Task] = None
    
    async def check_postgresql(self) -> ComponentHealth:
        """Check PostgreSQL database health."""
        start_time = time.time()
        
        try:
            conn = await asyncpg.connect(settings.database_url)
            
            # Basic connectivity test
            await conn.execute('SELECT 1')
            
            # Check database size and connections
            db_size_result = await conn.fetchrow(
                "SELECT pg_size_pretty(pg_database_size(current_database())) as size"
            )
            
            connection_count = await conn.fetchval(
                "SELECT count(*) FROM pg_stat_activity WHERE state = 'active'"
            )
            
            # Check for long-running queries
            long_queries = await conn.fetchval(
                """
                SELECT count(*) FROM pg_stat_activity 
                WHERE state = 'active' AND now() - query_start > interval '5 minutes'
                """
            )
            
            await conn.close()
            
            response_time = time.time() - start_time
            
            details = {
                "database_size": db_size_result['size'] if db_size_result else "unknown",
                "active_connections": connection_count,
                "long_running_queries": long_queries
            }
            
            # Determine status based on metrics
            if long_queries > 5 or connection_count > 100:
                status = HealthStatus.DEGRADED
                message = "Database performance degraded"
            else:
                status = HealthStatus.HEALTHY
                message = "Database operational"
            
            update_system_health('postgresql', status == HealthStatus.HEALTHY)
            
            return ComponentHealth(
                name="postgresql",
                status=status,
                message=message,
                details=details,
                response_time=response_time
            )
            
        except Exception as e:
            response_time = time.time() - start_time
            logger.error(f"PostgreSQL health check failed: {e}")
            record_error("postgresql_health_check", "high")
            update_system_health('postgresql', False)
            
            return ComponentHealth(
                name="postgresql",
                status=HealthStatus.UNHEALTHY,
                message=f"Database connection failed: {str(e)}",
                details={"error": str(e)},
                response_time=response_time
            )
    
    async def check_mongodb(self) -> ComponentHealth:
        """Check MongoDB health."""
        start_time = time.time()
        
        try:
            client = AsyncIOMotorClient(settings.mongodb_url)
            
            # Basic connectivity test
            await client.admin.command('ping')
            
            # Get server status
            server_status = await client.admin.command('serverStatus')
            
            # Get database stats
            db_stats = await client.satac_analytics.command('dbStats')
            
            client.close()
            
            response_time = time.time() - start_time
            
            details = {
                "version": server_status.get('version', 'unknown'),
                "uptime_seconds": server_status.get('uptime', 0),
                "connections_current": server_status.get('connections', {}).get('current', 0),
                "connections_available": server_status.get('connections', {}).get('available', 0),
                "database_size_mb": round(db_stats.get('dataSize', 0) / (1024 * 1024), 2)
            }
            
            # Check connection usage
            connections = server_status.get('connections', {})
            connection_usage = connections.get('current', 0) / max(connections.get('available', 1), 1)
            
            if connection_usage > 0.8:
                status = HealthStatus.DEGRADED
                message = "High connection usage"
            else:
                status = HealthStatus.HEALTHY
                message = "MongoDB operational"
            
            update_system_health('mongodb', status == HealthStatus.HEALTHY)
            
            return ComponentHealth(
                name="mongodb",
                status=status,
                message=message,
                details=details,
                response_time=response_time
            )
            
        except Exception as e:
            response_time = time.time() - start_time
            logger.error(f"MongoDB health check failed: {e}")
            record_error("mongodb_health_check", "high")
            update_system_health('mongodb', False)
            
            return ComponentHealth(
                name="mongodb",
                status=HealthStatus.UNHEALTHY,
                message=f"MongoDB connection failed: {str(e)}",
                details={"error": str(e)},
                response_time=response_time
            )
    
    async def check_redis(self) -> ComponentHealth:
        """Check Redis health."""
        start_time = time.time()
        
        try:
            redis = aioredis.from_url(settings.redis_url)
            
            # Basic connectivity test
            await redis.ping()
            
            # Get Redis info
            info = await redis.info()
            
            # Test read/write operations
            test_key = "health_check_test"
            await redis.set(test_key, "test_value", ex=60)
            test_value = await redis.get(test_key)
            await redis.delete(test_key)
            
            await redis.close()
            
            response_time = time.time() - start_time
            
            details = {
                "version": info.get('redis_version', 'unknown'),
                "uptime_seconds": info.get('uptime_in_seconds', 0),
                "connected_clients": info.get('connected_clients', 0),
                "used_memory_mb": round(info.get('used_memory', 0) / (1024 * 1024), 2),
                "keyspace_hits": info.get('keyspace_hits', 0),
                "keyspace_misses": info.get('keyspace_misses', 0)
            }
            
            # Check memory usage
            max_memory = info.get('maxmemory', 0)
            used_memory = info.get('used_memory', 0)
            
            if max_memory > 0 and (used_memory / max_memory) > 0.9:
                status = HealthStatus.DEGRADED
                message = "High memory usage"
            elif test_value != b"test_value":
                status = HealthStatus.DEGRADED
                message = "Read/write test failed"
            else:
                status = HealthStatus.HEALTHY
                message = "Redis operational"
            
            update_system_health('redis', status == HealthStatus.HEALTHY)
            
            return ComponentHealth(
                name="redis",
                status=status,
                message=message,
                details=details,
                response_time=response_time
            )
            
        except Exception as e:
            response_time = time.time() - start_time
            logger.error(f"Redis health check failed: {e}")
            record_error("redis_health_check", "high")
            update_system_health('redis', False)
            
            return ComponentHealth(
                name="redis",
                status=HealthStatus.UNHEALTHY,
                message=f"Redis connection failed: {str(e)}",
                details={"error": str(e)},
                response_time=response_time
            )
    
    async def check_system_resources(self) -> ComponentHealth:
        """Check system resource health."""
        start_time = time.time()
        
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Disk usage
            disk_usage = psutil.disk_usage('/')
            disk_percent = (disk_usage.used / disk_usage.total) * 100
            
            # Load average (Unix-like systems)
            try:
                load_avg = psutil.getloadavg()
                load_avg_1min = load_avg[0]
            except:
                load_avg_1min = 0
            
            response_time = time.time() - start_time
            
            details = {
                "cpu_percent": round(cpu_percent, 2),
                "memory_percent": round(memory_percent, 2),
                "disk_percent": round(disk_percent, 2),
                "load_average_1min": round(load_avg_1min, 2),
                "memory_available_gb": round(memory.available / (1024**3), 2),
                "disk_free_gb": round(disk_usage.free / (1024**3), 2)
            }
            
            # Determine status based on resource usage
            if cpu_percent > 90 or memory_percent > 95 or disk_percent > 95:
                status = HealthStatus.UNHEALTHY
                message = "Critical resource usage"
            elif cpu_percent > 80 or memory_percent > 85 or disk_percent > 85:
                status = HealthStatus.DEGRADED
                message = "High resource usage"
            else:
                status = HealthStatus.HEALTHY
                message = "System resources normal"
            
            update_system_health('system_resources', status == HealthStatus.HEALTHY)
            
            return ComponentHealth(
                name="system_resources",
                status=status,
                message=message,
                details=details,
                response_time=response_time
            )
            
        except Exception as e:
            response_time = time.time() - start_time
            logger.error(f"System resource check failed: {e}")
            record_error("system_resource_check", "medium")
            
            return ComponentHealth(
                name="system_resources",
                status=HealthStatus.UNKNOWN,
                message=f"Resource check failed: {str(e)}",
                details={"error": str(e)},
                response_time=response_time
            )
    
    async def check_external_services(self) -> ComponentHealth:
        """Check external service connectivity."""
        start_time = time.time()
        
        services_status = {}
        overall_status = HealthStatus.HEALTHY
        
        # Check SMS gateway if configured
        if settings.sms_gateway_url:
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                    async with session.get(f"{settings.sms_gateway_url}/health") as response:
                        if response.status == 200:
                            services_status['sms_gateway'] = 'healthy'
                        else:
                            services_status['sms_gateway'] = 'degraded'
                            overall_status = HealthStatus.DEGRADED
            except Exception as e:
                services_status['sms_gateway'] = f'unhealthy: {str(e)}'
                overall_status = HealthStatus.DEGRADED
        
        # Check email service if configured
        if settings.email_service_url:
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                    async with session.get(f"{settings.email_service_url}/health") as response:
                        if response.status == 200:
                            services_status['email_service'] = 'healthy'
                        else:
                            services_status['email_service'] = 'degraded'
                            overall_status = HealthStatus.DEGRADED
            except Exception as e:
                services_status['email_service'] = f'unhealthy: {str(e)}'
                overall_status = HealthStatus.DEGRADED
        
        response_time = time.time() - start_time
        
        return ComponentHealth(
            name="external_services",
            status=overall_status,
            message=f"Checked {len(services_status)} external services",
            details=services_status,
            response_time=response_time
        )
    
    async def perform_full_health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check of all components."""
        logger.info("Starting comprehensive health check")
        
        # Run all health checks concurrently
        health_checks = await asyncio.gather(
            self.check_postgresql(),
            self.check_mongodb(),
            self.check_redis(),
            self.check_system_resources(),
            self.check_external_services(),
            return_exceptions=True
        )
        
        # Process results
        components = {}
        overall_status = HealthStatus.HEALTHY
        
        for health_check in health_checks:
            if isinstance(health_check, ComponentHealth):
                components[health_check.name] = health_check.to_dict()
                self.component_health[health_check.name] = health_check
                
                # Update overall status
                if health_check.status == HealthStatus.UNHEALTHY:
                    overall_status = HealthStatus.UNHEALTHY
                elif health_check.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                    overall_status = HealthStatus.DEGRADED
            else:
                # Handle exceptions
                logger.error(f"Health check failed with exception: {health_check}")
                overall_status = HealthStatus.DEGRADED
        
        # Calculate summary statistics
        total_components = len(components)
        healthy_components = sum(1 for c in components.values() if c['status'] == 'healthy')
        degraded_components = sum(1 for c in components.values() if c['status'] == 'degraded')
        unhealthy_components = sum(1 for c in components.values() if c['status'] == 'unhealthy')
        
        result = {
            "overall_status": overall_status.value,
            "timestamp": datetime.utcnow().isoformat(),
            "summary": {
                "total_components": total_components,
                "healthy": healthy_components,
                "degraded": degraded_components,
                "unhealthy": unhealthy_components
            },
            "components": components
        }
        
        logger.info(f"Health check completed: {overall_status.value} "
                   f"({healthy_components}/{total_components} healthy)")
        
        return result
    
    async def start_monitoring(self):
        """Start continuous health monitoring."""
        if self.running:
            return
        
        self.running = True
        logger.info("Starting health monitoring service")
        
        async def monitoring_loop():
            while self.running:
                try:
                    await self.perform_full_health_check()
                    await asyncio.sleep(self.check_interval)
                except Exception as e:
                    logger.error(f"Health monitoring error: {e}")
                    record_error("health_monitoring", "medium")
                    await asyncio.sleep(60)  # Wait longer on error
        
        self._task = asyncio.create_task(monitoring_loop())
    
    def stop_monitoring(self):
        """Stop health monitoring."""
        self.running = False
        if self._task:
            self._task.cancel()
        logger.info("Health monitoring service stopped")
    
    def get_component_health(self, component_name: str) -> Optional[ComponentHealth]:
        """Get health status for a specific component."""
        return self.component_health.get(component_name)
    
    def get_all_component_health(self) -> Dict[str, ComponentHealth]:
        """Get health status for all components."""
        return self.component_health.copy()


# Global health checker instance
health_checker = HealthChecker()