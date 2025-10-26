"""
Equipment status tracking and history service.
Maintains real-time status and historical records of equipment health and performance.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc

from ...models.production_equipment import (
    ProductionEquipment, EquipmentMeasurement, ConditionAssessment,
    EquipmentType, EquipmentStatus
)
from ...crud.production_equipment import (
    ProductionEquipmentCRUD, EquipmentMeasurementCRUD, ConditionAssessmentCRUD
)
from ...core.logging import get_logger
from .equipment_health_monitor import HealthStatus, HealthMetrics

logger = get_logger("edg.predictive_maintenance.status_tracker")


class StatusChangeType(str, Enum):
    """Types of status changes."""
    HEALTH_DEGRADATION = "health_degradation"
    HEALTH_IMPROVEMENT = "health_improvement"
    OPERATIONAL_STATUS = "operational_status"
    MAINTENANCE_STATUS = "maintenance_status"
    ANOMALY_DETECTED = "anomaly_detected"
    ANOMALY_CLEARED = "anomaly_cleared"


@dataclass
class StatusChangeEvent:
    """Equipment status change event."""
    equipment_id: str
    timestamp: datetime
    change_type: StatusChangeType
    previous_value: Any
    new_value: Any
    severity: float  # 0-1 scale
    description: str
    metadata: Dict[str, Any]


@dataclass
class EquipmentStatusSnapshot:
    """Complete equipment status snapshot."""
    equipment_id: str
    timestamp: datetime
    operational_status: EquipmentStatus
    health_status: HealthStatus
    health_score: float
    component_scores: Dict[str, float]
    active_anomalies: List[Dict[str, Any]]
    performance_metrics: Dict[str, float]
    last_maintenance: Optional[datetime]
    next_maintenance_due: Optional[datetime]
    uptime_hours: float
    availability_percent: float


class EquipmentStatusTracker:
    """
    Equipment status tracking service.
    Maintains real-time status and historical records.
    """
    
    def __init__(self):
        self.status_cache: Dict[str, EquipmentStatusSnapshot] = {}
        self.status_history: Dict[str, List[StatusChangeEvent]] = {}
        self.alert_thresholds = self._initialize_alert_thresholds()
    
    def _initialize_alert_thresholds(self) -> Dict[str, Dict[str, float]]:
        """Initialize alert thresholds for different status changes."""
        return {
            "health_score_drop": 2.0,      # Alert if health score drops by 2 points
            "health_score_critical": 3.0,  # Alert if health score below 3
            "anomaly_severity": 0.7,       # Alert if anomaly severity above 0.7
            "availability_drop": 0.05,     # Alert if availability drops by 5%
            "temperature_rise": 10.0,      # Alert if temperature rises by 10°C
            "vibration_increase": 2.0      # Alert if vibration increases by 2 mm/s
        }
    
    async def update_equipment_status(
        self,
        db: AsyncSession,
        equipment_id: str,
        health_metrics: HealthMetrics
    ) -> List[StatusChangeEvent]:
        """
        Update equipment status based on new health metrics.
        
        Args:
            db: Database session
            equipment_id: Equipment identifier
            health_metrics: Latest health metrics
            
        Returns:
            List of status change events
        """
        try:
            # Get current status snapshot
            current_snapshot = self.status_cache.get(equipment_id)
            
            # Get equipment information
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
            if not equipment:
                raise ValueError(f"Equipment {equipment_id} not found")
            
            # Calculate performance metrics
            performance_metrics = await self._calculate_performance_metrics(
                db, equipment_id, health_metrics
            )
            
            # Calculate uptime and availability
            uptime_hours, availability_percent = await self._calculate_uptime_availability(
                db, equipment_id
            )
            
            # Create new status snapshot
            new_snapshot = EquipmentStatusSnapshot(
                equipment_id=equipment_id,
                timestamp=health_metrics.timestamp,
                operational_status=equipment.status,
                health_status=health_metrics.health_status,
                health_score=health_metrics.overall_health_score,
                component_scores=health_metrics.component_scores,
                active_anomalies=health_metrics.anomalies,
                performance_metrics=performance_metrics,
                last_maintenance=equipment.last_maintenance_date,
                next_maintenance_due=equipment.next_maintenance_due,
                uptime_hours=uptime_hours,
                availability_percent=availability_percent
            )
            
            # Detect status changes
            status_changes = []
            if current_snapshot:
                status_changes = self._detect_status_changes(current_snapshot, new_snapshot)
            
            # Update status cache
            self.status_cache[equipment_id] = new_snapshot
            
            # Store status change events
            if status_changes:
                if equipment_id not in self.status_history:
                    self.status_history[equipment_id] = []
                
                self.status_history[equipment_id].extend(status_changes)
                
                # Keep only recent history (last 1000 events)
                self.status_history[equipment_id] = self.status_history[equipment_id][-1000:]
            
            # Log significant changes
            for change in status_changes:
                if change.severity > 0.5:
                    logger.warning(
                        f"Significant status change detected",
                        equipment_id=equipment_id,
                        change_type=change.change_type.value,
                        severity=change.severity,
                        description=change.description
                    )
            
            return status_changes
            
        except Exception as e:
            logger.error(
                f"Error updating equipment status",
                equipment_id=equipment_id,
                error=str(e)
            )
            raise
    
    def _detect_status_changes(
        self,
        previous: EquipmentStatusSnapshot,
        current: EquipmentStatusSnapshot
    ) -> List[StatusChangeEvent]:
        """Detect changes between status snapshots."""
        changes = []
        
        # Health score changes
        health_score_change = current.health_score - previous.health_score
        if abs(health_score_change) >= self.alert_thresholds["health_score_drop"]:
            change_type = (StatusChangeType.HEALTH_DEGRADATION 
                          if health_score_change < 0 
                          else StatusChangeType.HEALTH_IMPROVEMENT)
            
            severity = min(abs(health_score_change) / 5.0, 1.0)
            
            changes.append(StatusChangeEvent(
                equipment_id=current.equipment_id,
                timestamp=current.timestamp,
                change_type=change_type,
                previous_value=previous.health_score,
                new_value=current.health_score,
                severity=severity,
                description=f"Health score changed by {health_score_change:.1f} points",
                metadata={"component_scores": current.component_scores}
            ))
        
        # Health status changes
        if previous.health_status != current.health_status:
            severity = self._calculate_health_status_severity(
                previous.health_status, current.health_status
            )
            
            changes.append(StatusChangeEvent(
                equipment_id=current.equipment_id,
                timestamp=current.timestamp,
                change_type=(StatusChangeType.HEALTH_DEGRADATION 
                           if severity > 0.5 
                           else StatusChangeType.HEALTH_IMPROVEMENT),
                previous_value=previous.health_status.value,
                new_value=current.health_status.value,
                severity=severity,
                description=f"Health status changed from {previous.health_status.value} to {current.health_status.value}",
                metadata={}
            ))
        
        # Operational status changes
        if previous.operational_status != current.operational_status:
            severity = self._calculate_operational_status_severity(
                previous.operational_status, current.operational_status
            )
            
            changes.append(StatusChangeEvent(
                equipment_id=current.equipment_id,
                timestamp=current.timestamp,
                change_type=StatusChangeType.OPERATIONAL_STATUS,
                previous_value=previous.operational_status.value,
                new_value=current.operational_status.value,
                severity=severity,
                description=f"Operational status changed from {previous.operational_status.value} to {current.operational_status.value}",
                metadata={}
            ))
        
        # New anomalies detected
        previous_anomaly_ids = {a.get("anomaly_type") for a in previous.active_anomalies}
        current_anomaly_ids = {a.get("anomaly_type") for a in current.active_anomalies}
        
        new_anomalies = current_anomaly_ids - previous_anomaly_ids
        cleared_anomalies = previous_anomaly_ids - current_anomaly_ids
        
        for anomaly_type in new_anomalies:
            anomaly_data = next(a for a in current.active_anomalies if a.get("anomaly_type") == anomaly_type)
            severity = anomaly_data.get("severity", 0.5)
            
            if severity >= self.alert_thresholds["anomaly_severity"]:
                changes.append(StatusChangeEvent(
                    equipment_id=current.equipment_id,
                    timestamp=current.timestamp,
                    change_type=StatusChangeType.ANOMALY_DETECTED,
                    previous_value=None,
                    new_value=anomaly_type,
                    severity=severity,
                    description=f"New anomaly detected: {anomaly_data.get('description', anomaly_type)}",
                    metadata=anomaly_data
                ))
        
        for anomaly_type in cleared_anomalies:
            changes.append(StatusChangeEvent(
                equipment_id=current.equipment_id,
                timestamp=current.timestamp,
                change_type=StatusChangeType.ANOMALY_CLEARED,
                previous_value=anomaly_type,
                new_value=None,
                severity=0.3,
                description=f"Anomaly cleared: {anomaly_type}",
                metadata={}
            ))
        
        # Availability changes
        availability_change = current.availability_percent - previous.availability_percent
        if availability_change <= -self.alert_thresholds["availability_drop"]:
            changes.append(StatusChangeEvent(
                equipment_id=current.equipment_id,
                timestamp=current.timestamp,
                change_type=StatusChangeType.OPERATIONAL_STATUS,
                previous_value=previous.availability_percent,
                new_value=current.availability_percent,
                severity=min(abs(availability_change) / 0.1, 1.0),
                description=f"Availability decreased by {abs(availability_change):.1f}%",
                metadata={"uptime_hours": current.uptime_hours}
            ))
        
        return changes
    
    def _calculate_health_status_severity(
        self,
        previous: HealthStatus,
        current: HealthStatus
    ) -> float:
        """Calculate severity of health status change."""
        status_values = {
            HealthStatus.EXCELLENT: 5,
            HealthStatus.GOOD: 4,
            HealthStatus.FAIR: 3,
            HealthStatus.POOR: 2,
            HealthStatus.CRITICAL: 1
        }
        
        prev_value = status_values[previous]
        curr_value = status_values[current]
        
        change = prev_value - curr_value  # Positive means degradation
        
        if change > 0:  # Degradation
            return min(change / 4.0, 1.0)
        else:  # Improvement
            return max(change / 4.0, -1.0) + 1.0  # Convert to 0-1 scale
    
    def _calculate_operational_status_severity(
        self,
        previous: EquipmentStatus,
        current: EquipmentStatus
    ) -> float:
        """Calculate severity of operational status change."""
        severity_map = {
            (EquipmentStatus.OPERATIONAL, EquipmentStatus.FAULT): 0.9,
            (EquipmentStatus.OPERATIONAL, EquipmentStatus.OUT_OF_SERVICE): 0.8,
            (EquipmentStatus.OPERATIONAL, EquipmentStatus.MAINTENANCE): 0.4,
            (EquipmentStatus.STANDBY, EquipmentStatus.FAULT): 0.8,
            (EquipmentStatus.STANDBY, EquipmentStatus.OUT_OF_SERVICE): 0.7,
            (EquipmentStatus.FAULT, EquipmentStatus.OPERATIONAL): 0.2,
            (EquipmentStatus.MAINTENANCE, EquipmentStatus.OPERATIONAL): 0.2,
            (EquipmentStatus.OUT_OF_SERVICE, EquipmentStatus.OPERATIONAL): 0.2
        }
        
        return severity_map.get((previous, current), 0.5)
    
    async def _calculate_performance_metrics(
        self,
        db: AsyncSession,
        equipment_id: str,
        health_metrics: HealthMetrics
    ) -> Dict[str, float]:
        """Calculate equipment performance metrics."""
        # Get recent measurements for performance calculation
        end_time = health_metrics.timestamp
        start_time = end_time - timedelta(hours=24)
        
        measurements = await EquipmentMeasurementCRUD.get_measurements_in_range(
            db, equipment_id, start_time, end_time
        )
        
        if not measurements:
            return {}
        
        metrics = {}
        
        # Calculate average power factor
        power_factors = [m.power_factor for m in measurements if m.power_factor]
        if power_factors:
            metrics["avg_power_factor"] = sum(power_factors) / len(power_factors)
        
        # Calculate load factor
        active_powers = [m.active_power for m in measurements if m.active_power]
        if active_powers:
            avg_power = sum(active_powers) / len(active_powers)
            max_power = max(active_powers)
            if max_power > 0:
                metrics["load_factor"] = avg_power / max_power
        
        # Calculate voltage stability
        voltages_l1 = [m.voltage_l1 for m in measurements if m.voltage_l1]
        if voltages_l1:
            avg_voltage = sum(voltages_l1) / len(voltages_l1)
            voltage_std = (sum((v - avg_voltage) ** 2 for v in voltages_l1) / len(voltages_l1)) ** 0.5
            metrics["voltage_stability"] = 1.0 - min(voltage_std / avg_voltage, 1.0) if avg_voltage > 0 else 0.0
        
        # Calculate frequency stability
        frequencies = [m.frequency for m in measurements if m.frequency]
        if frequencies:
            freq_std = (sum((f - 50.0) ** 2 for f in frequencies) / len(frequencies)) ** 0.5
            metrics["frequency_stability"] = 1.0 - min(freq_std / 50.0, 1.0)
        
        # Calculate thermal efficiency (simplified)
        oil_temps = [m.oil_temp_top for m in measurements if m.oil_temp_top]
        ambient_temps = [m.ambient_temperature for m in measurements if m.ambient_temperature]
        if oil_temps and ambient_temps and len(oil_temps) == len(ambient_temps):
            temp_rises = [oil - amb for oil, amb in zip(oil_temps, ambient_temps)]
            avg_temp_rise = sum(temp_rises) / len(temp_rises)
            # Normalize to 0-1 scale (assuming 40°C rise is normal)
            metrics["thermal_efficiency"] = max(0.0, 1.0 - avg_temp_rise / 40.0)
        
        return metrics
    
    async def _calculate_uptime_availability(
        self,
        db: AsyncSession,
        equipment_id: str
    ) -> Tuple[float, float]:
        """Calculate equipment uptime and availability."""
        # Get equipment information
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
        if not equipment:
            return 0.0, 0.0
        
        # Calculate uptime based on operational status history
        # For now, use a simplified calculation based on current status
        if equipment.status == EquipmentStatus.OPERATIONAL:
            # Assume equipment has been operational since last maintenance
            if equipment.last_maintenance_date:
                uptime_delta = datetime.utcnow() - equipment.last_maintenance_date
                uptime_hours = uptime_delta.total_seconds() / 3600
            else:
                # Assume 30 days uptime if no maintenance record
                uptime_hours = 30 * 24
            
            availability_percent = 95.0  # Assume 95% availability for operational equipment
        elif equipment.status == EquipmentStatus.STANDBY:
            uptime_hours = 0.0
            availability_percent = 100.0  # Available but not running
        else:
            uptime_hours = 0.0
            availability_percent = 0.0  # Not available
        
        return uptime_hours, availability_percent
    
    async def get_equipment_status_history(
        self,
        equipment_id: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        change_types: Optional[List[StatusChangeType]] = None
    ) -> List[StatusChangeEvent]:
        """Get equipment status change history."""
        if equipment_id not in self.status_history:
            return []
        
        history = self.status_history[equipment_id]
        
        # Filter by time range
        if start_time or end_time:
            filtered_history = []
            for event in history:
                if start_time and event.timestamp < start_time:
                    continue
                if end_time and event.timestamp > end_time:
                    continue
                filtered_history.append(event)
            history = filtered_history
        
        # Filter by change types
        if change_types:
            history = [event for event in history if event.change_type in change_types]
        
        return sorted(history, key=lambda x: x.timestamp, reverse=True)
    
    def get_current_status(self, equipment_id: str) -> Optional[EquipmentStatusSnapshot]:
        """Get current equipment status snapshot."""
        return self.status_cache.get(equipment_id)
    
    def get_equipment_summary(
        self,
        equipment_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get summary of equipment status."""
        if equipment_ids:
            snapshots = {eid: self.status_cache[eid] for eid in equipment_ids if eid in self.status_cache}
        else:
            snapshots = self.status_cache
        
        summary = {
            "total_equipment": len(snapshots),
            "status_distribution": {
                "operational": 0,
                "maintenance": 0,
                "fault": 0,
                "out_of_service": 0,
                "standby": 0,
                "testing": 0
            },
            "health_distribution": {
                "excellent": 0,
                "good": 0,
                "fair": 0,
                "poor": 0,
                "critical": 0
            },
            "critical_equipment": [],
            "recent_changes": []
        }
        
        for equipment_id, snapshot in snapshots.items():
            # Count operational status
            summary["status_distribution"][snapshot.operational_status.value] += 1
            
            # Count health status
            summary["health_distribution"][snapshot.health_status.value] += 1
            
            # Identify critical equipment
            if (snapshot.health_status == HealthStatus.CRITICAL or 
                snapshot.operational_status == EquipmentStatus.FAULT):
                summary["critical_equipment"].append({
                    "equipment_id": equipment_id,
                    "health_status": snapshot.health_status.value,
                    "operational_status": snapshot.operational_status.value,
                    "health_score": snapshot.health_score,
                    "active_anomalies": len(snapshot.active_anomalies)
                })
        
        # Get recent significant changes
        all_recent_changes = []
        for equipment_id in snapshots.keys():
            if equipment_id in self.status_history:
                recent_changes = [
                    event for event in self.status_history[equipment_id]
                    if event.timestamp > datetime.utcnow() - timedelta(hours=24) and event.severity > 0.5
                ]
                all_recent_changes.extend(recent_changes)
        
        # Sort by timestamp and take top 10
        summary["recent_changes"] = sorted(
            all_recent_changes, 
            key=lambda x: x.timestamp, 
            reverse=True
        )[:10]
        
        # Convert to dict for JSON serialization
        summary["recent_changes"] = [asdict(change) for change in summary["recent_changes"]]
        
        return summary
    
    async def export_status_data(
        self,
        equipment_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, Any]:
        """Export equipment status data for analysis."""
        # Get status history
        history = await self.get_equipment_status_history(
            equipment_id, start_time, end_time
        )
        
        # Get current status
        current_status = self.get_current_status(equipment_id)
        
        export_data = {
            "equipment_id": equipment_id,
            "export_timestamp": datetime.utcnow().isoformat(),
            "period": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat()
            },
            "current_status": asdict(current_status) if current_status else None,
            "status_changes": [asdict(event) for event in history],
            "summary": {
                "total_changes": len(history),
                "change_types": {},
                "severity_distribution": {"low": 0, "medium": 0, "high": 0}
            }
        }
        
        # Calculate summary statistics
        for event in history:
            change_type = event.change_type.value
            export_data["summary"]["change_types"][change_type] = (
                export_data["summary"]["change_types"].get(change_type, 0) + 1
            )
            
            if event.severity < 0.3:
                export_data["summary"]["severity_distribution"]["low"] += 1
            elif event.severity < 0.7:
                export_data["summary"]["severity_distribution"]["medium"] += 1
            else:
                export_data["summary"]["severity_distribution"]["high"] += 1
        
        return export_data