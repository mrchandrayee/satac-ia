"""
Reading validation and quality assurance service.
Implements comprehensive validation rules for meter readings.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
import statistics
import math

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption, MeterStatus
from ...services.data_validator import ValidationResult


logger = logging.getLogger(__name__)


class ValidationSeverity(str, Enum):
    """Validation issue severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ValidationRule(str, Enum):
    """Validation rule types."""
    RANGE_CHECK = "range_check"
    CONSISTENCY_CHECK = "consistency_check"
    TREND_ANALYSIS = "trend_analysis"
    PHYSICS_VALIDATION = "physics_validation"
    TEMPORAL_VALIDATION = "temporal_validation"
    QUALITY_ASSESSMENT = "quality_assessment"


@dataclass
class ValidationIssue:
    """Represents a validation issue found in meter reading."""
    rule: ValidationRule
    severity: ValidationSeverity
    message: str
    field: str
    expected_value: Optional[Any] = None
    actual_value: Optional[Any] = None
    confidence: float = 1.0


@dataclass
class ReadingValidationResult:
    """Result of reading validation process."""
    meter_id: str
    timestamp: datetime
    is_valid: bool
    quality_score: float
    issues: List[ValidationIssue]
    corrected_values: Dict[str, Any]
    validation_flags: Dict[str, Any]
    
    @property
    def has_critical_issues(self) -> bool:
        """Check if validation has critical issues."""
        return any(issue.severity == ValidationSeverity.CRITICAL for issue in self.issues)
    
    @property
    def has_errors(self) -> bool:
        """Check if validation has errors."""
        return any(issue.severity == ValidationSeverity.ERROR for issue in self.issues)


class ReadingValidator:
    """
    Advanced reading validator with comprehensive quality assurance.
    Implements multiple validation rules and quality scoring.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.validation_rules = {
            ValidationRule.RANGE_CHECK: self._validate_ranges,
            ValidationRule.CONSISTENCY_CHECK: self._validate_consistency,
            ValidationRule.TREND_ANALYSIS: self._validate_trends,
            ValidationRule.PHYSICS_VALIDATION: self._validate_physics,
            ValidationRule.TEMPORAL_VALIDATION: self._validate_temporal,
            ValidationRule.QUALITY_ASSESSMENT: self._assess_quality
        }
        
        # Validation thresholds
        self.voltage_range = (180, 280)  # Volts
        self.current_range = (0, 200)   # Amperes
        self.frequency_range = (48, 52)  # Hz
        self.power_factor_range = (-1, 1)
        self.max_power_change_rate = 0.5  # 50% change per hour
        self.min_quality_score = 0.7
    
    async def validate_reading(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: Optional[datetime] = None
    ) -> ReadingValidationResult:
        """
        Validate a meter reading comprehensively.
        
        Args:
            meter_id: Meter identifier
            reading_data: Raw reading data
            timestamp: Reading timestamp (optional)
            
        Returns:
            Validation result with quality score and issues
        """
        try:
            if not timestamp:
                timestamp = datetime.utcnow()
            
            # Initialize validation result
            result = ReadingValidationResult(
                meter_id=meter_id,
                timestamp=timestamp,
                is_valid=True,
                quality_score=1.0,
                issues=[],
                corrected_values={},
                validation_flags={}
            )
            
            # Get meter information
            meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
            if not meter:
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.QUALITY_ASSESSMENT,
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Meter {meter_id} not found in database",
                    field="meter_id"
                ))
                result.is_valid = False
                result.quality_score = 0.0
                return result
            
            # Run all validation rules
            for rule, validator_func in self.validation_rules.items():
                try:
                    await validator_func(meter, reading_data, result)
                except Exception as e:
                    logger.warning(f"Validation rule {rule} failed: {str(e)}")
                    result.issues.append(ValidationIssue(
                        rule=rule,
                        severity=ValidationSeverity.WARNING,
                        message=f"Validation rule failed: {str(e)}",
                        field="validation_system"
                    ))
            
            # Calculate final quality score
            result.quality_score = self._calculate_quality_score(result.issues)
            
            # Determine if reading is valid
            result.is_valid = (
                not result.has_critical_issues and
                result.quality_score >= self.min_quality_score
            )
            
            # Set validation flags
            result.validation_flags = {
                "has_warnings": any(i.severity == ValidationSeverity.WARNING for i in result.issues),
                "has_errors": result.has_errors,
                "has_critical_issues": result.has_critical_issues,
                "quality_score": result.quality_score,
                "total_issues": len(result.issues)
            }
            
            logger.debug(
                f"Validation completed for meter {meter_id}: "
                f"valid={result.is_valid}, quality={result.quality_score:.3f}, "
                f"issues={len(result.issues)}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error validating reading for meter {meter_id}: {str(e)}")
            return ReadingValidationResult(
                meter_id=meter_id,
                timestamp=timestamp or datetime.utcnow(),
                is_valid=False,
                quality_score=0.0,
                issues=[ValidationIssue(
                    rule=ValidationRule.QUALITY_ASSESSMENT,
                    severity=ValidationSeverity.CRITICAL,
                    message=f"Validation system error: {str(e)}",
                    field="validation_system"
                )],
                corrected_values={},
                validation_flags={"system_error": True}
            )
    
    async def _validate_ranges(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Validate that all readings are within acceptable ranges."""
        
        # Voltage validation
        for phase in ['l1', 'l2', 'l3']:
            voltage_key = f'voltage_{phase}'
            if voltage_key in reading_data and reading_data[voltage_key] is not None:
                voltage = reading_data[voltage_key]
                if not (self.voltage_range[0] <= voltage <= self.voltage_range[1]):
                    severity = ValidationSeverity.CRITICAL if voltage < 150 or voltage > 300 else ValidationSeverity.ERROR
                    result.issues.append(ValidationIssue(
                        rule=ValidationRule.RANGE_CHECK,
                        severity=severity,
                        message=f"Voltage {phase.upper()} out of range: {voltage}V",
                        field=voltage_key,
                        expected_value=f"{self.voltage_range[0]}-{self.voltage_range[1]}V",
                        actual_value=voltage
                    ))
        
        # Current validation
        for phase in ['l1', 'l2', 'l3']:
            current_key = f'current_{phase}'
            if current_key in reading_data and reading_data[current_key] is not None:
                current = reading_data[current_key]
                if not (self.current_range[0] <= current <= self.current_range[1]):
                    severity = ValidationSeverity.ERROR if current > meter.max_current else ValidationSeverity.WARNING
                    result.issues.append(ValidationIssue(
                        rule=ValidationRule.RANGE_CHECK,
                        severity=severity,
                        message=f"Current {phase.upper()} out of range: {current}A",
                        field=current_key,
                        expected_value=f"{self.current_range[0]}-{self.current_range[1]}A",
                        actual_value=current
                    ))
        
        # Frequency validation
        if 'frequency' in reading_data and reading_data['frequency'] is not None:
            frequency = reading_data['frequency']
            if not (self.frequency_range[0] <= frequency <= self.frequency_range[1]):
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.RANGE_CHECK,
                    severity=ValidationSeverity.ERROR,
                    message=f"Frequency out of range: {frequency}Hz",
                    field="frequency",
                    expected_value=f"{self.frequency_range[0]}-{self.frequency_range[1]}Hz",
                    actual_value=frequency
                ))
        
        # Power factor validation
        if 'power_factor' in reading_data and reading_data['power_factor'] is not None:
            pf = reading_data['power_factor']
            if not (self.power_factor_range[0] <= pf <= self.power_factor_range[1]):
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.RANGE_CHECK,
                    severity=ValidationSeverity.ERROR,
                    message=f"Power factor out of range: {pf}",
                    field="power_factor",
                    expected_value=f"{self.power_factor_range[0]}-{self.power_factor_range[1]}",
                    actual_value=pf
                ))
        
        # Energy validation (should be non-negative and increasing)
        for energy_type in ['active_energy_import', 'active_energy_export', 
                           'reactive_energy_import', 'reactive_energy_export']:
            if energy_type in reading_data and reading_data[energy_type] is not None:
                energy = reading_data[energy_type]
                if energy < 0:
                    result.issues.append(ValidationIssue(
                        rule=ValidationRule.RANGE_CHECK,
                        severity=ValidationSeverity.ERROR,
                        message=f"Negative energy value: {energy_type}={energy}",
                        field=energy_type,
                        expected_value="≥ 0",
                        actual_value=energy
                    ))
    
    async def _validate_consistency(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Validate internal consistency of readings."""
        
        # Power triangle validation (P² + Q² = S²)
        active_power = reading_data.get('active_power')
        reactive_power = reading_data.get('reactive_power')
        apparent_power = reading_data.get('apparent_power')
        
        if all(p is not None for p in [active_power, reactive_power, apparent_power]):
            calculated_apparent = math.sqrt(active_power**2 + reactive_power**2)
            tolerance = 0.05  # 5% tolerance
            
            if abs(apparent_power - calculated_apparent) > (calculated_apparent * tolerance):
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.CONSISTENCY_CHECK,
                    severity=ValidationSeverity.WARNING,
                    message=f"Power triangle inconsistency: S={apparent_power}, calculated={calculated_apparent:.2f}",
                    field="apparent_power",
                    expected_value=f"~{calculated_apparent:.2f}",
                    actual_value=apparent_power
                ))
        
        # Power factor consistency
        power_factor = reading_data.get('power_factor')
        if all(p is not None for p in [active_power, apparent_power, power_factor]) and apparent_power > 0:
            calculated_pf = active_power / apparent_power
            tolerance = 0.02  # 2% tolerance
            
            if abs(power_factor - calculated_pf) > tolerance:
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.CONSISTENCY_CHECK,
                    severity=ValidationSeverity.WARNING,
                    message=f"Power factor inconsistency: PF={power_factor}, calculated={calculated_pf:.3f}",
                    field="power_factor",
                    expected_value=f"~{calculated_pf:.3f}",
                    actual_value=power_factor
                ))
        
        # Voltage balance check
        voltages = [
            reading_data.get('voltage_l1'),
            reading_data.get('voltage_l2'),
            reading_data.get('voltage_l3')
        ]
        valid_voltages = [v for v in voltages if v is not None]
        
        if len(valid_voltages) >= 2:
            avg_voltage = statistics.mean(valid_voltages)
            max_imbalance = max(abs(v - avg_voltage) for v in valid_voltages)
            imbalance_percent = (max_imbalance / avg_voltage) * 100
            
            if imbalance_percent > 5:  # 5% imbalance threshold
                severity = ValidationSeverity.ERROR if imbalance_percent > 10 else ValidationSeverity.WARNING
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.CONSISTENCY_CHECK,
                    severity=severity,
                    message=f"Voltage imbalance: {imbalance_percent:.1f}%",
                    field="voltage_balance",
                    expected_value="< 5%",
                    actual_value=f"{imbalance_percent:.1f}%"
                ))
    
    async def _validate_trends(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Validate readings against historical trends."""
        try:
            # Get recent readings for trend analysis
            recent_readings = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == meter.meter_id,
                    MeterConsumption.timestamp > datetime.utcnow() - timedelta(hours=24)
                )
            ).order_by(MeterConsumption.timestamp.desc()).limit(10).all()
            
            if len(recent_readings) < 3:
                return  # Not enough data for trend analysis
            
            # Analyze energy consumption trend
            active_energy = reading_data.get('active_energy_import')
            if active_energy is not None:
                recent_energies = [r.active_energy_import for r in recent_readings if r.active_energy_import is not None]
                
                if recent_energies:
                    # Check for unrealistic jumps
                    last_energy = recent_energies[0]
                    energy_diff = active_energy - last_energy
                    time_diff_hours = (result.timestamp - recent_readings[0].timestamp).total_seconds() / 3600
                    
                    if time_diff_hours > 0:
                        consumption_rate = energy_diff / time_diff_hours
                        
                        # Calculate average consumption rate from recent data
                        if len(recent_energies) >= 2:
                            avg_rate = statistics.mean([
                                (recent_energies[i] - recent_energies[i+1]) / 
                                ((recent_readings[i].timestamp - recent_readings[i+1].timestamp).total_seconds() / 3600)
                                for i in range(len(recent_energies)-1)
                                if (recent_readings[i].timestamp - recent_readings[i+1].timestamp).total_seconds() > 0
                            ])
                            
                            # Check for unusual consumption rate
                            if abs(consumption_rate - avg_rate) > (avg_rate * 2):  # 200% deviation
                                severity = ValidationSeverity.ERROR if abs(consumption_rate - avg_rate) > (avg_rate * 5) else ValidationSeverity.WARNING
                                result.issues.append(ValidationIssue(
                                    rule=ValidationRule.TREND_ANALYSIS,
                                    severity=severity,
                                    message=f"Unusual consumption rate: {consumption_rate:.2f} kWh/h vs avg {avg_rate:.2f} kWh/h",
                                    field="active_energy_import",
                                    expected_value=f"~{avg_rate:.2f} kWh/h",
                                    actual_value=f"{consumption_rate:.2f} kWh/h"
                                ))
            
            # Analyze power trend
            active_power = reading_data.get('active_power')
            if active_power is not None:
                recent_powers = [r.active_power for r in recent_readings if r.active_power is not None]
                
                if recent_powers:
                    avg_power = statistics.mean(recent_powers)
                    power_deviation = abs(active_power - avg_power) / avg_power if avg_power > 0 else 0
                    
                    if power_deviation > self.max_power_change_rate:
                        severity = ValidationSeverity.ERROR if power_deviation > 1.0 else ValidationSeverity.WARNING
                        result.issues.append(ValidationIssue(
                            rule=ValidationRule.TREND_ANALYSIS,
                            severity=severity,
                            message=f"Unusual power reading: {active_power:.2f} kW vs avg {avg_power:.2f} kW ({power_deviation*100:.1f}% deviation)",
                            field="active_power",
                            expected_value=f"~{avg_power:.2f} kW",
                            actual_value=f"{active_power:.2f} kW"
                        ))
                        
        except Exception as e:
            logger.warning(f"Error in trend validation: {str(e)}")
    
    async def _validate_physics(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Validate readings against physical laws and constraints."""
        
        # Ohm's law validation (V = I × R, P = V × I)
        voltage = reading_data.get('voltage_l1')
        current = reading_data.get('current_l1')
        power = reading_data.get('active_power')
        
        if all(v is not None for v in [voltage, current, power]) and voltage > 0 and current > 0:
            calculated_power = (voltage * current) / 1000  # Convert to kW
            tolerance = 0.1  # 10% tolerance
            
            if abs(power - calculated_power) > (calculated_power * tolerance):
                result.issues.append(ValidationIssue(
                    rule=ValidationRule.PHYSICS_VALIDATION,
                    severity=ValidationSeverity.WARNING,
                    message=f"Power calculation mismatch: P={power:.2f}kW, V×I={calculated_power:.2f}kW",
                    field="active_power",
                    expected_value=f"~{calculated_power:.2f}kW",
                    actual_value=f"{power:.2f}kW"
                ))
        
        # Energy conservation check
        active_import = reading_data.get('active_energy_import', 0)
        active_export = reading_data.get('active_energy_export', 0)
        
        if active_export > active_import:
            result.issues.append(ValidationIssue(
                rule=ValidationRule.PHYSICS_VALIDATION,
                severity=ValidationSeverity.WARNING,
                message=f"Export energy ({active_export}) exceeds import energy ({active_import})",
                field="energy_balance",
                expected_value="Import ≥ Export",
                actual_value=f"Import: {active_import}, Export: {active_export}"
            ))
    
    async def _validate_temporal(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Validate temporal aspects of readings."""
        
        # Check for future timestamps
        if result.timestamp > datetime.utcnow() + timedelta(minutes=5):
            result.issues.append(ValidationIssue(
                rule=ValidationRule.TEMPORAL_VALIDATION,
                severity=ValidationSeverity.ERROR,
                message=f"Future timestamp: {result.timestamp}",
                field="timestamp",
                expected_value="≤ current time",
                actual_value=result.timestamp.isoformat()
            ))
        
        # Check for very old timestamps
        if result.timestamp < datetime.utcnow() - timedelta(days=7):
            result.issues.append(ValidationIssue(
                rule=ValidationRule.TEMPORAL_VALIDATION,
                severity=ValidationSeverity.WARNING,
                message=f"Very old timestamp: {result.timestamp}",
                field="timestamp",
                expected_value="Recent timestamp",
                actual_value=result.timestamp.isoformat()
            ))
        
        # Check for duplicate timestamps
        existing_reading = self.db.query(MeterConsumption).filter(
            and_(
                MeterConsumption.meter_id == meter.meter_id,
                MeterConsumption.timestamp == result.timestamp
            )
        ).first()
        
        if existing_reading:
            result.issues.append(ValidationIssue(
                rule=ValidationRule.TEMPORAL_VALIDATION,
                severity=ValidationSeverity.WARNING,
                message=f"Duplicate timestamp detected",
                field="timestamp",
                expected_value="Unique timestamp",
                actual_value=result.timestamp.isoformat()
            ))
    
    async def _assess_quality(
        self,
        meter: Meter,
        reading_data: Dict[str, Any],
        result: ReadingValidationResult
    ):
        """Assess overall data quality indicators."""
        
        # Communication quality assessment
        comm_quality = reading_data.get('communication_quality', 1.0)
        if comm_quality < 0.8:
            severity = ValidationSeverity.ERROR if comm_quality < 0.5 else ValidationSeverity.WARNING
            result.issues.append(ValidationIssue(
                rule=ValidationRule.QUALITY_ASSESSMENT,
                severity=severity,
                message=f"Poor communication quality: {comm_quality:.2f}",
                field="communication_quality",
                expected_value="≥ 0.8",
                actual_value=comm_quality
            ))
        
        # Signal strength assessment
        signal_strength = reading_data.get('signal_strength')
        if signal_strength is not None and signal_strength < -90:  # dBm
            result.issues.append(ValidationIssue(
                rule=ValidationRule.QUALITY_ASSESSMENT,
                severity=ValidationSeverity.WARNING,
                message=f"Weak signal strength: {signal_strength} dBm",
                field="signal_strength",
                expected_value="≥ -90 dBm",
                actual_value=f"{signal_strength} dBm"
            ))
        
        # Data completeness assessment
        required_fields = ['active_energy_import', 'voltage_l1', 'current_l1']
        missing_fields = [field for field in required_fields if reading_data.get(field) is None]
        
        if missing_fields:
            result.issues.append(ValidationIssue(
                rule=ValidationRule.QUALITY_ASSESSMENT,
                severity=ValidationSeverity.WARNING,
                message=f"Missing required fields: {', '.join(missing_fields)}",
                field="data_completeness",
                expected_value="All required fields present",
                actual_value=f"Missing: {', '.join(missing_fields)}"
            ))
    
    def _calculate_quality_score(self, issues: List[ValidationIssue]) -> float:
        """Calculate overall quality score based on validation issues."""
        if not issues:
            return 1.0
        
        # Weight penalties by severity
        severity_weights = {
            ValidationSeverity.INFO: 0.01,
            ValidationSeverity.WARNING: 0.05,
            ValidationSeverity.ERROR: 0.15,
            ValidationSeverity.CRITICAL: 0.5
        }
        
        total_penalty = sum(severity_weights.get(issue.severity, 0.1) for issue in issues)
        quality_score = max(0.0, 1.0 - total_penalty)
        
        return round(quality_score, 3)
    
    def get_validation_summary(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get validation summary statistics.
        
        Args:
            start_date: Start date for summary (optional)
            end_date: End date for summary (optional)
            
        Returns:
            Validation summary statistics
        """
        try:
            # This would typically query a validation log table
            # For now, return a placeholder summary
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None
                },
                "validation_statistics": {
                    "total_validations": 0,
                    "valid_readings": 0,
                    "invalid_readings": 0,
                    "average_quality_score": 0.0
                },
                "issue_breakdown": {
                    "critical_issues": 0,
                    "errors": 0,
                    "warnings": 0,
                    "info": 0
                },
                "common_issues": []
            }
            
        except Exception as e:
            logger.error(f"Error generating validation summary: {str(e)}")
            return {"error": str(e)}