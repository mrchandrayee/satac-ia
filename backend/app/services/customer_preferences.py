"""
Customer preference management service.
Handles business logic for customer notification preferences, opt-in/opt-out management,
and communication channel controls.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from ..core.logging import get_logger
from ..crud.customer import CustomerPreferencesCRUD, CustomerCRUD
from ..models.customer import (
    CustomerPreferences, NotificationFrequency, NotificationChannel,
    CustomerPreferencesUpdate
)

logger = get_logger("satac.services.customer_preferences")


class CustomerPreferenceService:
    """Service for managing customer preferences and communication settings."""
    
    @staticmethod
    async def validate_customer_exists(db: AsyncSession, customer_id: str) -> bool:
        """Validate that a customer exists."""
        customer = await CustomerCRUD.get_customer_by_id(db, customer_id)
        return customer is not None
    
    @staticmethod
    async def get_or_create_preferences(
        db: AsyncSession, 
        customer_id: str
    ) -> CustomerPreferences:
        """Get customer preferences or create default ones if they don't exist."""
        
        # Validate customer exists
        if not await CustomerPreferenceService.validate_customer_exists(db, customer_id):
            raise ValueError(f"Customer {customer_id} not found")
        
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        
        if not preferences:
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
            logger.info(f"Created default preferences for customer", customer_id=customer_id)
        
        return preferences
    
    @staticmethod
    async def update_notification_channel(
        db: AsyncSession,
        customer_id: str,
        channel: NotificationChannel,
        enabled: bool
    ) -> CustomerPreferences:
        """Update a specific notification channel preference."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        update_data = {}
        if channel == NotificationChannel.SMS:
            update_data["sms_enabled"] = enabled
        elif channel == NotificationChannel.EMAIL:
            update_data["email_enabled"] = enabled
        elif channel == NotificationChannel.PUSH:
            update_data["push_enabled"] = enabled
        elif channel == NotificationChannel.VOICE:
            update_data["voice_enabled"] = enabled
        
        if update_data:
            preferences_update = CustomerPreferencesUpdate(**update_data)
            preferences = await CustomerPreferencesCRUD.update_preferences(
                db, customer_id, preferences_update
            )
            
            logger.info(
                f"Updated notification channel preference",
                customer_id=customer_id,
                channel=channel.value,
                enabled=enabled
            )
        
        return preferences
    
    @staticmethod
    async def update_notification_frequency(
        db: AsyncSession,
        customer_id: str,
        notification_type: str,
        frequency: NotificationFrequency
    ) -> CustomerPreferences:
        """Update notification frequency for a specific type."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        update_data = {}
        valid_types = {
            "consumption_alerts": "consumption_alerts",
            "billing_alerts": "billing_alerts", 
            "maintenance_alerts": "maintenance_alerts",
            "fraud_alerts": "fraud_alerts",
            "outage_alerts": "outage_alerts"
        }
        
        if notification_type in valid_types:
            update_data[valid_types[notification_type]] = frequency
        else:
            raise ValueError(f"Invalid notification type: {notification_type}")
        
        preferences_update = CustomerPreferencesUpdate(**update_data)
        preferences = await CustomerPreferencesCRUD.update_preferences(
            db, customer_id, preferences_update
        )
        
        logger.info(
            f"Updated notification frequency",
            customer_id=customer_id,
            notification_type=notification_type,
            frequency=frequency.value
        )
        
        return preferences
    
    @staticmethod
    async def global_opt_out(
        db: AsyncSession,
        customer_id: str,
        opt_out: bool = True
    ) -> CustomerPreferences:
        """Globally opt customer out of all communications."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        if opt_out:
            # Disable all channels and set all notifications to never
            update_data = {
                "sms_enabled": False,
                "email_enabled": False,
                "push_enabled": False,
                "voice_enabled": False,
                "consumption_alerts": NotificationFrequency.NEVER,
                "billing_alerts": NotificationFrequency.NEVER,
                "maintenance_alerts": NotificationFrequency.NEVER,
                "fraud_alerts": NotificationFrequency.NEVER,
                "outage_alerts": NotificationFrequency.NEVER,
                "marketing_consent": False
            }
        else:
            # Re-enable with default settings
            update_data = {
                "sms_enabled": True,
                "push_enabled": True,
                "consumption_alerts": NotificationFrequency.DAILY,
                "billing_alerts": NotificationFrequency.MONTHLY,
                "maintenance_alerts": NotificationFrequency.IMMEDIATE,
                "fraud_alerts": NotificationFrequency.IMMEDIATE,
                "outage_alerts": NotificationFrequency.IMMEDIATE
            }
        
        preferences_update = CustomerPreferencesUpdate(**update_data)
        preferences = await CustomerPreferencesCRUD.update_preferences(
            db, customer_id, preferences_update
        )
        
        logger.info(
            f"Global opt-out updated",
            customer_id=customer_id,
            opt_out=opt_out
        )
        
        return preferences
    
    @staticmethod
    async def update_consent(
        db: AsyncSession,
        customer_id: str,
        consent_type: str,
        consent_given: bool
    ) -> CustomerPreferences:
        """Update customer consent for marketing or data sharing."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        update_data = {}
        if consent_type == "marketing":
            update_data["marketing_consent"] = consent_given
        elif consent_type == "data_sharing":
            update_data["data_sharing_consent"] = consent_given
        else:
            raise ValueError(f"Invalid consent type: {consent_type}")
        
        preferences_update = CustomerPreferencesUpdate(**update_data)
        preferences = await CustomerPreferencesCRUD.update_preferences(
            db, customer_id, preferences_update
        )
        
        logger.info(
            f"Updated consent",
            customer_id=customer_id,
            consent_type=consent_type,
            consent_given=consent_given
        )
        
        return preferences
    
    @staticmethod
    async def get_customers_for_notification(
        db: AsyncSession,
        notification_type: str,
        channel: NotificationChannel
    ) -> List[CustomerPreferences]:
        """Get customers who should receive a specific type of notification via a specific channel."""
        
        # Map notification types to database fields
        notification_field_map = {
            "consumption": "consumption_alerts",
            "billing": "billing_alerts",
            "maintenance": "maintenance_alerts", 
            "fraud": "fraud_alerts",
            "outage": "outage_alerts"
        }
        
        if notification_type not in notification_field_map:
            raise ValueError(f"Invalid notification type: {notification_type}")
        
        # Get customers with the specific channel enabled and notification type not set to NEVER
        customers = await CustomerPreferencesCRUD.get_customers_with_notification_preferences(
            db, notification_field_map[notification_type], channel.value
        )
        
        return customers
    
    @staticmethod
    async def is_in_quiet_hours(
        db: AsyncSession,
        customer_id: str,
        current_time: datetime
    ) -> bool:
        """Check if current time is within customer's quiet hours."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        # Parse quiet hours
        try:
            quiet_start_hour, quiet_start_min = map(int, preferences.quiet_hours_start.split(':'))
            quiet_end_hour, quiet_end_min = map(int, preferences.quiet_hours_end.split(':'))
            
            current_hour = current_time.hour
            current_min = current_time.minute
            current_minutes = current_hour * 60 + current_min
            
            quiet_start_minutes = quiet_start_hour * 60 + quiet_start_min
            quiet_end_minutes = quiet_end_hour * 60 + quiet_end_min
            
            # Handle quiet hours that span midnight
            if quiet_start_minutes > quiet_end_minutes:
                # Quiet hours span midnight (e.g., 22:00 to 07:00)
                return current_minutes >= quiet_start_minutes or current_minutes <= quiet_end_minutes
            else:
                # Quiet hours within same day
                return quiet_start_minutes <= current_minutes <= quiet_end_minutes
                
        except (ValueError, AttributeError):
            # If parsing fails, assume not in quiet hours
            logger.warning(f"Failed to parse quiet hours for customer", customer_id=customer_id)
            return False
    
    @staticmethod
    async def should_send_notification(
        db: AsyncSession,
        customer_id: str,
        notification_type: str,
        channel: NotificationChannel,
        current_time: Optional[datetime] = None
    ) -> bool:
        """
        Determine if a notification should be sent to a customer based on their preferences.
        
        Checks:
        - Channel is enabled
        - Notification type is not set to NEVER
        - Not in quiet hours (for non-urgent notifications)
        - Customer hasn't globally opted out
        """
        
        if current_time is None:
            current_time = datetime.utcnow()
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        # Check if globally opted out
        if all([
            not preferences.sms_enabled,
            not preferences.email_enabled,
            not preferences.push_enabled,
            not preferences.voice_enabled
        ]):
            return False
        
        # Check if specific channel is enabled
        channel_enabled = False
        if channel == NotificationChannel.SMS and preferences.sms_enabled:
            channel_enabled = True
        elif channel == NotificationChannel.EMAIL and preferences.email_enabled:
            channel_enabled = True
        elif channel == NotificationChannel.PUSH and preferences.push_enabled:
            channel_enabled = True
        elif channel == NotificationChannel.VOICE and preferences.voice_enabled:
            channel_enabled = True
        
        if not channel_enabled:
            return False
        
        # Check notification type frequency
        notification_enabled = False
        is_urgent = False
        
        if notification_type == "consumption":
            notification_enabled = preferences.consumption_alerts != NotificationFrequency.NEVER
        elif notification_type == "billing":
            notification_enabled = preferences.billing_alerts != NotificationFrequency.NEVER
        elif notification_type == "maintenance":
            notification_enabled = preferences.maintenance_alerts != NotificationFrequency.NEVER
            is_urgent = preferences.maintenance_alerts == NotificationFrequency.IMMEDIATE
        elif notification_type == "fraud":
            notification_enabled = preferences.fraud_alerts != NotificationFrequency.NEVER
            is_urgent = preferences.fraud_alerts == NotificationFrequency.IMMEDIATE
        elif notification_type == "outage":
            notification_enabled = preferences.outage_alerts != NotificationFrequency.NEVER
            is_urgent = preferences.outage_alerts == NotificationFrequency.IMMEDIATE
        
        if not notification_enabled:
            return False
        
        # Check quiet hours for non-urgent notifications
        if not is_urgent:
            in_quiet_hours = await CustomerPreferenceService.is_in_quiet_hours(
                db, customer_id, current_time
            )
            if in_quiet_hours:
                return False
        
        return True
    
    @staticmethod
    async def get_preference_summary(
        db: AsyncSession,
        customer_id: str
    ) -> Dict[str, Any]:
        """Get a comprehensive summary of customer preferences."""
        
        preferences = await CustomerPreferenceService.get_or_create_preferences(db, customer_id)
        
        return {
            "customer_id": customer_id,
            "channels": {
                "sms": preferences.sms_enabled,
                "email": preferences.email_enabled,
                "push": preferences.push_enabled,
                "voice": preferences.voice_enabled
            },
            "notifications": {
                "consumption_alerts": {
                    "enabled": preferences.consumption_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.consumption_alerts.value
                },
                "billing_alerts": {
                    "enabled": preferences.billing_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.billing_alerts.value
                },
                "maintenance_alerts": {
                    "enabled": preferences.maintenance_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.maintenance_alerts.value
                },
                "fraud_alerts": {
                    "enabled": preferences.fraud_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.fraud_alerts.value
                },
                "outage_alerts": {
                    "enabled": preferences.outage_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.outage_alerts.value
                }
            },
            "consent": {
                "marketing": preferences.marketing_consent,
                "data_sharing": preferences.data_sharing_consent
            },
            "quiet_hours": {
                "start": preferences.quiet_hours_start,
                "end": preferences.quiet_hours_end
            },
            "global_opt_out": all([
                not preferences.sms_enabled,
                not preferences.email_enabled,
                not preferences.push_enabled,
                not preferences.voice_enabled
            ]),
            "last_updated": preferences.updated_at
        }