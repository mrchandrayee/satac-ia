"""
Notification manager that orchestrates multi-channel notification delivery.
Handles routing, templating, preferences, and delivery tracking.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import (
    NotificationChannel, NotificationStatus, AlertType, AlertSeverity,
    AlertNotification, NotificationTemplate
)
from app.models.customer import CustomerPreferences, NotificationFrequency
from app.services.notifications.base import (
    BaseNotificationService, NotificationResult, NotificationTemplate as BaseTemplate
)
from app.services.notifications.sms_service import create_sms_service
from app.services.notifications.email_service import create_email_service
from app.services.notifications.push_service import create_push_service
from app.crud.alert import AlertNotificationCRUD
from app.crud.customer import CustomerPreferencesCRUD


logger = logging.getLogger(__name__)


class NotificationPriority(int, Enum):
    """Notification priority levels."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    BULK = 5


@dataclass
class NotificationRequest:
    """Notification delivery request."""
    recipient_id: str
    recipient_type: str  # "customer", "operator", "technician"
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    message: str
    channels: List[NotificationChannel]
    template_vars: Optional[Dict[str, Any]] = None
    priority: NotificationPriority = NotificationPriority.MEDIUM
    reference_id: Optional[str] = None
    alert_id: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    language: str = "fr"


@dataclass
class DeliveryResult:
    """Result of multi-channel notification delivery."""
    request_id: str
    total_channels: int
    successful_channels: int
    failed_channels: int
    channel_results: Dict[NotificationChannel, NotificationResult]
    overall_success: bool
    delivery_time: float  # seconds


class NotificationManager:
    """
    Notification manager that orchestrates multi-channel notification delivery.
    Handles routing, templating, preferences, and delivery tracking with retry mechanisms.
    """
    
    def __init__(self, db_session: AsyncSession):
        """Initialize notification manager with database session."""
        self.db = db_session
        self.services: Dict[NotificationChannel, BaseNotificationService] = {}
        self.templates: Dict[str, NotificationTemplate] = {}
        self.alert_notification_crud = AlertNotificationCRUD(db_session)
        self.customer_preferences_crud = CustomerPreferencesCRUD(db_session)
        
        # Initialize notification services
        self._initialize_services()
        
        # Load templates
        asyncio.create_task(self._load_templates())
    
    def _initialize_services(self):
        """Initialize notification service instances."""
        try:
            self.services[NotificationChannel.SMS] = create_sms_service()
            logger.info("SMS service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize SMS service: {e}")
        
        try:
            self.services[NotificationChannel.EMAIL] = create_email_service()
            logger.info("Email service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Email service: {e}")
        
        try:
            self.services[NotificationChannel.PUSH] = create_push_service()
            logger.info("Push service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Push service: {e}")
    
    async def _load_templates(self):
        """Load notification templates from database."""
        try:
            # Query active templates from database
            templates = await self.db.execute(
                "SELECT * FROM notification_templates WHERE is_active = true"
            )
            
            for template_row in templates:
                template_key = f"{template_row.alert_type}_{template_row.channel}_{template_row.language}"
                self.templates[template_key] = BaseTemplate(
                    template_id=template_row.template_name,
                    channel=template_row.channel,
                    language=template_row.language,
                    subject_template=template_row.subject_template,
                    body_template=template_row.body_template,
                    required_variables=template_row.required_variables or [],
                    supports_html=template_row.channel == NotificationChannel.EMAIL
                )
            
            logger.info(f"Loaded {len(self.templates)} notification templates")
            
        except Exception as e:
            logger.error(f"Failed to load notification templates: {e}")
    
    async def send_notification(self, request: NotificationRequest) -> DeliveryResult:
        """
        Send notification through multiple channels based on request.
        
        Args:
            request: Notification delivery request
            
        Returns:
            DeliveryResult with delivery status across all channels
        """
        start_time = asyncio.get_event_loop().time()
        request_id = f"notif_{datetime.utcnow().timestamp()}"
        
        logger.info(f"Processing notification request {request_id} for {request.recipient_id}")
        
        # Get recipient preferences
        preferences = await self._get_recipient_preferences(
            request.recipient_id, 
            request.recipient_type
        )
        
        # Filter channels based on preferences
        allowed_channels = self._filter_channels_by_preferences(
            request.channels, 
            preferences, 
            request.alert_type,
            request.severity
        )
        
        if not allowed_channels:
            logger.warning(f"No allowed channels for recipient {request.recipient_id}")
            return DeliveryResult(
                request_id=request_id,
                total_channels=0,
                successful_channels=0,
                failed_channels=0,
                channel_results={},
                overall_success=False,
                delivery_time=0.0
            )
        
        # Send notifications through each channel
        channel_results = {}
        successful_channels = 0
        
        for channel in allowed_channels:
            try:
                # Get recipient contact info for channel
                contact_info = await self._get_contact_info(
                    request.recipient_id,
                    request.recipient_type,
                    channel
                )
                
                if not contact_info:
                    logger.warning(f"No contact info for {request.recipient_id} on {channel}")
                    channel_results[channel] = NotificationResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="NO_CONTACT_INFO",
                        error_message=f"No contact information for channel {channel}"
                    )
                    continue
                
                # Get and render template
                rendered_message = await self._render_message(
                    request.alert_type,
                    channel,
                    request.language,
                    request.title,
                    request.message,
                    request.template_vars or {}
                )
                
                # Create notification record
                notification_record = await self._create_notification_record(
                    request, channel, contact_info, rendered_message
                )
                
                # Send through service
                service = self.services.get(channel)
                if not service:
                    logger.error(f"No service available for channel {channel}")
                    channel_results[channel] = NotificationResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="SERVICE_UNAVAILABLE",
                        error_message=f"Service not available for channel {channel}"
                    )
                    continue
                
                result = await service.send_notification(
                    recipient=contact_info,
                    message=rendered_message["body"],
                    subject=rendered_message.get("subject"),
                    template_vars=request.template_vars,
                    priority=request.priority.value,
                    reference_id=notification_record.notification_id
                )
                
                # Update notification record with result
                await self._update_notification_record(notification_record, result)
                
                channel_results[channel] = result
                if result.success:
                    successful_channels += 1
                
            except Exception as e:
                logger.exception(f"Error sending notification via {channel}")
                channel_results[channel] = NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="CHANNEL_ERROR",
                    error_message=str(e)
                )
        
        # Calculate delivery time
        delivery_time = asyncio.get_event_loop().time() - start_time
        
        # Create delivery result
        result = DeliveryResult(
            request_id=request_id,
            total_channels=len(allowed_channels),
            successful_channels=successful_channels,
            failed_channels=len(allowed_channels) - successful_channels,
            channel_results=channel_results,
            overall_success=successful_channels > 0,
            delivery_time=delivery_time
        )
        
        logger.info(
            f"Notification {request_id} completed: "
            f"{successful_channels}/{len(allowed_channels)} channels successful"
        )
        
        return result
    
    async def _get_recipient_preferences(
        self, 
        recipient_id: str, 
        recipient_type: str
    ) -> Optional[CustomerPreferences]:
        """Get recipient notification preferences."""
        try:
            if recipient_type == "customer":
                return await self.customer_preferences_crud.get_by_customer_id(recipient_id)
            else:
                # For operators/admins, return default preferences
                return None
        except Exception as e:
            logger.error(f"Error getting preferences for {recipient_id}: {e}")
            return None
    
    def _filter_channels_by_preferences(
        self,
        requested_channels: List[NotificationChannel],
        preferences: Optional[CustomerPreferences],
        alert_type: AlertType,
        severity: AlertSeverity
    ) -> List[NotificationChannel]:
        """Filter channels based on recipient preferences."""
        if not preferences:
            # No preferences found, allow all requested channels
            return requested_channels
        
        allowed_channels = []
        
        for channel in requested_channels:
            # Check if channel is enabled in preferences
            if not self._is_channel_enabled(preferences, channel):
                continue
            
            # Check frequency limits
            if not self._check_frequency_limits(preferences, channel, alert_type):
                continue
            
            # Critical alerts override preferences
            if severity == AlertSeverity.CRITICAL:
                allowed_channels.append(channel)
                continue
            
            # Check alert type preferences
            if self._is_alert_type_allowed(preferences, alert_type, channel):
                allowed_channels.append(channel)
        
        return allowed_channels
    
    def _is_channel_enabled(
        self, 
        preferences: CustomerPreferences, 
        channel: NotificationChannel
    ) -> bool:
        """Check if notification channel is enabled in preferences."""
        # This would check the preferences model for channel settings
        # For now, assume all channels are enabled
        return True
    
    def _check_frequency_limits(
        self,
        preferences: CustomerPreferences,
        channel: NotificationChannel,
        alert_type: AlertType
    ) -> bool:
        """Check if notification frequency limits allow sending."""
        # This would implement frequency limiting logic
        # For now, allow all notifications
        return True
    
    def _is_alert_type_allowed(
        self,
        preferences: CustomerPreferences,
        alert_type: AlertType,
        channel: NotificationChannel
    ) -> bool:
        """Check if alert type is allowed for the channel."""
        # This would check alert type preferences
        # For now, allow all alert types
        return True
    
    async def _get_contact_info(
        self,
        recipient_id: str,
        recipient_type: str,
        channel: NotificationChannel
    ) -> Optional[str]:
        """Get contact information for recipient and channel."""
        try:
            if recipient_type == "customer":
                # Query customer contact info from database
                customer = await self.db.execute(
                    "SELECT phone, email FROM customers WHERE customer_id = ?",
                    (recipient_id,)
                )
                customer_row = customer.fetchone()
                
                if not customer_row:
                    return None
                
                if channel == NotificationChannel.SMS:
                    return customer_row.phone
                elif channel == NotificationChannel.EMAIL:
                    return customer_row.email
                elif channel == NotificationChannel.PUSH:
                    # Would need to get device tokens from separate table
                    return None
            
            # For operators/admins, would query from user management system
            return None
            
        except Exception as e:
            logger.error(f"Error getting contact info for {recipient_id}: {e}")
            return None
    
    async def _render_message(
        self,
        alert_type: AlertType,
        channel: NotificationChannel,
        language: str,
        title: str,
        message: str,
        template_vars: Dict[str, Any]
    ) -> Dict[str, str]:
        """Render message using templates."""
        try:
            # Look for specific template
            template_key = f"{alert_type}_{channel}_{language}"
            template = self.templates.get(template_key)
            
            if not template:
                # Fallback to default template or use provided content
                return {
                    "subject": title,
                    "body": message
                }
            
            # Render template with variables
            rendered = template.render(template_vars)
            return rendered
            
        except Exception as e:
            logger.error(f"Error rendering message template: {e}")
            # Fallback to original content
            return {
                "subject": title,
                "body": message
            }
    
    async def _create_notification_record(
        self,
        request: NotificationRequest,
        channel: NotificationChannel,
        contact_info: str,
        rendered_message: Dict[str, str]
    ) -> AlertNotification:
        """Create notification record in database."""
        notification_id = f"notif_{channel}_{datetime.utcnow().timestamp()}"
        
        notification = AlertNotification(
            notification_id=notification_id,
            alert_id=request.alert_id,
            recipient_type=request.recipient_type,
            recipient_id=request.recipient_id,
            recipient_contact=contact_info,
            channel=channel,
            status=NotificationStatus.PENDING,
            subject=rendered_message.get("subject"),
            message_body=rendered_message["body"],
            language=request.language,
            scheduled_at=request.scheduled_at or datetime.utcnow(),
            max_attempts=3
        )
        
        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)
        
        return notification
    
    async def _update_notification_record(
        self,
        notification: AlertNotification,
        result: NotificationResult
    ):
        """Update notification record with delivery result."""
        try:
            notification.status = result.status
            notification.delivery_attempts += 1
            notification.external_message_id = result.external_id
            notification.external_response = result.provider_response
            notification.error_code = result.error_code
            notification.error_message = result.error_message
            
            if result.success:
                notification.sent_at = datetime.utcnow()
            else:
                notification.failed_at = datetime.utcnow()
                
                # Schedule retry if not max attempts reached
                if notification.delivery_attempts < notification.max_attempts:
                    retry_delay = min(300, 60 * (2 ** notification.delivery_attempts))  # Exponential backoff
                    notification.retry_after = datetime.utcnow() + timedelta(seconds=retry_delay)
                    notification.status = NotificationStatus.PENDING
            
            await self.db.commit()
            
        except Exception as e:
            logger.error(f"Error updating notification record: {e}")
    
    async def retry_failed_notifications(self):
        """Retry failed notifications that are due for retry."""
        try:
            # Query notifications due for retry
            now = datetime.utcnow()
            notifications = await self.alert_notification_crud.get_retry_due(now)
            
            logger.info(f"Found {len(notifications)} notifications due for retry")
            
            for notification in notifications:
                try:
                    # Get the service for this channel
                    service = self.services.get(notification.channel)
                    if not service:
                        logger.error(f"No service for channel {notification.channel}")
                        continue
                    
                    # Retry the notification
                    result = await service.send_notification(
                        recipient=notification.recipient_contact,
                        message=notification.message_body,
                        subject=notification.subject,
                        reference_id=notification.notification_id
                    )
                    
                    # Update the record
                    await self._update_notification_record(notification, result)
                    
                    if result.success:
                        logger.info(f"Retry successful for notification {notification.notification_id}")
                    else:
                        logger.warning(f"Retry failed for notification {notification.notification_id}")
                
                except Exception as e:
                    logger.exception(f"Error retrying notification {notification.notification_id}")
        
        except Exception as e:
            logger.exception("Error in retry_failed_notifications")
    
    async def get_delivery_status(self, notification_id: str) -> Optional[NotificationStatus]:
        """Get current delivery status of a notification."""
        try:
            notification = await self.alert_notification_crud.get_by_notification_id(notification_id)
            if not notification:
                return None
            
            # If we have an external ID, check with the service
            if notification.external_message_id and notification.channel in self.services:
                service = self.services[notification.channel]
                external_status = await service.get_delivery_status(notification.external_message_id)
                
                if external_status and external_status != notification.status:
                    # Update our record with the latest status
                    notification.status = external_status
                    if external_status == NotificationStatus.DELIVERED:
                        notification.delivered_at = datetime.utcnow()
                    await self.db.commit()
            
            return notification.status
            
        except Exception as e:
            logger.error(f"Error getting delivery status for {notification_id}: {e}")
            return None
    
    async def create_template(
        self,
        template_name: str,
        alert_type: AlertType,
        channel: NotificationChannel,
        language: str,
        subject_template: Optional[str],
        body_template: str,
        required_variables: Optional[List[str]] = None
    ) -> bool:
        """Create a new notification template."""
        try:
            template = NotificationTemplate(
                template_name=template_name,
                alert_type=alert_type,
                channel=channel,
                language=language,
                subject_template=subject_template,
                body_template=body_template,
                required_variables=required_variables or [],
                is_active=True
            )
            
            self.db.add(template)
            await self.db.commit()
            
            # Reload templates
            await self._load_templates()
            
            logger.info(f"Created notification template: {template_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating template {template_name}: {e}")
            return False
    
    async def update_template(
        self,
        template_name: str,
        **updates
    ) -> bool:
        """Update an existing notification template."""
        try:
            # Query and update template
            result = await self.db.execute(
                "UPDATE notification_templates SET updated_at = ? WHERE template_name = ?",
                (datetime.utcnow(), template_name)
            )
            
            if result.rowcount == 0:
                logger.warning(f"Template {template_name} not found")
                return False
            
            await self.db.commit()
            
            # Reload templates
            await self._load_templates()
            
            logger.info(f"Updated notification template: {template_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating template {template_name}: {e}")
            return False
    
    async def get_notification_metrics(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Get notification delivery metrics for a date range."""
        try:
            # Query notification statistics
            stats = await self.db.execute("""
                SELECT 
                    channel,
                    status,
                    COUNT(*) as count,
                    AVG(delivery_attempts) as avg_attempts
                FROM alert_notifications 
                WHERE created_at BETWEEN ? AND ?
                GROUP BY channel, status
            """, (start_date, end_date))
            
            metrics = {
                "total_notifications": 0,
                "successful_deliveries": 0,
                "failed_deliveries": 0,
                "pending_deliveries": 0,
                "channel_breakdown": {},
                "average_attempts": 0.0
            }
            
            total_attempts = 0
            total_count = 0
            
            for row in stats:
                channel = row.channel
                status = row.status
                count = row.count
                avg_attempts = row.avg_attempts or 0
                
                if channel not in metrics["channel_breakdown"]:
                    metrics["channel_breakdown"][channel] = {
                        "total": 0,
                        "successful": 0,
                        "failed": 0,
                        "pending": 0
                    }
                
                metrics["channel_breakdown"][channel]["total"] += count
                metrics["total_notifications"] += count
                
                if status == NotificationStatus.DELIVERED:
                    metrics["successful_deliveries"] += count
                    metrics["channel_breakdown"][channel]["successful"] += count
                elif status == NotificationStatus.FAILED:
                    metrics["failed_deliveries"] += count
                    metrics["channel_breakdown"][channel]["failed"] += count
                elif status in [NotificationStatus.PENDING, NotificationStatus.SENT]:
                    metrics["pending_deliveries"] += count
                    metrics["channel_breakdown"][channel]["pending"] += count
                
                total_attempts += avg_attempts * count
                total_count += count
            
            if total_count > 0:
                metrics["average_attempts"] = total_attempts / total_count
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error getting notification metrics: {e}")
            return {}
    
    async def close(self):
        """Close all notification services."""
        for service in self.services.values():
            try:
                await service.close()
            except Exception as e:
                logger.error(f"Error closing notification service: {e}")


# Factory function for creating notification manager
def create_notification_manager(db_session: AsyncSession) -> NotificationManager:
    """Create notification manager with database session."""
    return NotificationManager(db_session)
