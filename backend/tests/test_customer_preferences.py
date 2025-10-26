"""
Tests for customer preference management system.
Tests API endpoints, service logic, and CRUD operations for customer preferences.
"""

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.customer import (
    Customer, CustomerPreferences, NotificationFrequency, NotificationChannel
)
from app.services.customer_preferences import CustomerPreferenceService
from app.crud.customer import CustomerCRUD, CustomerPreferencesCRUD
from app.models.customer import CustomerCreate


@pytest.fixture
def client():
    """Test client fixture."""
    return TestClient(app)


@pytest.fixture
async def sample_customer(db_session: AsyncSession):
    """Create a sample customer for testing."""
    customer_data = CustomerCreate(
        customer_id="TEST_CUST_001",
        account_number="ACC_001",
        first_name="John",
        last_name="Doe",
        phone_number="+224123456789",
        email="john.doe@example.com",
        address_line1="123 Test Street",
        city="Conakry",
        region="Conakry"
    )
    
    customer = await CustomerCRUD.create_customer(db_session, customer_data)
    return customer


class TestCustomerPreferenceAPI:
    """Test customer preference API endpoints."""
    
    async def test_get_customer_preferences(self, client, sample_customer):
        """Test getting customer preferences."""
        customer_id = sample_customer.customer_id
        
        response = client.get(f"/api/v1/customers/{customer_id}/preferences")
        assert response.status_code == 200
        
        data = response.json()
        assert data["customer_id"] == customer_id
        assert "sms_enabled" in data
        assert "email_enabled" in data
        assert "consumption_alerts" in data
    
    async def test_update_customer_preferences(self, client, sample_customer):
        """Test updating customer preferences."""
        customer_id = sample_customer.customer_id
        
        update_data = {
            "sms_enabled": False,
            "email_enabled": True,
            "consumption_alerts": "weekly",
            "marketing_consent": True
        }
        
        response = client.put(
            f"/api/v1/customers/{customer_id}/preferences",
            json=update_data
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["sms_enabled"] == False
        assert data["email_enabled"] == True
        assert data["consumption_alerts"] == "weekly"
        assert data["marketing_consent"] == True
    
    async def test_get_detailed_preferences(self, client, sample_customer):
        """Test getting detailed customer preferences."""
        customer_id = sample_customer.customer_id
        
        response = client.get(f"/api/v1/customers/{customer_id}/preferences/detailed")
        assert response.status_code == 200
        
        data = response.json()
        assert data["customer_id"] == customer_id
        assert "notification_channels" in data
        assert "notification_types" in data
        assert "communication_opt_ins" in data
        assert "global_opt_out" in data
    
    async def test_communication_opt_in_out(self, client, sample_customer):
        """Test communication opt-in/opt-out functionality."""
        customer_id = sample_customer.customer_id
        
        # Test opt-out from marketing
        opt_request = {
            "communication_type": "marketing",
            "opt_in": False,
            "reason": "Not interested"
        }
        
        response = client.post(
            f"/api/v1/customers/{customer_id}/preferences/communication-opt",
            json=opt_request
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["opt_in"] == False
        assert data["communication_type"] == "marketing"
        
        # Verify the preference was updated
        response = client.get(f"/api/v1/customers/{customer_id}/preferences")
        assert response.status_code == 200
        prefs = response.json()
        assert prefs["marketing_consent"] == False
    
    async def test_global_opt_out(self, client, sample_customer):
        """Test global opt-out functionality."""
        customer_id = sample_customer.customer_id
        
        # Global opt-out
        opt_request = {
            "communication_type": "all_notifications",
            "opt_in": False
        }
        
        response = client.post(
            f"/api/v1/customers/{customer_id}/preferences/communication-opt",
            json=opt_request
        )
        assert response.status_code == 200
        
        # Verify all channels are disabled
        response = client.get(f"/api/v1/customers/{customer_id}/preferences/detailed")
        assert response.status_code == 200
        data = response.json()
        assert data["global_opt_out"] == True
        
        # Check that all channels are disabled
        for channel in data["notification_channels"]:
            assert channel["enabled"] == False
    
    async def test_bulk_preferences_update(self, client, sample_customer):
        """Test bulk preferences update."""
        customer_id = sample_customer.customer_id
        
        bulk_update = {
            "notification_channels": [
                {
                    "channel": "sms",
                    "enabled": True,
                    "verified": True
                },
                {
                    "channel": "email", 
                    "enabled": True,
                    "verified": True
                }
            ],
            "notification_types": [
                {
                    "notification_type": "consumption_alerts",
                    "frequency": "daily",
                    "enabled": True
                }
            ],
            "communication_opt_ins": {
                "marketing": True,
                "data_sharing": False
            }
        }
        
        response = client.put(
            f"/api/v1/customers/{customer_id}/preferences/bulk",
            json=bulk_update
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["communication_opt_ins"]["marketing"] == True
        assert data["communication_opt_ins"]["data_sharing"] == False
    
    async def test_communication_status(self, client, sample_customer):
        """Test getting communication status."""
        customer_id = sample_customer.customer_id
        
        response = client.get(f"/api/v1/customers/{customer_id}/preferences/communication-status")
        assert response.status_code == 200
        
        data = response.json()
        assert data["customer_id"] == customer_id
        assert "global_opt_out" in data
        assert "channels" in data
        assert "notification_types" in data
        assert "consent" in data
        assert "quiet_hours" in data


class TestCustomerPreferenceService:
    """Test customer preference service logic."""
    
    async def test_get_or_create_preferences(self, db_session, sample_customer):
        """Test getting or creating customer preferences."""
        customer_id = sample_customer.customer_id
        
        # Should create preferences if they don't exist
        preferences = await CustomerPreferenceService.get_or_create_preferences(
            db_session, customer_id
        )
        
        assert preferences is not None
        assert preferences.customer_id == customer_id
        assert preferences.sms_enabled == True  # Default value
    
    async def test_update_notification_channel(self, db_session, sample_customer):
        """Test updating notification channel preferences."""
        customer_id = sample_customer.customer_id
        
        # Update SMS channel
        preferences = await CustomerPreferenceService.update_notification_channel(
            db_session, customer_id, NotificationChannel.SMS, False
        )
        
        assert preferences.sms_enabled == False
        
        # Update email channel
        preferences = await CustomerPreferenceService.update_notification_channel(
            db_session, customer_id, NotificationChannel.EMAIL, True
        )
        
        assert preferences.email_enabled == True
    
    async def test_update_notification_frequency(self, db_session, sample_customer):
        """Test updating notification frequency."""
        customer_id = sample_customer.customer_id
        
        preferences = await CustomerPreferenceService.update_notification_frequency(
            db_session, customer_id, "consumption_alerts", NotificationFrequency.WEEKLY
        )
        
        assert preferences.consumption_alerts == NotificationFrequency.WEEKLY
    
    async def test_global_opt_out(self, db_session, sample_customer):
        """Test global opt-out functionality."""
        customer_id = sample_customer.customer_id
        
        # Opt out globally
        preferences = await CustomerPreferenceService.global_opt_out(
            db_session, customer_id, True
        )
        
        assert preferences.sms_enabled == False
        assert preferences.email_enabled == False
        assert preferences.push_enabled == False
        assert preferences.voice_enabled == False
        assert preferences.consumption_alerts == NotificationFrequency.NEVER
        assert preferences.marketing_consent == False
        
        # Opt back in
        preferences = await CustomerPreferenceService.global_opt_out(
            db_session, customer_id, False
        )
        
        assert preferences.sms_enabled == True
        assert preferences.push_enabled == True
        assert preferences.consumption_alerts == NotificationFrequency.DAILY
    
    async def test_update_consent(self, db_session, sample_customer):
        """Test updating customer consent."""
        customer_id = sample_customer.customer_id
        
        # Update marketing consent
        preferences = await CustomerPreferenceService.update_consent(
            db_session, customer_id, "marketing", True
        )
        
        assert preferences.marketing_consent == True
        
        # Update data sharing consent
        preferences = await CustomerPreferenceService.update_consent(
            db_session, customer_id, "data_sharing", False
        )
        
        assert preferences.data_sharing_consent == False
    
    async def test_is_in_quiet_hours(self, db_session, sample_customer):
        """Test quiet hours checking."""
        customer_id = sample_customer.customer_id
        
        # Set quiet hours from 22:00 to 07:00
        await CustomerPreferenceService.get_or_create_preferences(db_session, customer_id)
        
        # Test time during quiet hours (23:00)
        test_time = datetime(2024, 1, 1, 23, 0, 0)
        in_quiet = await CustomerPreferenceService.is_in_quiet_hours(
            db_session, customer_id, test_time
        )
        assert in_quiet == True
        
        # Test time outside quiet hours (10:00)
        test_time = datetime(2024, 1, 1, 10, 0, 0)
        in_quiet = await CustomerPreferenceService.is_in_quiet_hours(
            db_session, customer_id, test_time
        )
        assert in_quiet == False
    
    async def test_should_send_notification(self, db_session, sample_customer):
        """Test notification sending decision logic."""
        customer_id = sample_customer.customer_id
        
        # Should send during normal hours
        test_time = datetime(2024, 1, 1, 10, 0, 0)
        should_send = await CustomerPreferenceService.should_send_notification(
            db_session, customer_id, "consumption", NotificationChannel.SMS, test_time
        )
        assert should_send == True
        
        # Should not send during quiet hours for non-urgent notifications
        test_time = datetime(2024, 1, 1, 23, 0, 0)
        should_send = await CustomerPreferenceService.should_send_notification(
            db_session, customer_id, "consumption", NotificationChannel.SMS, test_time
        )
        assert should_send == False
        
        # Should send urgent notifications even during quiet hours
        should_send = await CustomerPreferenceService.should_send_notification(
            db_session, customer_id, "fraud", NotificationChannel.SMS, test_time
        )
        assert should_send == True
    
    async def test_get_preference_summary(self, db_session, sample_customer):
        """Test getting preference summary."""
        customer_id = sample_customer.customer_id
        
        summary = await CustomerPreferenceService.get_preference_summary(
            db_session, customer_id
        )
        
        assert summary["customer_id"] == customer_id
        assert "channels" in summary
        assert "notifications" in summary
        assert "consent" in summary
        assert "quiet_hours" in summary
        assert "global_opt_out" in summary
        assert "last_updated" in summary


class TestCustomerPreferenceCRUD:
    """Test customer preference CRUD operations."""
    
    async def test_create_default_preferences(self, db_session, sample_customer):
        """Test creating default preferences."""
        customer_id = sample_customer.customer_id
        
        preferences = await CustomerPreferencesCRUD.create_default_preferences(
            db_session, customer_id
        )
        
        assert preferences.customer_id == customer_id
        assert preferences.sms_enabled == True
        assert preferences.preferred_language == "fr"
        assert preferences.consumption_alerts == NotificationFrequency.DAILY
    
    async def test_get_customer_preferences(self, db_session, sample_customer):
        """Test getting customer preferences."""
        customer_id = sample_customer.customer_id
        
        # Create preferences first
        await CustomerPreferencesCRUD.create_default_preferences(db_session, customer_id)
        
        # Get preferences
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(
            db_session, customer_id
        )
        
        assert preferences is not None
        assert preferences.customer_id == customer_id
    
    async def test_get_customers_with_notification_preferences(self, db_session, sample_customer):
        """Test getting customers with specific notification preferences."""
        customer_id = sample_customer.customer_id
        
        # Create preferences
        await CustomerPreferencesCRUD.create_default_preferences(db_session, customer_id)
        
        # Get customers with SMS consumption alerts
        customers = await CustomerPreferencesCRUD.get_customers_with_notification_preferences(
            db_session, "consumption_alerts", "sms"
        )
        
        # Should include our test customer
        customer_ids = [pref.customer_id for pref in customers]
        assert customer_id in customer_ids


# Error handling tests
class TestCustomerPreferenceErrors:
    """Test error handling in customer preference management."""
    
    async def test_invalid_customer_id(self, client):
        """Test handling of invalid customer ID."""
        response = client.get("/api/v1/customers/INVALID_ID/preferences")
        assert response.status_code == 500  # Should handle gracefully
    
    async def test_invalid_communication_type(self, client, sample_customer):
        """Test handling of invalid communication type."""
        customer_id = sample_customer.customer_id
        
        opt_request = {
            "communication_type": "invalid_type",
            "opt_in": False
        }
        
        response = client.post(
            f"/api/v1/customers/{customer_id}/preferences/communication-opt",
            json=opt_request
        )
        assert response.status_code == 400
    
    async def test_invalid_notification_frequency(self, db_session, sample_customer):
        """Test handling of invalid notification frequency."""
        customer_id = sample_customer.customer_id
        
        with pytest.raises(ValueError):
            await CustomerPreferenceService.update_notification_frequency(
                db_session, customer_id, "invalid_type", NotificationFrequency.DAILY
            )