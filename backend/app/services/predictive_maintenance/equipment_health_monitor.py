"""
Equipment health monitoring system for predictive maintenance.
Implements IoT sensor data ingestion, equipment status tracking, and anomaly detection.
"""

import asyncio
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.production_equipment import (
    ProductionEquipment, EquipmentMeasurement, ConditionAssessment,
    EquipmentType, EquipmentStatus, EquipmentMeasurementCreate
)
from ...crud.production_equipment import (
    ProductionEquipmentCRUD, EquipmentMeasurementCRUD, ConditionAssessmentCRUD
)
from ...core.logging import get_logger

logger = get_logger("edg.predictive_maintenance.health_monitor")


class HealthStatus(str, Enum):
    """Equipment health status enumeration."""
    EXCELLENT = "excellent"      # 9-10 score
    GOOD = "good"               # 7-8 score
    FAIR = "fair"               # 5-6 score
    POOR = "poor"               # 3-4 score
    CRITICAL = "critical"       # 1-2 score


class AnomalyType(str, Enum):
    """Types of equipment anomalies."""
    TEMPERATURE_HIGH = "temperature_high"
    VIBRATION_HIGH = "vibration_high"
    VOLTAGE_DEVIATION = "voltage_deviation"
    CURRENT_IMBALANCE = "current_imbalance"
    POWER_FACTOR_LOW = "power_factor_low"
    INSULATION_DEGRADATION = "insulation_degradation"
    OIL_QUALITY_POOR = "oil_quality_poor"
    FREQUENCY_DEVIATION = "frequency_deviation"


@dataclass
class HealthMetrics:
    """Equipment health metrics container."""
    equipment_id: str
    timestamp: datetime
    overall_health_score: float
    health_status: HealthStatus
    component_scores: Dict[str, float]
    anomalies: List[Dict[str, Any]]
    trend_indicators: Dict[str, float]
    recommendations: List[str]


@dataclass
class AnomalyDetection:
    """Anomaly detection result."""
    equipment_id: str
    timestamp: datetime
    anomaly_type: AnomalyType
    severity: float  # 0-1 scale
    parameter: str
    current_value: float
    expected_range: Tuple[float, float]
    confidence: float
    description: str


class EquipmentHealthMonitor:
    """
    Equipment health monitoring system.
    Processes IoT sensor data and detects equipment anomalies.
    """
    
    def __init__(self):
        self.anomaly_thresholds = self._initialize_thresholds()
        self.health_weights = self._initialize_health_weights()
    
    def _initialize_thresholds(self) -> Dict[str, Dict[str, Any]]:
        """Initialize anomaly detection thresholds for different equipment types."""
        return {
            EquipmentType.TRANSFORMER: {
                "oil_temp_top": {"warning": 85.0, "critical": 95.0, "unit": "°C"},
                "winding_temp_1": {"warning": 105.0, "critical": 120.0, "unit": "°C"},
                "voltage_deviation": {"warning": 0.05, "critical": 0.10, "unit": "pu"},
                "current_imbalance": {"warning": 0.10, "critical": 0.20, "unit": "%"},
                "power_factor": {"warning": 0.85, "critical": 0.80, "unit": ""},
                "hydrogen_ppm": {"warning": 150, "critical": 300, "unit": "ppm"},
                "acetylene_ppm": {"warning": 35, "critical": 50, "unit": "ppm"},
                "insulation_resistance": {"warning": 1000, "critical": 500, "unit": "MΩ"}
            },
            EquipmentType.GENERATOR: {
                "bearing_temp_1": {"warning": 80.0, "critical": 90.0, "unit": "°C"},
                "bearing_temp_2": {"warning": 80.0, "critical": 90.0, "unit": "°C"},
                "vibration_x": {"warning": 4.5, "critical": 7.1, "unit": "mm/s"},
                "vibration_y": {"warning": 4.5, "critical": 7.1, "unit": "mm/s"},
                "vibration_z": {"warning": 4.5, "critical": 7.1, "unit": "mm/s"},
                "voltage_deviation": {"warning": 0.05, "critical": 0.10, "unit": "pu"},
                "frequency_deviation": {"warning": 0.5, "critical": 1.0, "unit": "Hz"},
                "power_factor": {"warning": 0.85, "critical": 0.80, "unit": ""}
            },
            EquipmentType.TRANSMISSION_LINE: {
                "current_l1": {"warning": 0.8, "critical": 0.95, "unit": "pu"},
                "current_l2": {"warning": 0.8, "critical": 0.95, "unit": "pu"},
                "current_l3": {"warning": 0.8, "critical": 0.95, "unit": "pu"},
                "voltage_deviation": {"warning": 0.05, "critical": 0.10, "unit": "pu"},
                "current_imbalance": {"warning": 0.15, "critical": 0.25, "unit": "%"},
                "ambient_temperature": {"warning": 40.0, "critical": 50.0, "unit": "°C"}
            }
        }
    
    def _initialize_health_weights(self) -> Dict[str, Dict[str, float]]:
        """Initialize health scoring weights for different equipment types."""
        return {
            EquipmentType.TRANSFORMER: {
                "electrical": 0.30,
                "thermal": 0.25,
                "insulation": 0.25,
                "mechanical": 0.10,
                "oil_quality": 0.10
            },
            EquipmentType.GENERATOR: {
                "electrical": 0.25,
                "mechanical": 0.35,
                "thermal": 0.25,
                "vibration": 0.15
            },
            EquipmentType.TRANSMISSION_LINE: {
                "electrical": 0.40,
                "thermal": 0.30,
                "mechanical": 0.20,
                "environmental": 0.10
            }
        }
    
    async def process_sensor_data(
        self,
        db: AsyncSession,
        measurement_data: EquipmentMeasurementCreate
    ) -> HealthMetrics:
        """
        Process incoming IoT sensor data and calculate equipment health metrics.
        
        Args:
            db: Database session
            measurement_data: Sensor measurement data
            
        Returns:
            HealthMetrics: Calculated health metrics and anomalies
        """
        try:
            # Get equipment information
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(
                db, measurement_data.equipment_id
            )
            if not equipment:
                raise ValueError(f"Equipment {measurement_data.equipment_id} not found")
            
            # Store measurement data
            measurement = await EquipmentMeasurementCRUD.create_measurement(
                db, measurement_data
            )
            
            # Detect anomalies
            anomalies = await self._detect_anomalies(
                db, equipment, measurement_data
            )
            
            # Calculate component health scores
            component_scores = await self._calculate_component_scores(
                db, equipment, measurement_data, anomalies
            )
            
            # Calculate overall health score
            overall_score = self._calculate_overall_health_score(
                equipment.equipment_type, component_scores
            )
            
            # Determine health status
            health_status = self._determine_health_status(overall_score)
            
            # Calculate trend indicators
            trend_indicators = await self._calculate_trend_indicators(
                db, equipment.equipment_id
            )
            
            # Generate recommendations
            recommendations = self._generate_recommendations(
                equipment, anomalies, component_scores, trend_indicators
            )
            
            # Create health metrics
            health_metrics = HealthMetrics(
                equipment_id=equipment.equipment_id,
                timestamp=measurement_data.timestamp,
                overall_health_score=overall_score,
                health_status=health_status,
                component_scores=component_scores,
                anomalies=[anomaly.__dict__ for anomaly in anomalies],
                trend_indicators=trend_indicators,
                recommendations=recommendations
            )
            
            # Log health status changes
            await self._log_health_status_change(db, equipment, health_metrics)
            
            logger.info(
                f"Processed sensor data for equipment",
                equipment_id=equipment.equipment_id,
                health_score=overall_score,
                health_status=health_status.value,
                anomaly_count=len(anomalies)
            )
            
            return health_metrics
            
        except Exception as e:
            logger.error(
                f"Error processing sensor data",
                equipment_id=measurement_data.equipment_id,
                error=str(e)
            )
            raise
    
    async def _detect_anomalies(
        self,
        db: AsyncSession,
        equipment: ProductionEquipment,
        measurement: EquipmentMeasurementCreate
    ) -> List[AnomalyDetection]:
        """Detect anomalies in equipment measurements."""
        anomalies = []
        thresholds = self.anomaly_thresholds.get(equipment.equipment_type, {})
        
        # Get historical data for baseline comparison
        historical_data = await EquipmentMeasurementCRUD.get_measurements_in_range(
            db,
            equipment.equipment_id,
            measurement.timestamp - timedelta(days=30),
            measurement.timestamp
        )
        
        # Check temperature anomalies
        if measurement.oil_temp_top and "oil_temp_top" in thresholds:
            anomaly = self._check_threshold_anomaly(
                equipment.equipment_id,
                measurement.timestamp,
                AnomalyType.TEMPERATURE_HIGH,
                "oil_temp_top",
                measurement.oil_temp_top,
                thresholds["oil_temp_top"]
            )
            if anomaly:
                anomalies.append(anomaly)
        
        if measurement.winding_temp_1 and "winding_temp_1" in thresholds:
            anomaly = self._check_threshold_anomaly(
                equipment.equipment_id,
                measurement.timestamp,
                AnomalyType.TEMPERATURE_HIGH,
                "winding_temp_1",
                measurement.winding_temp_1,
                thresholds["winding_temp_1"]
            )
            if anomaly:
                anomalies.append(anomaly)
        
        # Check vibration anomalies
        if measurement.vibration_x and "vibration_x" in thresholds:
            anomaly = self._check_threshold_anomaly(
                equipment.equipment_id,
                measurement.timestamp,
                AnomalyType.VIBRATION_HIGH,
                "vibration_x",
                measurement.vibration_x,
                thresholds["vibration_x"]
            )
            if anomaly:
                anomalies.append(anomaly)
        
        # Check voltage deviation
        if measurement.voltage_l1 and equipment.rated_voltage:
            voltage_pu = measurement.voltage_l1 / (equipment.rated_voltage * 1000)  # Convert to per unit
            deviation = abs(voltage_pu - 1.0)
            
            if "voltage_deviation" in thresholds:
                threshold_config = thresholds["voltage_deviation"]
                if deviation > threshold_config["critical"]:
                    severity = 0.9
                elif deviation > threshold_config["warning"]:
                    severity = 0.6
                else:
                    severity = 0.0
                
                if severity > 0:
                    anomalies.append(AnomalyDetection(
                        equipment_id=equipment.equipment_id,
                        timestamp=measurement.timestamp,
                        anomaly_type=AnomalyType.VOLTAGE_DEVIATION,
                        severity=severity,
                        parameter="voltage_l1",
                        current_value=voltage_pu,
                        expected_range=(0.95, 1.05),
                        confidence=0.85,
                        description=f"Voltage deviation: {deviation:.3f} pu"
                    ))
        
        # Check current imbalance
        if all([measurement.current_l1, measurement.current_l2, measurement.current_l3]):
            currents = [measurement.current_l1, measurement.current_l2, measurement.current_l3]
            avg_current = np.mean(currents)
            max_deviation = max(abs(i - avg_current) for i in currents)
            imbalance_percent = (max_deviation / avg_current) * 100 if avg_current > 0 else 0
            
            if "current_imbalance" in thresholds:
                threshold_config = thresholds["current_imbalance"]
                if imbalance_percent > threshold_config["critical"]:
                    severity = 0.9
                elif imbalance_percent > threshold_config["warning"]:
                    severity = 0.6
                else:
                    severity = 0.0
                
                if severity > 0:
                    anomalies.append(AnomalyDetection(
                        equipment_id=equipment.equipment_id,
                        timestamp=measurement.timestamp,
                        anomaly_type=AnomalyType.CURRENT_IMBALANCE,
                        severity=severity,
                        parameter="current_imbalance",
                        current_value=imbalance_percent,
                        expected_range=(0, threshold_config["warning"]),
                        confidence=0.80,
                        description=f"Current imbalance: {imbalance_percent:.1f}%"
                    ))
        
        # Check gas analysis for transformers
        if equipment.equipment_type == EquipmentType.TRANSFORMER:
            if measurement.hydrogen_ppm and "hydrogen_ppm" in thresholds:
                anomaly = self._check_threshold_anomaly(
                    equipment.equipment_id,
                    measurement.timestamp,
                    AnomalyType.OIL_QUALITY_POOR,
                    "hydrogen_ppm",
                    measurement.hydrogen_ppm,
                    thresholds["hydrogen_ppm"]
                )
                if anomaly:
                    anomalies.append(anomaly)
        
        return anomalies
    
    def _check_threshold_anomaly(
        self,
        equipment_id: str,
        timestamp: datetime,
        anomaly_type: AnomalyType,
        parameter: str,
        value: float,
        threshold_config: Dict[str, Any]
    ) -> Optional[AnomalyDetection]:
        """Check if a parameter exceeds threshold limits."""
        warning_threshold = threshold_config["warning"]
        critical_threshold = threshold_config["critical"]
        
        if value > critical_threshold:
            severity = 0.9
            expected_range = (0, warning_threshold)
        elif value > warning_threshold:
            severity = 0.6
            expected_range = (0, warning_threshold)
        else:
            return None
        
        return AnomalyDetection(
            equipment_id=equipment_id,
            timestamp=timestamp,
            anomaly_type=anomaly_type,
            severity=severity,
            parameter=parameter,
            current_value=value,
            expected_range=expected_range,
            confidence=0.85,
            description=f"{parameter}: {value} {threshold_config['unit']}"
        )
    
    async def _calculate_component_scores(
        self,
        db: AsyncSession,
        equipment: ProductionEquipment,
        measurement: EquipmentMeasurementCreate,
        anomalies: List[AnomalyDetection]
    ) -> Dict[str, float]:
        """Calculate health scores for equipment components."""
        component_scores = {}
        
        if equipment.equipment_type == EquipmentType.TRANSFORMER:
            # Electrical component score
            electrical_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type in [AnomalyType.VOLTAGE_DEVIATION, AnomalyType.CURRENT_IMBALANCE]:
                    electrical_score -= anomaly.severity * 3.0
            component_scores["electrical"] = max(1.0, electrical_score)
            
            # Thermal component score
            thermal_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.TEMPERATURE_HIGH:
                    thermal_score -= anomaly.severity * 4.0
            component_scores["thermal"] = max(1.0, thermal_score)
            
            # Insulation component score
            insulation_score = 10.0
            if measurement.insulation_resistance:
                if measurement.insulation_resistance < 500:
                    insulation_score = 2.0
                elif measurement.insulation_resistance < 1000:
                    insulation_score = 5.0
            component_scores["insulation"] = max(1.0, insulation_score)
            
            # Oil quality component score
            oil_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.OIL_QUALITY_POOR:
                    oil_score -= anomaly.severity * 5.0
            component_scores["oil_quality"] = max(1.0, oil_score)
            
            # Mechanical component score (basic)
            component_scores["mechanical"] = 8.0
        
        elif equipment.equipment_type == EquipmentType.GENERATOR:
            # Electrical component score
            electrical_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type in [AnomalyType.VOLTAGE_DEVIATION, AnomalyType.FREQUENCY_DEVIATION]:
                    electrical_score -= anomaly.severity * 3.0
            component_scores["electrical"] = max(1.0, electrical_score)
            
            # Mechanical component score
            mechanical_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.VIBRATION_HIGH:
                    mechanical_score -= anomaly.severity * 4.0
            component_scores["mechanical"] = max(1.0, mechanical_score)
            
            # Thermal component score
            thermal_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.TEMPERATURE_HIGH:
                    thermal_score -= anomaly.severity * 3.0
            component_scores["thermal"] = max(1.0, thermal_score)
            
            # Vibration component score
            vibration_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.VIBRATION_HIGH:
                    vibration_score -= anomaly.severity * 5.0
            component_scores["vibration"] = max(1.0, vibration_score)
        
        elif equipment.equipment_type == EquipmentType.TRANSMISSION_LINE:
            # Electrical component score
            electrical_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type in [AnomalyType.VOLTAGE_DEVIATION, AnomalyType.CURRENT_IMBALANCE]:
                    electrical_score -= anomaly.severity * 3.0
            component_scores["electrical"] = max(1.0, electrical_score)
            
            # Thermal component score
            thermal_score = 10.0
            for anomaly in anomalies:
                if anomaly.anomaly_type == AnomalyType.TEMPERATURE_HIGH:
                    thermal_score -= anomaly.severity * 2.0
            component_scores["thermal"] = max(1.0, thermal_score)
            
            # Mechanical and environmental scores (basic)
            component_scores["mechanical"] = 8.0
            component_scores["environmental"] = 8.0
        
        return component_scores
    
    def _calculate_overall_health_score(
        self,
        equipment_type: EquipmentType,
        component_scores: Dict[str, float]
    ) -> float:
        """Calculate overall equipment health score using weighted components."""
        weights = self.health_weights.get(equipment_type, {})
        
        if not weights:
            # Default equal weighting
            return np.mean(list(component_scores.values()))
        
        weighted_score = 0.0
        total_weight = 0.0
        
        for component, score in component_scores.items():
            weight = weights.get(component, 0.0)
            weighted_score += score * weight
            total_weight += weight
        
        return weighted_score / total_weight if total_weight > 0 else 5.0
    
    def _determine_health_status(self, health_score: float) -> HealthStatus:
        """Determine health status based on score."""
        if health_score >= 9.0:
            return HealthStatus.EXCELLENT
        elif health_score >= 7.0:
            return HealthStatus.GOOD
        elif health_score >= 5.0:
            return HealthStatus.FAIR
        elif health_score >= 3.0:
            return HealthStatus.POOR
        else:
            return HealthStatus.CRITICAL
    
    async def _calculate_trend_indicators(
        self,
        db: AsyncSession,
        equipment_id: str
    ) -> Dict[str, float]:
        """Calculate trend indicators for equipment health."""
        # Get recent measurements for trend analysis
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=7)
        
        measurements = await EquipmentMeasurementCRUD.get_measurements_in_range(
            db, equipment_id, start_time, end_time
        )
        
        if len(measurements) < 2:
            return {"temperature_trend": 0.0, "vibration_trend": 0.0, "voltage_trend": 0.0}
        
        # Calculate temperature trend
        temp_values = [m.oil_temp_top for m in measurements if m.oil_temp_top]
        temp_trend = self._calculate_linear_trend(temp_values) if len(temp_values) > 1 else 0.0
        
        # Calculate vibration trend
        vib_values = [m.vibration_x for m in measurements if m.vibration_x]
        vib_trend = self._calculate_linear_trend(vib_values) if len(vib_values) > 1 else 0.0
        
        # Calculate voltage trend
        volt_values = [m.voltage_l1 for m in measurements if m.voltage_l1]
        volt_trend = self._calculate_linear_trend(volt_values) if len(volt_values) > 1 else 0.0
        
        return {
            "temperature_trend": temp_trend,
            "vibration_trend": vib_trend,
            "voltage_trend": volt_trend
        }
    
    def _calculate_linear_trend(self, values: List[float]) -> float:
        """Calculate linear trend slope for a series of values."""
        if len(values) < 2:
            return 0.0
        
        x = np.arange(len(values))
        y = np.array(values)
        
        # Calculate linear regression slope
        slope = np.polyfit(x, y, 1)[0]
        return float(slope)
    
    def _generate_recommendations(
        self,
        equipment: ProductionEquipment,
        anomalies: List[AnomalyDetection],
        component_scores: Dict[str, float],
        trend_indicators: Dict[str, float]
    ) -> List[str]:
        """Generate maintenance recommendations based on health analysis."""
        recommendations = []
        
        # Critical anomaly recommendations
        critical_anomalies = [a for a in anomalies if a.severity > 0.8]
        if critical_anomalies:
            recommendations.append("URGENT: Schedule immediate inspection due to critical anomalies")
        
        # Component-specific recommendations
        for component, score in component_scores.items():
            if score < 4.0:
                if component == "thermal":
                    recommendations.append("Schedule thermal inspection and cooling system check")
                elif component == "electrical":
                    recommendations.append("Perform electrical testing and insulation assessment")
                elif component == "mechanical":
                    recommendations.append("Schedule mechanical inspection and alignment check")
                elif component == "oil_quality":
                    recommendations.append("Perform oil analysis and consider oil replacement")
        
        # Trend-based recommendations
        if trend_indicators.get("temperature_trend", 0) > 0.5:
            recommendations.append("Monitor temperature trend - cooling system may need attention")
        
        if trend_indicators.get("vibration_trend", 0) > 0.1:
            recommendations.append("Investigate increasing vibration levels - check mechanical components")
        
        # Equipment age-based recommendations
        if equipment.installation_date:
            age_years = (datetime.utcnow() - equipment.installation_date).days / 365.25
            if age_years > 20:
                recommendations.append("Consider comprehensive condition assessment due to equipment age")
        
        return recommendations[:5]  # Limit to top 5 recommendations
    
    async def _log_health_status_change(
        self,
        db: AsyncSession,
        equipment: ProductionEquipment,
        health_metrics: HealthMetrics
    ) -> None:
        """Log significant health status changes."""
        # Get latest condition assessment
        latest_assessment = await ConditionAssessmentCRUD.get_latest_assessment(
            db, equipment.equipment_id
        )
        
        # Check if health status has changed significantly
        if latest_assessment:
            previous_score = latest_assessment.overall_condition_score
            score_change = abs(health_metrics.overall_health_score - previous_score)
            
            if score_change > 1.0:  # Significant change threshold
                logger.warning(
                    f"Significant health score change detected",
                    equipment_id=equipment.equipment_id,
                    previous_score=previous_score,
                    current_score=health_metrics.overall_health_score,
                    change=score_change
                )
    
    async def get_equipment_health_summary(
        self,
        db: AsyncSession,
        substation_name: Optional[str] = None,
        equipment_type: Optional[EquipmentType] = None
    ) -> Dict[str, Any]:
        """Get health summary for equipment in a substation or by type."""
        # Get equipment list
        if substation_name:
            equipment_list = await ProductionEquipmentCRUD.get_equipment_by_substation(
                db, substation_name, equipment_type
            )
        else:
            # Get all equipment (implement this method if needed)
            equipment_list = []
        
        health_summary = {
            "total_equipment": len(equipment_list),
            "health_distribution": {status.value: 0 for status in HealthStatus},
            "critical_equipment": [],
            "maintenance_due": []
        }
        
        for equipment in equipment_list:
            # Get latest measurements and calculate health
            latest_measurements = await EquipmentMeasurementCRUD.get_latest_measurements(
                db, equipment.equipment_id, 1
            )
            
            if latest_measurements:
                # This would need the full health calculation - simplified for now
                health_status = HealthStatus.GOOD  # Placeholder
                health_summary["health_distribution"][health_status.value] += 1
                
                if health_status == HealthStatus.CRITICAL:
                    health_summary["critical_equipment"].append({
                        "equipment_id": equipment.equipment_id,
                        "equipment_name": equipment.equipment_name,
                        "substation": equipment.substation_name
                    })
        
        return health_summary