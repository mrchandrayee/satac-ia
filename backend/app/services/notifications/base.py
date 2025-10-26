"""
Base notification service interface and common models.
Defines the contract for all notification channel implementations.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

from pydantic import BaseModel

from app.models.alert import NotificationStatus, NotificationChannel


@dataclass
class NotificationResult:
    """Result of a notification delivery attempt."""
    success: bool
    status: NotificationStatus
    external_id: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    provider_response: Optional[Dict[str, Any]] = None
    delivery_time: Optional[datetime] = None
    cost: Optional[float] = None


class NotificationPriority(int, Enum):
    """Notification priority levels."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    BULK = 5


class BaseNotificationService(ABC):
    """Abstract base class for notification services."""
    
    @property
    @abstractmethod
    def channel(self) -> NotificationChannel:
        """Get the notification channel this service handles."""
        pass
    
    @abstractmethod
    async def send_notification(
        self,
        recipient: str,
        message: str,
        subject: Optional[str] = None,
        template_vars: Optional[Dict[str, Any]] = None,
        priority: int = NotificationPriority.MEDIUM,
        reference_id: Optional[str] = None
    ) -> NotificationResult:
        """
        Send a notification to the specified recipient.
        
        Args:
            recipient: Recipient identifier (phone, email, device token, etc.)
            message: Message content
            subject: Message subject (for channels that support it)
            template_vars: Variables for message templating
            priority: Message priority level
            reference_id: Internal reference for tracking
            
        Returns:
            NotificationResult with delivery status and details
        """
        pass
    
    @abstractmethod
    async def get_delivery_status(self, external_id: str) -> Optional[NotificationStatus]:
        """
        Get delivery status from the notification provider.
        
        Args:
            external_id: Provider's message identifier
            
        Returns:
            Current delivery status or None if unavailable
        """
        pass
    
    async def validate_recipient(self, recipient: str) -> bool:
        """
        Validate recipient identifier format.
        
        Args:
            recipient: Recipient identifier to validate
            
        Returns:
            True if valid, False otherwise
        """
        return bool(recipient and recipient.strip())
    
    async def supports_feature(self, feature: str) -> bool:
        """
        Check if the service supports a specific feature.
        
        Args:
            feature: Feature name to check
            
        Returns:
            True if supported, False otherwise
        """
        supported_features = getattr(self, 'SUPPORTED_FEATURES', [])
        return feature in supported_features
    
    async def get_cost_estimate(
        self,
        recipient: str,
        message: str,
        priority: int = NotificationPriority.MEDIUM
    ) -> Optional[float]:
        """
        Get estimated cost for sending notification.
        
        Args:
            recipient: Recipient identifier
            message: Message content
            priority: Message priority
            
        Returns:
            Estimated cost or None if not available
        """
        return None
    
    async def close(self):
        """Clean up resources (connections, clients, etc.)."""
        pass


class NotificationTemplate(BaseModel):
    """Notification message template."""
    template_id: str
    channel: NotificationChannel
    language: str
    subject_template: Optional[str] = None
    body_template: str
    required_variables: List[str] = []
    supports_html: bool = False
    max_length: Optional[int] = None
    
    def render(self, variables: Dict[str, Any]) -> Dict[str, str]:
        """
        Render template with provided variables.
        
        Args:
            variables: Template variables
            
        Returns:
            Dict with rendered subject and body
        """
        try:
            rendered = {
                "body": self.body_template.format(**variables)
            }
            
            if self.subject_template:
                rendered["subject"] = self.subject_template.format(**variables)
            
            return rendered
            
        except KeyError as e:
            raise ValueError(f"Missing required template variable: {e}")
        except Exception as e:
            raise ValueError(f"Template rendering error: {e}")
    
    def validate_variables(self, variables: Dict[str, Any]) -> List[str]:
        """
        Validate that all required variables are provided.
        
        Args:
            variables: Variables to validate
            
        Returns:
            List of missing variable names
        """
        missing = []
        for var in self.required_variables:
            if var not in variables:
                missing.append(var)
        return missing


class NotificationBatch(BaseModel):
    """Batch notification request."""
    recipients: List[str]
    message: str
    subject: Optional[str] = None
    template_vars: Optional[Dict[str, Any]] = None
    priority: int = NotificationPriority.MEDIUM
    reference_id: Optional[str] = None
    send_at: Optional[datetime] = None
    
    def validate(self) -> List[str]:
        """Validate batch request."""
        errors = []
        
        if not self.recipients:
            errors.append("No recipients specified")
        
        if len(self.recipients) > 1000:  # Reasonable batch limit
            errors.append("Too many recipients (max 1000)")
        
        if not self.message or not self.message.strip():
            errors.append("Message content is required")
        
        return errors


class NotificationMetrics(BaseModel):
    """Notification delivery metrics."""
    total_sent: int = 0
    total_delivered: int = 0
    total_failed: int = 0
    total_pending: int = 0
    delivery_rate: float = 0.0
    average_delivery_time: Optional[float] = None  # seconds
    total_cost: Optional[float] = None
    
    def calculate_delivery_rate(self):
        """Calculate delivery rate percentage."""
        if self.total_sent > 0:
            self.delivery_rate = (self.total_delivered / self.total_sent) * 100
        else:
            self.delivery_rate = 0.0


# Common notification errors
class NotificationError(Exception):
    """Base notification error."""
    pass


class InvalidRecipientError(NotificationError):
    """Invalid recipient identifier."""
    pass


class TemplateError(NotificationError):
    """Template processing error."""
    pass


class ProviderError(NotificationError):
    """Notification provider error."""
    pass


class RateLimitError(NotificationError):
    """Rate limit exceeded."""
    pass