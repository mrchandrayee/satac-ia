"""
Notification retry service for handling failed notification deliveries.
Implements background task processing for retry mechanisms.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.postgres import get_async_session
from app.services.notifications.notification_manager import create_notification_manager
from app.core.logging import get_logger

logger = get_logger("satac.notifications.retry")


class NotificationRetryService:
    """
    Background service for processing notification retries.
    Handles failed notifications and implements retry logic with exponential backoff.
    """
    
    def __init__(self):
        """Initialize retry service."""
        self.is_running = False
        self.retry_interval = 300  # 5 minutes
        self.max_concurrent_retries = 10
        self._retry_task: Optional[asyncio.Task] = None
    
    async def start(self):
        """Start the retry service background task."""
        if self.is_running:
            logger.warning("Retry service is already running")
            return
        
        self.is_running = True
        self._retry_task = asyncio.create_task(self._retry_loop())
        logger.info("Notification retry service started")
    
    async def stop(self):
        """Stop the retry service background task."""
        if not self.is_running:
            return
        
        self.is_running = False
        
        if self._retry_task:
            self._retry_task.cancel()
            try:
                await self._retry_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Notification retry service stopped")
    
    async def _retry_loop(self):
        """Main retry processing loop."""
        logger.info("Starting notification retry loop")
        
        while self.is_running:
            try:
                await self._process_retries()
                await asyncio.sleep(self.retry_interval)
                
            except asyncio.CancelledError:
                logger.info("Retry loop cancelled")
                break
            except Exception as e:
                logger.exception("Error in retry loop")
                # Wait a bit before retrying to avoid tight error loops
                await asyncio.sleep(60)
    
    async def _process_retries(self):
        """Process notifications that are due for retry."""
        try:
            async with self._get_db_session() as db:
                notification_manager = create_notification_manager(db)
                
                # Process retries
                await notification_manager.retry_failed_notifications()
                
                # Clean up resources
                await notification_manager.close()
                
        except Exception as e:
            logger.exception("Error processing notification retries")
    
    @asynccontextmanager
    async def _get_db_session(self):
        """Get database session context manager."""
        async for session in get_async_session():
            try:
                yield session
            finally:
                await session.close()
    
    async def retry_specific_notification(self, notification_id: str) -> bool:
        """
        Retry a specific notification immediately.
        
        Args:
            notification_id: ID of the notification to retry
            
        Returns:
            True if retry was successful, False otherwise
        """
        try:
            async with self._get_db_session() as db:
                notification_manager = create_notification_manager(db)
                
                # Get the notification
                from app.crud.alert import AlertNotificationCRUD
                notification = await AlertNotificationCRUD.get_by_notification_id(db, notification_id)
                
                if not notification:
                    logger.warning(f"Notification {notification_id} not found")
                    return False
                
                # Check if retry is allowed
                if notification.delivery_attempts >= notification.max_attempts:
                    logger.warning(f"Notification {notification_id} has exceeded max attempts")
                    return False
                
                # Get the service for this channel
                service = notification_manager.services.get(notification.channel)
                if not service:
                    logger.error(f"No service available for channel {notification.channel}")
                    return False
                
                # Retry the notification
                result = await service.send_notification(
                    recipient=notification.recipient_contact,
                    message=notification.message_body,
                    subject=notification.subject,
                    reference_id=notification.notification_id
                )
                
                # Update the record
                await notification_manager._update_notification_record(notification, result)
                
                # Clean up resources
                await notification_manager.close()
                
                if result.success:
                    logger.info(f"Manual retry successful for notification {notification_id}")
                    return True
                else:
                    logger.warning(f"Manual retry failed for notification {notification_id}: {result.error_message}")
                    return False
                
        except Exception as e:
            logger.exception(f"Error retrying notification {notification_id}")
            return False
    
    async def get_retry_statistics(self) -> Dict[str, Any]:
        """Get retry service statistics."""
        try:
            async with self._get_db_session() as db:
                from app.crud.alert import AlertNotificationCRUD
                from app.models.alert import NotificationStatus
                
                # Get notifications pending retry
                now = datetime.utcnow()
                pending_retries = await AlertNotificationCRUD.get_retry_due(db, now)
                
                # Get failed notifications in last 24 hours
                yesterday = now - timedelta(hours=24)
                failed_notifications = await AlertNotificationCRUD.get_failed_notifications(db, 24)
                
                # Calculate retry success rate
                retry_stats = await db.execute("""
                    SELECT 
                        COUNT(*) as total_retries,
                        COUNT(CASE WHEN status = 'delivered' THEN 1 END) as successful_retries,
                        COUNT(CASE WHEN delivery_attempts >= max_attempts THEN 1 END) as exhausted_retries
                    FROM alert_notifications 
                    WHERE delivery_attempts > 1 
                    AND created_at >= ?
                """, (yesterday,))
                
                stats_row = retry_stats.fetchone()
                
                total_retries = stats_row.total_retries if stats_row else 0
                successful_retries = stats_row.successful_retries if stats_row else 0
                exhausted_retries = stats_row.exhausted_retries if stats_row else 0
                
                retry_success_rate = (successful_retries / total_retries * 100) if total_retries > 0 else 0
                
                return {
                    "service_running": self.is_running,
                    "retry_interval_seconds": self.retry_interval,
                    "pending_retries": len(pending_retries),
                    "failed_last_24h": len(failed_notifications),
                    "total_retries_24h": total_retries,
                    "successful_retries_24h": successful_retries,
                    "exhausted_retries_24h": exhausted_retries,
                    "retry_success_rate": retry_success_rate
                }
                
        except Exception as e:
            logger.exception("Error getting retry statistics")
            return {
                "service_running": self.is_running,
                "error": str(e)
            }
    
    async def cleanup_old_notifications(self, days_old: int = 30):
        """
        Clean up old notification records to prevent database bloat.
        
        Args:
            days_old: Number of days after which to clean up notifications
        """
        try:
            async with self._get_db_session() as db:
                cutoff_date = datetime.utcnow() - timedelta(days=days_old)
                
                # Delete old notifications that are completed (delivered/failed with max attempts)
                result = await db.execute("""
                    DELETE FROM alert_notifications 
                    WHERE created_at < ? 
                    AND (
                        status IN ('delivered', 'read') 
                        OR (status = 'failed' AND delivery_attempts >= max_attempts)
                    )
                """, (cutoff_date,))
                
                deleted_count = result.rowcount
                await db.commit()
                
                logger.info(f"Cleaned up {deleted_count} old notification records")
                return deleted_count
                
        except Exception as e:
            logger.exception("Error cleaning up old notifications")
            return 0


# Global retry service instance
_retry_service: Optional[NotificationRetryService] = None


def get_retry_service() -> NotificationRetryService:
    """Get the global retry service instance."""
    global _retry_service
    if _retry_service is None:
        _retry_service = NotificationRetryService()
    return _retry_service


async def start_retry_service():
    """Start the global retry service."""
    service = get_retry_service()
    await service.start()


async def stop_retry_service():
    """Stop the global retry service."""
    service = get_retry_service()
    await service.stop()