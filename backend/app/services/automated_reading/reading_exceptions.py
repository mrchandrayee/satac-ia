"""
Reading validation and exception handling service.
Handles data validation exceptions and reading anomalies for billing integration.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
import json
import statistics
import math

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption, MeterStatus
from ...services.data_validator import DataValidator, ValidationResult


logger = logging.getLogger(__name__)


class ExceptionType(str, Enum):
    """Types of reading exceptions."""
    MISSING_READING = "missing_reading"
    INVALID_DATA = "invalid_data"
    CONSUMPTION_ANOMALY = "consumption_anomaly"
    METER_ROLLOVER = "meter_rollover"
    CLOCK_ADJUSTMENT = "clock_adjustment"
    COMMUNICATION_GAP = "communication_gap"
    DUPLICATE_READING = "duplicate_reading"
    NEGATIVE_CONSUMPTION = "negative_consumption"
    EXCESSIVE_CONSUMPTION = "excessive_consumption"
    POWER_OUTAGE = "power_outage"
    METER_TAMPERING = "meter_tampering"


class ExceptionSeverity(str, Enum):
    """Exception severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ResolutionMethod(str, Enum):
    """Methods for resolving exceptions."""
    INTERPOLATION = "interpolation"
    ESTIMATION = "estimation"
    MANUAL_ENTRY = "manual_entry"
    IGNORE = "ignore"
    ROLLBACK = "rollback"
    SUBSTITUTE = "substitute"


@dataclass
class ReadingException:
    """Represents a reading exception."""
    exception_id: str
    meter_id: str
    timestamp: datetime
    exception_type: ExceptionType
    severity: ExceptionSeverity
    description: str
    original_value: Optional[Any] = None
    expected_value: Optional[Any] = None
    corrected_value: Optional[Any] = None
    resolution_method: Optional[ResolutionMethod] = None
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    confidence_score: float = 0.0
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "exception_id": self.exception_id,
            "meter_id": self.meter_id,
            "timestamp": self.timestamp.isoformat(),
            "exception_type": self.exception_type,
            "severity": self.severity,
            "description": self.description,
            "original_value": self.original_value,
            "expected_value": self.expected_value,
            "corrected_value": self.corrected_value,
            "resolution_method": self.resolution_method,
            "resolved": self.resolved,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "resolved_by": self.resolved_by,
            "confidence_score": self.confidence_score,
            "metadata": self.metadata
        }


class ReadingExceptionHandler:
    """
    Advanced reading exception handler for billing integration.
    Detects, validates, and resolves reading anomalies and exceptions.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.data_validator = DataValidator()
        
        # Exception tracking
        self.active_exceptions: Dict[str, ReadingException] = {}
        
        # Configuration thresholds
        self.max_consumption_change = 10.0  # 10x normal consumption
        self.max_missing_hours = 24  # Maximum hours without reading
        self.rollover_threshold = 0.9  # 90% of meter capacity
        self.duplicate_tolerance_minutes = 5  # Tolerance for duplicate timestamps
        
        # Estimation parameters
        self.estimation_window_hours = 168  # 7 days for historical analysis
        self.min_historical_readings = 10  # Minimum readings for estimation
    
    async def validate_reading_for_billing(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: datetime
    ) -> Tuple[bool, List[ReadingException]]:
        """
        Validate a reading for billing purposes and detect exceptions.
        
        Args:
            meter_id: Meter identifier
            reading_data: Reading data to validate
            timestamp: Reading timestamp
            
        Returns:
            Tuple of (is_valid, list_of_exceptions)
        """
        try:
            exceptions = []
            
            # Basic data validation
            validation_result = self.data_validator.validate_meter_reading(meter_id, reading_data)
            
            if not validation_result.is_valid:
                exception = ReadingException(
                    exception_id=f"validation_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                    meter_id=meter_id,
                    timestamp=timestamp,
                    exception_type=ExceptionType.INVALID_DATA,
                    severity=ExceptionSeverity.ERROR,
                    description=f"Data validation failed: {validation_result.errors}",
                    confidence_score=1.0 - validation_result.quality_score
                )
                exceptions.append(exception)
            
            # Check for missing readings
            missing_exceptions = await self._check_missing_readings(meter_id, timestamp)
            exceptions.extend(missing_exceptions)
            
            # Check for consumption anomalies
            consumption_exceptions = await self._check_consumption_anomalies(
                meter_id, reading_data, timestamp
            )
            exceptions.extend(consumption_exceptions)
            
            # Check for meter rollover
            rollover_exceptions = await self._check_meter_rollover(
                meter_id, reading_data, timestamp
            )
            exceptions.extend(rollover_exceptions)
            
            # Check for duplicates
            duplicate_exceptions = await self._check_duplicate_readings(meter_id, timestamp)
            exceptions.extend(duplicate_exceptions)
            
            # Check for negative consumption
            negative_exceptions = await self._check_negative_consumption(
                meter_id, reading_data, timestamp
            )
            exceptions.extend(negative_exceptions)
            
            # Store exceptions
            for exception in exceptions:
                self.active_exceptions[exception.exception_id] = exception
            
            # Determine if reading is valid for billing
            critical_exceptions = [e for e in exceptions if e.severity == ExceptionSeverity.CRITICAL]
            error_exceptions = [e for e in exceptions if e.severity == ExceptionSeverity.ERROR]
            
            is_valid = len(critical_exceptions) == 0 and len(error_exceptions) == 0
            
            return is_valid, exceptions
            
        except Exception as e:
            logger.error(f"Error validating reading for billing: {str(e)}")
            return False, []
    
    async def _check_missing_readings(
        self,
        meter_id: str,
        current_timestamp: datetime
    ) -> List[ReadingException]:
        """Check for missing readings."""
        try:
            exceptions = []
            
            # Get last reading
            last_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == meter_id,
                    MeterConsumption.timestamp < current_timestamp
                )
            ).order_by(MeterConsumption.timestamp.desc()).first()
            
            if last_reading:
                time_gap = current_timestamp - last_reading.timestamp
                gap_hours = time_gap.total_seconds() / 3600
                
                if gap_hours > self.max_missing_hours:
                    severity = ExceptionSeverity.CRITICAL if gap_hours > 72 else ExceptionSeverity.ERROR
                    
                    exception = ReadingException(
                        exception_id=f"missing_{meter_id}_{current_timestamp.strftime('%Y%m%d_%H%M%S')}",
                        meter_id=meter_id,
                        timestamp=current_timestamp,
                        exception_type=ExceptionType.MISSING_READING,
                        severity=severity,
                        description=f"Missing readings for {gap_hours:.1f} hours",
                        metadata={
                            "gap_hours": gap_hours,
                            "last_reading_timestamp": last_reading.timestamp.isoformat()
                        },
                        confidence_score=min(gap_hours / 72, 1.0)
                    )
                    exceptions.append(exception)
            
            return exceptions
            
        except Exception as e:
            logger.error(f"Error checking missing readings: {str(e)}")
            return []
    
    async def _check_consumption_anomalies(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: datetime
    ) -> List[ReadingException]:
        """Check for consumption anomalies."""
        try:
            exceptions = []
            
            current_energy = reading_data.get("active_energy_import", 0)
            
            # Get recent readings for comparison
            recent_readings = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == meter_id,
                    MeterConsumption.timestamp > timestamp - timedelta(hours=self.estimation_window_hours),
                    MeterConsumption.timestamp < timestamp
                )
            ).order_by(MeterConsumption.timestamp.desc()).limit(50).all()
            
            if len(recent_readings) < self.min_historical_readings:
                return exceptions
            
            # Calculate consumption rates
            consumption_rates = []
            for i in range(len(recent_readings) - 1):
                current = recent_readings[i]
                previous = recent_readings[i + 1]
                
                energy_diff = current.active_energy_import - previous.active_energy_import
                time_diff = (current.timestamp - previous.timestamp).total_seconds() / 3600
                
                if time_diff > 0 and energy_diff >= 0:
                    rate = energy_diff / time_diff
                    consumption_rates.append(rate)
            
            if consumption_rates:
                avg_rate = statistics.mean(consumption_rates)
                std_rate = statistics.stdev(consumption_rates) if len(consumption_rates) > 1 else 0
                
                # Calculate current consumption rate
                last_reading = recent_readings[0]
                energy_diff = current_energy - last_reading.active_energy_import
                time_diff = (timestamp - last_reading.timestamp).total_seconds() / 3600
                
                if time_diff > 0:
                    current_rate = energy_diff / time_diff
                    
                    # Check for excessive consumption
                    if current_rate > avg_rate * self.max_consumption_change:
                        exception = ReadingException(
                            exception_id=f"excessive_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                            meter_id=meter_id,
                            timestamp=timestamp,
                            exception_type=ExceptionType.EXCESSIVE_CONSUMPTION,
                            severity=ExceptionSeverity.ERROR,
                            description=f"Excessive consumption: {current_rate:.2f} kWh/h vs avg {avg_rate:.2f} kWh/h",
                            original_value=current_rate,
                            expected_value=avg_rate,
                            metadata={
                                "consumption_rate": current_rate,
                                "average_rate": avg_rate,
                                "standard_deviation": std_rate,
                                "deviation_factor": current_rate / avg_rate if avg_rate > 0 else 0
                            },
                            confidence_score=min((current_rate - avg_rate) / (avg_rate * self.max_consumption_change), 1.0)
                        )
                        exceptions.append(exception)
                    
                    # Check for anomalous patterns (statistical outlier)
                    if std_rate > 0 and abs(current_rate - avg_rate) > 3 * std_rate:
                        exception = ReadingException(
                            exception_id=f"anomaly_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                            meter_id=meter_id,
                            timestamp=timestamp,
                            exception_type=ExceptionType.CONSUMPTION_ANOMALY,
                            severity=ExceptionSeverity.WARNING,
                            description=f"Statistical anomaly: {current_rate:.2f} kWh/h (3σ = {3*std_rate:.2f})",
                            original_value=current_rate,
                            expected_value=avg_rate,
                            metadata={
                                "z_score": (current_rate - avg_rate) / std_rate,
                                "threshold": 3.0
                            },
                            confidence_score=min(abs(current_rate - avg_rate) / (3 * std_rate), 1.0)
                        )
                        exceptions.append(exception)
            
            return exceptions
            
        except Exception as e:
            logger.error(f"Error checking consumption anomalies: {str(e)}")
            return []
    
    async def _check_meter_rollover(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: datetime
    ) -> List[ReadingException]:
        """Check for meter rollover events."""
        try:
            exceptions = []
            
            current_energy = reading_data.get("active_energy_import", 0)
            
            # Get last reading
            last_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == meter_id,
                    MeterConsumption.timestamp < timestamp
                )
            ).order_by(MeterConsumption.timestamp.desc()).first()
            
            if last_reading and current_energy < last_reading.active_energy_import:
                # Potential rollover detected
                meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
                
                # Estimate meter capacity (common values: 99999.999, 999999.999)
                estimated_capacity = 999999.999  # Default assumption
                
                # Check if rollover is plausible
                if last_reading.active_energy_import > (estimated_capacity * self.rollover_threshold):
                    exception = ReadingException(
                        exception_id=f"rollover_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                        meter_id=meter_id,
                        timestamp=timestamp,
                        exception_type=ExceptionType.METER_ROLLOVER,
                        severity=ExceptionSeverity.WARNING,
                        description=f"Meter rollover detected: {last_reading.active_energy_import} → {current_energy}",
                        original_value=current_energy,
                        expected_value=last_reading.active_energy_import + estimated_capacity,
                        metadata={
                            "previous_reading": last_reading.active_energy_import,
                            "estimated_capacity": estimated_capacity,
                            "rollover_amount": estimated_capacity - last_reading.active_energy_import + current_energy
                        },
                        confidence_score=0.8
                    )
                    exceptions.append(exception)
                else:
                    # Unexpected negative consumption
                    exception = ReadingException(
                        exception_id=f"negative_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                        meter_id=meter_id,
                        timestamp=timestamp,
                        exception_type=ExceptionType.NEGATIVE_CONSUMPTION,
                        severity=ExceptionSeverity.ERROR,
                        description=f"Negative consumption: {current_energy} < {last_reading.active_energy_import}",
                        original_value=current_energy,
                        expected_value=last_reading.active_energy_import,
                        confidence_score=1.0
                    )
                    exceptions.append(exception)
            
            return exceptions
            
        except Exception as e:
            logger.error(f"Error checking meter rollover: {str(e)}")
            return []
    
    async def _check_duplicate_readings(
        self,
        meter_id: str,
        timestamp: datetime
    ) -> List[ReadingException]:
        """Check for duplicate readings."""
        try:
            exceptions = []
            
            # Check for readings within tolerance window
            tolerance = timedelta(minutes=self.duplicate_tolerance_minutes)
            
            existing_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == meter_id,
                    MeterConsumption.timestamp >= timestamp - tolerance,
                    MeterConsumption.timestamp <= timestamp + tolerance
                )
            ).first()
            
            if existing_reading and existing_reading.timestamp != timestamp:
                exception = ReadingException(
                    exception_id=f"duplicate_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                    meter_id=meter_id,
                    timestamp=timestamp,
                    exception_type=ExceptionType.DUPLICATE_READING,
                    severity=ExceptionSeverity.WARNING,
                    description=f"Duplicate reading within {self.duplicate_tolerance_minutes} minutes",
                    metadata={
                        "existing_timestamp": existing_reading.timestamp.isoformat(),
                        "time_difference_minutes": abs((timestamp - existing_reading.timestamp).total_seconds() / 60)
                    },
                    confidence_score=0.9
                )
                exceptions.append(exception)
            
            return exceptions
            
        except Exception as e:
            logger.error(f"Error checking duplicate readings: {str(e)}")
            return []
    
    async def _check_negative_consumption(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: datetime
    ) -> List[ReadingException]:
        """Check for negative consumption values."""
        try:
            exceptions = []
            
            # Check energy values
            energy_fields = [
                "active_energy_import", "active_energy_export",
                "reactive_energy_import", "reactive_energy_export"
            ]
            
            for field in energy_fields:
                value = reading_data.get(field)
                if value is not None and value < 0:
                    exception = ReadingException(
                        exception_id=f"negative_{field}_{meter_id}_{timestamp.strftime('%Y%m%d_%H%M%S')}",
                        meter_id=meter_id,
                        timestamp=timestamp,
                        exception_type=ExceptionType.NEGATIVE_CONSUMPTION,
                        severity=ExceptionSeverity.ERROR,
                        description=f"Negative {field}: {value}",
                        original_value=value,
                        expected_value=0,
                        confidence_score=1.0
                    )
                    exceptions.append(exception)
            
            return exceptions
            
        except Exception as e:
            logger.error(f"Error checking negative consumption: {str(e)}")
            return []
    
    async def resolve_exception(
        self,
        exception_id: str,
        resolution_method: ResolutionMethod,
        corrected_value: Optional[Any] = None,
        resolved_by: str = "system"
    ) -> bool:
        """
        Resolve a reading exception.
        
        Args:
            exception_id: Exception identifier
            resolution_method: Method used to resolve the exception
            corrected_value: Corrected value (if applicable)
            resolved_by: Who resolved the exception
            
        Returns:
            True if resolved successfully
        """
        try:
            if exception_id not in self.active_exceptions:
                logger.warning(f"Exception {exception_id} not found")
                return False
            
            exception = self.active_exceptions[exception_id]
            
            # Apply resolution method
            if resolution_method == ResolutionMethod.INTERPOLATION:
                corrected_value = await self._interpolate_value(exception)
            elif resolution_method == ResolutionMethod.ESTIMATION:
                corrected_value = await self._estimate_value(exception)
            elif resolution_method == ResolutionMethod.SUBSTITUTE:
                corrected_value = await self._substitute_value(exception)
            
            # Update exception
            exception.resolution_method = resolution_method
            exception.corrected_value = corrected_value
            exception.resolved = True
            exception.resolved_at = datetime.utcnow()
            exception.resolved_by = resolved_by
            
            # Apply correction to database if needed
            if corrected_value is not None and resolution_method != ResolutionMethod.IGNORE:
                await self._apply_correction(exception, corrected_value)
            
            logger.info(f"Resolved exception {exception_id} using {resolution_method}")
            return True
            
        except Exception as e:
            logger.error(f"Error resolving exception {exception_id}: {str(e)}")
            return False
    
    async def _interpolate_value(self, exception: ReadingException) -> Optional[float]:
        """Interpolate missing or invalid value."""
        try:
            # Get surrounding readings
            before_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    MeterConsumption.timestamp < exception.timestamp
                )
            ).order_by(MeterConsumption.timestamp.desc()).first()
            
            after_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    MeterConsumption.timestamp > exception.timestamp
                )
            ).order_by(MeterConsumption.timestamp.asc()).first()
            
            if before_reading and after_reading:
                # Linear interpolation
                time_before = (exception.timestamp - before_reading.timestamp).total_seconds()
                time_after = (after_reading.timestamp - exception.timestamp).total_seconds()
                total_time = time_before + time_after
                
                if total_time > 0:
                    weight_after = time_before / total_time
                    weight_before = time_after / total_time
                    
                    interpolated_value = (
                        before_reading.active_energy_import * weight_before +
                        after_reading.active_energy_import * weight_after
                    )
                    
                    return interpolated_value
            
            return None
            
        except Exception as e:
            logger.error(f"Error interpolating value: {str(e)}")
            return None
    
    async def _estimate_value(self, exception: ReadingException) -> Optional[float]:
        """Estimate value based on historical patterns."""
        try:
            # Get historical readings for same time period
            same_hour_readings = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    func.extract('hour', MeterConsumption.timestamp) == exception.timestamp.hour,
                    MeterConsumption.timestamp > exception.timestamp - timedelta(days=30),
                    MeterConsumption.timestamp < exception.timestamp
                )
            ).all()
            
            if same_hour_readings:
                # Calculate average consumption for this hour
                avg_consumption = statistics.mean([
                    reading.active_energy_import for reading in same_hour_readings
                ])
                
                return avg_consumption
            
            # Fallback to recent average
            recent_readings = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    MeterConsumption.timestamp > exception.timestamp - timedelta(days=7),
                    MeterConsumption.timestamp < exception.timestamp
                )
            ).limit(10).all()
            
            if recent_readings:
                return statistics.mean([reading.active_energy_import for reading in recent_readings])
            
            return None
            
        except Exception as e:
            logger.error(f"Error estimating value: {str(e)}")
            return None
    
    async def _substitute_value(self, exception: ReadingException) -> Optional[float]:
        """Substitute with a reasonable value."""
        try:
            if exception.expected_value is not None:
                return exception.expected_value
            
            # Use last known good value
            last_reading = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    MeterConsumption.timestamp < exception.timestamp
                )
            ).order_by(MeterConsumption.timestamp.desc()).first()
            
            if last_reading:
                return last_reading.active_energy_import
            
            return None
            
        except Exception as e:
            logger.error(f"Error substituting value: {str(e)}")
            return None
    
    async def _apply_correction(self, exception: ReadingException, corrected_value: Any):
        """Apply correction to the database."""
        try:
            # Find and update the consumption record
            consumption_record = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.meter_id == exception.meter_id,
                    MeterConsumption.timestamp == exception.timestamp
                )
            ).first()
            
            if consumption_record:
                # Update the record with corrected value
                if exception.exception_type in [ExceptionType.EXCESSIVE_CONSUMPTION, ExceptionType.CONSUMPTION_ANOMALY]:
                    consumption_record.active_energy_import = corrected_value
                    consumption_record.is_estimated = True
                    
                    # Update validation flags
                    if not consumption_record.validation_flags:
                        consumption_record.validation_flags = {}
                    
                    consumption_record.validation_flags["corrected"] = True
                    consumption_record.validation_flags["correction_method"] = exception.resolution_method
                    consumption_record.validation_flags["original_value"] = exception.original_value
                
                self.db.commit()
                logger.info(f"Applied correction for exception {exception.exception_id}")
            
        except Exception as e:
            logger.error(f"Error applying correction: {str(e)}")
            self.db.rollback()
    
    def get_exception_summary(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        meter_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get summary of reading exceptions.
        
        Args:
            start_date: Start date for summary (optional)
            end_date: End date for summary (optional)
            meter_id: Specific meter ID (optional)
            
        Returns:
            Exception summary statistics
        """
        try:
            # Filter exceptions
            filtered_exceptions = []
            for exception in self.active_exceptions.values():
                if start_date and exception.timestamp < start_date:
                    continue
                if end_date and exception.timestamp > end_date:
                    continue
                if meter_id and exception.meter_id != meter_id:
                    continue
                filtered_exceptions.append(exception)
            
            if not filtered_exceptions:
                return {"message": "No exceptions found for the specified criteria"}
            
            # Calculate statistics
            total_exceptions = len(filtered_exceptions)
            resolved_exceptions = len([e for e in filtered_exceptions if e.resolved])
            
            # Group by type
            by_type = {}
            for exception in filtered_exceptions:
                exception_type = exception.exception_type
                if exception_type not in by_type:
                    by_type[exception_type] = 0
                by_type[exception_type] += 1
            
            # Group by severity
            by_severity = {}
            for exception in filtered_exceptions:
                severity = exception.severity
                if severity not in by_severity:
                    by_severity[severity] = 0
                by_severity[severity] += 1
            
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None,
                    "meter_id": meter_id
                },
                "summary": {
                    "total_exceptions": total_exceptions,
                    "resolved_exceptions": resolved_exceptions,
                    "resolution_rate": (resolved_exceptions / total_exceptions * 100) if total_exceptions > 0 else 0
                },
                "by_type": by_type,
                "by_severity": by_severity,
                "recent_exceptions": [
                    exception.to_dict()
                    for exception in sorted(filtered_exceptions, key=lambda x: x.timestamp, reverse=True)[:10]
                ]
            }
            
        except Exception as e:
            logger.error(f"Error generating exception summary: {str(e)}")
            return {"error": str(e)}