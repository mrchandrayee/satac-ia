"""
Tests for predictive maintenance algorithms.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

from ..app.services.predictive_maintenance.predictive_algorithms import (
    PredictiveMaintenanceAlgorithms,
    RULPrediction,
    FailurePrediction,
    MaintenanceRecommendation,
    FailureMode,
    MaintenancePriority
)
from ..app.models.production_equipment import (
    ProductionEquipment,
    EquipmentMeasurement,
    EquipmentType,
    EquipmentStatus,
    VoltageLevel,
    MaintenanceType
)


@pytest.fixture
def predictive_algorithms():
    """Create predictive algorithms instance."""
    return PredictiveMaintenanceAlgorithms()


@pytest.fixture
def sample_transformer():
    """Create sample transformer equipment."""
    return ProductionEquipment(
        equipment_id="TRANS_001",
        equipment_type=EquipmentType.TRANSFORMER,
        equipment_name="Main Transformer 1",
        manufacturer="ABB",
        model="ONAN-150MVA",
        serial_number="TF001-2020",
        installation_date=datetime(2020, 1, 1),
        substation_name="Main Substation",
        rated_voltage=33.0,
        rated_power=150.0,
        voltage_level=VoltageLevel.HIGH_VOLTAGE,
        status=EquipmentStatus.OPERATIONAL,
        criticality_level=1
    )


@pytest.fixture
def sample_measurements():
    """Create sample equipment measurements."""
    base_time = datetime.utcnow() - timedelta(days=30)
    measurements = []
    
    for i in range(100):
        measurement = EquipmentMeasurement(
            equipment_id="TRANS_001",
            timestamp=base_time + timedelta(hours=i * 6),
            voltage_l1=33000.0 + (i % 10) * 100,
            voltage_l2=33000.0 + (i % 8) * 120,
            voltage_l3=33000.0 + (i % 12) * 80,
            current_l1=500.0 + (i % 15) * 10,
            current_l2=500.0 + (i % 12) * 12,
            current_l3=500.0 + (i % 18) * 8,
            active_power=25.0 + (i % 5) * 2,
            reactive_power=8.0 + (i % 3) * 1,
            frequency=50.0 + (i % 7) * 0.1,
            winding_temp_1=75.0 + (i % 20) * 2,
            oil_temp_top=65.0 + (i % 15) * 1.5,
            ambient_temperature=25.0 + (i % 10) * 2,
            hydrogen_ppm=100.0 + (i % 25) * 5,
            insulation_resistance=2000.0 - (i % 30) * 20,
            load_factor=0.7 + (i % 10) * 0.02,
            power_factor=0.95 + (i % 8) * 0.005,
            measurement_source="test"
        )
        measurements.append(measurement)
    
    return measurements


@pytest.mark.asyncio
async def test_rul_prediction_normal_conditions(predictive_algorithms, sample_transformer, sample_measurements):
    """Test RUL prediction for equipment in normal conditions."""
    
    # Mock database session and CRUD operations
    db_mock = AsyncMock()
    
    # Mock CRUD calls
    with pytest.mock.patch('..app.crud.production_equipment.ProductionEquipmentCRUD.get_equipment_by_id') as mock_get_equipment:
        with pytest.mock.patch('..app.crud.production_equipment.EquipmentMeasurementCRUD.get_measurements_in_range') as mock_get_measurements:
            
            mock_get_equipment.return_value = sample_transformer
            mock_get_measurements.return_value = sample_measurements
            
            # Test RUL prediction
            rul_prediction = await predictive_algorithms.predict_remaining_useful_life(
                db_mock, "TRANS_001"
            )
            
            # Verify prediction structure
            assert isinstance(rul_prediction, RULPrediction)
            assert rul_prediction.equipment_id == "TRANS_001"
            assert rul_prediction.remaining_life_days > 0
            assert 0 <= rul_prediction.confidence <= 1
            assert isinstance(rul_prediction.failure_mode, FailureMode)
            assert len(rul_prediction.contributing_factors) >= 0
            assert len(rul_prediction.uncertainty_range) == 2
            
            # For a 4-year-old transformer with normal conditions, 
            # should have significant remaining life
            assert rul_prediction.remaining_life_days > 1000  # More than 3 years


@pytest.mark.asyncio
async def test_failure_prediction_critical_conditions(predictive_algorithms, sample_transformer):
    """Test failure prediction for equipment with critical conditions."""
    
    # Create critical measurements
    critical_measurements = [
        EquipmentMeasurement(
            equipment_id="TRANS_001",
            timestamp=datetime.utcnow() - timedelta(hours=1),
            oil_temp_top=98.0,  # Critical temperature
            winding_temp_1=125.0,  # Critical temperature
            hydrogen_ppm=350.0,  # Critical gas level
            insulation_resistance=400.0,  # Critical insulation
            measurement_source="test"
        )
    ]
    
    db_mock = AsyncMock()
    
    with pytest.mock.patch('..app.crud.production_equipment.ProductionEquipmentCRUD.get_equipment_by_id') as mock_get_equipment:
        with pytest.mock.patch('..app.crud.production_equipment.EquipmentMeasurementCRUD.get_measurements_in_range') as mock_get_measurements:
            
            mock_get_equipment.return_value = sample_transformer
            mock_get_measurements.return_value = critical_measurements
            
            # Test failure prediction
            failure_prediction = await predictive_algorithms.predict_failure(
                db_mock, "TRANS_001"
            )
            
            # Should detect failure risk
            assert failure_prediction is not None
            assert isinstance(failure_prediction, FailurePrediction)
            assert failure_prediction.equipment_id == "TRANS_001"
            assert failure_prediction.failure_probability >= 0.3
            assert failure_prediction.warning_level in ["72h", "7d", "30d"]
            assert len(failure_prediction.key_indicators) > 0
            
            # Should predict thermal failure due to high temperatures
            assert failure_prediction.failure_mode in [FailureMode.THERMAL_FAILURE, FailureMode.INSULATION_FAILURE]


@pytest.mark.asyncio
async def test_maintenance_schedule_optimization(predictive_algorithms, sample_transformer, sample_measurements):
    """Test maintenance schedule optimization."""
    
    db_mock = AsyncMock()
    
    with pytest.mock.patch('..app.crud.production_equipment.ProductionEquipmentCRUD.get_equipment_by_id') as mock_get_equipment:
        with pytest.mock.patch('..app.crud.production_equipment.EquipmentMeasurementCRUD.get_measurements_in_range') as mock_get_measurements:
            with pytest.mock.patch('..app.crud.production_equipment.MaintenanceRecordCRUD.get_latest_maintenance') as mock_get_maintenance:
                
                mock_get_equipment.return_value = sample_transformer
                mock_get_measurements.return_value = sample_measurements
                mock_get_maintenance.return_value = None  # No recent maintenance
                
                # Test maintenance optimization
                recommendations = await predictive_algorithms.optimize_maintenance_schedule(
                    db_mock, ["TRANS_001"], planning_horizon_days=90
                )
                
                # Should generate recommendations
                assert len(recommendations) > 0
                
                for rec in recommendations:
                    assert isinstance(rec, MaintenanceRecommendation)
                    assert rec.equipment_id == "TRANS_001"
                    assert isinstance(rec.maintenance_type, MaintenanceType)
                    assert isinstance(rec.priority, MaintenancePriority)
                    assert rec.estimated_duration_hours > 0
                    assert rec.estimated_cost > 0
                    assert 0 <= rec.risk_if_deferred <= 1
                    assert len(rec.required_resources) > 0
                    assert len(rec.maintenance_tasks) > 0


def test_degradation_score_calculation(predictive_algorithms, sample_transformer, sample_measurements):
    """Test degradation score calculation."""
    
    # Get model parameters for transformer
    model_params = predictive_algorithms.rul_models[EquipmentType.TRANSFORMER]
    degradation_factors = model_params["degradation_factors"]
    
    # Calculate degradation score
    degradation_score = asyncio.run(
        predictive_algorithms._calculate_degradation_score(
            sample_transformer, sample_measurements, degradation_factors
        )
    )
    
    # Should return a valid score
    assert isinstance(degradation_score, float)
    assert 0 <= degradation_score <= 2.0  # Can exceed 1.0 for severe degradation


def test_failure_mode_determination(predictive_algorithms, sample_measurements):
    """Test failure mode determination logic."""
    
    # Test with transformer failure modes
    failure_modes = {
        FailureMode.INSULATION_FAILURE: 0.4,
        FailureMode.THERMAL_FAILURE: 0.3,
        FailureMode.MECHANICAL_FAILURE: 0.2,
        FailureMode.CORROSION_FAILURE: 0.1
    }
    
    # Test with normal measurements
    failure_mode = predictive_algorithms._determine_failure_mode(
        EquipmentType.TRANSFORMER, sample_measurements, failure_modes
    )
    
    assert isinstance(failure_mode, FailureMode)
    assert failure_mode in failure_modes.keys()
    
    # Test with high temperature measurements
    high_temp_measurements = [
        EquipmentMeasurement(
            equipment_id="TRANS_001",
            timestamp=datetime.utcnow(),
            oil_temp_top=95.0,  # High temperature
            winding_temp_1=110.0,  # High temperature
            measurement_source="test"
        )
    ]
    
    failure_mode_thermal = predictive_algorithms._determine_failure_mode(
        EquipmentType.TRANSFORMER, high_temp_measurements, failure_modes
    )
    
    assert failure_mode_thermal == FailureMode.THERMAL_FAILURE


def test_critical_parameter_analysis(predictive_algorithms):
    """Test critical parameter violation analysis."""
    
    # Create measurement with critical violations
    critical_measurement = EquipmentMeasurement(
        equipment_id="TRANS_001",
        timestamp=datetime.utcnow(),
        oil_temp_top=98.0,  # Above critical threshold (95°C)
        winding_temp_1=125.0,  # Above critical threshold (120°C)
        hydrogen_ppm=350.0,  # Above critical threshold (300 ppm)
        insulation_resistance=400.0,  # Below critical threshold (500 MΩ)
        measurement_source="test"
    )
    
    # Get critical parameters for transformer
    failure_model = predictive_algorithms.failure_models[EquipmentType.TRANSFORMER]
    critical_parameters = failure_model["critical_parameters"]
    
    # Analyze violations
    violations = predictive_algorithms._analyze_critical_parameters(
        [critical_measurement], critical_parameters
    )
    
    # Should detect multiple violations
    assert len(violations) > 0
    
    for violation in violations:
        assert "parameter" in violation
        assert "current_value" in violation
        assert "threshold" in violation
        assert "severity" in violation
        assert violation["severity"] in ["warning", "critical"]


def test_maintenance_task_generation(predictive_algorithms):
    """Test maintenance task generation for different scenarios."""
    
    # Test emergency tasks
    emergency_tasks = predictive_algorithms._get_emergency_tasks(
        EquipmentType.TRANSFORMER, FailureMode.THERMAL_FAILURE
    )
    
    assert len(emergency_tasks) > 0
    assert any("shutdown" in task.lower() for task in emergency_tasks)
    assert any("cooling" in task.lower() for task in emergency_tasks)
    
    # Test corrective tasks
    corrective_tasks = predictive_algorithms._get_corrective_tasks(
        EquipmentType.TRANSFORMER, FailureMode.INSULATION_FAILURE
    )
    
    assert len(corrective_tasks) > 0
    assert any("insulation" in task.lower() for task in corrective_tasks)
    assert any("testing" in task.lower() for task in corrective_tasks)
    
    # Test predictive tasks
    predictive_tasks = predictive_algorithms._get_predictive_tasks(
        EquipmentType.GENERATOR, FailureMode.MECHANICAL_FAILURE
    )
    
    assert len(predictive_tasks) > 0
    assert any("vibration" in task.lower() for task in predictive_tasks)
    
    # Test preventive tasks
    preventive_tasks = predictive_algorithms._get_preventive_tasks(
        EquipmentType.TRANSMISSION_LINE
    )
    
    assert len(preventive_tasks) > 0
    assert any("inspection" in task.lower() for task in preventive_tasks)


def test_confidence_calculation(predictive_algorithms, sample_measurements):
    """Test confidence calculation for predictions."""
    
    # Test RUL confidence
    confidence = predictive_algorithms._calculate_rul_confidence(
        sample_measurements, age_years=4.0, base_life_years=30.0
    )
    
    assert 0 <= confidence <= 1
    assert confidence > 0.5  # Should have reasonable confidence with good data
    
    # Test failure confidence
    critical_violations = [
        {"parameter": "oil_temp_top", "severity": "critical"},
        {"parameter": "winding_temp_1", "severity": "warning"}
    ]
    
    failure_confidence = predictive_algorithms._calculate_failure_confidence(
        critical_violations, len(sample_measurements)
    )
    
    assert 0 <= failure_confidence <= 1
    assert failure_confidence > 0.5  # Should have good confidence with violations and data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])