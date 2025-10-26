"""
Predictive maintenance algorithms for equipment lifecycle management.
Implements RUL prediction, failure prediction, and maintenance scheduling optimization.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import math
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.production_equipment import (
    ProductionEquipment, EquipmentMeasurement, MaintenanceRecord, ConditionAssessment,
    EquipmentType, MaintenanceType
)
from ...crud.production_equipment import (
    ProductionEquipmentCRUD, EquipmentMeasurementCRUD, MaintenanceRecordCRUD, ConditionAssessmentCRUD
)
from ...core.logging import get_logger

logger = get_logger("edg.predictive_maintenance.algorithms")


class FailureMode(str, Enum):
    """Equipment failure modes."""
    INSULATION_FAILURE = "insulation_failure"
    THERMAL_FAILURE = "thermal_failure"
    MECHANICAL_FAILURE = "mechanical_failure"
    ELECTRICAL_FAILURE = "electrical_failure"
    CORROSION_FAILURE = "corrosion_failure"
    FATIGUE_FAILURE = "fatigue_failure"


class MaintenancePriority(str, Enum):
    """Maintenance priority levels."""
    CRITICAL = "critical"      # Immediate action required
    HIGH = "high"             # Within 7 days
    MEDIUM = "medium"         # Within 30 days
    LOW = "low"               # Within 90 days
    ROUTINE = "routine"       # Scheduled maintenance


@dataclass
class RULPrediction:
    """Remaining Useful Life prediction result."""
    equipment_id: str
    prediction_date: datetime
    remaining_life_days: float
    confidence: float  # 0-1 scale
    failure_mode: FailureMode
    contributing_factors: List[str]
    uncertainty_range: Tuple[float, float]  # (min_days, max_days)


@dataclass
class FailurePrediction:
    """Equipment failure prediction result."""
    equipment_id: str
    prediction_date: datetime
    failure_probability: float  # 0-1 scale
    predicted_failure_time: datetime
    failure_mode: FailureMode
    warning_level: str  # "72h", "7d", "30d"
    confidence: float
    key_indicators: List[Dict[str, Any]]


@dataclass
class MaintenanceRecommendation:
    """Maintenance scheduling recommendation."""
    equipment_id: str
    maintenance_type: MaintenanceType
    recommended_date: datetime
    priority: MaintenancePriority
    estimated_duration_hours: float
    estimated_cost: float
    risk_if_deferred: float  # 0-1 scale
    required_resources: List[str]
    maintenance_tasks: List[str]


class PredictiveMaintenanceAlgorithms:
    """
    Predictive maintenance algorithms implementation.
    Provides RUL prediction, failure prediction, and maintenance optimization.
    """
    
    def __init__(self):
        self.rul_models = self._initialize_rul_models()
        self.failure_models = self._initialize_failure_models()
        self.maintenance_costs = self._initialize_maintenance_costs()
    
    def _initialize_rul_models(self) -> Dict[EquipmentType, Dict[str, Any]]:
        """Initialize RUL prediction models for different equipment types."""
        return {
            EquipmentType.TRANSFORMER: {
                "base_life_years": 30,
                "degradation_factors": {
                    "temperature": {"weight": 0.3, "threshold": 85.0},
                    "oil_quality": {"weight": 0.25, "threshold": 200.0},  # H2 ppm
                    "insulation": {"weight": 0.25, "threshold": 1000.0},  # MΩ
                    "load_factor": {"weight": 0.15, "threshold": 0.8},
                    "age": {"weight": 0.05, "threshold": 20.0}
                },
                "failure_modes": {
                    FailureMode.INSULATION_FAILURE: 0.4,
                    FailureMode.THERMAL_FAILURE: 0.3,
                    FailureMode.MECHANICAL_FAILURE: 0.2,
                    FailureMode.CORROSION_FAILURE: 0.1
                }
            },
            EquipmentType.GENERATOR: {
                "base_life_years": 25,
                "degradation_factors": {
                    "vibration": {"weight": 0.35, "threshold": 4.5},
                    "temperature": {"weight": 0.25, "threshold": 80.0},
                    "running_hours": {"weight": 0.2, "threshold": 50000},
                    "electrical_stress": {"weight": 0.15, "threshold": 0.9},
                    "age": {"weight": 0.05, "threshold": 15.0}
                },
                "failure_modes": {
                    FailureMode.MECHANICAL_FAILURE: 0.4,
                    FailureMode.ELECTRICAL_FAILURE: 0.3,
                    FailureMode.THERMAL_FAILURE: 0.2,
                    FailureMode.FATIGUE_FAILURE: 0.1
                }
            },
            EquipmentType.TRANSMISSION_LINE: {
                "base_life_years": 40,
                "degradation_factors": {
                    "current_loading": {"weight": 0.3, "threshold": 0.8},
                    "weather_exposure": {"weight": 0.25, "threshold": 0.7},
                    "corrosion": {"weight": 0.2, "threshold": 0.6},
                    "mechanical_stress": {"weight": 0.2, "threshold": 0.8},
                    "age": {"weight": 0.05, "threshold": 25.0}
                },
                "failure_modes": {
                    FailureMode.CORROSION_FAILURE: 0.4,
                    FailureMode.MECHANICAL_FAILURE: 0.3,
                    FailureMode.ELECTRICAL_FAILURE: 0.2,
                    FailureMode.FATIGUE_FAILURE: 0.1
                }
            }
        }
    
    def _initialize_failure_models(self) -> Dict[EquipmentType, Dict[str, Any]]:
        """Initialize failure prediction models."""
        return {
            EquipmentType.TRANSFORMER: {
                "critical_parameters": {
                    "oil_temp_top": {"critical": 95.0, "warning": 85.0},
                    "winding_temp_1": {"critical": 120.0, "warning": 105.0},
                    "hydrogen_ppm": {"critical": 300.0, "warning": 150.0},
                    "acetylene_ppm": {"critical": 50.0, "warning": 35.0},
                    "insulation_resistance": {"critical": 500.0, "warning": 1000.0}
                },
                "failure_progression": {
                    "thermal_runaway": {"time_to_failure_hours": 24, "probability_increase": 0.8},
                    "insulation_breakdown": {"time_to_failure_hours": 72, "probability_increase": 0.6},
                    "oil_degradation": {"time_to_failure_hours": 168, "probability_increase": 0.4}
                }
            },
            EquipmentType.GENERATOR: {
                "critical_parameters": {
                    "vibration_x": {"critical": 7.1, "warning": 4.5},
                    "vibration_y": {"critical": 7.1, "warning": 4.5},
                    "bearing_temp_1": {"critical": 90.0, "warning": 80.0},
                    "bearing_temp_2": {"critical": 90.0, "warning": 80.0}
                },
                "failure_progression": {
                    "bearing_failure": {"time_to_failure_hours": 48, "probability_increase": 0.9},
                    "rotor_imbalance": {"time_to_failure_hours": 72, "probability_increase": 0.7},
                    "winding_failure": {"time_to_failure_hours": 96, "probability_increase": 0.5}
                }
            }
        }
    
    def _initialize_maintenance_costs(self) -> Dict[EquipmentType, Dict[str, Any]]:
        """Initialize maintenance cost models."""
        return {
            EquipmentType.TRANSFORMER: {
                MaintenanceType.PREVENTIVE: {"cost": 5000, "duration_hours": 8},
                MaintenanceType.PREDICTIVE: {"cost": 3000, "duration_hours": 4},
                MaintenanceType.CORRECTIVE: {"cost": 15000, "duration_hours": 24},
                MaintenanceType.EMERGENCY: {"cost": 50000, "duration_hours": 48}
            },
            EquipmentType.GENERATOR: {
                MaintenanceType.PREVENTIVE: {"cost": 8000, "duration_hours": 12},
                MaintenanceType.PREDICTIVE: {"cost": 4000, "duration_hours": 6},
                MaintenanceType.CORRECTIVE: {"cost": 25000, "duration_hours": 36},
                MaintenanceType.EMERGENCY: {"cost": 80000, "duration_hours": 72}
            },
            EquipmentType.TRANSMISSION_LINE: {
                MaintenanceType.PREVENTIVE: {"cost": 2000, "duration_hours": 6},
                MaintenanceType.PREDICTIVE: {"cost": 1500, "duration_hours": 3},
                MaintenanceType.CORRECTIVE: {"cost": 10000, "duration_hours": 16},
                MaintenanceType.EMERGENCY: {"cost": 30000, "duration_hours": 24}
            }
        }
    
    async def predict_remaining_useful_life(
        self,
        db: AsyncSession,
        equipment_id: str
    ) -> RULPrediction:
        """
        Predict remaining useful life for equipment.
        
        Args:
            db: Database session
            equipment_id: Equipment identifier
            
        Returns:
            RULPrediction: RUL prediction result
        """
        try:
            # Get equipment information
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
            if not equipment:
                raise ValueError(f"Equipment {equipment_id} not found")
            
            # Get model parameters
            model_params = self.rul_models.get(equipment.equipment_type)
            if not model_params:
                raise ValueError(f"No RUL model for equipment type {equipment.equipment_type}")
            
            # Calculate equipment age
            age_years = (datetime.utcnow() - equipment.installation_date).days / 365.25
            
            # Get recent measurements for degradation analysis
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(days=90)  # 3 months of data
            
            measurements = await EquipmentMeasurementCRUD.get_measurements_in_range(
                db, equipment_id, start_time, end_time
            )
            
            # Calculate degradation factors
            degradation_score = await self._calculate_degradation_score(
                equipment, measurements, model_params["degradation_factors"]
            )
            
            # Base RUL calculation using Weibull distribution
            base_life_years = model_params["base_life_years"]
            shape_parameter = 2.0  # Weibull shape parameter
            scale_parameter = base_life_years * 365.25  # Convert to days
            
            # Adjust for current age and degradation
            age_factor = (age_years / base_life_years) ** shape_parameter
            degradation_factor = 1.0 + degradation_score
            
            # Calculate remaining life
            remaining_life_days = (scale_parameter * (1 - age_factor)) / degradation_factor
            remaining_life_days = max(0, remaining_life_days)  # Cannot be negative
            
            # Determine most likely failure mode
            failure_mode = self._determine_failure_mode(
                equipment.equipment_type, measurements, model_params["failure_modes"]
            )
            
            # Calculate confidence based on data quality and quantity
            confidence = self._calculate_rul_confidence(measurements, age_years, base_life_years)
            
            # Calculate uncertainty range (±20% based on confidence)
            uncertainty_factor = 0.2 * (1 - confidence)
            min_days = remaining_life_days * (1 - uncertainty_factor)
            max_days = remaining_life_days * (1 + uncertainty_factor)
            
            # Identify contributing factors
            contributing_factors = self._identify_contributing_factors(
                equipment, measurements, model_params["degradation_factors"]
            )
            
            prediction = RULPrediction(
                equipment_id=equipment_id,
                prediction_date=datetime.utcnow(),
                remaining_life_days=remaining_life_days,
                confidence=confidence,
                failure_mode=failure_mode,
                contributing_factors=contributing_factors,
                uncertainty_range=(min_days, max_days)
            )
            
            logger.info(
                f"RUL prediction completed",
                equipment_id=equipment_id,
                remaining_days=remaining_life_days,
                confidence=confidence,
                failure_mode=failure_mode.value
            )
            
            return prediction
            
        except Exception as e:
            logger.error(
                f"Error predicting RUL",
                equipment_id=equipment_id,
                error=str(e)
            )
            raise
    
    async def predict_failure(
        self,
        db: AsyncSession,
        equipment_id: str,
        prediction_horizon_hours: int = 168  # 7 days
    ) -> Optional[FailurePrediction]:
        """
        Predict equipment failure within specified time horizon.
        
        Args:
            db: Database session
            equipment_id: Equipment identifier
            prediction_horizon_hours: Prediction time horizon in hours
            
        Returns:
            FailurePrediction or None if no failure predicted
        """
        try:
            # Get equipment information
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
            if not equipment:
                raise ValueError(f"Equipment {equipment_id} not found")
            
            # Get failure model parameters
            failure_model = self.failure_models.get(equipment.equipment_type)
            if not failure_model:
                return None
            
            # Get recent measurements
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=24)  # Last 24 hours
            
            measurements = await EquipmentMeasurementCRUD.get_measurements_in_range(
                db, equipment_id, start_time, end_time
            )
            
            if not measurements:
                return None
            
            # Analyze critical parameters
            critical_violations = self._analyze_critical_parameters(
                measurements, failure_model["critical_parameters"]
            )
            
            if not critical_violations:
                return None
            
            # Calculate failure probability
            failure_probability = self._calculate_failure_probability(
                critical_violations, failure_model["failure_progression"]
            )
            
            # Only proceed if probability is significant
            if failure_probability < 0.3:
                return None
            
            # Determine failure mode and timing
            failure_mode, time_to_failure_hours = self._determine_failure_timing(
                critical_violations, failure_model["failure_progression"]
            )
            
            # Check if failure is within prediction horizon
            if time_to_failure_hours > prediction_horizon_hours:
                return None
            
            # Calculate predicted failure time
            predicted_failure_time = datetime.utcnow() + timedelta(hours=time_to_failure_hours)
            
            # Determine warning level
            if time_to_failure_hours <= 72:
                warning_level = "72h"
            elif time_to_failure_hours <= 168:  # 7 days
                warning_level = "7d"
            else:
                warning_level = "30d"
            
            # Calculate confidence
            confidence = self._calculate_failure_confidence(
                critical_violations, len(measurements)
            )
            
            # Identify key indicators
            key_indicators = [
                {
                    "parameter": violation["parameter"],
                    "current_value": violation["current_value"],
                    "threshold": violation["threshold"],
                    "severity": violation["severity"]
                }
                for violation in critical_violations
            ]
            
            prediction = FailurePrediction(
                equipment_id=equipment_id,
                prediction_date=datetime.utcnow(),
                failure_probability=failure_probability,
                predicted_failure_time=predicted_failure_time,
                failure_mode=failure_mode,
                warning_level=warning_level,
                confidence=confidence,
                key_indicators=key_indicators
            )
            
            logger.warning(
                f"Failure prediction generated",
                equipment_id=equipment_id,
                failure_probability=failure_probability,
                time_to_failure_hours=time_to_failure_hours,
                warning_level=warning_level
            )
            
            return prediction
            
        except Exception as e:
            logger.error(
                f"Error predicting failure",
                equipment_id=equipment_id,
                error=str(e)
            )
            raise
    
    async def optimize_maintenance_schedule(
        self,
        db: AsyncSession,
        equipment_ids: List[str],
        planning_horizon_days: int = 90
    ) -> List[MaintenanceRecommendation]:
        """
        Optimize maintenance schedule for multiple equipment.
        
        Args:
            db: Database session
            equipment_ids: List of equipment identifiers
            planning_horizon_days: Planning horizon in days
            
        Returns:
            List of maintenance recommendations
        """
        try:
            recommendations = []
            
            for equipment_id in equipment_ids:
                # Get equipment information
                equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
                if not equipment:
                    continue
                
                # Get RUL prediction
                rul_prediction = await self.predict_remaining_useful_life(db, equipment_id)
                
                # Get failure prediction
                failure_prediction = await self.predict_failure(db, equipment_id)
                
                # Determine maintenance recommendations
                equipment_recommendations = await self._generate_maintenance_recommendations(
                    db, equipment, rul_prediction, failure_prediction, planning_horizon_days
                )
                
                recommendations.extend(equipment_recommendations)
            
            # Optimize schedule considering resource constraints
            optimized_recommendations = self._optimize_schedule_constraints(recommendations)
            
            logger.info(
                f"Maintenance schedule optimization completed",
                equipment_count=len(equipment_ids),
                recommendations=len(optimized_recommendations)
            )
            
            return optimized_recommendations
            
        except Exception as e:
            logger.error(
                f"Error optimizing maintenance schedule",
                error=str(e)
            )
            raise    
 
    async def _calculate_degradation_score(
        self,
        equipment: ProductionEquipment,
        measurements: List[EquipmentMeasurement],
        degradation_factors: Dict[str, Dict[str, float]]
    ) -> float:
        """Calculate overall degradation score based on multiple factors."""
        if not measurements:
            return 0.0
        
        total_score = 0.0
        total_weight = 0.0
        
        # Age factor
        age_years = (datetime.utcnow() - equipment.installation_date).days / 365.25
        age_threshold = degradation_factors.get("age", {}).get("threshold", 20.0)
        age_weight = degradation_factors.get("age", {}).get("weight", 0.05)
        
        if age_years > age_threshold:
            age_score = min((age_years - age_threshold) / age_threshold, 1.0)
            total_score += age_score * age_weight
        total_weight += age_weight
        
        # Temperature factor
        if "temperature" in degradation_factors:
            temp_values = [m.oil_temp_top or m.winding_temp_1 for m in measurements 
                          if m.oil_temp_top or m.winding_temp_1]
            if temp_values:
                avg_temp = sum(temp_values) / len(temp_values)
                temp_threshold = degradation_factors["temperature"]["threshold"]
                temp_weight = degradation_factors["temperature"]["weight"]
                
                if avg_temp > temp_threshold:
                    temp_score = min((avg_temp - temp_threshold) / temp_threshold, 1.0)
                    total_score += temp_score * temp_weight
                total_weight += temp_weight
        
        # Oil quality factor (for transformers)
        if "oil_quality" in degradation_factors:
            h2_values = [m.hydrogen_ppm for m in measurements if m.hydrogen_ppm]
            if h2_values:
                avg_h2 = sum(h2_values) / len(h2_values)
                h2_threshold = degradation_factors["oil_quality"]["threshold"]
                h2_weight = degradation_factors["oil_quality"]["weight"]
                
                if avg_h2 > h2_threshold:
                    h2_score = min((avg_h2 - h2_threshold) / h2_threshold, 1.0)
                    total_score += h2_score * h2_weight
                total_weight += h2_weight
        
        # Insulation factor
        if "insulation" in degradation_factors:
            insulation_values = [m.insulation_resistance for m in measurements if m.insulation_resistance]
            if insulation_values:
                avg_insulation = sum(insulation_values) / len(insulation_values)
                insulation_threshold = degradation_factors["insulation"]["threshold"]
                insulation_weight = degradation_factors["insulation"]["weight"]
                
                # Lower insulation resistance is worse
                if avg_insulation < insulation_threshold:
                    insulation_score = min((insulation_threshold - avg_insulation) / insulation_threshold, 1.0)
                    total_score += insulation_score * insulation_weight
                total_weight += insulation_weight
        
        # Vibration factor (for generators)
        if "vibration" in degradation_factors:
            vibration_values = []
            for m in measurements:
                if m.vibration_x and m.vibration_y:
                    vibration_values.append(max(m.vibration_x, m.vibration_y))
            
            if vibration_values:
                avg_vibration = sum(vibration_values) / len(vibration_values)
                vibration_threshold = degradation_factors["vibration"]["threshold"]
                vibration_weight = degradation_factors["vibration"]["weight"]
                
                if avg_vibration > vibration_threshold:
                    vibration_score = min((avg_vibration - vibration_threshold) / vibration_threshold, 1.0)
                    total_score += vibration_score * vibration_weight
                total_weight += vibration_weight
        
        # Load factor
        if "load_factor" in degradation_factors:
            load_values = [m.load_factor for m in measurements if m.load_factor]
            if load_values:
                avg_load = sum(load_values) / len(load_values)
                load_threshold = degradation_factors["load_factor"]["threshold"]
                load_weight = degradation_factors["load_factor"]["weight"]
                
                if avg_load > load_threshold:
                    load_score = min((avg_load - load_threshold) / (1.0 - load_threshold), 1.0)
                    total_score += load_score * load_weight
                total_weight += load_weight
        
        # Return normalized score
        return total_score / total_weight if total_weight > 0 else 0.0
    
    def _determine_failure_mode(
        self,
        equipment_type: EquipmentType,
        measurements: List[EquipmentMeasurement],
        failure_modes: Dict[FailureMode, float]
    ) -> FailureMode:
        """Determine most likely failure mode based on current conditions."""
        if not measurements:
            # Return most common failure mode for equipment type
            return max(failure_modes.keys(), key=lambda k: failure_modes[k])
        
        # Analyze measurements to determine failure mode
        latest_measurement = measurements[-1]
        
        if equipment_type == EquipmentType.TRANSFORMER:
            # Check for thermal issues
            if (latest_measurement.oil_temp_top and latest_measurement.oil_temp_top > 85) or \
               (latest_measurement.winding_temp_1 and latest_measurement.winding_temp_1 > 105):
                return FailureMode.THERMAL_FAILURE
            
            # Check for insulation issues
            if latest_measurement.insulation_resistance and latest_measurement.insulation_resistance < 1000:
                return FailureMode.INSULATION_FAILURE
            
            # Check for oil degradation
            if latest_measurement.hydrogen_ppm and latest_measurement.hydrogen_ppm > 150:
                return FailureMode.THERMAL_FAILURE
        
        elif equipment_type == EquipmentType.GENERATOR:
            # Check for mechanical issues
            if (latest_measurement.vibration_x and latest_measurement.vibration_x > 4.5) or \
               (latest_measurement.vibration_y and latest_measurement.vibration_y > 4.5):
                return FailureMode.MECHANICAL_FAILURE
            
            # Check for thermal issues
            if (latest_measurement.bearing_temp_1 and latest_measurement.bearing_temp_1 > 80) or \
               (latest_measurement.bearing_temp_2 and latest_measurement.bearing_temp_2 > 80):
                return FailureMode.THERMAL_FAILURE
        
        # Default to most common failure mode
        return max(failure_modes.keys(), key=lambda k: failure_modes[k])
    
    def _calculate_rul_confidence(
        self,
        measurements: List[EquipmentMeasurement],
        age_years: float,
        base_life_years: float
    ) -> float:
        """Calculate confidence in RUL prediction."""
        confidence = 0.5  # Base confidence
        
        # Data quality factor
        if len(measurements) > 100:
            confidence += 0.2
        elif len(measurements) > 50:
            confidence += 0.1
        
        # Age factor - more confident for equipment in middle of life
        age_ratio = age_years / base_life_years
        if 0.2 <= age_ratio <= 0.8:
            confidence += 0.2
        elif age_ratio > 0.8:
            confidence += 0.1
        
        # Data completeness factor
        complete_measurements = sum(1 for m in measurements if self._is_measurement_complete(m))
        completeness_ratio = complete_measurements / len(measurements) if measurements else 0
        confidence += 0.1 * completeness_ratio
        
        return min(confidence, 1.0)
    
    def _is_measurement_complete(self, measurement: EquipmentMeasurement) -> bool:
        """Check if measurement has all required fields."""
        required_fields = 0
        present_fields = 0
        
        # Check common fields
        for field in ['oil_temp_top', 'winding_temp_1', 'hydrogen_ppm', 'insulation_resistance',
                     'vibration_x', 'vibration_y', 'bearing_temp_1', 'bearing_temp_2', 'load_factor']:
            required_fields += 1
            if getattr(measurement, field, None) is not None:
                present_fields += 1
        
        return present_fields / required_fields > 0.7
    
    def _identify_contributing_factors(
        self,
        equipment: ProductionEquipment,
        measurements: List[EquipmentMeasurement],
        degradation_factors: Dict[str, Dict[str, float]]
    ) -> List[str]:
        """Identify factors contributing to equipment degradation."""
        factors = []
        
        if not measurements:
            return factors
        
        # Age factor
        age_years = (datetime.utcnow() - equipment.installation_date).days / 365.25
        age_threshold = degradation_factors.get("age", {}).get("threshold", 20.0)
        if age_years > age_threshold:
            factors.append(f"Equipment age ({age_years:.1f} years)")
        
        # Temperature factor
        if "temperature" in degradation_factors:
            temp_values = [m.oil_temp_top or m.winding_temp_1 for m in measurements 
                          if m.oil_temp_top or m.winding_temp_1]
            if temp_values:
                avg_temp = sum(temp_values) / len(temp_values)
                temp_threshold = degradation_factors["temperature"]["threshold"]
                if avg_temp > temp_threshold:
                    factors.append(f"High operating temperature ({avg_temp:.1f}°C)")
        
        # Oil quality factor
        if "oil_quality" in degradation_factors:
            h2_values = [m.hydrogen_ppm for m in measurements if m.hydrogen_ppm]
            if h2_values:
                avg_h2 = sum(h2_values) / len(h2_values)
                h2_threshold = degradation_factors["oil_quality"]["threshold"]
                if avg_h2 > h2_threshold:
                    factors.append(f"Oil degradation ({avg_h2:.1f} ppm H2)")
        
        # Insulation factor
        if "insulation" in degradation_factors:
            insulation_values = [m.insulation_resistance for m in measurements if m.insulation_resistance]
            if insulation_values:
                avg_insulation = sum(insulation_values) / len(insulation_values)
                insulation_threshold = degradation_factors["insulation"]["threshold"]
                if avg_insulation < insulation_threshold:
                    factors.append(f"Low insulation resistance ({avg_insulation:.0f} MΩ)")
        
        # Vibration factor
        if "vibration" in degradation_factors:
            vibration_values = []
            for m in measurements:
                if m.vibration_x and m.vibration_y:
                    vibration_values.append(max(m.vibration_x, m.vibration_y))
            
            if vibration_values:
                avg_vibration = sum(vibration_values) / len(vibration_values)
                vibration_threshold = degradation_factors["vibration"]["threshold"]
                if avg_vibration > vibration_threshold:
                    factors.append(f"High vibration levels ({avg_vibration:.1f} mm/s)")
        
        # Load factor
        if "load_factor" in degradation_factors:
            load_values = [m.load_factor for m in measurements if m.load_factor]
            if load_values:
                avg_load = sum(load_values) / len(load_values)
                load_threshold = degradation_factors["load_factor"]["threshold"]
                if avg_load > load_threshold:
                    factors.append(f"High load factor ({avg_load:.2f})")
        
        return factors
    
    def _analyze_critical_parameters(
        self,
        measurements: List[EquipmentMeasurement],
        critical_parameters: Dict[str, Dict[str, float]]
    ) -> List[Dict[str, Any]]:
        """Analyze measurements for critical parameter violations."""
        violations = []
        
        if not measurements:
            return violations
        
        latest_measurement = measurements[-1]
        
        for param_name, thresholds in critical_parameters.items():
            current_value = getattr(latest_measurement, param_name, None)
            if current_value is None:
                continue
            
            critical_threshold = thresholds["critical"]
            warning_threshold = thresholds["warning"]
            
            severity = None
            threshold_exceeded = None
            
            # Determine if parameter is "higher is worse" or "lower is worse"
            if param_name in ["insulation_resistance"]:
                # Lower is worse
                if current_value <= critical_threshold:
                    severity = "critical"
                    threshold_exceeded = critical_threshold
                elif current_value <= warning_threshold:
                    severity = "warning"
                    threshold_exceeded = warning_threshold
            else:
                # Higher is worse
                if current_value >= critical_threshold:
                    severity = "critical"
                    threshold_exceeded = critical_threshold
                elif current_value >= warning_threshold:
                    severity = "warning"
                    threshold_exceeded = warning_threshold
            
            if severity:
                violations.append({
                    "parameter": param_name,
                    "current_value": current_value,
                    "threshold": threshold_exceeded,
                    "severity": severity
                })
        
        return violations
    
    def _calculate_failure_probability(
        self,
        critical_violations: List[Dict[str, Any]],
        failure_progression: Dict[str, Dict[str, Any]]
    ) -> float:
        """Calculate overall failure probability based on critical violations."""
        if not critical_violations:
            return 0.0
        
        base_probability = 0.1  # 10% base probability
        
        for violation in critical_violations:
            severity = violation["severity"]
            
            if severity == "critical":
                base_probability += 0.4
            elif severity == "warning":
                base_probability += 0.2
        
        # Cap at 95%
        return min(base_probability, 0.95)
    
    def _determine_failure_timing(
        self,
        critical_violations: List[Dict[str, Any]],
        failure_progression: Dict[str, Dict[str, Any]]
    ) -> Tuple[FailureMode, float]:
        """Determine failure mode and timing based on violations."""
        if not critical_violations:
            return FailureMode.ELECTRICAL_FAILURE, 168.0  # Default 7 days
        
        # Find most severe violation
        critical_violations_sorted = sorted(
            critical_violations,
            key=lambda x: 1 if x["severity"] == "critical" else 0,
            reverse=True
        )
        
        most_severe = critical_violations_sorted[0]
        param_name = most_severe["parameter"]
        
        # Map parameter to failure mode and timing
        if "temp" in param_name:
            if "thermal_runaway" in failure_progression:
                return FailureMode.THERMAL_FAILURE, failure_progression["thermal_runaway"]["time_to_failure_hours"]
            return FailureMode.THERMAL_FAILURE, 24.0
        
        elif "insulation" in param_name:
            if "insulation_breakdown" in failure_progression:
                return FailureMode.INSULATION_FAILURE, failure_progression["insulation_breakdown"]["time_to_failure_hours"]
            return FailureMode.INSULATION_FAILURE, 72.0
        
        elif "vibration" in param_name:
            if "bearing_failure" in failure_progression:
                return FailureMode.MECHANICAL_FAILURE, failure_progression["bearing_failure"]["time_to_failure_hours"]
            return FailureMode.MECHANICAL_FAILURE, 48.0
        
        elif "bearing" in param_name:
            if "bearing_failure" in failure_progression:
                return FailureMode.MECHANICAL_FAILURE, failure_progression["bearing_failure"]["time_to_failure_hours"]
            return FailureMode.MECHANICAL_FAILURE, 48.0
        
        else:
            return FailureMode.ELECTRICAL_FAILURE, 72.0
    
    def _calculate_failure_confidence(
        self,
        critical_violations: List[Dict[str, Any]],
        measurement_count: int
    ) -> float:
        """Calculate confidence in failure prediction."""
        confidence = 0.5  # Base confidence
        
        # More violations increase confidence
        if len(critical_violations) >= 3:
            confidence += 0.3
        elif len(critical_violations) >= 2:
            confidence += 0.2
        elif len(critical_violations) >= 1:
            confidence += 0.1
        
        # More data increases confidence
        if measurement_count > 50:
            confidence += 0.2
        elif measurement_count > 20:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    async def _generate_maintenance_recommendations(
        self,
        db: AsyncSession,
        equipment: ProductionEquipment,
        rul_prediction: RULPrediction,
        failure_prediction: Optional[FailurePrediction],
        planning_horizon_days: int
    ) -> List[MaintenanceRecommendation]:
        """Generate maintenance recommendations for equipment."""
        recommendations = []
        
        # Get maintenance cost parameters
        cost_params = self.maintenance_costs.get(equipment.equipment_type, {})
        
        # Emergency maintenance if failure predicted within 72 hours
        if failure_prediction and failure_prediction.warning_level == "72h":
            recommendations.append(MaintenanceRecommendation(
                equipment_id=equipment.equipment_id,
                maintenance_type=MaintenanceType.EMERGENCY,
                recommended_date=datetime.utcnow() + timedelta(hours=12),
                priority=MaintenancePriority.CRITICAL,
                estimated_duration_hours=cost_params.get(MaintenanceType.EMERGENCY, {}).get("duration_hours", 48),
                estimated_cost=cost_params.get(MaintenanceType.EMERGENCY, {}).get("cost", 50000),
                risk_if_deferred=0.9,
                required_resources=["Emergency crew", "Replacement parts", "Mobile equipment"],
                maintenance_tasks=self._get_emergency_tasks(equipment.equipment_type, failure_prediction.failure_mode)
            ))
        
        # Corrective maintenance if failure predicted within 7 days
        elif failure_prediction and failure_prediction.warning_level == "7d":
            recommendations.append(MaintenanceRecommendation(
                equipment_id=equipment.equipment_id,
                maintenance_type=MaintenanceType.CORRECTIVE,
                recommended_date=datetime.utcnow() + timedelta(days=2),
                priority=MaintenancePriority.HIGH,
                estimated_duration_hours=cost_params.get(MaintenanceType.CORRECTIVE, {}).get("duration_hours", 24),
                estimated_cost=cost_params.get(MaintenanceType.CORRECTIVE, {}).get("cost", 15000),
                risk_if_deferred=0.7,
                required_resources=["Maintenance crew", "Spare parts", "Testing equipment"],
                maintenance_tasks=self._get_corrective_tasks(equipment.equipment_type, failure_prediction.failure_mode)
            ))
        
        # Predictive maintenance based on RUL
        elif rul_prediction.remaining_life_days < planning_horizon_days:
            priority = MaintenancePriority.HIGH if rul_prediction.remaining_life_days < 30 else MaintenancePriority.MEDIUM
            recommended_date = datetime.utcnow() + timedelta(days=max(7, rul_prediction.remaining_life_days * 0.8))
            
            recommendations.append(MaintenanceRecommendation(
                equipment_id=equipment.equipment_id,
                maintenance_type=MaintenanceType.PREDICTIVE,
                recommended_date=recommended_date,
                priority=priority,
                estimated_duration_hours=cost_params.get(MaintenanceType.PREDICTIVE, {}).get("duration_hours", 4),
                estimated_cost=cost_params.get(MaintenanceType.PREDICTIVE, {}).get("cost", 3000),
                risk_if_deferred=0.4,
                required_resources=["Maintenance crew", "Diagnostic equipment"],
                maintenance_tasks=self._get_predictive_tasks(equipment.equipment_type, rul_prediction.failure_mode)
            ))
        
        # Preventive maintenance for healthy equipment
        else:
            # Check last maintenance date
            last_maintenance = await MaintenanceRecordCRUD.get_latest_maintenance(db, equipment.equipment_id)
            
            if not last_maintenance or \
               (datetime.utcnow() - last_maintenance.completion_date).days > 180:
                
                recommendations.append(MaintenanceRecommendation(
                    equipment_id=equipment.equipment_id,
                    maintenance_type=MaintenanceType.PREVENTIVE,
                    recommended_date=datetime.utcnow() + timedelta(days=30),
                    priority=MaintenancePriority.LOW,
                    estimated_duration_hours=cost_params.get(MaintenanceType.PREVENTIVE, {}).get("duration_hours", 8),
                    estimated_cost=cost_params.get(MaintenanceType.PREVENTIVE, {}).get("cost", 5000),
                    risk_if_deferred=0.2,
                    required_resources=["Maintenance crew", "Standard tools"],
                    maintenance_tasks=self._get_preventive_tasks(equipment.equipment_type)
                ))
        
        return recommendations
    
    def _optimize_schedule_constraints(
        self,
        recommendations: List[MaintenanceRecommendation]
    ) -> List[MaintenanceRecommendation]:
        """Optimize maintenance schedule considering resource constraints."""
        # Sort by priority and date
        recommendations.sort(key=lambda x: (
            {"critical": 0, "high": 1, "medium": 2, "low": 3, "routine": 4}[x.priority.value],
            x.recommended_date
        ))
        
        # Simple resource constraint handling
        # In a real implementation, this would be more sophisticated
        optimized = []
        scheduled_dates = {}
        
        for rec in recommendations:
            # Check if date conflicts with existing schedule
            date_key = rec.recommended_date.date()
            
            if date_key not in scheduled_dates:
                scheduled_dates[date_key] = []
            
            # Limit concurrent maintenance activities
            if len(scheduled_dates[date_key]) < 3:  # Max 3 activities per day
                scheduled_dates[date_key].append(rec)
                optimized.append(rec)
            else:
                # Reschedule to next available date
                new_date = rec.recommended_date + timedelta(days=1)
                rec.recommended_date = new_date
                
                new_date_key = new_date.date()
                if new_date_key not in scheduled_dates:
                    scheduled_dates[new_date_key] = []
                
                scheduled_dates[new_date_key].append(rec)
                optimized.append(rec)
        
        return optimized
    
    def _get_emergency_tasks(self, equipment_type: EquipmentType, failure_mode: FailureMode) -> List[str]:
        """Get emergency maintenance tasks for equipment type and failure mode."""
        tasks = {
            EquipmentType.TRANSFORMER: {
                FailureMode.THERMAL_FAILURE: [
                    "Immediate shutdown and isolation",
                    "Emergency cooling system activation",
                    "Oil temperature monitoring",
                    "Thermal imaging inspection",
                    "Oil sampling and analysis",
                    "Cooling system repair/replacement"
                ],
                FailureMode.INSULATION_FAILURE: [
                    "Immediate de-energization",
                    "Insulation resistance testing",
                    "Partial discharge testing",
                    "Oil dielectric strength testing",
                    "Winding inspection",
                    "Insulation system replacement"
                ]
            },
            EquipmentType.GENERATOR: {
                FailureMode.MECHANICAL_FAILURE: [
                    "Emergency shutdown",
                    "Vibration analysis",
                    "Bearing inspection",
                    "Rotor balance check",
                    "Coupling alignment",
                    "Bearing replacement"
                ],
                FailureMode.THERMAL_FAILURE: [
                    "Immediate shutdown",
                    "Cooling system inspection",
                    "Bearing temperature monitoring",
                    "Lubrication system check",
                    "Heat exchanger cleaning",
                    "Cooling system repair"
                ]
            }
        }
        
        return tasks.get(equipment_type, {}).get(failure_mode, ["Emergency inspection", "Safety assessment"])
    
    def _get_corrective_tasks(self, equipment_type: EquipmentType, failure_mode: FailureMode) -> List[str]:
        """Get corrective maintenance tasks for equipment type and failure mode."""
        tasks = {
            EquipmentType.TRANSFORMER: {
                FailureMode.THERMAL_FAILURE: [
                    "Oil temperature analysis",
                    "Cooling system inspection",
                    "Load tap changer maintenance",
                    "Oil filtration and treatment",
                    "Thermal protection calibration"
                ],
                FailureMode.INSULATION_FAILURE: [
                    "Insulation resistance testing",
                    "Oil dielectric testing",
                    "Partial discharge measurement",
                    "Bushing inspection",
                    "Insulation drying"
                ]
            },
            EquipmentType.GENERATOR: {
                FailureMode.MECHANICAL_FAILURE: [
                    "Vibration monitoring setup",
                    "Bearing lubrication",
                    "Coupling inspection",
                    "Foundation check",
                    "Balancing correction"
                ],
                FailureMode.THERMAL_FAILURE: [
                    "Cooling system maintenance",
                    "Bearing lubrication",
                    "Air filter replacement",
                    "Heat exchanger cleaning",
                    "Temperature sensor calibration"
                ]
            }
        }
        
        return tasks.get(equipment_type, {}).get(failure_mode, ["Detailed inspection", "Performance testing"])
    
    def _get_predictive_tasks(self, equipment_type: EquipmentType, failure_mode: FailureMode) -> List[str]:
        """Get predictive maintenance tasks for equipment type and failure mode."""
        tasks = {
            EquipmentType.TRANSFORMER: [
                "Oil analysis and testing",
                "Thermal imaging inspection",
                "Partial discharge testing",
                "Insulation resistance measurement",
                "Load tap changer operation check",
                "Cooling system performance test"
            ],
            EquipmentType.GENERATOR: [
                "Vibration analysis",
                "Bearing temperature monitoring",
                "Lubrication analysis",
                "Electrical testing",
                "Performance efficiency test",
                "Cooling system inspection"
            ],
            EquipmentType.TRANSMISSION_LINE: [
                "Visual inspection",
                "Thermal imaging",
                "Corona discharge detection",
                "Conductor sag measurement",
                "Insulator testing",
                "Right-of-way inspection"
            ]
        }
        
        return tasks.get(equipment_type, ["Condition assessment", "Performance monitoring"])
    
    def _get_preventive_tasks(self, equipment_type: EquipmentType) -> List[str]:
        """Get preventive maintenance tasks for equipment type."""
        tasks = {
            EquipmentType.TRANSFORMER: [
                "Routine oil sampling",
                "Visual inspection",
                "Cooling system check",
                "Load tap changer lubrication",
                "Bushing cleaning",
                "Protection system test"
            ],
            EquipmentType.GENERATOR: [
                "Lubrication service",
                "Air filter replacement",
                "Cooling system cleaning",
                "Electrical connection check",
                "Vibration monitoring",
                "Performance test"
            ],
            EquipmentType.TRANSMISSION_LINE: [
                "Visual patrol inspection",
                "Vegetation management",
                "Hardware tightening",
                "Insulator cleaning",
                "Grounding system check",
                "Access road maintenance"
            ]
        }
        
        return tasks.get(equipment_type, ["Routine inspection", "Basic maintenance"])