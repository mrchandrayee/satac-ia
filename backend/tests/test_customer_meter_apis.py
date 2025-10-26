"""
Tests for customer and meter management API endpoints.
Tests the implementation of task 3.5: Customer and meter management APIs.
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime
from unittest.mock import AsyncMock, patch

from app.main import app
from app.models.customer import CustomerType, ConnectionType
from app.models.meter import MeterStatus


client = TestClient(app)


class TestCustomerManagementAPI:
    """Test customer management endpoints."""
    
    @patch('app.crud.customer.CustomerCRUD.create_customer')
    @patch('app.crud.customer.CustomerPreferencesCRUD.create_default_preferences')
    def test_create_customer(self, mock_create_prefs, mock_create_customer):
        """Test customer creation endpoint."""
        # Mock the database operations
        mock_customer = AsyncMock()
        mock_customer.customer_id = "CUST001"
        mock_customer.account_number = "ACC001"
        mock_customer.first_name = "John"
        mock_customer.last_name = "Doe"
        mock_customer.phone_number = "+224123456789"
        mock_customer.email = "john.doe@example.com"
        mock_customer.address_line1 = "123 Main St"
        mock_customer.city = "Conakry"
        mock_customer.region = "Conakry"
        mock_customer.customer_type = CustomerType.RESIDENTIAL
        mock_customer.connection_type = ConnectionType.SINGLE_PHASE
        mock_customer.tariff_category = "standard"
        mock_customer.is_active = True
        mock_customer.registration_date = datetime.utcnow()
        mock_customer.last_updated = datetime.utcnow()
        
        mock_create_customer.return_value = mock_customer
        
        customer_data = {
            "customer_id": "CUST001",
            "account_number": "ACC001",
            "first_name": "John",
            "last_name": "Doe",
            "phone_number": "+224123456789",
            "email": "john.doe@example.com",
            "address_line1": "123 Main St",
            "city": "Conakry",
            "region": "Conakry",
            "customer_type": "residential",
            "connection_type": "single_phase"
        }
        
        response = client.post("/api/v1/customers/", json=customer_data)
        
        assert response.status_code == 201
        data = response.json()
        assert data["customer_id"] == "CUST001"
        assert data["first_name"] == "John"
        assert data["last_name"] == "Doe"
        assert data["customer_type"] == "residential"
    
    @patch('app.crud.customer.CustomerCRUD.get_customer_by_id')
    def test_get_customer(self, mock_get_customer):
        """Test get customer endpoint."""
        mock_customer = AsyncMock()
        mock_customer.customer_id = "CUST001"
        mock_customer.account_number = "ACC001"
        mock_customer.first_name = "John"
        mock_customer.last_name = "Doe"
        mock_customer.is_active = True
        mock_customer.segmentation = None
        mock_customer.consumption_profile = None
        
        mock_get_customer.return_value = mock_customer
        
        response = client.get("/api/v1/customers/CUST001")
        
        assert response.status_code == 200
        data = response.json()
        assert data["customer_id"] == "CUST001"
    
    @patch('app.crud.customer.CustomerCRUD.get_customer_by_id')
    def test_get_customer_not_found(self, mock_get_customer):
        """Test get customer endpoint with non-existent customer."""
        mock_get_customer.return_value = None
        
        response = client.get("/api/v1/customers/NONEXISTENT")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    @patch('app.crud.customer.CustomerMeterCRUD.assign_meter_to_customer')
    def test_assign_meter_to_customer(self, mock_assign_meter):
        """Test meter assignment endpoint."""
        mock_assignment = AsyncMock()
        mock_assignment.id = 1
        mock_assignment.customer_id = "CUST001"
        mock_assignment.meter_id = "METER001"
        mock_assignment.installation_date = datetime.utcnow()
        mock_assignment.is_primary = True
        mock_assignment.is_active = True
        
        mock_assign_meter.return_value = mock_assignment
        
        assignment_data = {
            "meter_id": "METER001",
            "installation_date": "2024-01-01T10:00:00",
            "is_primary": True,
            "installation_location": "Main entrance"
        }
        
        response = client.post("/api/v1/customers/CUST001/meters", json=assignment_data)
        
        assert response.status_code == 201
        data = response.json()
        assert data["customer_id"] == "CUST001"
        assert data["meter_id"] == "METER001"


class TestMeterManagementAPI:
    """Test meter management endpoints."""
    
    @patch('app.crud.meter.MeterCRUD.create_meter')
    def test_register_meter(self, mock_create_meter):
        """Test meter registration endpoint."""
        mock_meter = AsyncMock()
        mock_meter.meter_id = "METER001"
        mock_meter.serial_number = "SN123456"
        mock_meter.manufacturer = "Schneider Electric"
        mock_meter.model = "ION7650"
        mock_meter.firmware_version = "1.0.0"
        mock_meter.status = "active"
        mock_meter.installation_date = datetime.utcnow()
        mock_meter.last_maintenance = None
        mock_meter.latitude = 9.5092
        mock_meter.longitude = -13.7122
        mock_meter.max_current = 100.0
        mock_meter.voltage_rating = 230.0
        mock_meter.accuracy_class = "0.2"
        mock_meter.communication_type = "GPRS"
        mock_meter.created_at = datetime.utcnow()
        mock_meter.updated_at = datetime.utcnow()
        
        mock_create_meter.return_value = mock_meter
        
        meter_data = {
            "meter_id": "METER001",
            "serial_number": "SN123456",
            "manufacturer": "Schneider Electric",
            "model": "ION7650",
            "firmware_version": "1.0.0",
            "latitude": 9.5092,
            "longitude": -13.7122,
            "address": "123 Main St, Conakry",
            "zone": "Zone1",
            "max_current": 100.0,
            "voltage_rating": 230.0,
            "accuracy_class": "0.2",
            "communication_type": "GPRS"
        }
        
        response = client.post("/api/v1/meters/", json=meter_data)
        
        assert response.status_code == 201
        data = response.json()
        assert data["meter_id"] == "METER001"
        assert data["serial_number"] == "SN123456"
        assert data["manufacturer"] == "Schneider Electric"
    
    @patch('app.crud.meter.MeterCRUD.get_meter_by_id')
    @patch('app.crud.meter.MeterStatusCRUD.get_latest_status')
    @patch('app.crud.meter.MeterConsumptionCRUD.get_latest_reading')
    def test_get_meter(self, mock_get_reading, mock_get_status, mock_get_meter):
        """Test get meter endpoint."""
        mock_meter = AsyncMock()
        mock_meter.meter_id = "METER001"
        mock_meter.serial_number = "SN123456"
        mock_meter.manufacturer = "Schneider Electric"
        mock_meter.status = "active"
        mock_meter.last_maintenance = None
        
        mock_get_meter.return_value = mock_meter
        mock_get_status.return_value = None
        mock_get_reading.return_value = None
        
        response = client.get("/api/v1/meters/METER001")
        
        assert response.status_code == 200
        data = response.json()
        assert data["meter_id"] == "METER001"
    
    @patch('app.crud.meter.MeterCRUD.get_meter_by_id')
    def test_get_meter_not_found(self, mock_get_meter):
        """Test get meter endpoint with non-existent meter."""
        mock_get_meter.return_value = None
        
        response = client.get("/api/v1/meters/NONEXISTENT")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    @patch('app.crud.meter.MeterCRUD.get_meter_by_id')
    def test_update_meter_configuration(self, mock_get_meter):
        """Test meter configuration update endpoint."""
        mock_meter = AsyncMock()
        mock_meter.meter_id = "METER001"
        mock_meter.sampling_rate_seconds = 60
        mock_meter.updated_at = datetime.utcnow()
        
        mock_get_meter.return_value = mock_meter
        
        config_data = {
            "sampling_rate_seconds": 30,
            "voltage_threshold_high": 250.0,
            "voltage_threshold_low": 200.0
        }
        
        response = client.post("/api/v1/meters/METER001/configure", json=config_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["meter_id"] == "METER001"


class TestAPIIntegration:
    """Test API integration scenarios."""
    
    @patch('app.crud.customer.CustomerCRUD.search_customers')
    def test_search_customers(self, mock_search):
        """Test customer search functionality."""
        mock_customers = [AsyncMock()]
        mock_customers[0].customer_id = "CUST001"
        mock_customers[0].first_name = "John"
        mock_customers[0].last_name = "Doe"
        mock_customers[0].customer_type = CustomerType.RESIDENTIAL
        mock_customers[0].region = "Conakry"
        mock_customers[0].is_active = True
        
        mock_search.return_value = mock_customers
        
        search_data = {
            "search_term": "John",
            "limit": 10
        }
        
        response = client.post("/api/v1/customers/search", json=search_data)
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["first_name"] == "John"
    
    @patch('app.crud.meter.MeterCRUD.get_meters_by_zone')
    def test_list_meters_by_zone(self, mock_get_meters):
        """Test meter listing by zone."""
        mock_meters = [AsyncMock()]
        mock_meters[0].meter_id = "METER001"
        mock_meters[0].zone = "Zone1"
        mock_meters[0].status = "active"
        
        mock_get_meters.return_value = mock_meters
        
        response = client.get("/api/v1/meters/?zone=Zone1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == 1
        assert data["meters"][0]["meter_id"] == "METER001"


if __name__ == "__main__":
    pytest.main([__file__])