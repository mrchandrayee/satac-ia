"""
Unit tests for meter data validation functions.
Tests data validation, sanitization, and quality scoring.
"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, Any

from app.utils.meter_validation import (
    validate_meter_reading,
    sanitize_meter_data,
    validate_meter_status,
    ValidationResult,
    DataQualityFlags,
    _validate_timestamp,
    _validate_ranges,
    _validate_consistency,
    _validate_historical_consistency,
    _calculate_quality_score
)
from app.models.meter import MeterReadingData, MeterStatusData


class TestMeterReadingValidation:
    """Test meter reading validation functions."""
    
    def test_valid_meter_reading(self):
        """Test validation of valid meter reading."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        readings = {
            "active_energy_import": 1234.5,
            "active_energy_export": 0.0,
            "active_power": 5.2,
            "voltage_l1": 230.0,
            "current_l1": 22.6,
            "frequency": 50.0,
            "power_factor": 0.95
        }
        
        result, validated_data, messages = validate_meter_reading(
            meter_id, timestamp, readings
        )
        
        assert result == ValidationResult.VALID
        assert len(messages) == 0
        assert validated_data["data_quality_score"] == 1.0
        assert validated_data["active_energy_import"] == 1234.5
    
    def test_invalid_meter_reading_negative_energy(self):
        """Test validation with negative energy reading."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        readings = {
            "active_energy_import": -100.0,  # Invalid negative value
            "voltage_l1": 230.0,
            "current_l1": 22.6
        }
        
        result, validated_data, messages = validate_meter_reading(
            meter_id, timestamp, readings
        )
        
        assert result == ValidationResult.ERROR
        assert len(messages) > 0
        assert any("cannot be negative" in msg for msg in messages)
    
    def test_meter_reading_with_warnings(self):
        """Test validation with warning conditions."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        readings = {
            "active_energy_import": 1234.5,
            "voltage_l1": 190.0,  # Low voltage - warning
            "current_l1": 150.0,  # High current - warning
            "frequency": 48.5     # Low frequency - warning
        }
        
        result, validated_data, messages = validate_meter_reading(
            meter_id, timestamp, readings
        )
        
        assert result == ValidationResult.WARNING
        assert len(messages) > 0
        assert validated_data["data_quality_score"] < 1.0
        assert DataQualityFlags.RANGE_ERROR in validated_data.get("validation_flags", {})
    
    def test_historical_consistency_rollback(self):
        """Test detection of energy rollback (tampering)."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        current_readings = {
            "active_energy_import": 1000.0,  # Lower than previous
            "voltage_l1": 230.0
        }
        previous_readings = {
            "active_energy_import": 1200.0,  # Higher than current
            "voltage_l1": 230.0
        }
        
        result, validated_data, messages = validate_meter_reading(
            meter_id, timestamp, current_readings, previous_readings
        )
        
        assert result == ValidationResult.CRITICAL
        assert any("rollback" in msg.lower() for msg in messages)
        assert DataQualityFlags.TAMPER_SUSPECTED in validated_data.get("validation_flags", {})
    
    def test_power_triangle_consistency(self):
        """Test power triangle consistency validation."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        readings = {
            "active_power": 10.0,
            "reactive_power": 5.0,
            "apparent_power": 20.0,  # Should be ~11.18, not 20
            "voltage_l1": 230.0
        }
        
        result, validated_data, messages = validate_meter_reading(
            meter_id, timestamp, readings
        )
        
        assert result == ValidationResult.WARNING
        assert any("power triangle" in msg.lower() for msg in messages)
        assert DataQualityFlags.CONSISTENCY_ERROR in validated_data.get("validation_flags", {})


class TestTimestampValidation:
    """Test timestamp validation functions."""
    
    def test_valid_timestamp(self):
        """Test validation of valid timestamp."""
        timestamp = datetime.utcnow() - timedelta(minutes=5)
        result, messages = _validate_timestamp(timestamp)
        
        assert result == ValidationResult.VALID
        assert len(messages) == 0
    
    def test_future_timestamp(self):
        """Test validation of future timestamp."""
        timestamp = datetime.utcnow() + timedelta(minutes=10)
        result, messages = _validate_timestamp(timestamp)
        
        assert result == ValidationResult.ERROR
        assert any("future" in msg.lower() for msg in messages)
    
    def test_old_timestamp(self):
        """Test validation of old timestamp."""
        timestamp = datetime.utcnow() - timedelta(days=10)
        result, messages = _validate_timestamp(timestamp)
        
        assert result == ValidationResult.WARNING
        assert any("older than" in msg.lower() for msg in messages)


class TestRangeValidation:
    """Test range validation functions."""
    
    def test_valid_ranges(self):
        """Test validation of values within valid ranges."""
        readings = {
            "active_energy_import": 1234.5,
            "voltage_l1": 230.0,
            "current_l1": 50.0,
            "frequency": 50.0,
            "power_factor": 0.95
        }
        
        result, messages = _validate_ranges(readings)
        
        assert result == ValidationResult.VALID
        assert len(messages) == 0
    
    def test_voltage_out_of_range(self):
        """Test validation of voltage outside acceptable range."""
        readings = {
            "voltage_l1": 450.0,  # Too high
            "voltage_l2": 50.0    # Too low
        }
        
        result, messages = _validate_ranges(readings)
        
        assert result == ValidationResult.ERROR
        assert len(messages) >= 2
        assert any("450" in msg for msg in messages)
        assert any("50" in msg for msg in messages)
    
    def test_frequency_warning_range(self):
        """Test frequency in warning range."""
        readings = {
            "frequency": 48.5  # Outside normal range but within acceptable
        }
        
        result, messages = _validate_ranges(readings)
        
        assert result == ValidationResult.WARNING
        assert any("frequency" in msg.lower() for msg in messages)


class TestConsistencyValidation:
    """Test consistency validation functions."""
    
    def test_power_factor_consistency(self):
        """Test power factor consistency with power readings."""
        readings = {
            "active_power": 10.0,
            "apparent_power": 10.0,
            "power_factor": 0.5  # Should be 1.0 (10/10)
        }
        
        result, messages = _validate_consistency(readings)
        
        assert result == ValidationResult.WARNING
        assert any("power factor" in msg.lower() for msg in messages)
    
    def test_voltage_imbalance(self):
        """Test voltage imbalance detection."""
        readings = {
            "voltage_l1": 230.0,
            "voltage_l2": 220.0,
            "voltage_l3": 200.0  # Significant imbalance
        }
        
        result, messages = _validate_consistency(readings)
        
        assert result == ValidationResult.WARNING
        assert any("imbalance" in msg.lower() for msg in messages)


class TestHistoricalConsistency:
    """Test historical consistency validation."""
    
    def test_normal_consumption_increase(self):
        """Test normal consumption increase."""
        current_readings = {"active_energy_import": 1250.0}
        previous_readings = {"active_energy_import": 1200.0}
        timestamp = datetime.utcnow()
        
        result, messages = _validate_historical_consistency(
            current_readings, previous_readings, timestamp
        )
        
        assert result == ValidationResult.VALID
        assert len(messages) == 0
    
    def test_excessive_consumption_increase(self):
        """Test excessive consumption increase."""
        current_readings = {"active_energy_import": 1300.0}  # 100 kWh increase
        previous_readings = {"active_energy_import": 1200.0}
        timestamp = datetime.utcnow()
        
        result, messages = _validate_historical_consistency(
            current_readings, previous_readings, timestamp
        )
        
        assert result == ValidationResult.WARNING
        assert any("unusually high" in msg.lower() for msg in messages)
    
    def test_energy_rollback_detection(self):
        """Test energy rollback detection."""
        current_readings = {"active_energy_import": 1100.0}  # Decreased
        previous_readings = {"active_energy_import": 1200.0}
        timestamp = datetime.utcnow()
        
        result, messages = _validate_historical_consistency(
            current_readings, previous_readings, timestamp
        )
        
        assert result == ValidationResult.CRITICAL
        assert any("rollback" in msg.lower() for msg in messages)


class TestQualityScoreCalculation:
    """Test data quality score calculation."""
    
    def test_perfect_quality_score(self):
        """Test calculation of perfect quality score."""
        validation_flags = {}
        warning_count = 0
        error_count = 0
        
        score = _calculate_quality_score(validation_flags, warning_count, error_count)
        
        assert score == 1.0
    
    def test_quality_score_with_warnings(self):
        """Test quality score with warnings."""
        validation_flags = {DataQualityFlags.RANGE_ERROR: ["voltage warning"]}
        warning_count = 2
        error_count = 0
        
        score = _calculate_quality_score(validation_flags, warning_count, error_count)
        
        assert score < 1.0
        assert score >= 0.7  # Should still be reasonably high
    
    def test_quality_score_with_errors(self):
        """Test quality score with errors."""
        validation_flags = {DataQualityFlags.TAMPER_SUSPECTED: ["rollback detected"]}
        warning_count = 0
        error_count = 1
        
        score = _calculate_quality_score(validation_flags, warning_count, error_count)
        
        assert score <= 0.3  # Should be low due to tamper suspicion
    
    def test_minimum_quality_score(self):
        """Test minimum quality score boundary."""
        validation_flags = {
            DataQualityFlags.TAMPER_SUSPECTED: ["multiple issues"],
            DataQualityFlags.RANGE_ERROR: ["range issues"],
            DataQualityFlags.CONSISTENCY_ERROR: ["consistency issues"]
        }
        warning_count = 10
        error_count = 5
        
        score = _calculate_quality_score(validation_flags, warning_count, error_count)
        
        assert score >= 0.0  # Should not go below 0


class TestDataSanitization:
    """Test data sanitization functions."""
    
    def test_sanitize_valid_data(self):
        """Test sanitization of valid data."""
        raw_data = {
            "active_energy_import": "1234.5",
            "voltage_l1": 230.0,
            "current_l1": "22.6",
            "non_numeric_field": "some_value"
        }
        
        sanitized = sanitize_meter_data(raw_data)
        
        assert sanitized["active_energy_import"] == 1234.5
        assert sanitized["voltage_l1"] == 230.0
        assert sanitized["current_l1"] == 22.6
        assert sanitized["non_numeric_field"] == "some_value"
    
    def test_sanitize_invalid_numeric_data(self):
        """Test sanitization of invalid numeric data."""
        raw_data = {
            "active_energy_import": "invalid",
            "voltage_l1": None,
            "current_l1": "",
            "frequency": "not_a_number"
        }
        
        sanitized = sanitize_meter_data(raw_data)
        
        assert sanitized["active_energy_import"] is None
        assert sanitized["voltage_l1"] is None
        assert sanitized["current_l1"] is None
        assert sanitized["frequency"] is None


class TestMeterStatusValidation:
    """Test meter status validation functions."""
    
    def test_valid_meter_status(self):
        """Test validation of valid meter status."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "tamper_detected": False,
            "battery_level": 85.0,
            "signal_strength": -70.0,
            "internal_temperature": 25.0,
            "communication_errors": 0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.VALID
        assert len(messages) == 0
        assert validated_data["battery_level"] == 85.0
    
    def test_low_battery_warning(self):
        """Test low battery warning."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "battery_level": 15.0,  # Low battery
            "signal_strength": -70.0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.WARNING
        assert any("low battery" in msg.lower() for msg in messages)
    
    def test_critical_battery_error(self):
        """Test critical battery level error."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "battery_level": 5.0,  # Critical battery
            "signal_strength": -70.0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.ERROR
        assert any("critical battery" in msg.lower() for msg in messages)
    
    def test_tamper_detection_critical(self):
        """Test tamper detection as critical error."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "tamper_detected": True,
            "tamper_type": "magnetic_interference",
            "battery_level": 85.0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.CRITICAL
        assert any("tamper" in msg.lower() for msg in messages)
    
    def test_weak_signal_warning(self):
        """Test weak signal strength warning."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "signal_strength": -110.0,  # Weak signal
            "battery_level": 85.0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.WARNING
        assert any("weak signal" in msg.lower() for msg in messages)
    
    def test_high_temperature_warning(self):
        """Test high temperature warning."""
        meter_id = "MTR-001"
        timestamp = datetime.utcnow()
        status_data = {
            "internal_temperature": 75.0,  # High temperature
            "battery_level": 85.0
        }
        
        result, validated_data, messages = validate_meter_status(
            meter_id, timestamp, status_data
        )
        
        assert result == ValidationResult.WARNING
        assert any("high internal temperature" in msg.lower() for msg in messages)


class TestPydanticModelValidation:
    """Test Pydantic model validation."""
    
    def test_valid_meter_reading_data(self):
        """Test valid MeterReadingData model."""
        data = {
            "active_energy_import": 1234.5,
            "active_energy_export": 0.0,
            "voltage_l1": 230.0,
            "current_l1": 22.6,
            "frequency": 50.0,
            "power_factor": 0.95
        }
        
        reading = MeterReadingData(**data)
        
        assert reading.active_energy_import == 1234.5
        assert reading.power_factor == 0.95
        assert reading.frequency == 50.0
    
    def test_invalid_power_factor_range(self):
        """Test invalid power factor range."""
        data = {
            "active_energy_import": 1234.5,
            "power_factor": 1.5  # Invalid: > 1.0
        }
        
        with pytest.raises(ValueError, match="Power factor must be between -1 and 1"):
            MeterReadingData(**data)
    
    def test_invalid_frequency_range(self):
        """Test invalid frequency range."""
        data = {
            "active_energy_import": 1234.5,
            "frequency": 70.0  # Invalid: > 65 Hz
        }
        
        with pytest.raises(ValueError, match="Frequency must be between 45 and 65 Hz"):
            MeterReadingData(**data)
    
    def test_negative_energy_validation(self):
        """Test negative energy validation."""
        data = {
            "active_energy_import": -100.0  # Invalid: negative
        }
        
        with pytest.raises(ValueError):
            MeterReadingData(**data)
    
    def test_valid_meter_status_data(self):
        """Test valid MeterStatusData model."""
        data = {
            "tamper_detected": False,
            "battery_level": 85.0,
            "signal_strength": -70.0,
            "internal_temperature": 25.0,
            "communication_errors": 0,
            "diagnostic_flags": {"flag1": "value1"},
            "error_codes": ["E001", "E002"]
        }
        
        status = MeterStatusData(**data)
        
        assert status.battery_level == 85.0
        assert status.tamper_detected is False
        assert len(status.error_codes) == 2
    
    def test_invalid_battery_level_range(self):
        """Test invalid battery level range."""
        data = {
            "battery_level": 150.0  # Invalid: > 100%
        }
        
        with pytest.raises(ValueError):
            MeterStatusData(**data)


if __name__ == "__main__":
    pytest.main([__file__])