"""
Notification API endpoints for SATAC-IA system.
Provides REST API for notification management and delivery tracking.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.db.postgres import get_async_session
from app.services.notifications.notification_manager import (
    create_notification_manager, NotificationRequest, NotificationPriority
)
from app.services.notifications.retry_service import get_retry_service
from app.models.alert import (
    AlertType, AlertSeverity, NotificationChannel, NotificationStatus,
    NotificationInfo, AlertNotification
)
from app.crud.alert import AlertNotificationCRUD
from app.core.logging import get_logger

logger = get_logger("satac.api.notifications")

router = APIRouter(prefix="/notifications", tags=["notifications"])


# Pydantic models for API requests/responses

class NotificationSendRequest(BaseModel):
    """Request model for sending notifications."""
    recipient_id: str = Field(..., description="Recipient identifier")
    recipient_type: str = Field(..., description="Recipient type (customer, operator, admin)")
    alert_type: AlertType = Field(..., description="Type of alert")
    severity: AlertSeverity = Field(..., description="Alert severity")
    title: str = Field(..., description="Notification title")
    message: str = Field(..., description="Notification message")
    channels: List[NotificationChannel] = Field(..., description="Delivery channels")
    template_vars: Optional[Dict[str, Any]] = Field(None, description="Template variables")
    priority: NotificationPriority = Field(NotificationPriority.MEDIUM, description="Notification priority")
    reference_id: Optional[str] = Field(None, description="Reference ID")
    alert_id: Optional[str] = Field(None, description="Associated alert ID")
    scheduled_at: Optional[datetime] = Field(None, description="Scheduled delivery time")
    language: str = Field("fr", description="Message language")


class NotificationSendResponse(BaseModel):
    """Response model for notification sending."""
    request_id: str
    total_channels: int
    successful_channels: int
    failed_channels: int
    overall_success: bool
    delivery_time: float
    channel_results: Dict[str, Dict[str, Any]]


class NotificationStatusResponse(BaseModel):
    """Response model for notification status."""
    notification_id: str
    status: NotificationStatus
    delivery_attempts: int
    max_attempts: int
    last_attempt: Optional[datetime]
    error_message: Optional[str]


class NotificationMetricsResponse(BaseModel):
    """Response model for notification metrics."""
    total_notifications: int
    successful_deliveries: int
    failed_deliveries: int
    pending_deliveries: int
    delivery_rate: float
    average_attempts: float
    channel_breakdown: Dict[str, Dict[str, int]]


class TemplateCreateRequest(BaseModel):
    """Request model for creating notification templates."""
    template_name: str = Field(..., description="Template name")
    alert_type: AlertType = Field(..., description="Alert type")
    channel: NotificationChannel = Field(..., description="Notification channel")
    language: str = Field("fr", description="Template language")
    subject_template: Optional[str] = Field(None, description="Subject template")
    body_template: str = Field(..., description="Body template")
    required_variables: Optional[List[str]] = Field(None, description="Required template variables")


class RetryServiceStatusResponse(BaseModel):
    """Response model for retry service status."""
    service_running: bool
    retry_interval_seconds: int
    pending_retries: int
    failed_last_24h: int
    total_retries_24h: int
    successful_retries_24h: int
    retry_success_rate: float


# API Endpoints

@router.post("/send", response_model=NotificationSendResponse)
async def send_notification(
    request: NotificationSendRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Send notification through multiple channels.
    
    This endpoint allows sending notifications to customers, operators, or administrators
    through various channels (SMS, email, push notifications).
    """
    try:
        # Create notification manager
        notification_manager = create_notification_manager(db)
        
        # Create notification request
        notification_request = NotificationRequest(
            recipient_id=request.recipient_id,
            recipient_type=request.recipient_type,
            alert_type=request.alert_type,
            severity=request.severity,
            title=request.title,
            message=request.message,
            channels=request.channels,
            template_vars=request.template_vars,
            priority=request.priority,
            reference_id=request.reference_id,
            alert_id=request.alert_id,
            scheduled_at=request.scheduled_at,
            language=request.language
        )
        
        # Send notification
        result = await notification_manager.send_notification(notification_request)
        
        # Clean up resources in background
        background_tasks.add_task(notification_manager.close)
        
        # Convert channel results for response
        channel_results = {}
        for channel, channel_result in result.channel_results.items():
            channel_results[channel.value] = {
                "success": channel_result.success,
                "status": channel_result.status.value,
                "external_id": channel_result.external_id,
                "error_code": channel_result.error_code,
                "error_message": channel_result.error_message
            }
        
        logger.info(
            f"Notification sent via API",
            request_id=result.request_id,
            recipient_id=request.recipient_id,
            channels=len(request.channels),
            success=result.overall_success
        )
        
        return NotificationSendResponse(
            request_id=result.request_id,
            total_channels=result.total_channels,
            successful_channels=result.successful_channels,
            failed_channels=result.failed_channels,
            overall_success=result.overall_success,
            delivery_time=result.delivery_time,
            channel_results=channel_results
        )
        
    except Exception as e:
        logger.exception("Error sending notification via API")
        raise HTTPException(status_code=500, detail=f"Failed to send notification: {str(e)}")


@router.get("/status/{notification_id}", response_model=NotificationStatusResponse)
async def get_notification_status(
    notification_id: str,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get the delivery status of a specific notification.
    
    Returns the current status, delivery attempts, and any error information
    for the specified notification.
    """
    try:
        # Get notification from database
        notification = await AlertNotificationCRUD.get_by_notification_id(db, notification_id)
        
        if not notification:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        # Check for updated status from external services
        notification_manager = create_notification_manager(db)
        current_status = await notification_manager.get_delivery_status(notification_id)
        await notification_manager.close()
        
        return NotificationStatusResponse(
            notification_id=notification_id,
            status=current_status or notification.status,
            delivery_attempts=notification.delivery_attempts,
            max_attempts=notification.max_attempts,
            last_attempt=notification.sent_at or notification.failed_at,
            error_message=notification.error_message
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error getting notification status for {notification_id}")
        raise HTTPException(status_code=500, detail=f"Failed to get notification status: {str(e)}")


@router.get("/alert/{alert_id}", response_model=List[NotificationInfo])
async def get_alert_notifications(
    alert_id: str,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get all notifications for a specific alert.
    
    Returns a list of all notification attempts for the specified alert,
    including their delivery status and details.
    """
    try:
        notifications = await AlertNotificationCRUD.get_notifications_by_alert(db, alert_id)
        
        return [
            NotificationInfo(
                notification_id=notif.notification_id,
                alert_id=notif.alert_id,
                recipient_type=notif.recipient_type,
                recipient_id=notif.recipient_id,
                recipient_contact=notif.recipient_contact,
                channel=notif.channel,
                status=notif.status,
                subject=notif.subject,
                message_body=notif.message_body,
                language=notif.language,
                scheduled_at=notif.scheduled_at,
                sent_at=notif.sent_at,
                delivered_at=notif.delivered_at,
                read_at=notif.read_at,
                failed_at=notif.failed_at,
                delivery_attempts=notif.delivery_attempts,
                max_attempts=notif.max_attempts,
                error_code=notif.error_code,
                error_message=notif.error_message,
                created_at=notif.created_at,
                updated_at=notif.updated_at
            )
            for notif in notifications
        ]
        
    except Exception as e:
        logger.exception(f"Error getting notifications for alert {alert_id}")
        raise HTTPException(status_code=500, detail=f"Failed to get alert notifications: {str(e)}")


@router.get("/metrics", response_model=NotificationMetricsResponse)
async def get_notification_metrics(
    start_date: datetime = Query(..., description="Start date for metrics"),
    end_date: datetime = Query(..., description="End date for metrics"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get notification delivery metrics for a date range.
    
    Returns comprehensive metrics including delivery rates, channel performance,
    and average delivery times.
    """
    try:
        notification_manager = create_notification_manager(db)
        metrics = await notification_manager.get_notification_metrics(start_date, end_date)
        await notification_manager.close()
        
        return NotificationMetricsResponse(
            total_notifications=metrics.get("total_notifications", 0),
            successful_deliveries=metrics.get("successful_deliveries", 0),
            failed_deliveries=metrics.get("failed_deliveries", 0),
            pending_deliveries=metrics.get("pending_deliveries", 0),
            delivery_rate=metrics.get("delivery_rate", 0.0),
            average_attempts=metrics.get("average_attempts", 0.0),
            channel_breakdown=metrics.get("channel_breakdown", {})
        )
        
    except Exception as e:
        logger.exception("Error getting notification metrics")
        raise HTTPException(status_code=500, detail=f"Failed to get notification metrics: {str(e)}")


@router.post("/retry/{notification_id}")
async def retry_notification(
    notification_id: str,
    background_tasks: BackgroundTasks
):
    """
    Manually retry a failed notification.
    
    Attempts to resend a notification that previously failed, if it hasn't
    exceeded the maximum retry attempts.
    """
    try:
        retry_service = get_retry_service()
        
        # Schedule retry in background
        background_tasks.add_task(retry_service.retry_specific_notification, notification_id)
        
        return {"message": f"Retry scheduled for notification {notification_id}"}
        
    except Exception as e:
        logger.exception(f"Error scheduling retry for notification {notification_id}")
        raise HTTPException(status_code=500, detail=f"Failed to schedule retry: {str(e)}")


@router.get("/retry/status", response_model=RetryServiceStatusResponse)
async def get_retry_service_status():
    """
    Get the status of the notification retry service.
    
    Returns information about the retry service including pending retries,
    success rates, and service health.
    """
    try:
        retry_service = get_retry_service()
        stats = await retry_service.get_retry_statistics()
        
        return RetryServiceStatusResponse(
            service_running=stats.get("service_running", False),
            retry_interval_seconds=stats.get("retry_interval_seconds", 0),
            pending_retries=stats.get("pending_retries", 0),
            failed_last_24h=stats.get("failed_last_24h", 0),
            total_retries_24h=stats.get("total_retries_24h", 0),
            successful_retries_24h=stats.get("successful_retries_24h", 0),
            retry_success_rate=stats.get("retry_success_rate", 0.0)
        )
        
    except Exception as e:
        logger.exception("Error getting retry service status")
        raise HTTPException(status_code=500, detail=f"Failed to get retry service status: {str(e)}")


@router.post("/templates", status_code=201)
async def create_notification_template(
    request: TemplateCreateRequest,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Create a new notification template.
    
    Templates are used to standardize notification content and support
    variable substitution for personalized messages.
    """
    try:
        notification_manager = create_notification_manager(db)
        
        success = await notification_manager.create_template(
            template_name=request.template_name,
            alert_type=request.alert_type,
            channel=request.channel,
            language=request.language,
            subject_template=request.subject_template,
            body_template=request.body_template,
            required_variables=request.required_variables
        )
        
        await notification_manager.close()
        
        if success:
            logger.info(f"Created notification template: {request.template_name}")
            return {"message": f"Template '{request.template_name}' created successfully"}
        else:
            raise HTTPException(status_code=400, detail="Failed to create template")
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error creating notification template: {request.template_name}")
        raise HTTPException(status_code=500, detail=f"Failed to create template: {str(e)}")


@router.get("/pending")
async def get_pending_notifications(
    channel: Optional[NotificationChannel] = Query(None, description="Filter by channel"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of results"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get pending notifications awaiting delivery.
    
    Returns notifications that are scheduled for delivery but haven't been
    sent yet, optionally filtered by channel.
    """
    try:
        notifications = await AlertNotificationCRUD.get_pending_notifications(db, channel, limit)
        
        return [
            {
                "notification_id": notif.notification_id,
                "alert_id": notif.alert_id,
                "recipient_contact": notif.recipient_contact,
                "channel": notif.channel.value,
                "scheduled_at": notif.scheduled_at,
                "delivery_attempts": notif.delivery_attempts,
                "max_attempts": notif.max_attempts
            }
            for notif in notifications
        ]
        
    except Exception as e:
        logger.exception("Error getting pending notifications")
        raise HTTPException(status_code=500, detail=f"Failed to get pending notifications: {str(e)}")


@router.get("/failed")
async def get_failed_notifications(
    hours_back: int = Query(24, ge=1, le=168, description="Hours to look back"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of results"),
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get notifications that have failed delivery.
    
    Returns notifications that have failed and exhausted their retry attempts,
    useful for investigating delivery issues.
    """
    try:
        notifications = await AlertNotificationCRUD.get_failed_notifications(db, hours_back, limit)
        
        return [
            {
                "notification_id": notif.notification_id,
                "alert_id": notif.alert_id,
                "recipient_contact": notif.recipient_contact,
                "channel": notif.channel.value,
                "failed_at": notif.failed_at,
                "delivery_attempts": notif.delivery_attempts,
                "error_code": notif.error_code,
                "error_message": notif.error_message
            }
            for notif in notifications
        ]
        
    except Exception as e:
        logger.exception("Error getting failed notifications")
        raise HTTPException(status_code=500, detail=f"Failed to get failed notifications: {str(e)}")


@router.post("/cleanup")
async def cleanup_old_notifications(
    days_old: int = Query(30, ge=7, le=365, description="Age in days for cleanup"),
    background_tasks: BackgroundTasks
):
    """
    Clean up old notification records.
    
    Removes old notification records that are completed (delivered or failed
    with max attempts) to prevent database bloat.
    """
    try:
        retry_service = get_retry_service()
        
        # Schedule cleanup in background
        background_tasks.add_task(retry_service.cleanup_old_notifications, days_old)
        
        return {"message": f"Cleanup scheduled for notifications older than {days_old} days"}
        
    except Exception as e:
        logger.exception("Error scheduling notification cleanup")
        raise HTTPException(status_code=500, detail=f"Failed to schedule cleanup: {str(e)}")