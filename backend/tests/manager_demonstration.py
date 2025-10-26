"""
Notification manager demonstration script.
Shows how to use the notification system for sending alerts and managing delivery.
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any

from app.services.notifications import (
    create_notification_manager,
    NotificationRequest,
    NotificationPriority,
    start_retry_service,
    stop_retry_service
)
from app.models.alert import AlertType, AlertSeverity, NotificationChannel
from app.db.postgres import get_async_session

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def demo_notification_manager():
    """Demonstrate notification manager functionality."""
    
    logger.info("Starting notification manager demonstration")
    
    # Get database session
    async for db in get_async_session():
        try:
            # Create notification manager
            notification_manager = create_notification_manager(db)
            
            # Demo 1: Send a fraud detection alert
            logger.info("Demo 1: Sending fraud detection alert")
            
            fraud_request = NotificationRequest(
                recipient_id="CUST-001",
                recipient_type="customer",
                alert_type=AlertType.FRAUD_DETECTION,
                severity=AlertSeverity.CRITICAL,
                title="Fraud Detection Alert",
                message="Unusual activity detected on your electricity meter. Please contact EDG immediately.",
                channels=[NotificationChannel.SMS, NotificationChannel.EMAIL],
                template_vars={
                    "customer_name": "Jean Dupont",
                    "meter_id": "MTR-001",
                    "detection_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "contact_phone": "+224 123 456 789"
                },
                priority=NotificationPriority.CRITICAL,
                alert_id="ALT-20241026-001",
                language="fr"
            )
            
            result = await notification_manager.send_notification(fraud_request)
            
            logger.info(f"Fraud alert result: {result.overall_success}")
            logger.info(f"Successful channels: {result.successful_channels}/{result.total_channels}")
            
            # Demo 2: Send a high consumption warning
            logger.info("Demo 2: Sending high consumption warning")
            
            consumption_request = NotificationRequest(
                recipient_id="CUST-002",
                recipient_type="customer",
                alert_type=AlertType.HIGH_CONSUMPTION,
                severity=AlertSeverity.MEDIUM,
                title="High Consumption Alert",
                message="Your electricity consumption is 30% higher than usual this month. Consider energy-saving measures.",
                channels=[NotificationChannel.SMS, NotificationChannel.PUSH],
                template_vars={
                    "customer_name": "Marie Camara",
                    "consumption_increase": "30%",
                    "current_month": "October 2024",
                    "savings_tip": "Turn off unused appliances"
                },
                priority=NotificationPriority.MEDIUM,
                language="fr"
            )
            
            result = await notification_manager.send_notification(consumption_request)
            
            logger.info(f"Consumption alert result: {result.overall_success}")
            logger.info(f"Delivery time: {result.delivery_time:.2f} seconds")
            
            # Demo 3: Send maintenance notification to operator
            logger.info("Demo 3: Sending maintenance notification to operator")
            
            maintenance_request = NotificationRequest(
                recipient_id="OP-001",
                recipient_type="operator",
                alert_type=AlertType.MAINTENANCE_DUE,
                severity=AlertSeverity.HIGH,
                title="Equipment Maintenance Required",
                message="Transformer T-001 requires maintenance within 72 hours based on predictive analysis.",
                channels=[NotificationChannel.EMAIL, NotificationChannel.SMS],
                template_vars={
                    "operator_name": "Amadou Diallo",
                    "equipment_id": "T-001",
                    "maintenance_window": "72 hours",
                    "location": "Conakry District 1",
                    "priority": "High"
                },
                priority=NotificationPriority.HIGH,
                language="fr"
            )
            
            result = await notification_manager.send_notification(maintenance_request)
            
            logger.info(f"Maintenance alert result: {result.overall_success}")
            
            # Demo 4: Create a notification template
            logger.info("Demo 4: Creating notification template")
            
            template_created = await notification_manager.create_template(
                template_name="fraud_detection_sms_fr",
                alert_type=AlertType.FRAUD_DETECTION,
                channel=NotificationChannel.SMS,
                language="fr",
                subject_template=None,  # SMS doesn't use subject
                body_template="ALERTE EDG: Activité suspecte détectée sur votre compteur {meter_id} le {detection_time}. Contactez EDG au {contact_phone}.",
                required_variables=["meter_id", "detection_time", "contact_phone"]
            )
            
            logger.info(f"Template created: {template_created}")
            
            # Demo 5: Get notification metrics
            logger.info("Demo 5: Getting notification metrics")
            
            start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = datetime.now()
            
            metrics = await notification_manager.get_notification_metrics(start_date, end_date)
            
            logger.info(f"Today's metrics: {metrics}")
            
            # Clean up
            await notification_manager.close()
            
            logger.info("Notification manager demonstration completed successfully")
            
        except Exception as e:
            logger.exception("Error in notification manager demonstration")
        finally:
            await db.close()
            break


async def demo_retry_service():
    """Demonstrate retry service functionality."""
    
    logger.info("Starting retry service demonstration")
    
    try:
        # Start retry service
        await start_retry_service()
        
        # Wait a bit to let it process any pending retries
        await asyncio.sleep(10)
        
        # Get retry service statistics
        from app.services.notifications import get_retry_service
        retry_service = get_retry_service()
        
        stats = await retry_service.get_retry_statistics()
        logger.info(f"Retry service stats: {stats}")
        
        # Stop retry service
        await stop_retry_service()
        
        logger.info("Retry service demonstration completed")
        
    except Exception as e:
        logger.exception("Error in retry service demonstration")


async def main():
    """Main demonstration function."""
    
    logger.info("=== SATAC-IA Notification System Demonstration ===")
    
    # Run notification manager demo
    await demo_notification_manager()
    
    # Run retry service demo
    await demo_retry_service()
    
    logger.info("=== Demonstration Complete ===")


if __name__ == "__main__":
    asyncio.run(main())