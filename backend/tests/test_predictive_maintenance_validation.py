"""
Test suite for predictive maintenance validation framework.
Tests the accuracy validation of RUL predictions, failure predictions, and maintenance scheduling.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

from app.services.predictive_maintenance.validation_framework import (
    PredictiveMaintenanceValidator,
    ValidationResult,
    ValidationMetric,
    RULValidationCase,
    FailureValidationCase,
    MaintenanceScheduleValidationCase
)
from app.models.production_equipment import (
    ProductionEquipment,
    MaintenanceRecord,
    MaintenanceType,
    EquipmentType,
    EquipmentStatus,
    VoltageLevel
)


class TestPredictiveMaintenanceValidator:
    """Test cases for PredictiveMaintenanceValidator."""
    
    @pytest.fixture
    def validator(self):
        """Create a validator instance for testing."""
        return PredictiveMaintenanceValidator()
    
    @pytest.fixture
    def sample_equipment(self):
        """Create sample equipment for testing."""
        return ProductionEquipment(
            equipment_id="TEST-TRF-001",
            equipment_name="Test Transformer 1",
            equipment_type=EquipmentType.TRANSFORMER,
            substation_name="Test Substation",
            voltage_level=VoltageLevel.HIGH_VOLTAGE,
            status=EquipmentStatus.OPERATIONAL,
            criticality_level=2,
            maintenance_interval_days=90
        )
    
    @pytest.fixture
    def sample_rul_cases(self):
        """Create sample RUL validation cases."""
        return [
            RULValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 1, 1),
                predicted_rul_days=45.0,
                actual_failure_date=datetime(2024, 2, 20),
                actual_rul_days=50.0,
                confidence=0.85
            ),
            RULValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 3, 1),
                predicted_rul_days=30.0,
                actual_failure_date=datetime(2024, 3, 25),
                actual_rul_days=24.0,
                confidence=0.90
            ),
            RULValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 5, 1),
                predicted_rul_days=60.0,
                actual_failure_date=datetime(2024, 6, 15),
                actual_rul_days=45.0,
                confidence=0.80
            )
        ]
    
    @pytest.fixture
    def sample_failure_cases(self):
        """Create sample failure validation cases."""
        return [
            FailureValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 1, 1),
                predicted_failure=True,
                predicted_failure_time=datetime(2024, 1, 4),
                actual_failure_occurred=True,
                actual_failure_time=datetime(2024, 1, 3),
                prediction_horizon_hours=72
            ),
            FailureValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 2, 1),
                predicted_failure=False,
                predicted_failure_time=None,
                actual_failure_occurred=False,
                actual_failure_time=None,
                prediction_horizon_hours=72
            ),
            FailureValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 3, 1),
                predicted_failure=True,
                predicted_failure_time=datetime(2024, 3, 4),
                actual_failure_occurred=False,
                actual_failure_time=None,
                prediction_horizon_hours=72
            ),
            FailureValidationCase(
                equipment_id="TEST-TRF-001",
                prediction_date=datetime(2024, 4, 1),
                predicted_failure=False,
                predicted_failure_time=None,
                actual_failure_occurred=True,
                actual_failure_time=datetime(2024, 4, 2),
                prediction_horizon_hours=72
            )
        ]
    
    def test_validator_initialization(self, validator):
        """Test validator initialization."""
        assert validator is not None
        assert validator.algorithms is not None
        assert validator.health_monitor is not None
        assert len(validator.validation_results) == 0
        assert ValidationMetric.ACCURACY in validator.thresholds
        assert validator.thresholds[ValidationMetric.ACCURACY] == 0.85
    
    def test_rul_mae_calculation(self, validator, sample_rul_cases):
        """Test RUL Mean Absolute Error calculation."""
        mae = validator._calculate_rul_mae(sample_rul_cases)
        
        # Expected MAE: (|45-50| + |30-24| + |60-45|) / 3 = (5 + 6 + 15) / 3 = 8.67
        expected_mae = (5.0 + 6.0 + 15.0) / 3
        assert abs(mae - expected_mae) < 0.01
    
    def test_rul_rmse_calculation(self, validator, sample_rul_cases):
        """Test RUL Root Mean Square Error calculation."""
        rmse = validator._calculate_rul_rmse(sample_rul_cases)
        
        # Expected RMSE: sqrt((5^2 + 6^2 + 15^2) / 3) = sqrt((25 + 36 + 225) / 3) = sqrt(95.33) ≈ 9.76
        expected_rmse = ((5.0**2 + 6.0**2 + 15.0**2) / 3) ** 0.5
        assert abs(rmse - expected_rmse) < 0.01
    
    def test_rul_mape_calculation(self, validator, sample_rul_cases):
        """Test RUL Mean Absolute Percentage Error calculation."""
        mape = validator._calculate_rul_mape(sample_rul_cases)
        
        # Expected MAPE: (|45-50|/50 + |30-24|/24 + |60-45|/45) / 3 = (0.1 + 0.25 + 0.333) / 3 ≈ 0.228
        expected_mape = (5.0/50.0 + 6.0/24.0 + 15.0/45.0) / 3
        assert abs(mape - expected_mape) < 0.01
    
    def test_failure_confusion_matrix(self, validator, sample_failure_cases):
        """Test failure prediction confusion matrix calculation."""
        tp, fp, tn, fn = validator._calculate_failure_confusion_matrix(sample_failure_cases)
        
        # From sample cases:
        # Case 1: predicted=True, actual=True -> TP
        # Case 2: predicted=False, actual=False -> TN
        # Case 3: predicted=True, actual=False -> FP
        # Case 4: predicted=False, actual=True -> FN
        assert tp == 1  # True Positives
        assert fp == 1  # False Positives
        assert tn == 1  # True Negatives
        assert fn == 1  # False Negatives
    
    def test_failure_prediction_metrics(self, validator, sample_failure_cases):
        """Test failure prediction accuracy metrics."""
        tp, fp, tn, fn = validator._calculate_failure_confusion_matrix(sample_failure_cases)
        
        # Calculate metrics
        accuracy = (tp + tn) / (tp + fp + tn + fn)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        # Expected values
        assert accuracy == 0.5  # (1+1)/(1+1+1+1) = 2/4 = 0.5
        assert precision == 0.5  # 1/(1+1) = 1/2 = 0.5
        assert recall == 0.5     # 1/(1+1) = 1/2 = 0.5
        assert f1_score == 0.5   # 2*(0.5*0.5)/(0.5+0.5) = 0.5/1 = 0.5
    
    @pytest.mark.asyncio
    async def test_validate_rul_predictions(self, validator, sample_equipment):
        """Test RUL prediction validation."""
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with patch('app.services.predictive_maintenance.validation_framework.ProductionEquipmentCRUD.get_equipment_by_id', 
                   return_value=sample_equipment):
            with patch.object(validator, '_generate_rul_validation_cases', 
                             return_value=[
                                 RULValidationCase(
                                     equipment_id="TEST-TRF-001",
                                     prediction_date=datetime(2024, 1, 1),
                                     predicted_rul_days=45.0,
                                     actual_failure_date=datetime(2024, 2, 20),
                                     actual_rul_days=50.0,
                                     confidence=0.85
                                 )
                             ]):
                results = await validator.validate_rul_predictions(
                    db_mock, ["TEST-TRF-001"], 365
                )
        
        # Verify results
        assert len(results) == 3  # MAE, RMSE, MAPE
        assert all(isinstance(result, ValidationResult) for result in results)
        assert any(result.metric == ValidationMetric.MAE for result in results)
        assert any(result.metric == ValidationMetric.RMSE for result in results)
        assert any(result.metric == ValidationMetric.MAPE for result in results)
    
    @pytest.mark.asyncio
    async def test_validate_failure_predictions(self, validator, sample_equipment):
        """Test failure prediction validation."""
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with patch('app.services.predictive_maintenance.validation_framework.ProductionEquipmentCRUD.get_equipment_by_id', 
                   return_value=sample_equipment):
            with patch.object(validator, '_generate_failure_validation_cases', 
                             return_value=[
                                 FailureValidationCase(
                                     equipment_id="TEST-TRF-001",
                                     prediction_date=datetime(2024, 1, 1),
                                     predicted_failure=True,
                                     predicted_failure_time=datetime(2024, 1, 4),
                                     actual_failure_occurred=True,
                                     actual_failure_time=datetime(2024, 1, 3),
                                     prediction_horizon_hours=72
                                 )
                             ]):
                results = await validator.validate_failure_predictions(
                    db_mock, ["TEST-TRF-001"], 365, 72
                )
        
        # Verify results
        assert len(results) == 4  # Accuracy, Precision, Recall, F1 Score
        assert all(isinstance(result, ValidationResult) for result in results)
        assert any(result.metric == ValidationMetric.ACCURACY for result in results)
        assert any(result.metric == ValidationMetric.PRECISION for result in results)
        assert any(result.metric == ValidationMetric.RECALL for result in results)
        assert any(result.metric == ValidationMetric.F1_SCORE for result in results)
    
    @pytest.mark.asyncio
    async def test_validate_maintenance_scheduling(self, validator, sample_equipment):
        """Test maintenance scheduling validation."""
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with patch('app.services.predictive_maintenance.validation_framework.ProductionEquipmentCRUD.get_equipment_by_id', 
                   return_value=sample_equipment):
            with patch.object(validator, '_generate_schedule_validation_cases', 
                             return_value=[
                                 MaintenanceScheduleValidationCase(
                                     equipment_ids=["TEST-TRF-001"],
                                     planning_horizon_days=90,
                                     recommended_schedule=[],
                                     actual_maintenance_performed=[],
                                     resource_constraints={},
                                     cost_effectiveness=0.85
                                 )
                             ]):
                results = await validator.validate_maintenance_scheduling(
                    db_mock, ["TEST-TRF-001"], 180
                )
        
        # Verify results
        assert len(results) == 2  # Schedule adherence, Cost effectiveness
        assert all(isinstance(result, ValidationResult) for result in results)
        assert any("Schedule Adherence" in result.test_name for result in results)
        assert any("Cost Optimization" in result.test_name for result in results)
    
    @pytest.mark.asyncio
    async def test_validate_equipment_health_monitoring(self, validator, sample_equipment):
        """Test equipment health monitoring validation."""
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with patch('app.services.predictive_maintenance.validation_framework.ProductionEquipmentCRUD.get_equipment_by_id', 
                   return_value=sample_equipment):
            with patch.object(validator, '_validate_anomaly_detection', return_value=0.87):
                with patch.object(validator, '_validate_health_scoring', return_value=0.92):
                    results = await validator.validate_equipment_health_monitoring(
                        db_mock, ["TEST-TRF-001"], 90
                    )
        
        # Verify results
        assert len(results) == 2  # Anomaly detection, Health scoring
        assert all(isinstance(result, ValidationResult) for result in results)
        assert any("Anomaly Detection" in result.test_name for result in results)
        assert any("Health Scoring" in result.test_name for result in results)
    
    def test_validation_summary(self, validator):
        """Test validation summary generation."""
        # Add some mock results
        validator.validation_results = [
            ValidationResult(
                test_name="Test 1",
                metric=ValidationMetric.ACCURACY,
                value=0.90,
                threshold=0.85,
                passed=True,
                details={},
                timestamp=datetime.utcnow()
            ),
            ValidationResult(
                test_name="Test 2",
                metric=ValidationMetric.PRECISION,
                value=0.75,
                threshold=0.80,
                passed=False,
                details={},
                timestamp=datetime.utcnow()
            )
        ]
        
        summary = validator.get_validation_summary()
        
        assert summary["total_tests"] == 2
        assert summary["passed_tests"] == 1
        assert summary["failed_tests"] == 1
        assert summary["overall_pass_rate"] == 0.5
        assert len(summary["results"]) == 2
    
    def test_empty_validation_summary(self, validator):
        """Test validation summary with no results."""
        summary = validator.get_validation_summary()
        
        assert summary["total_tests"] == 0
        assert summary["passed_tests"] == 0
        assert summary["failed_tests"] == 0
        assert summary["overall_pass_rate"] == 0.0
        assert len(summary["results"]) == 0


def test_validation_framework_integration():
    """Integration test for the validation framework."""
    print("Testing Predictive Maintenance Validation Framework")
    print("=" * 55)
    
    # Test 1: Import validation framework
    try:
        from app.services.predictive_maintenance.validation_framework import (
            PredictiveMaintenanceValidator,
            ValidationResult,
            ValidationMetric
        )
        print("✓ Validation framework imports successful")
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        return False
    
    # Test 2: Initialize validator
    try:
        validator = PredictiveMaintenanceValidator()
        print("✓ PredictiveMaintenanceValidator initialized")
    except Exception as e:
        print(f"✗ Validator initialization failed: {e}")
        return False
    
    # Test 3: Test metric calculations
    try:
        # Test RUL validation cases
        rul_cases = [
            RULValidationCase(
                equipment_id="TEST-001",
                prediction_date=datetime.now(),
                predicted_rul_days=45.0,
                actual_failure_date=datetime.now() + timedelta(days=50),
                actual_rul_days=50.0,
                confidence=0.85
            )
        ]
        
        mae = validator._calculate_rul_mae(rul_cases)
        rmse = validator._calculate_rul_rmse(rul_cases)
        mape = validator._calculate_rul_mape(rul_cases)
        
        print(f"✓ RUL metrics calculated: MAE={mae:.2f}, RMSE={rmse:.2f}, MAPE={mape:.3f}")
    except Exception as e:
        print(f"✗ Metric calculation failed: {e}")
        return False
    
    # Test 4: Test failure prediction metrics
    try:
        failure_cases = [
            FailureValidationCase(
                equipment_id="TEST-001",
                prediction_date=datetime.now(),
                predicted_failure=True,
                predicted_failure_time=datetime.now() + timedelta(hours=72),
                actual_failure_occurred=True,
                actual_failure_time=datetime.now() + timedelta(hours=70),
                prediction_horizon_hours=72
            )
        ]
        
        tp, fp, tn, fn = validator._calculate_failure_confusion_matrix(failure_cases)
        print(f"✓ Failure prediction metrics calculated: TP={tp}, FP={fp}, TN={tn}, FN={fn}")
    except Exception as e:
        print(f"✗ Failure prediction calculation failed: {e}")
        return False
    
    # Test 5: Test validation summary
    try:
        summary = validator.get_validation_summary()
        print(f"✓ Validation summary generated: {summary['total_tests']} tests")
    except Exception as e:
        print(f"✗ Validation summary failed: {e}")
        return False
    
    print("\n✓ Predictive maintenance validation framework implementation completed successfully!")
    return True


if __name__ == "__main__":
    # Run integration test
    test_validation_framework_integration()