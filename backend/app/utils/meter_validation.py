"""
Data validation and sanitization functions for meter data.
Implements comprehensive validation rules for consumption data and meter readings.
"""

from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from pydantic import ValidationError
import logging
from enum import Enum

from ..models.meter import MeterReadingData, MeterConsumptionCreate, MeterStatusData
from ..core.logging import get_logger

logger = get_logger("satac.validation.meter")


class ValidationResult(str, Enum):
    """Validation result enumeration."""
    VALID = "valid"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class DataQualityFlags:
    """Data quality flag constants."""
    RANGE_ERROR = "range_error"
    CONSISTENCY_ERROR = "consistency_error"
    TIMESTAMP_ERROR = "timestamp_error"
    MISSING_DATA = "missing_data"
    DUPLICATE_DATA = "duplicate_data"
    COMMUNICATION_ERROR = "communication_error"
    TAMPER_SUSPECTED = "tamper_suspected"
    ESTIMATED_VALUE = "estimated_value"


def validate_meter_reading(
    meter_id: str,
    timestamp: datetime,
    readings: Dict[str, Any],
    previous_reading: Optional[Dict[str, Any]] = None
) -> Tuple[ValidationResult, Dict[str, Any], List[str]]:
    """
    Comprehensive validation of meter reading data.
    
    Args:
        meter_id: Unique meter identifier
        timestamp: Reading timestamp
        readings: Dictionary containing meter readings
        previous_reading: Previous reading for consistency checks
        
    Returns:
        Tuple of (validation_result, validated_data, error_messages)
    """
    errors = []
    warnings = []
    validation_flags = {}
    
    try:
        # Validate using Pydantic model
        reading_data = MeterReadingData(**readings)
        validated_readings = reading_data.dict()
        
    except ValidationError as e:
        errors.extend([f"Pydantic validation: {error['msg']}" for error in e.errors()])
        return ValidationResult.ERROR, {}, errors
    
    # Timestamp validation
    timestamp_result = _validate_timestamp(timestamp)
    if timestamp_result[0] != ValidationResult.VALID:
        if timestamp_result[0] == ValidationResult.ERROR:
            errors.extend(timestamp_result[1])
        else:
            warnings.extend(timestamp_result[1])
        validation_flags[DataQualityFlags.TIMESTAMP_ERROR] = timestamp_result[1]
    
    # Range validation
    range_result = _validate_ranges(validated_readings)
    if range_result[0] != ValidationResult.VALID:
        if range_result[0] == ValidationResult.ERROR:
            errors.extend(range_result[1])
        else:
            warnings.extend(range_result[1])
        validation_flags[DataQualityFlags.RANGE_ERROR] = range_result[1]
    
    # Consistency validation
    consistency_result = _validate_consistency(validated_readings)
    if consistency_result[0] != ValidationResult.VALID:
        warnings.extend(consistency_result[1])
        validation_flags[DataQualityFlags.CONSISTENCY_ERROR] = consistency_result[1]
    
    # Historical consistency validation
    if previous_reading:
        historical_result = _validate_historical_consistency(
            validated_readings, previous_reading, timestamp
        )
        if historical_result[0] != ValidationResult.VALID:
            if historical_result[0] == ValidationResult.CRITICAL:
                errors.extend(historical_result[1])
                validation_flags[DataQualityFlags.TAMPER_SUSPECTED] = historical_result[1]
            else:
                warnings.extend(historical_result[1])
    
    # Calculate data quality score
    quality_score = _calculate_quality_score(validation_flags, len(warnings), len(errors))
    
    # Prepare validated data
    validated_data = {
        **validated_readings,
        'data_quality_score': quality_score,
        'validation_flags': validation_flags if validation_flags else None,
        'is_estimated': False
    }
    
    # Determine overall validation result
    if errors:
        result = ValidationResult.CRITICAL if any("tamper" in str(e).lower() for e in errors) else ValidationResult.ERROR
    elif warnings:
        result = ValidationResult.WARNING
    else:
        result = ValidationResult.VALID
    
    all_messages = errors + warnings
    
    logger.info(
        f"Meter reading validation completed",
        meter_id=meter_id,
        result=result.value,
        quality_score=quality_score,
        errors=len(errors),
        warnings=len(warnings)
    )
    
    return result, validated_data, all_messages


def _validate_timestamp(timestamp: datetime) -> Tuple[ValidationResult, List[str]]:
    """Validate timestamp for reasonableness."""
    errors = []
    warnings = []
    
    now = datetime.utcnow()
    
    # Check if timestamp is too far in the future
    if timestamp > now + timedelta(minutes=5):
        errors.append(f"Timestamp is too far in the future: {timestamp}")
    
    # Check if timestamp is too old
    elif timestamp < now - timedelta(days=7):
        warnings.append(f"Timestamp is older than 7 days: {timestamp}")
    
    # Check if timestamp is too recent (possible clock sync issue)
    elif timestamp > now - timedelta(seconds=30):
        warnings.append(f"Timestamp is very recent, possible clock sync issue: {timestamp}")
    
    if errors:
        return ValidationResult.ERROR, errors
    elif warnings:
        return ValidationResult.WARNING, warnings
    else:
        return ValidationResult.VALID, []


def _validate_ranges(readings: Dict[str, Any]) -> Tuple[ValidationResult, List[str]]:
    """Validate that readings are within acceptable ranges."""
    errors = []
    warnings = []
    
    # Energy readings should be non-negative and reasonable
    energy_fields = ['active_energy_import', 'active_energy_export', 
                    'reactive_energy_import', 'reactive_energy_export']
    
    for field in energy_fields:
        value = readings.get(field)
        if value is not None:
            if value < 0:
                errors.append(f"{field} cannot be negative: {value}")
            elif value > 1000000:  # 1 million kWh seems unreasonable for single reading
                warnings.append(f"{field} seems unusually high: {value} kWh")
    
    # Power readings validation
    power_fields = ['active_power', 'reactive_power', 'apparent_power']
    for field in power_fields:
        value = readings.get(field)
        if value is not None:
            if abs(value) > 1000:  # 1 MW seems high for single meter
                warnings.append(f"{field} seems unusually high: {value} kW")
    
    # Voltage validation
    voltage_fields = ['voltage_l1', 'voltage_l2', 'voltage_l3']
    for field in voltage_fields:
        value = readings.get(field)
        if value is not None:
            if value < 180 or value > 280:  # Assuming 230V ±20%
                warnings.append(f"{field} outside normal range (180-280V): {value}V")
            if value < 100 or value > 400:
                errors.append(f"{field} outside acceptable range (100-400V): {value}V")
    
    # Current validation
    current_fields = ['current_l1', 'current_l2', 'current_l3']
    for field in current_fields:
        value = readings.get(field)
        if value is not None:
            if value < 0:
                errors.append(f"{field} cannot be negative: {value}A")
            elif value > 200:  # Assuming max 200A
                warnings.append(f"{field} seems unusually high: {value}A")
    
    # Frequency validation
    frequency = readings.get('frequency')
    if frequency is not None:
        if frequency < 49 or frequency > 51:  # Assuming 50Hz ±2%
            warnings.append(f"Frequency outside normal range (49-51Hz): {frequency}Hz")
        if frequency < 45 or frequency > 65:
            errors.append(f"Frequency outside acceptable range (45-65Hz): {frequency}Hz")
    
    if errors:
        return ValidationResult.ERROR, errors
    elif warnings:
        return ValidationResult.WARNING, warnings
    else:
        return ValidationResult.VALID, []


def _validate_consistency(readings: Dict[str, Any]) -> Tuple[ValidationResult, List[str]]:
    """Validate internal consistency of readings."""
    warnings = []
    
    # Check power triangle consistency (P² + Q² = S²)
    active_power = readings.get('active_power')
    reactive_power = readings.get('reactive_power')
    apparent_power = readings.get('apparent_power')
    
    if all(v is not None for v in [active_power, reactive_power, apparent_power]):
        calculated_apparent = (active_power**2 + reactive_power**2)**0.5
        if abs(calculated_apparent - apparent_power) > 0.1 * apparent_power:
            warnings.append(
                f"Power triangle inconsistency: P={active_power}, Q={reactive_power}, "
                f"S={apparent_power}, calculated S={calculated_apparent:.2f}"
            )
    
    # Check power factor consistency
    power_factor = readings.get('power_factor')
    if power_factor is not None and active_power is not None and apparent_power is not None:
        if apparent_power > 0:
            calculated_pf = active_power / apparent_power
            if abs(calculated_pf - power_factor) > 0.05:
                warnings.append(
                    f"Power factor inconsistency: reported={power_factor}, "
                    f"calculated={calculated_pf:.3f}"
                )
    
    # Check voltage balance
    voltages = [readings.get(f'voltage_l{i}') for i in range(1, 4)]
    valid_voltages = [v for v in voltages if v is not None]
    
    if len(valid_voltages) >= 2:
        avg_voltage = sum(valid_voltages) / len(valid_voltages)
        for i, voltage in enumerate(valid_voltages, 1):
            deviation = abs(voltage - avg_voltage) / avg_voltage
            if deviation > 0.05:  # 5% deviation
                warnings.append(
                    f"Voltage imbalance detected: L{i}={voltage}V, "
                    f"average={avg_voltage:.1f}V, deviation={deviation:.1%}"
                )
    
    if warnings:
        return ValidationResult.WARNING, warnings
    else:
        return ValidationResult.VALID, []


def _validate_historical_consistency(
    current_readings: Dict[str, Any],
    previous_readings: Dict[str, Any],
    current_timestamp: datetime
) -> Tuple[ValidationResult, List[str]]:
    """Validate consistency with historical data."""
    errors = []
    warnings = []
    
    # Check for energy reading rollbacks (possible tampering)
    energy_fields = ['active_energy_import', 'active_energy_export']
    
    for field in energy_fields:
        current_value = current_readings.get(field)
        previous_value = previous_readings.get(field)
        
        if current_value is not None and previous_value is not None:
            if current_value < previous_value:
                errors.append(
                    f"Energy rollback detected for {field}: "
                    f"current={current_value}, previous={previous_value}"
                )
    
    # Check for unrealistic consumption increases
    active_energy_current = current_readings.get('active_energy_import')
    active_energy_previous = previous_readings.get('active_energy_import')
    
    if active_energy_current is not None and active_energy_previous is not None:
        consumption_diff = active_energy_current - active_energy_previous
        
        # Assuming maximum reasonable consumption rate
        time_diff_hours = 1.0  # Assuming 1-hour interval, adjust as needed
        max_reasonable_consumption = 50 * time_diff_hours  # 50 kW max load
        
        if consumption_diff > max_reasonable_consumption:
            warnings.append(
                f"Unusually high consumption: {consumption_diff:.2f} kWh "
                f"in {time_diff_hours} hours"
            )
        elif consumption_diff < 0:
            errors.append(f"Negative consumption detected: {consumption_diff:.2f} kWh")
    
    if errors:
        return ValidationResult.CRITICAL, errors
    elif warnings:
        return ValidationResult.WARNING, warnings
    else:
        return ValidationResult.VALID, []


def _calculate_quality_score(
    validation_flags: Dict[str, Any],
    warning_count: int,
    error_count: int
) -> float:
    """Calculate data quality score based on validation results."""
    base_score = 1.0
    
    # Deduct points for errors and warnings
    score_deduction = error_count * 0.2 + warning_count * 0.05
    
    # Additional deductions for specific flags
    if DataQualityFlags.TAMPER_SUSPECTED in validation_flags:
        score_deduction += 0.5
    if DataQualityFlags.RANGE_ERROR in validation_flags:
        score_deduction += 0.1
    if DataQualityFlags.CONSISTENCY_ERROR in validation_flags:
        score_deduction += 0.1
    
    final_score = max(0.0, base_score - score_deduction)
    return round(final_score, 3)


def sanitize_meter_data(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitize and clean meter data before validation.
    
    Args:
        raw_data: Raw meter data dictionary
        
    Returns:
        Sanitized data dictionary
    """
    sanitized = {}
    
    # Define expected numeric fields
    numeric_fields = [
        'active_energy_import', 'active_energy_export',
        'reactive_energy_import', 'reactive_energy_export',
        'active_power', 'reactive_power', 'apparent_power',
        'power_factor', 'frequency',
        'voltage_l1', 'voltage_l2', 'voltage_l3',
        'current_l1', 'current_l2', 'current_l3'
    ]
    
    for field, value in raw_data.items():
        if field in numeric_fields:
            # Convert to float and handle None/null values
            if value is None or value == '':
                sanitized[field] = None
            else:
                try:
                    sanitized[field] = float(value)
                except (ValueError, TypeError):
                    logger.warning(f"Could not convert {field}={value} to float")
                    sanitized[field] = None
        else:
            # Keep non-numeric fields as-is
            sanitized[field] = value
    
    return sanitized


def validate_meter_status(
    meter_id: str,
    timestamp: datetime,
    status_data: Dict[str, Any]
) -> Tuple[ValidationResult, Dict[str, Any], List[str]]:
    """
    Validate meter status and diagnostic data.
    
    Args:
        meter_id: Unique meter identifier
        timestamp: Status timestamp
        status_data: Dictionary containing status information
        
    Returns:
        Tuple of (validation_result, validated_data, error_messages)
    """
    errors = []
    warnings = []
    
    try:
        # Validate using Pydantic model
        status_model = MeterStatusData(**status_data)
        validated_data = status_model.dict()
        
    except ValidationError as e:
        errors.extend([f"Status validation: {error['msg']}" for error in e.errors()])
        return ValidationResult.ERROR, {}, errors
    
    # Validate battery level
    battery_level = validated_data.get('battery_level')
    if battery_level is not None:
        if battery_level < 20:
            warnings.append(f"Low battery level: {battery_level}%")
        elif battery_level < 10:
            errors.append(f"Critical battery level: {battery_level}%")
    
    # Validate signal strength
    signal_strength = validated_data.get('signal_strength')
    if signal_strength is not None:
        if signal_strength < -100:  # Very weak signal
            warnings.append(f"Weak signal strength: {signal_strength} dBm")
        elif signal_strength < -120:  # Critical signal
            errors.append(f"Critical signal strength: {signal_strength} dBm")
    
    # Validate temperature
    temperature = validated_data.get('internal_temperature')
    if temperature is not None:
        if temperature > 70:  # High temperature
            warnings.append(f"High internal temperature: {temperature}°C")
        elif temperature > 85:  # Critical temperature
            errors.append(f"Critical internal temperature: {temperature}°C")
        elif temperature < -20:  # Too cold
            warnings.append(f"Very low internal temperature: {temperature}°C")
    
    # Check for tamper detection
    if validated_data.get('tamper_detected'):
        errors.append("Tamper detection alert")
    
    # Determine validation result
    if errors:
        result = ValidationResult.CRITICAL if validated_data.get('tamper_detected') else ValidationResult.ERROR
    elif warnings:
        result = ValidationResult.WARNING
    else:
        result = ValidationResult.VALID
    
    all_messages = errors + warnings
    
    logger.info(
        f"Meter status validation completed",
        meter_id=meter_id,
        result=result.value,
        tamper_detected=validated_data.get('tamper_detected', False),
        errors=len(errors),
        warnings=len(warnings)
    )
    
    return result, validated_data, all_messages