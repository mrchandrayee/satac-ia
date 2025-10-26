from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.monitoring import metrics_middleware, get_metrics, start_monitoring_tasks
from app.core.health_checks import health_checker
from app.core.alerting import alert_manager
from app.db.mongo import connect_to_mongo, close_mongo_connection
from app.db.postgres import connect_to_postgres, close_postgres_connection
from app.db.redis import connect_to_redis, close_redis_connection
from app.db.rabbitmq import connect_to_rabbitmq, close_rabbitmq_connection
from app.api.v1.routers.meter_data import router as meter_data_router
from app.api.v1.routers.customers import router as customers_router
from app.api.v1.routers.meters import router as meters_router
from app.api.v1.routers.analytics import router as analytics_router
from app.api.v1.routers.alerts import router as alerts_router
from app.api.v1.routers.auth import router as auth_router
from app.api.v1.routers.monitoring import router as monitoring_router
from app.api.v1.predictive_maintenance import router as predictive_maintenance_router
from app.api.v1.fraud_detection import router as fraud_detection_router
from app.services.message_queue import initialize_message_queue, close_message_queue
from app.services.timescaledb_manager import initialize_timescaledb
from app.shared.security import (
    initialize_default_keys,
    SecureTransmissionMiddleware,
    audit_logger,
    AuditEventType,
    AuditSeverity
)
from app.middleware.session_middleware import SessionManagementMiddleware, SessionTimeoutMiddleware

# Configure logging
configure_logging()
logger = get_logger("edg.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting EDG-IA production monitoring system")
    try:
        await connect_to_mongo()
        await connect_to_postgres()
        await connect_to_redis()
        connect_to_rabbitmq()
        await initialize_message_queue()
        await initialize_timescaledb()
        
        # Initialize security components
        initialize_default_keys()
        await audit_logger.log_event(
            event_type=AuditEventType.SYSTEM_ACCESS,
            action="system_startup",
            severity=AuditSeverity.LOW,
            details={"version": settings.app_version}
        )
        
        # Start monitoring services
        await start_monitoring_tasks()
        await health_checker.start_monitoring()
        
        logger.info("All database connections, TimescaleDB, security components, and monitoring services initialized")
    except Exception as e:
        logger.error("Failed to establish database connections", error=str(e))
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down EDG-IA system")
    
    # Stop monitoring services
    health_checker.stop_monitoring()
    
    await close_mongo_connection()
    await close_postgres_connection()
    await close_redis_connection()
    close_rabbitmq_connection()
    close_message_queue()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add security middleware
app.add_middleware(SecureTransmissionMiddleware, require_encryption=True)

# Add session management middleware
app.add_middleware(SessionManagementMiddleware, session_timeout_minutes=480)
app.add_middleware(SessionTimeoutMiddleware, idle_timeout_minutes=30)

# Add monitoring middleware
if settings.enable_metrics:
    app.middleware("http")(metrics_middleware)

# Include API routers
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(meter_data_router, prefix=settings.api_v1_prefix)
app.include_router(customers_router, prefix=settings.api_v1_prefix)
app.include_router(meters_router, prefix=settings.api_v1_prefix)
app.include_router(analytics_router, prefix=settings.api_v1_prefix)
app.include_router(alerts_router, prefix=settings.api_v1_prefix)
app.include_router(monitoring_router, prefix=settings.api_v1_prefix)
app.include_router(predictive_maintenance_router, prefix=settings.api_v1_prefix)
app.include_router(fraud_detection_router, prefix=settings.api_v1_prefix)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version
    }

# Metrics endpoint for Prometheus
@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=get_metrics(), media_type="text/plain")

@app.get("/")
async def read_root():
    """Root endpoint."""
    return {
        "message": f"Welcome to {settings.app_name}!",
        "version": settings.app_version,
        "status": "operational"
    }