from prometheus_client import Counter, Histogram, Gauge, generate_latest, Info
from fastapi import Request, Response
from typing import Callable, Dict, Any
import time
import asyncio
import psutil
import redis.asyncio as aioredis
import asyncpg
from motor.motor_asyncio import AsyncIOMotorClient
from .config import settings
from .logging import get_logger

logger = get_logger("satac.monitoring")

# Application Performance Monitoring (APM) Metrics
REQUEST_COUNT = Counter(
    'satac_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code']
)

REQUEST_DURATION = Histogram(
    'satac_http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0, float('inf'))
)

REQUEST_SIZE = Histogram(
    'satac_http_request_size_bytes',
    'HTTP request size in bytes',
    ['method', 'endpoint']
)

RESPONSE_SIZE = Histogram(
    'satac_http_response_size_bytes',
    'HTTP response size in bytes',
    ['method', 'endpoint']
)

ACTIVE_CONNECTIONS = Gauge(
    'satac_active_connections',
    'Number of active connections'
)

# Business Logic Metrics
METER_DATA_PROCESSED = Counter(
    'satac_meter_data_processed_total',
    'Total meter data records processed',
    ['status']
)

FRAUD_ALERTS_GENERATED = Counter(
    'satac_fraud_alerts_total',
    'Total fraud alerts generated',
    ['alert_type', 'severity']
)

NOTIFICATIONS_SENT = Counter(
    'satac_notifications_sent_total',
    'Total notifications sent',
    ['channel', 'status']
)

AI_MODEL_PREDICTIONS = Counter(
    'satac_ai_predictions_total',
    'Total AI model predictions',
    ['model_type', 'result']
)

AI_MODEL_LATENCY = Histogram(
    'satac_ai_model_latency_seconds',
    'AI model prediction latency',
    ['model_type']
)

# System Health Metrics
SYSTEM_HEALTH = Gauge(
    'satac_system_health',
    'System health status (1=healthy, 0=unhealthy)',
    ['component']
)

DATABASE_CONNECTIONS = Gauge(
    'satac_database_connections',
    'Number of database connections',
    ['database']
)

MEMORY_USAGE = Gauge(
    'satac_memory_usage_bytes',
    'Memory usage in bytes',
    ['type']
)

CPU_USAGE = Gauge(
    'satac_cpu_usage_percent',
    'CPU usage percentage'
)

DISK_USAGE = Gauge(
    'satac_disk_usage_bytes',
    'Disk usage in bytes',
    ['device', 'type']
)

NETWORK_IO = Counter(
    'satac_network_io_bytes_total',
    'Network I/O in bytes',
    ['direction']
)

# Application Info
APP_INFO = Info(
    'satac_application_info',
    'Application information'
)

# Error Tracking
ERROR_COUNT = Counter(
    'satac_errors_total',
    'Total application errors',
    ['error_type', 'severity']
)

# Queue Metrics
QUEUE_SIZE = Gauge(
    'satac_queue_size',
    'Message queue size',
    ['queue_name']
)

QUEUE_PROCESSING_TIME = Histogram(
    'satac_queue_processing_seconds',
    'Queue message processing time',
    ['queue_name']
)


async def metrics_middleware(request: Request, call_next: Callable) -> Response:
    """Enhanced middleware to collect comprehensive HTTP metrics."""
    if not settings.enable_metrics:
        return await call_next(request)
    
    start_time = time.time()
    
    # Record request size
    request_size = 0
    if hasattr(request, 'body'):
        try:
            body = await request.body()
            request_size = len(body)
        except:
            pass
    
    REQUEST_SIZE.labels(
        method=request.method,
        endpoint=request.url.path
    ).observe(request_size)
    
    # Process request
    try:
        response = await call_next(request)
        
        # Record metrics
        duration = time.time() - start_time
        REQUEST_DURATION.labels(
            method=request.method,
            endpoint=request.url.path
        ).observe(duration)
        
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.url.path,
            status_code=response.status_code
        ).inc()
        
        # Record response size
        if hasattr(response, 'body'):
            try:
                response_size = len(response.body) if response.body else 0
                RESPONSE_SIZE.labels(
                    method=request.method,
                    endpoint=request.url.path
                ).observe(response_size)
            except:
                pass
        
        return response
        
    except Exception as e:
        # Record error
        ERROR_COUNT.labels(
            error_type=type(e).__name__,
            severity='high'
        ).inc()
        
        # Still record request metrics
        duration = time.time() - start_time
        REQUEST_DURATION.labels(
            method=request.method,
            endpoint=request.url.path
        ).observe(duration)
        
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.url.path,
            status_code=500
        ).inc()
        
        raise


def get_metrics() -> str:
    """Get Prometheus metrics."""
    return generate_latest()


# Business Logic Metrics Functions
def record_meter_data_processed(status: str = "success"):
    """Record meter data processing."""
    METER_DATA_PROCESSED.labels(status=status).inc()


def record_fraud_alert(alert_type: str, severity: str = "medium"):
    """Record fraud alert generation."""
    FRAUD_ALERTS_GENERATED.labels(alert_type=alert_type, severity=severity).inc()


def record_notification_sent(channel: str, status: str):
    """Record notification sending."""
    NOTIFICATIONS_SENT.labels(channel=channel, status=status).inc()


def record_ai_prediction(model_type: str, result: str, latency: float):
    """Record AI model prediction."""
    AI_MODEL_PREDICTIONS.labels(model_type=model_type, result=result).inc()
    AI_MODEL_LATENCY.labels(model_type=model_type).observe(latency)


def record_error(error_type: str, severity: str = "medium"):
    """Record application error."""
    ERROR_COUNT.labels(error_type=error_type, severity=severity).inc()


def update_queue_metrics(queue_name: str, size: int, processing_time: float = None):
    """Update queue metrics."""
    QUEUE_SIZE.labels(queue_name=queue_name).set(size)
    if processing_time is not None:
        QUEUE_PROCESSING_TIME.labels(queue_name=queue_name).observe(processing_time)


# System Health Functions
def update_system_health(component: str, healthy: bool):
    """Update system health status."""
    SYSTEM_HEALTH.labels(component=component).set(1 if healthy else 0)


def update_database_connections(database: str, count: int):
    """Update database connection count."""
    DATABASE_CONNECTIONS.labels(database=database).set(count)


async def collect_system_metrics():
    """Collect system-level metrics."""
    try:
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)
        CPU_USAGE.set(cpu_percent)
        
        # Memory usage
        memory = psutil.virtual_memory()
        MEMORY_USAGE.labels(type='used').set(memory.used)
        MEMORY_USAGE.labels(type='available').set(memory.available)
        MEMORY_USAGE.labels(type='total').set(memory.total)
        
        # Disk usage
        for disk in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(disk.mountpoint)
                DISK_USAGE.labels(device=disk.device, type='used').set(usage.used)
                DISK_USAGE.labels(device=disk.device, type='free').set(usage.free)
                DISK_USAGE.labels(device=disk.device, type='total').set(usage.total)
            except:
                continue
        
        # Network I/O
        net_io = psutil.net_io_counters()
        NETWORK_IO.labels(direction='sent').inc(net_io.bytes_sent)
        NETWORK_IO.labels(direction='recv').inc(net_io.bytes_recv)
        
        # Application info
        APP_INFO.info({
            'version': settings.app_version,
            'name': settings.app_name,
            'debug': str(settings.debug)
        })
        
    except Exception as e:
        logger.error(f"Error collecting system metrics: {e}")
        record_error("system_metrics_collection", "low")


async def health_check_databases() -> Dict[str, bool]:
    """Perform health checks on all databases."""
    health_status = {}
    
    # PostgreSQL health check
    try:
        conn = await asyncpg.connect(settings.database_url)
        await conn.execute('SELECT 1')
        await conn.close()
        health_status['postgresql'] = True
        update_system_health('postgresql', True)
    except Exception as e:
        logger.error(f"PostgreSQL health check failed: {e}")
        health_status['postgresql'] = False
        update_system_health('postgresql', False)
        record_error("postgresql_health_check", "high")
    
    # MongoDB health check
    try:
        client = AsyncIOMotorClient(settings.mongodb_url)
        await client.admin.command('ping')
        client.close()
        health_status['mongodb'] = True
        update_system_health('mongodb', True)
    except Exception as e:
        logger.error(f"MongoDB health check failed: {e}")
        health_status['mongodb'] = False
        update_system_health('mongodb', False)
        record_error("mongodb_health_check", "high")
    
    # Redis health check
    try:
        redis = aioredis.from_url(settings.redis_url)
        await redis.ping()
        await redis.close()
        health_status['redis'] = True
        update_system_health('redis', True)
    except Exception as e:
        logger.error(f"Redis health check failed: {e}")
        health_status['redis'] = False
        update_system_health('redis', False)
        record_error("redis_health_check", "high")
    
    return health_status


async def start_monitoring_tasks():
    """Start background monitoring tasks."""
    async def monitoring_loop():
        while True:
            try:
                await collect_system_metrics()
                await health_check_databases()
                await asyncio.sleep(30)  # Collect metrics every 30 seconds
            except Exception as e:
                logger.error(f"Monitoring loop error: {e}")
                await asyncio.sleep(60)  # Wait longer on error
    
    # Start monitoring task
    asyncio.create_task(monitoring_loop())