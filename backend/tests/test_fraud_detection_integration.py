"""
Integration tests for the complete AI-powered fraud detection system.
Tests all components working together: anomaly detection, classification, alerts, and validation.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
import asyncio

from app.services.fraud_detection.anomaly_detector import (
    AnomalyDetectionOrchestrator,
    BaselineProfileGenerator,
    IsolationForestDetector,
    AnomalyResult
)
from app.services.fraud_detection.fraud_classifier import (
    RandomForestFraudClassifier,
    ConsumptionFeatureEngineer,
    FraudEvidenceCollector,
    FraudClassificationResult,
    FraudSeverity
)
from app.services.fraud_detection.alert_generator import (
    RealTimeAlertGenerator,
    AlertContext
)
from app.services.fraud_detection.model_validator import (
    ModelValidationOrchestrator,
    TestDatasetGenerator,
    ModelPerformanceMonitor
)
from app.models.alert import AlertType, AlertSeverity, FraudType


class TestFraudDetectionIntegration:
    """Integration tests for the fraud detection system."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.baseline_generator = BaselineProfileGenerator()
        self.anomaly_detector = IsolationForestDetector()
        self.feature_engineer = ConsumptionFeatureEngineer()
        self.evidence_collector = FraudEvidenceCollector()
        self.alert_generator = RealTimeAlertGenerator()
        self.model_validator = ModelValidationOrchestrator()
        
    def create_normal_consumption_data(self, samples=100):
        """Create normal consumption data for testing."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            hour = timestamp.hour
            
            # Normal daily pattern
            base_consumption = 0.5 + 0.3 * np.sin(2 * np.pi * hour / 24)
            noise = np.random.normal(0, 0.05)
            consumption_value = max(0, base_consumption + noise)
            
            timestamps.append(timestamp)
            consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption,
            'power_factor': np.random.uniform(0.85, 0.95, samples),
            'voltage_l1': np.random.uniform(225, 235, samples),
            'voltage_l2': np.random.uniform(225, 235, samples),
            'voltage_l3': np.random.uniform(225, 235, samples),
            'current_l1': np.random.uniform(5, 15, samples),
            'current_l2': np.random.uniform(5, 15, samples),
            'current_l3': np.random.uniform(5, 15, samples)
        })
    
    def create_fraud_consumption_data(self, samples=50):
        """Create consumption data with fraud patterns."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            
            if i < 10:  # First 10 samples are zero consumption (energy theft)
                consumption_value = 0.0
            elif i < 15:  # Next 5 are very low (meter tampering)
                consumption_value = 0.05
            else:  # Rest are normal
                hour = timestamp.hour
                base_consumption = 0.5 + 0.3 * np.sin(2 * np.pi * hour / 24)
                consumption_value = max(0, base_consumption + np.random.normal(0, 0.05))
            
            timestamps.append(timestamp)
            consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption,
            'power_factor': np.random.uniform(0.6, 0.9, samples),  # Lower power factor
            'voltage_l1': np.random.uniform(200, 250, samples),  # More variable voltage
            'voltage_l2': np.random.uniform(200, 250, samples),
            'voltage_l3': np.random.uniform(200, 250, samples),
            'current_l1': np.random.uniform(0, 10, samples),  # Lower current
            'current_l2': np.random.uniform(0, 10, samples),
            'current_l3': np.random.uniform(0, 10, samples)
        })
    
    def test_baseline_generation_workflow(self):
        """Test baseline profile generation workflow."""
        meter_id = "TEST_METER_001"
        consumption_data = self.create_normal_consumption_data()
        
        # Generate baseline
        baseline = self.baseline_generator.generate_customer_baseline(
            meter_id, consumption_data
        )
        
        assert baseline is not None
        assert baseline['meter_id'] == meter_id
        assert 'avg_hourly_consumption' in baseline
        assert 'hourly_pattern' in baseline
        assert baseline['data_points'] > 0
        
        # Verify baseline can be retrieved
        retrieved_baseline = self.baseline_generator.get_baseline(meter_id)
        assert retrieved_baseline == baseline
    
    def test_anomaly_detection_workflow(self):
        """Test anomaly detection workflow."""
        # Train anomaly detector
        training_data = self.create_normal_consumption_data()
        success = self.anomaly_detector.train(training_data)
        assert success is True
        
        # Test with fraud data
        fraud_data = self.create_fraud_consumption_data()
        baseline = {
            'avg_hourly_consumption': 0.5,
            'std_hourly_consumption': 0.1
        }
        
        results = self.anomaly_detector.detect_anomalies(fraud_data, baseline)
        
        assert len(results) == len(fraud_data)
        assert all(isinstance(r, AnomalyResult) for r in results)
        
        # Check that some anomalies were detected
        anomalies = [r for r in results if r.is_anomaly]
        assert len(anomalies) > 0
        
        # Verify zero consumption was flagged
        zero_consumption_detected = any(
            r.is_anomaly for i, r in enumerate(results)
            if fraud_data.iloc[i]['active_energy_import'] == 0.0
        )
        assert zero_consumption_detected
    
    def test_feature_engineering_workflow(self):
        """Test feature engineering workflow."""
        consumption_data = self.create_fraud_consumption_data()
        baseline = {
            'avg_hourly_consumption': 0.5,
            'std_hourly_consumption': 0.1,
            'hourly_pattern': {str(h): 0.3 + 0.4 * np.sin(2 * np.pi * h / 24) for h in range(24)}
        }
        
        # Extract features
        features, feature_names = self.feature_engineer.create_feature_matrix(
            consumption_data, baseline
        )
        
        assert features.shape[0] == len(consumption_data)
        assert features.shape[1] == len(feature_names)
        assert len(feature_names) > 20  # Should have many features
        
        # Check for key fraud indicators
        fraud_indicators = ['is_zero_consumption', 'below_baseline', 'sudden_drop']
        found_indicators = [f for f in feature_names if f in fraud_indicators]
        assert len(found_indicators) > 0
    
    def test_evidence_collection_workflow(self):
        """Test evidence collection workflow."""
        meter_id = "TEST_METER_001"
        consumption_data = self.create_fraud_consumption_data()
        baseline = {'avg_hourly_consumption': 0.5}
        
        # Create mock classification and anomaly results
        classification_results = [
            FraudClassificationResult(
                fraud_type=FraudType.ENERGY_THEFT,
                confidence=0.9,
                severity=FraudSeverity.CRITICAL,
                evidence_score=0.8,
                feature_importance={'is_zero_consumption': 0.4},
                supporting_evidence={'zero_periods': 10}
            )
        ]
        
        anomaly_results = [
            AnomalyResult(
                is_anomaly=True,
                anomaly_score=0.85,
                confidence=0.9,
                algorithm_used="isolation_forest",
                pattern_type="near_zero_consumption"
            )
        ]
        
        # Collect evidence
        evidence_package = self.evidence_collector.collect_evidence(
            meter_id,
            consumption_data,
            classification_results,
            anomaly_results,
            baseline
        )
        
        assert evidence_package['meter_id'] == meter_id
        assert 'evidence_summary' in evidence_package
        assert 'detailed_evidence' in evidence_package
        assert 'confidence_assessment' in evidence_package
        
        # Check evidence summary
        summary = evidence_package['evidence_summary']
        assert 'fraud_likelihood' in summary
        assert 'key_indicators' in summary
        assert 'evidence_strength' in summary
    
    @pytest.mark.asyncio
    async def test_alert_generation_workflow(self):
        """Test alert generation workflow."""
        # Create alert context
        context = AlertContext(
            meter_id="TEST_METER_001",
            customer_id="CUST_001",
            timestamp=datetime.now(),
            location=(9.5092, -13.7122),
            consumption_data={'current_consumption': 0.0},
            baseline_data={'avg_hourly_consumption': 0.5},
            anomaly_results=[
                AnomalyResult(
                    is_anomaly=True,
                    anomaly_score=0.85,
                    confidence=0.9,
                    algorithm_used="isolation_forest",
                    pattern_type="near_zero_consumption"
                )
            ],
            classification_results=[
                FraudClassificationResult(
                    fraud_type=FraudType.ENERGY_THEFT,
                    confidence=0.92,
                    severity=FraudSeverity.CRITICAL,
                    evidence_score=0.88,
                    feature_importance={'is_zero_consumption': 0.4},
                    supporting_evidence={'zero_periods': 24}
                )
            ],
            evidence_package={
                'evidence_summary': {
                    'fraud_likelihood': 'high',
                    'key_indicators': ['zero_consumption_detected']
                },
                'detailed_evidence': {
                    'consumption_patterns': {'zero_consumption_periods': 24}
                }
            }
        )
        
        # Generate alerts
        generated_alerts = await self.alert_generator.process_fraud_detection_results(
            meter_id=context.meter_id,
            customer_id=context.customer_id,
            consumption_data=context.consumption_data,
            baseline_data=context.baseline_data,
            anomaly_results=context.anomaly_results,
            classification_results=context.classification_results,
            evidence_package=context.evidence_package,
            location=context.location
        )
        
        assert len(generated_alerts) > 0
        
        for alert in generated_alerts:
            assert 'alert_id' in alert
            assert 'alert_type' in alert
            assert 'severity' in alert
            assert 'title' in alert
            assert 'confidence_score' in alert
            assert alert['meter_id'] == context.meter_id
    
    def test_model_validation_workflow(self):
        """Test model validation workflow."""
        # Create test data
        base_data = self.create_normal_consumption_data(150)
        
        # Create test suite
        test_suite = self.model_validator.create_comprehensive_test_suite(
            base_data,
            historical_fraud_cases=[]
        )
        
        assert len(test_suite) > 0
        
        for dataset_name, dataset in test_suite.items():
            assert dataset.total_samples > 0
            assert dataset.consumption_data is not None
            assert dataset.labels is not None
        
        # Generate validation report
        validation_report = self.model_validator.generate_validation_report()
        
        assert 'test_datasets' in validation_report
        assert 'performance_history' in validation_report
        assert 'experiments' in validation_report
        assert 'recommendations' in validation_report
    
    def test_end_to_end_fraud_detection_pipeline(self):
        """Test complete end-to-end fraud detection pipeline."""
        meter_id = "TEST_METER_E2E"
        
        # Step 1: Generate baseline from historical data
        historical_data = self.create_normal_consumption_data(200)
        baseline = self.baseline_generator.generate_customer_baseline(
            meter_id, historical_data
        )
        
        # Step 2: Train anomaly detection model
        orchestrator = AnomalyDetectionOrchestrator()
        training_success = orchestrator.train_models({meter_id: historical_data})
        assert training_success is True
        
        # Step 3: Process new consumption data with fraud patterns
        new_data = self.create_fraud_consumption_data(30)
        
        # Step 4: Detect anomalies
        anomaly_results = orchestrator.detect_anomalies(meter_id, new_data)
        assert 'isolation_forest' in anomaly_results
        
        # Step 5: Extract features for classification
        features, feature_names = self.feature_engineer.create_feature_matrix(
            new_data, baseline
        )
        
        # Step 6: Collect evidence (simulated classification results)
        mock_classification_results = [
            FraudClassificationResult(
                fraud_type=FraudType.ENERGY_THEFT,
                confidence=0.88,
                severity=FraudSeverity.HIGH,
                evidence_score=0.82,
                feature_importance={'is_zero_consumption': 0.35},
                supporting_evidence={'pattern': 'zero_consumption'}
            )
        ]
        
        evidence_package = self.evidence_collector.collect_evidence(
            meter_id,
            new_data,
            mock_classification_results,
            anomaly_results['isolation_forest'],
            baseline
        )
        
        # Step 7: Verify pipeline results
        assert evidence_package['meter_id'] == meter_id
        assert evidence_package['evidence_summary']['fraud_likelihood'] in ['low', 'medium', 'high']
        
        # Check that anomalies were detected
        if_results = anomaly_results['isolation_forest']
        detected_anomalies = [r for r in if_results if r.is_anomaly]
        assert len(detected_anomalies) > 0
        
        # Verify evidence collection
        detailed_evidence = evidence_package['detailed_evidence']
        assert 'consumption_patterns' in detailed_evidence
        assert 'fraud_classification' in detailed_evidence
        
        print(f"✓ End-to-end pipeline completed successfully")
        print(f"  - Baseline generated: {baseline['data_points']} data points")
        print(f"  - Anomalies detected: {len(detected_anomalies)}/{len(if_results)}")
        print(f"  - Fraud likelihood: {evidence_package['evidence_summary']['fraud_likelihood']}")
        print(f"  - Evidence strength: {evidence_package['evidence_summary']['evidence_strength']:.2f}")


class TestFraudDetectionComponents:
    """Test individual fraud detection components."""
    
    def test_anomaly_result_structure(self):
        """Test AnomalyResult data structure."""
        result = AnomalyResult(
            is_anomaly=True,
            anomaly_score=0.85,
            confidence=0.9,
            algorithm_used="isolation_forest",
            baseline_value=0.5,
            detected_value=0.0,
            pattern_type="zero_consumption",
            evidence={'timestamp': datetime.now()}
        )
        
        assert result.is_anomaly is True
        assert result.anomaly_score == 0.85
        assert result.confidence == 0.9
        assert result.algorithm_used == "isolation_forest"
        assert result.pattern_type == "zero_consumption"
    
    def test_fraud_classification_result_structure(self):
        """Test FraudClassificationResult data structure."""
        result = FraudClassificationResult(
            fraud_type=FraudType.METER_TAMPERING,
            confidence=0.82,
            severity=FraudSeverity.HIGH,
            evidence_score=0.75,
            feature_importance={'voltage_anomaly': 0.3, 'current_drop': 0.25},
            supporting_evidence={'tamper_indicators': ['voltage_drop', 'current_anomaly']},
            estimated_loss_kwh=8.5,
            estimated_loss_amount=850.0
        )
        
        assert result.fraud_type == FraudType.METER_TAMPERING
        assert result.confidence == 0.82
        assert result.severity == FraudSeverity.HIGH
        assert result.estimated_loss_kwh == 8.5
        assert 'voltage_anomaly' in result.feature_importance
    
    def test_alert_context_structure(self):
        """Test AlertContext data structure."""
        context = AlertContext(
            meter_id="TEST_METER",
            customer_id="CUST_001",
            timestamp=datetime.now(),
            location=(9.5, -13.7),
            consumption_data={'value': 0.0},
            baseline_data={'avg': 0.5},
            anomaly_results=[],
            classification_results=[],
            evidence_package={}
        )
        
        assert context.meter_id == "TEST_METER"
        assert context.customer_id == "CUST_001"
        assert context.location == (9.5, -13.7)
        assert isinstance(context.timestamp, datetime)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])