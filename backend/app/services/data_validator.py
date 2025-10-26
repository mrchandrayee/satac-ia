"""
Data validation service for meter readings.
Implements quality checks and anomaly detection for incoming data.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.logging import get_logger
from app.models.meter import MeterReadingData, MeterConsumption, Meter
from app.db.postgres import get_db

logger = get_logger("edg.services.data_validator")


@dataclass
class ValidationResult:
    """Result of data validation process."""
    is_valid: bool
    quality_score: float
    errors: List[str]
    warnings: List[str]
    flags: Dict[str, Any]
    
    def dict(self) -> Dict[str, Any]:
        return {
            'is_valid': self.is_valid,
            'quality_score': self.quality_score,
            'errors': self.errors,
            'warnings': self.warnings,
            'flags': self.flags
        }


class DataValidator:
    """
    Validates meter reading data for quality and consistency.
    Implements various validation rules and anomaly detection.
    """
    
    def __init__(self):
        self.validation_rules = {
            'voltage_range': {'min': 180, 'max': 280},  # Volts
            'current_range': {'min': 0, 'max': 200},    # Amperes
            'frequency_range': {'min': 48, 'max': 52},  # Hz
            'power_factor_range': {'min': -1, 'max': 1},
            'max_power_change': 0.5,  # 50% change threshold
            'max_energy_jump': 1000,  # kWh jump threshold
        }
    
    async def validate_meter_reading(
        self, 
        meter_id: str, 
        reading_data: MeterReadingData, 
        timestamp: datetime
    ) -> ValidationResult:
        """
        Comprehensive validation of meter reading data.
        
        Args:
            meter_id: Meter identifier
            reading_data: Meter reading data to validate
            timestamp: Reading timestamp
            
        Returns:
            ValidationResult with validation outcome
        """
        errors = []
        warnings = []
        flags = {}
        quality_score = 1.0
        
        try:
            # Basic range validations
            range_result = self._validate_ranges(reading_data)
            errors.extend(range_result['errors'])
            warnings.extend(range_result['warnings'])
            quality_score *= range_result['quality_factor']
            
            # Physical consistency checks
            consistency_result = self._validate_physical_consistency(reading_data)
            errors.extend(consistency_result['errors'])
            warnings.extend(consistency_result['warnings'])
            quality_score *= consistency_result['quality_factor']
            
            # Historical comparison (requires database access)
            historical_result = await self._validate_historical_consistency(
                meter_id, reading_data, timestamp
            )
            errors.extend(historical_result['errors'])
            warnings.extend(historical_result['warnings'])
            quality_score *= historical_result['quality_factor']
            flags.update(historical_result['flags'])
            
            # Timestamp validation
            timestamp_result = self._validate_timestamp(timestamp)
            errors.extend(timestamp_result['errors'])
            warnings.extend(timestamp_result['warnings'])
            
            # Calculate final quality score
            quality_score = max(0.0, min(1.0, quality_score))
            
            # Determine if data is valid (no critical errors)
            is_valid = len(errors) == 0
            
            if not is_valid:
                logger.warning(f"Validation failed for meter {meter_id}: {errors}")
            elif warnings:
                logger.info(f"Validation warnings for meter {meter_id}: {warnings}")
            
            return ValidationResult(
                is_valid=is_valid,
                quality_score=quality_score,
                errors=errors,
                warnings=warnings,
                flags=flags
            )
            
        except Exception as e:
            logger.error(f"Validation error for meter {meter_id}: {str(e)}")
            return ValidationResult(
                is_valid=False,
                quality_score=0.0,
                errors=[f"Validation system error: {str(e)}"],
                warnings=[],
                flags={'system_error': True}
            )
    
    def _validate_ranges(self, reading_data: MeterReadingData) -> Dict[str, Any]:
        """Validate that all readings are within expected ranges."""
        errors = []
        warnings = []
        quality_factor = 1.0
        
        # Voltage validation
        voltages = [reading_data.voltage_l1, reading_data.voltage_l2, reading_data.voltage_l3]
        for i, voltage in enumerate(voltages, 1):
            if voltage is not None:
                if voltage < self.validation_rules['voltage_range']['min']:
                    errors.append(f"Voltage L{i} too low: {voltage}V")
                    quality_factor *= 0.7
                elif voltage > self.validation_rules['voltage_range']['max']:
                    errors.append(f"Voltage L{i} too high: {voltage}V")
                    quality_factor *= 0.7
                elif voltage < 200 or voltage > 250:
                    warnings.append(f"Voltage L{i} outside normal range: {voltage}V")
                    quality_factor *= 0.95
        
        # Current validation
        currents = [reading_data.current_l1, reading_data.current_l2, reading_data.current_l3]
        for i, current in enumerate(currents, 1):
            if current is not None:
                if current < 0:
                    errors.append(f"Current L{i} cannot be negative: {current}A")
                    quality_factor *= 0.8
                elif current > self.validation_rules['current_range']['max']:
                    warnings.append(f"Current L{i} very high: {current}A")
                    quality_factor *= 0.9
        
        # Frequency validation
        if reading_data.frequency is not None:
            freq_range = self.validation_rules['frequency_range']
            if reading_data.frequency < freq_range['min'] or reading_data.frequency > freq_range['max']:
                errors.append(f"Frequency out of range: {reading_data.frequency}Hz")
                quality_factor *= 0.6
        
        # Power factor validation
        if reading_data.power_factor is not None:
            pf_range = self.validation_rules['power_factor_range']
            if reading_data.power_factor < pf_range['min'] or reading_data.power_factor > pf_range['max']:
                errors.append(f"Power factor out of range: {reading_data.power_factor}")
                quality_factor *= 0.8
        
        # Energy validation (must be positive and increasing)
        if reading_data.active_energy_import < 0:
            errors.append("Active energy import cannot be negative")
            quality_factor *= 0.5
        
        return {
            'errors': errors,
            'warnings': warnings,
            'quality_factor': quality_factor
        }
    
    def _validate_physical_consistency(self, reading_data: MeterReadingData) -> Dict[str, Any]:
        """Validate physical consistency between different measurements."""
        errors = []
        warnings = []
        quality_factor = 1.0
        
        # Check power calculations if all values are present
        if all([reading_data.active_power, reading_data.reactive_power, reading_data.apparent_power]):
            calculated_apparent = (reading_data.active_power**2 + reading_data.reactive_power**2)**0.5
            if abs(calculated_apparent - reading_data.apparent_power) > 0.1:
                warnings.append("Power triangle inconsistency detected")
                quality_factor *= 0.9
        
        # Check power factor consistency
        if all([reading_data.active_power, reading_data.apparent_power, reading_data.power_factor]):
            if reading_data.apparent_power > 0:
                calculated_pf = reading_data.active_power / reading_data.apparent_power
                if abs(calculated_pf - reading_data.power_factor) > 0.05:
                    warnings.append("Power factor calculation inconsistency")
                    quality_factor *= 0.95
        
        # Check voltage balance (three-phase)
        voltages = [v for v in [reading_data.voltage_l1, reading_data.voltage_l2, reading_data.voltage_l3] if v is not None]
        if len(voltages) >= 2:
            avg_voltage = sum(voltages) / len(voltages)
            max_deviation = max(abs(v - avg_voltage) for v in voltages)
            if max_deviation > avg_voltage * 0.1:  # 10% unbalance threshold
                warnings.append(f"Voltage unbalance detected: {max_deviation:.1f}V deviation")
                quality_factor *= 0.9
        
        # Check current balance
        currents = [c for c in [reading_data.current_l1, reading_data.current_l2, reading_data.current_l3] if c is not None]
        if len(currents) >= 2:
            avg_current = sum(currents) / len(currents)
            if avg_current > 0:
                max_deviation = max(abs(c - avg_current) for c in currents)
                if max_deviation > avg_current * 0.2:  # 20% unbalance threshold
                    warnings.append(f"Current unbalance detected: {max_deviation:.1f}A deviation")
                    quality_factor *= 0.95
        
        return {
            'errors': errors,
            'warnings': warnings,
            'quality_factor': quality_factor
        }
    
    async def _validate_historical_consistency(
        self, 
        meter_id: str, 
        reading_data: MeterReadingData, 
        timestamp: datetime
    ) -> Dict[str, Any]:
        """Validate consistency with historical data."""
        errors = []
        warnings = []
        flags = {}
        quality_factor = 1.0
        
        try:
            # Get database session
            db = next(get_db())
            
            # Get recent readings for comparison
            recent_readings = db.query(MeterConsumption).filter(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= timestamp - timedelta(hours=24),
                MeterConsumption.timestamp < timestamp
            ).order_by(MeterConsumption.timestamp.desc()).limit(10).all()
            
            if recent_readings:
                latest_reading = recent_readings[0]
                
                # Check energy progression (should be increasing)
                if reading_data.active_energy_import < latest_reading.active_energy_import:
                    errors.append("Energy reading decreased (possible meter reset or tampering)")
                    flags['energy_regression'] = True
                    quality_factor *= 0.3
                
                # Check for unrealistic energy jumps
                energy_diff = reading_data.active_energy_import - latest_reading.active_energy_import
                time_diff_hours = (timestamp - latest_reading.timestamp).total_seconds() / 3600
                
                if time_diff_hours > 0:
                    avg_power = energy_diff / time_diff_hours
                    if avg_power > 100:  # More than 100kW average
                        warnings.append(f"High average power consumption: {avg_power:.1f}kW")
                        flags['high_consumption'] = True
                        quality_factor *= 0.8
                    elif energy_diff > self.validation_rules['max_energy_jump']:
                        errors.append(f"Unrealistic energy jump: {energy_diff:.1f}kWh")
                        flags['energy_jump'] = True
                        quality_factor *= 0.4
                
                # Check power consistency
                if reading_data.active_power and latest_reading.active_power:
                    power_change = abs(reading_data.active_power - latest_reading.active_power)
                    if latest_reading.active_power > 0:
                        power_change_ratio = power_change / latest_reading.active_power
                        if power_change_ratio > self.validation_rules['max_power_change']:
                            warnings.append(f"Large power change: {power_change_ratio:.1%}")
                            flags['power_spike'] = True
                            quality_factor *= 0.9
                
                # Check voltage stability
                if reading_data.voltage_l1 and latest_reading.voltage_l1:
                    voltage_change = abs(reading_data.voltage_l1 - latest_reading.voltage_l1)
                    if voltage_change > 20:  # More than 20V change
                        warnings.append(f"Large voltage change: {voltage_change:.1f}V")
                        flags['voltage_instability'] = True
                        quality_factor *= 0.95
            
            # Check for duplicate timestamps
            duplicate_check = db.query(MeterConsumption).filter(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp == timestamp
            ).first()
            
            if duplicate_check:
                errors.append("Duplicate timestamp detected")
                flags['duplicate_timestamp'] = True
                quality_factor *= 0.1
            
            db.close()
            
        except Exception as e:
            logger.error(f"Historical validation error for meter {meter_id}: {str(e)}")
            warnings.append("Could not perform historical validation")
            quality_factor *= 0.9
        
        return {
            'errors': errors,
            'warnings': warnings,
            'flags': flags,
            'quality_factor': quality_factor
        }
    
    def _validate_timestamp(self, timestamp: datetime) -> Dict[str, Any]:
        """Validate timestamp reasonableness."""
        errors = []
        warnings = []
        
        current_time = datetime.utcnow()
        
        # Check if timestamp is too far in the future
        if timestamp > current_time + timedelta(minutes=5):
            errors.append("Timestamp is in the future")
        
        # Check if timestamp is too old
        if timestamp < current_time - timedelta(days=7):
            warnings.append("Timestamp is more than 7 days old")
        
        # Check if timestamp is reasonable (not before year 2020)
        if timestamp.year < 2020:
            errors.append("Timestamp is unreasonably old")
        
        return {
            'errors': errors,
            'warnings': warnings
        }