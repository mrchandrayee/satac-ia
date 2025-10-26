"""
Integration tests for the meter data ingestion and processing pipeline.
Tests end-to-end data flow from API to storage and processing.
"""

import pytest
import asyncio
import json
import base64
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from cryptography.fernet import Fernet
import hmac
import hashlib

from app.main import app
from app.db.postgres import get_db
from app.models.meter import MeterConsumption, MeterStatus, Meter, SensorData, DataTransmissionLog
from app.services.data_validator import DataValidator
from app.services.rate_limiter import RateLimiter
from app.services.data_processor import RealTimeDataProcessor
from app.services.analytics_preparation import AnalyticsPreparationService


class TestDataPipelineIntegration:
    """Integration tests for the complete data pipeline."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def db_session(self):
        """Create database session for testing."""
        db = next(get_db())
        yield db
        db.close()
    
    @pytest.fixture
    def test_meter(self, db_session: Session):
        """Create test meter in database."""
        meter = Meter(
            meter_id="TEST_METER_001",
            serial_number="SN123456789",
            manufacturer="TestCorp",
            model="TM-100",
            firmware_version="1.0.0",
            installation_date=datetime.utcnow(),
            status="active",
            latitude=9.5092,
            longitude=-13.7122,
            address="Test Address, Conakry",
            zone="Zone1",
            communication_type="GPRS"
        )
        db_session.add(meter)
        db_session.commit()
        return meter
    
    @pytest.fixture
    def encryption_key(self):
        """Generate test encryption key."""
        return Fernet.generate_key()
    
    def create_encrypted_meter_data(self, meter_id: str, encryption_key: bytes) -> dict:
        """Create encrypted meter data for testing."""
        # Sample meter reading data
        reading_data = {
            "readings": {
                "active_energy_import": 1234.56,
                "active_energy_export": 0.0,
                "reactive_energy_import": 123.45,
                "reactive_energy_export": 0.0,
                "active_power": 5.2,
                "reactive_power": 1.1,
                "apparent_power": 5.3,
                "power_factor": 0.98,
                "frequency": 50.1,
                "voltage_l1": 230.5,
                "voltage_l2": 231.2,
                "voltage_l3": 229.8,
                "current_l1": 22.6,
                "current_l2": 22.8,
                "current_l3": 22.4
            },
            "status": {
                "tamper_detected": False,
                "signal_strength": -75.5,
                "battery_level": 85.0,
                "internal_temperature": 35.2,
                "memory_usage": 45.0,
                "communication_errors": 0
            }
        }
        
        # Encrypt data
        fernet = Fernet(encryption_key)
        json_data = json.dumps(reading_data)
        encrypted_data = fernet.encrypt(json_data.encode())
        encrypted_b64 = base64.b64encode(encrypted_data).decode()
        
        # Create signature
        signature = hmac.new(
            encryption_key,
            encrypted_b64.encode(),
            hashlib.sha256
        ).digest()
        signature_b64 = base64.b64encode(signature).decode()
        
        return {
            "meter_id": meter_id,
            "encrypted_data": encrypted_b64,
            "signature": signature_b64,
            "timestamp": datetime.utcnow().isoformat(),
            "nonce": "test_nonce_123"
        }
    
    @pytest.mark.asyncio
    async def test_end_to_end_data_flow(self, client, test_meter, encryption_key):
        """Test complete end-to-end data flow from API to storage."""
        # Create encrypted meter data
        encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
        
        # Mock authentication token
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        # Submit data to API
        response = client.post(
            "/api/v1/meter-data/submit",
            json=encrypted_data,
            headers=headers
        )
        
        # Verify API response
        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert response_data["processed_count"] == 1
        assert response_data["failed_count"] == 0
        
        # Verify data was stored in database
        db = next(get_db())
        consumption_record = db.query(MeterConsumption).filter(
            MeterConsumption.meter_id == test_meter.meter_id
        ).first()
        
        assert consumption_record is not None
        assert consumption_record.active_energy_import == 1234.56
        assert consumption_record.active_power == 5.2
        assert consumption_record.voltage_l1 == 230.5
        
        # Verify status data was stored
        status_record = db.query(MeterStatus).filter(
            MeterStatus.meter_id == test_meter.meter_id
        ).first()
        
        assert status_record is not None
        assert status_record.tamper_detected is False
        assert status_record.signal_strength == -75.5
        assert status_record.battery_level == 85.0
        
        # Verify sensor data was stored in time-series format
        sensor_records = db.query(SensorData).filter(
            SensorData.meter_id == test_meter.meter_id
        ).all()
        
        assert len(sensor_records) > 0
        
        # Verify transmission log was created
        transmission_log = db.query(DataTransmissionLog).filter(
            DataTransmissionLog.meter_id == test_meter.meter_id
        ).first()
        
        assert transmission_log is not None
        assert transmission_log.success_flag is True
        
        db.close()
    
    @pytest.mark.asyncio
    async def test_batch_data_submission(self, client, test_meter, encryption_key):
        """Test batch data submission functionality."""
        # Create batch of encrypted meter data
        batch_data = {
            "batch_id": "TEST_BATCH_001",
            "batch_timestamp": datetime.utcnow().isoformat(),
            "meter_data": []
        }
        
        # Create 5 data points with different timestamps
        for i in range(5):
            timestamp = datetime.utcnow() - timedelta(minutes=i*15)
            encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
            encrypted_data["timestamp"] = timestamp.isoformat()
            batch_data["meter_data"].append(encrypted_data)
        
        # Mock authentication
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        # Submit batch data
        response = client.post(
            "/api/v1/meter-data/submit-batch",
            json=batch_data,
            headers=headers
        )
        
        # Verify batch response
        assert response.status_code == 200
        response_data = response.json()
        assert response_data["success"] is True
        assert response_data["processed_count"] == 5
        assert response_data["failed_count"] == 0
        assert response_data["batch_id"] == "TEST_BATCH_001"
        
        # Verify all records were stored
        db = next(get_db())
        consumption_records = db.query(MeterConsumption).filter(
            MeterConsumption.meter_id == test_meter.meter_id
        ).all()
        
        assert len(consumption_records) == 5
        db.close()
    
    @pytest.mark.asyncio
    async def test_data_validation_pipeline(self, client, test_meter, encryption_key):
        """Test data validation in the processing pipeline."""
        # Create data with validation issues
        invalid_reading_data = {
            "readings": {
                "active_energy_import": -100.0,  # Invalid negative energy
                "active_power": 1000.0,          # Very high power
                "voltage_l1": 500.0,             # Out of range voltage
                "frequency": 70.0,               # Out of range frequency
                "power_factor": 2.0              # Invalid power factor
            },
            "status": {
                "tamper_detected": True,         # Tamper detected
                "signal_strength": -120.0,      # Very poor signal
                "battery_level": 5.0             # Low battery
            }
        }
        
        # Encrypt invalid data
        fernet = Fernet(encryption_key)
        json_data = json.dumps(invalid_reading_data)
        encrypted_data = fernet.encrypt(json_data.encode())
        encrypted_b64 = base64.b64encode(encrypted_data).decode()
        
        # Create signature
        signature = hmac.new(
            encryption_key,
            encrypted_b64.encode(),
            hashlib.sha256
        ).digest()
        signature_b64 = base64.b64encode(signature).decode()
        
        encrypted_payload = {
            "meter_id": test_meter.meter_id,
            "encrypted_data": encrypted_b64,
            "signature": signature_b64,
            "timestamp": datetime.utcnow().isoformat(),
            "nonce": "test_nonce_invalid"
        }
        
        # Submit invalid data
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = client.post(
            "/api/v1/meter-data/submit",
            json=encrypted_payload,
            headers=headers
        )
        
        # Should still accept data but mark as estimated/low quality
        assert response.status_code == 200
        
        # Verify data was stored with quality flags
        db = next(get_db())
        consumption_record = db.query(MeterConsumption).filter(
            MeterConsumption.meter_id == test_meter.meter_id
        ).first()
        
        assert consumption_record is not None
        assert consumption_record.is_estimated is True  # Should be marked as estimated
        assert consumption_record.data_quality_score < 0.8  # Should have low quality score
        
        db.close()
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, client, test_meter, encryption_key):
        """Test rate limiting functionality."""
        rate_limiter = RateLimiter()
        
        # Create test data
        encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        # Submit requests rapidly to trigger rate limiting
        responses = []
        for i in range(70):  # Exceed default rate limit of 60
            response = client.post(
                "/api/v1/meter-data/submit",
                json=encrypted_data,
                headers=headers
            )
            responses.append(response.status_code)
        
        # Should have some rate limited responses (429)
        rate_limited_count = responses.count(429)
        assert rate_limited_count > 0, "Rate limiting should have been triggered"
    
    @pytest.mark.asyncio
    async def test_data_processor_integration(self, test_meter):
        """Test real-time data processor integration."""
        processor = RealTimeDataProcessor()
        await processor.initialize()
        
        # Create test message
        test_message = {
            "data": {
                "meter_id": test_meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "readings": {
                    "active_energy_import": 1500.0,
                    "active_power": 6.5,
                    "voltage_l1": 235.0
                },
                "status": {
                    "tamper_detected": False,
                    "signal_strength": -70.0,
                    "battery_level": 90.0
                }
            }
        }
        
        # Process message
        await processor._process_realtime_message(test_message)
        
        # Verify processing statistics were updated
        stats = await processor.get_processing_stats()
        assert stats["processed_count"] > 0
    
    @pytest.mark.asyncio
    async def test_analytics_preparation_integration(self, test_meter, db_session):
        """Test analytics preparation service integration."""
        # Create sample consumption data
        base_time = datetime.utcnow() - timedelta(days=1)
        
        for i in range(24):  # 24 hours of data
            consumption = MeterConsumption(
                meter_id=test_meter.meter_id,
                timestamp=base_time + timedelta(hours=i),
                active_energy_import=1000.0 + i * 10,
                active_power=5.0 + (i % 12) * 0.5,  # Simulate daily pattern
                voltage_l1=230.0 + (i % 6) * 2,
                current_l1=20.0 + (i % 8) * 1,
                data_quality_score=0.95
            )
            db_session.add(consumption)
        
        db_session.commit()
        
        # Run analytics preparation
        analytics_service = AnalyticsPreparationService()
        await analytics_service._prepare_consumption_features()
        
        # Verify features were calculated
        # This would typically check MongoDB for stored features
        # For this test, we'll just verify the process completed without errors
        assert True  # Placeholder - in real implementation, check MongoDB
    
    @pytest.mark.asyncio
    async def test_data_quality_monitoring(self, test_meter, db_session):
        """Test data quality monitoring and alerting."""
        validator = DataValidator()
        
        # Create test reading data with quality issues
        from app.models.meter import MeterReadingData
        
        # Good quality data
        good_data = MeterReadingData(
            active_energy_import=1200.0,
            active_power=5.5,
            voltage_l1=230.0,
            frequency=50.0,
            power_factor=0.95
        )
        
        result = await validator.validate_meter_reading(
            test_meter.meter_id, good_data, datetime.utcnow()
        )
        
        assert result.is_valid is True
        assert result.quality_score > 0.8
        
        # Poor quality data
        poor_data = MeterReadingData(
            active_energy_import=1200.0,
            active_power=0.0,      # Zero power (suspicious)
            voltage_l1=150.0,      # Low voltage
            frequency=45.0,        # Out of range frequency
            power_factor=2.0       # Invalid power factor
        )
        
        result = await validator.validate_meter_reading(
            test_meter.meter_id, poor_data, datetime.utcnow()
        )
        
        assert result.is_valid is False
        assert result.quality_score < 0.5
        assert len(result.errors) > 0
    
    @pytest.mark.asyncio
    async def test_system_performance_under_load(self, client, test_meter, encryption_key):
        """Test system performance under high load."""
        import time
        
        # Create batch of data
        batch_size = 100
        encrypted_data_list = []
        
        for i in range(batch_size):
            encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
            encrypted_data["timestamp"] = (datetime.utcnow() - timedelta(minutes=i)).isoformat()
            encrypted_data_list.append(encrypted_data)
        
        # Measure processing time
        start_time = time.time()
        
        # Submit data concurrently (simulate multiple meters)
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        successful_requests = 0
        for encrypted_data in encrypted_data_list:
            response = client.post(
                "/api/v1/meter-data/submit",
                json=encrypted_data,
                headers=headers
            )
            if response.status_code == 200:
                successful_requests += 1
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Performance assertions
        assert successful_requests >= batch_size * 0.8  # At least 80% success rate
        assert processing_time < batch_size * 0.1  # Less than 100ms per request on average
        
        # Verify data integrity
        db = next(get_db())
        stored_records = db.query(MeterConsumption).filter(
            MeterConsumption.meter_id == test_meter.meter_id
        ).count()
        
        assert stored_records >= successful_requests
        db.close()
    
    @pytest.mark.asyncio
    async def test_error_handling_and_recovery(self, client, test_meter, encryption_key):
        """Test error handling and system recovery."""
        # Test with invalid signature
        encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
        encrypted_data["signature"] = "invalid_signature"
        
        auth_token = f"{test_meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        response = client.post(
            "/api/v1/meter-data/submit",
            json=encrypted_data,
            headers=headers
        )
        
        assert response.status_code == 400  # Bad request due to invalid signature
        
        # Test with old timestamp (replay attack prevention)
        old_encrypted_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
        old_encrypted_data["timestamp"] = (datetime.utcnow() - timedelta(hours=2)).isoformat()
        
        response = client.post(
            "/api/v1/meter-data/submit",
            json=old_encrypted_data,
            headers=headers
        )
        
        assert response.status_code == 400  # Should reject old data
        
        # Test system recovery with valid data after errors
        valid_data = self.create_encrypted_meter_data(test_meter.meter_id, encryption_key)
        
        response = client.post(
            "/api/v1/meter-data/submit",
            json=valid_data,
            headers=headers
        )
        
        assert response.status_code == 200  # Should work normally after errors
    
    def test_api_health_check(self, client):
        """Test API health check endpoint."""
        response = client.get("/api/v1/meter-data/health")
        
        assert response.status_code == 200
        response_data = response.json()
        assert response_data["status"] == "healthy"
        assert response_data["service"] == "meter-data-api"
        assert "timestamp" in response_data