"""
Customer notification and engagement service.
Provides multi-channel notification delivery with retry mechanisms and template management.
"""

from .notification_manager import (
    NotificationManager,
    NotificationRequest,
    NotificationPriority,
    DeliveryResult,
    create_notification_manager
)
from .retry_service import (
    NotificationRetryService,
    get_retry_service,
    start_retry_service,
    stop_retry_service
)
from .base import (
    BaseNotificationService,
    NotificationResult,
    NotificationTemplate,
    NotificationError,
    InvalidRecipientError,
    TemplateError,
    ProviderError,
    RateLimitError
)
from .sms_service import create_sms_service
from .email_service import create_email_service
from .push_service import create_push_service

__all__ = [
    "NotificationManager",
    "NotificationRequest", 
    "NotificationPriority",
    "DeliveryResult",
    "create_notification_manager",
    "NotificationRetryService",
    "get_retry_service",
    "start_retry_service",
    "stop_retry_service",
    "BaseNotificationService",
    "NotificationResult",
    "NotificationTemplate",
    "NotificationError",
    "InvalidRecipientError",
    "TemplateError",
    "ProviderError",
    "RateLimitError",
    "create_sms_service",
    "create_email_service",
    "create_push_service"
]