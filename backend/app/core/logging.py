import structlog
import logging
import sys
from typing import Any, Dict
from .config import settings


def configure_logging() -> None:
    """Configure structured logging for the EDG-IA system."""
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper()),
    )
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


# Application-specific loggers
equipment_logger = get_logger("edg.production_equipment")
maintenance_logger = get_logger("edg.maintenance")
condition_logger = get_logger("edg.condition_monitoring")
analytics_logger = get_logger("edg.analytics")
security_logger = get_logger("edg.security")
operations_logger = get_logger("edg.operations")