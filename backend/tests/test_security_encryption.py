"""
Tests for the security encryption system.
Validates end-to-end encryption, key management, and audit logging.
"""

import pytest
import json
import tempfile
import os
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

from app.shared.security.encryption import (
    KeyManager,
    EncryptionService,
    EncryptionKey,
    EncryptedData,
    initialize_default_keys
)
from app.shared.security.audit import (
    AuditLogger,
    AuditEventType,
    AuditSeverity
)
from app.shared.security.transmission import (
    MeterDataValidator,
    TransmissionSecurity
)


class TestKeyManager:
    """Test key management functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.key_manager = KeyManager(key_storage_path=self.temp_dir)
        
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_generate_symmetric_key(self):
        """Test symmetric key generation."""
        key = self.key_manager.generate_symmetric_key("test_key", expires_in_days=30)
        
        assert key.key_id == "test_key"
        assert key.algorithm == "AES-256-GCM"
        assert key.key_type == "symmetric"
        assert key.is_active is True
        assert key.expires_at is not None
        
        # Verify key is stored
        retrieved_key = self.key_manager.get_key("test_key")
        assert retrieved_key is not None
        assert retrieved_key.key_id == key.key_id
        
    def test_generate_asymmetric_keypair(self):
        """Test asymmetric key pair generation."""
        private_key, public_key = self.key_manager.generate_asymmetric_keypair("test_keypair")
        
        assert private_key.key_id == "test_keypair_private"
        assert public_key.key_id == "test_keypair_public"
        assert private_key.algorithm == "RSA-2048"
        assert public_key.algorithm == "RSA-2048"
        assert private_key.key_type == "asymmetric_private"
        assert public_key.key_type == "asymmetric_public"
        
    def test_key_rotation(self):
        """Test key rotation functionality."""
        # Generate initial key
        original_key = self.key_manager.generate_symmetric_key("rotate_test")
        original_key_data = original_key.key_data
        
        # Rotate key
        new_key = self.key_manager.rotate_key("rotate_test")
        
        # Verify rotation
        assert new_key.key_id == "rotate_test"
        assert new_key.key_data != original_key_data
        assert new_key.is_active is True
        
        # Original key should be deactivated
        old_key = self.key_manager.get_key("rotate_test")
        assert old_key.key_data == new_key.key_data  # Should get the new active key


class TestEncryptionService:
    """Test encryption and decryption functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.key_manager = KeyManager(key_storage_path=self.temp_dir)
        self.encryption_service = EncryptionService(self.key_manager)
        
        # Generate test key
        self.test_key = self.key_manager.generate_symmetric_key("test_encryption_key")
        
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_encrypt_decrypt_data(self):
        """Test basic encryption and decryption."""
        test_data = b"This is test data for encryption"
        
        # Encrypt data
        encrypted_data = self.encryption_service.encrypt_data(test_data, "test_encryption_key")
        
        assert isinstance(encrypted_data, EncryptedData)
        assert encrypted_data.key_id == "test_encryption_key"
        assert encrypted_data.algorithm == "AES-256-GCM"
        assert encrypted_data.data != test_data.decode()
        assert encrypted_data.iv is not None
        
        # Decrypt data
        decrypted_data = self.encryption_service.decrypt_data(encrypted_data)
        
        assert decrypted_data == test_data
        
    def test_encrypt_decrypt_meter_data(self):
        """Test meter data encryption and decryption."""
        meter_data = {
            "meter_id": "METER_001",
            "timestamp": "2024-01-15T10:30:00Z",
            "readings": {
                "active_energy_import": 1234.56,
                "voltage_l1": 230.5,
                "current_l1": 5.2,
                "power_factor": 0.95
            },
            "status": {
                "tamper_detected": False,
                "signal_strength": 85,
                "battery_level": 95
            }
        }
        
        # Encrypt meter data
        encrypted_data = self.encryption_service.encrypt_meter_data(meter_data, "test_encryption_key")
        
        assert isinstance(encrypted_data, EncryptedData)
        
        # Decrypt meter data
        decrypted_data = self.encryption_service.decrypt_meter_data(encrypted_data)
        
        assert decrypted_data == meter_data
        assert decrypted_data["meter_id"] == "METER_001"
        assert decrypted_data["readings"]["active_energy_import"] == 1234.56
        
    def test_encryption_with_invalid_key(self):
        """Test encryption with invalid key."""
        test_data = b"Test data"
        
        with pytest.raises(ValueError, match="Active key invalid_key not found"):
            self.encryption_service.encrypt_data(test_data, "invalid_key")
            
    def test_decryption_with_invalid_key(self):
        """Test decryption with invalid key."""
        # Create encrypted data with non-existent key
        encrypted_data = EncryptedData(
            data="invalid_encrypted_data",
            key_id="non_existent_key",
            algorithm="AES-256-GCM",
            iv="invalid_iv",
            timestamp=datetime.utcnow()
        )
        
        with pytest.raises(ValueError, match="Key non_existent_key not found"):
            self.encryption_service.decrypt_data(encrypted_data)


class TestAuditLogger:
    """Test audit logging functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.audit_logger = AuditLogger()
        
    @pytest.mark.asyncio
    async def test_log_event(self):
        """Test basic event logging."""
        event = await self.audit_logger.log_event(
            event_type=AuditEventType.USER_LOGIN,
            action="user_authentication",
            severity=AuditSeverity.LOW,
            user_id="test_user",
            ip_address="192.168.1.100",
            success=True
        )
        
        assert event.event_type == AuditEventType.USER_LOGIN
        assert event.action == "user_authentication"
        assert event.severity == AuditSeverity.LOW
        assert event.user_id == "test_user"
        assert event.ip_address == "192.168.1.100"
        assert event.success is True
        assert event.event_id is not None
        
    @pytest.mark.asyncio
    async def test_log_user_login(self):
        """Test user login logging."""
        await self.audit_logger.log_user_login(
            user_id="operator_001",
            session_id="session_123",
            ip_address="10.0.1.50",
            user_agent="Mozilla/5.0",
            success=True
        )
        
        # Should not raise any exceptions
        assert True
        
    @pytest.mark.asyncio
    async def test_log_security_violation(self):
        """Test security violation logging."""
        await self.audit_logger.log_security_violation(
            action="unauthorized_access_attempt",
            ip_address="192.168.1.200",
            user_id="unknown_user",
            details={"endpoint": "/admin/users", "method": "GET"},
            error_message="Access denied"
        )
        
        # Should not raise any exceptions
        assert True
        
    @pytest.mark.asyncio
    async def test_log_meter_data_received(self):
        """Test meter data reception logging."""
        await self.audit_logger.log_meter_data_received(
            meter_id="METER_001",
            data_size=1024,
            encrypted=True,
            ip_address="10.0.2.100"
        )
        
        # Should not raise any exceptions
        assert True
        
    @pytest.mark.asyncio
    async def test_log_fraud_detection(self):
        """Test fraud detection logging."""
        await self.audit_logger.log_fraud_detection(
            meter_id="METER_002",
            fraud_type="consumption_anomaly",
            confidence_score=0.85,
            details={
                "anomaly_type": "sudden_spike",
                "baseline_consumption": 100.0,
                "detected_consumption": 500.0
            }
        )
        
        # Should not raise any exceptions
        assert True


class TestMeterDataValidator:
    """Test meter data validation functionality."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.key_manager = KeyManager(key_storage_path=self.temp_dir)
        self.encryption_service = EncryptionService(self.key_manager)
        
        # Generate test key
        self.test_key = self.key_manager.generate_symmetric_key("meter_data_key")
        
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    @pytest.mark.asyncio
    async def test_validate_meter_transmission(self):
        """Test meter transmission validation."""
        # Create test meter data
        meter_data = {
            "meter_id": "METER_001",
            "timestamp": datetime.utcnow().isoformat(),
            "readings": {
                "active_energy_import": 1234.56,
                "voltage_l1": 230.5,
                "current_l1": 5.2
            }
        }
        
        # Encrypt the data
        encrypted_data = self.encryption_service.encrypt_meter_data(meter_data, "meter_data_key")
        
        # Create transmission payload
        encrypted_payload = {
            "encrypted_data": encrypted_data.model_dump(),
            "meter_signature": "test_signature"
        }
        
        # Validate transmission
        with patch('app.shared.security.encryption.encryption_service', self.encryption_service):
            validated_data = await MeterDataValidator.validate_meter_transmission(
                encrypted_payload, expected_meter_id="METER_001"
            )
            
        assert validated_data["meter_id"] == "METER_001"
        assert "readings" in validated_data
        assert validated_data["readings"]["active_energy_import"] == 1234.56
        
    @pytest.mark.asyncio
    async def test_validate_meter_transmission_invalid_payload(self):
        """Test validation with invalid payload."""
        invalid_payload = {
            "invalid_field": "test"
        }
        
        with pytest.raises(ValueError, match="Missing encrypted_data in payload"):
            await MeterDataValidator.validate_meter_transmission(invalid_payload)
            
    @pytest.mark.asyncio
    async def test_validate_meter_transmission_meter_id_mismatch(self):
        """Test validation with meter ID mismatch."""
        meter_data = {
            "meter_id": "METER_002",
            "timestamp": datetime.utcnow().isoformat(),
            "readings": {"active_energy_import": 100.0}
        }
        
        encrypted_data = self.encryption_service.encrypt_meter_data(meter_data, "meter_data_key")
        encrypted_payload = {
            "encrypted_data": encrypted_data.model_dump(),
            "meter_signature": "test_signature"
        }
        
        with patch('app.shared.security.encryption.encryption_service', self.encryption_service):
            with pytest.raises(ValueError, match="Meter ID mismatch"):
                await MeterDataValidator.validate_meter_transmission(
                    encrypted_payload, expected_meter_id="METER_001"
                )


class TestTransmissionSecurity:
    """Test transmission security utilities."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        self.key_manager = KeyManager(key_storage_path=self.temp_dir)
        self.encryption_service = EncryptionService(self.key_manager)
        
        # Generate test key
        self.test_key = self.key_manager.generate_symmetric_key("api_comm_key")
        
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_create_encrypted_payload(self):
        """Test encrypted payload creation."""
        test_data = {
            "message": "Hello, World!",
            "timestamp": datetime.utcnow().isoformat(),
            "data": [1, 2, 3, 4, 5]
        }
        
        with patch('app.shared.security.transmission.encryption_service', self.encryption_service):
            encrypted_payload = TransmissionSecurity.create_encrypted_payload(
                test_data, key_id="api_comm_key"
            )
            
        assert "encrypted_data" in encrypted_payload
        assert "encryption_info" in encrypted_payload
        assert encrypted_payload["encryption_info"]["algorithm"] == "AES-256-GCM"
        assert encrypted_payload["encryption_info"]["key_id"] == "api_comm_key"
        
    def test_decrypt_payload(self):
        """Test payload decryption."""
        test_data = {
            "message": "Test message",
            "value": 42
        }
        
        with patch('app.shared.security.transmission.encryption_service', self.encryption_service):
            # Create encrypted payload
            encrypted_payload = TransmissionSecurity.create_encrypted_payload(
                test_data, key_id="api_comm_key"
            )
            
            # Decrypt payload
            decrypted_data = TransmissionSecurity.decrypt_payload(encrypted_payload)
            
        assert decrypted_data == test_data
        assert decrypted_data["message"] == "Test message"
        assert decrypted_data["value"] == 42
        
    def test_decrypt_invalid_payload(self):
        """Test decryption with invalid payload."""
        invalid_payload = {
            "invalid_field": "test"
        }
        
        with pytest.raises(ValueError, match="Invalid encrypted payload format"):
            TransmissionSecurity.decrypt_payload(invalid_payload)
            
    @pytest.mark.asyncio
    async def test_verify_transmission_integrity(self):
        """Test transmission integrity verification."""
        test_payload = {
            "data": "test_data",
            "timestamp": "2024-01-15T10:30:00Z"
        }
        
        # Calculate expected checksum
        import hashlib
        payload_str = json.dumps(test_payload, sort_keys=True, default=str)
        expected_checksum = hashlib.sha256(payload_str.encode('utf-8')).hexdigest()
        
        # Verify integrity
        is_valid = await TransmissionSecurity.verify_transmission_integrity(
            test_payload, expected_checksum
        )
        
        assert is_valid is True
        
    @pytest.mark.asyncio
    async def test_verify_transmission_integrity_mismatch(self):
        """Test transmission integrity with checksum mismatch."""
        test_payload = {
            "data": "test_data",
            "timestamp": "2024-01-15T10:30:00Z"
        }
        
        wrong_checksum = "wrong_checksum_value"
        
        with patch('app.shared.security.audit.audit_logger') as mock_audit:
            mock_audit.log_security_violation = AsyncMock()
            
            is_valid = await TransmissionSecurity.verify_transmission_integrity(
                test_payload, wrong_checksum
            )
            
            assert is_valid is False
            mock_audit.log_security_violation.assert_called_once()


class TestSecurityIntegration:
    """Integration tests for security components."""
    
    def setup_method(self):
        """Set up test environment."""
        self.temp_dir = tempfile.mkdtemp()
        
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
        
    def test_initialize_default_keys(self):
        """Test default key initialization."""
        with patch('app.shared.security.encryption.key_manager') as mock_key_manager:
            mock_key_manager.get_key.return_value = None
            mock_key_manager.generate_symmetric_key = AsyncMock()
            mock_key_manager.generate_asymmetric_keypair = AsyncMock()
            
            initialize_default_keys()
            
            # Should generate default keys
            assert mock_key_manager.generate_symmetric_key.call_count >= 2
            assert mock_key_manager.generate_asymmetric_keypair.call_count >= 1
            
    @pytest.mark.asyncio
    async def test_end_to_end_encryption_flow(self):
        """Test complete encryption flow from meter to API."""
        # Set up components
        key_manager = KeyManager(key_storage_path=self.temp_dir)
        encryption_service = EncryptionService(key_manager)
        
        # Generate keys
        meter_key = key_manager.generate_symmetric_key("meter_data_key")
        
        # Simulate meter data
        meter_data = {
            "meter_id": "METER_001",
            "timestamp": datetime.utcnow().isoformat(),
            "readings": {
                "active_energy_import": 1500.75,
                "voltage_l1": 231.2,
                "current_l1": 6.5,
                "power_factor": 0.92
            },
            "status": {
                "tamper_detected": False,
                "signal_strength": 88,
                "battery_level": 92
            }
        }
        
        # Encrypt data (simulating meter)
        encrypted_data = encryption_service.encrypt_meter_data(meter_data, "meter_data_key")
        
        # Create transmission payload
        transmission_payload = {
            "encrypted_data": encrypted_data.model_dump(),
            "meter_signature": "test_signature_from_meter"
        }
        
        # Validate and decrypt (simulating API)
        with patch('app.shared.security.encryption.encryption_service', encryption_service):
            validated_data = await MeterDataValidator.validate_meter_transmission(
                transmission_payload, expected_meter_id="METER_001"
            )
            
        # Verify data integrity
        assert validated_data["meter_id"] == "METER_001"
        assert validated_data["readings"]["active_energy_import"] == 1500.75
        assert validated_data["status"]["battery_level"] == 92
        
        print("✓ End-to-end encryption flow test passed")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])