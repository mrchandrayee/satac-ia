"""
Test suite for fraud detection anomaly detection algorithms.
Tests Isolation Forest and LSTM pattern detection implementations.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from app.services.fraud_detection.anomaly_detector import (
    AnomalyDetectionOrchestrator,
    BaselineProfileGenerator,
    IsolationForestDetector,
    AnomalyResult
)

# Conditional import for TensorFlow-dependent classes
try:
    from app.services.fraud_detection.anomaly_detector import LSTMPatternDetector
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False


class TestBaselineProfileGenerator:
    """Test baseline profile generation."""
    
    def setup_method(self):
        self.generator = BaselineProfileGenerator()
        
    def create_sample_data(self, days=30, hourly_points=24):
        """Create sample consumption data."""
        start_date = datetime.now() - timedelta(days=days)
        timestamps = []
        consumption = []
        
        for day in range(days):
            for hour in range(hourly_points):
                timestamp = start_date + timedelta(days=day, hours=hour)
                # Simulate daily pattern with some noise
                base_consumption = 0.5 + 0.3 * np.sin(2 * np.pi * hour / 24)
                noise = np.random.normal(0, 0.1)
                consumption_value = max(0, base_consumption + noise)
                
                timestamps.append(timestamp)
                consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption,
            'power_factor': np.random.uniform(0.8, 1.0, len(timestamps)),
            'voltage_l1': np.random.uniform(220, 240, len(timestamps)),
            'voltage_l2': np.random.uniform(220, 240, len(timestamps)),
            'voltage_l3': np.random.uniform(220, 240, len(timestamps))
        })
    
    def test_generate_customer_baseline(self):
        """Test baseline profile generation."""
        meter_id = "TEST_METER_001"
        consumption_data = self.create_sample_data()
        
        baseline = self.generator.generate_customer_baseline(
            meter_id, consumption_data
        )
        
        assert baseline is not None
        assert baseline['meter_id'] == meter_id
        assert 'avg_daily_consumption' in baseline
        assert 'avg_hourly_consumption' in baseline
        assert 'hourly_pattern' in baseline
        assert baseline['data_points'] > 0
        
    def test_insufficient_data_baseline(self):
        """Test baseline generation with insufficient data."""
        meter_id = "TEST_METER_002"
        # Create very small dataset
        consumption_data = self.create_sample_data(days=1, hourly_points=5)
        
        baseline = self.generator.generate_customer_baseline(
            meter_id, consumption_data
        )
        
        # Should return default baseline
        assert baseline is not None
        assert baseline['data_points'] < 10


class TestIsolationForestDetector:
    """Test Isolation Forest anomaly detection."""
    
    def setup_method(self):
        self.detector = IsolationForestDetector()
        
    def create_training_data(self, samples=100):
        """Create training data with normal patterns."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            # Normal consumption pattern
            hour = timestamp.hour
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
            'voltage_l3': np.random.uniform(225, 235, samples)
        })
    
    def create_anomaly_data(self, samples=20):
        """Create data with anomalies."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            
            if i < 5:  # First 5 samples are anomalies
                consumption_value = 0.0  # Zero consumption anomaly
            elif i < 10:  # Next 5 are high consumption
                consumption_value = 2.0  # Very high consumption
            else:  # Rest are normal
                hour = timestamp.hour
                base_consumption = 0.5 + 0.3 * np.sin(2 * np.pi * hour / 24)
                consumption_value = max(0, base_consumption + np.random.normal(0, 0.05))
            
            timestamps.append(timestamp)
            consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption,
            'power_factor': np.random.uniform(0.8, 1.0, samples),
            'voltage_l1': np.random.uniform(220, 240, samples),
            'voltage_l2': np.random.uniform(220, 240, samples),
            'voltage_l3': np.random.uniform(220, 240, samples)
        })
    
    def test_isolation_forest_training(self):
        """Test Isolation Forest training."""
        training_data = self.create_training_data()
        
        success = self.detector.train(training_data)
        
        assert success is True
        assert self.detector.model is not None
        assert len(self.detector.feature_names) > 0
    
    def test_insufficient_training_data(self):
        """Test training with insufficient data."""
        # Create very small dataset
        training_data = self.create_training_data(samples=10)
        
        success = self.detector.train(training_data)
        
        assert success is False
        assert self.detector.model is None
    
    def test_anomaly_detection(self):
        """Test anomaly detection."""
        # Train the model
        training_data = self.create_training_data()
        self.detector.train(training_data)
        
        # Test with anomaly data
        test_data = self.create_anomaly_data()
        results = self.detector.detect_anomalies(test_data)
        
        assert len(results) == len(test_data)
        assert all(isinstance(r, AnomalyResult) for r in results)
        
        # Check that some anomalies were detected
        anomalies = [r for r in results if r.is_anomaly]
        assert len(anomalies) > 0
        
        # Check that zero consumption was detected as anomaly
        zero_consumption_results = [
            r for i, r in enumerate(results) 
            if test_data.iloc[i]['active_energy_import'] == 0.0
        ]
        assert any(r.is_anomaly for r in zero_consumption_results)


# Conditional LSTM test class
if TENSORFLOW_AVAILABLE:
    class TestLSTMPatternDetector:
        """Test LSTM pattern detection."""
        
        def setup_method(self):
            self.detector = LSTMPatternDetector(sequence_length=24)
        
    def create_pattern_data(self, samples=200):
        """Create data with consistent patterns."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            hour = timestamp.hour
            
            # Create consistent daily pattern
            base_consumption = 0.4 + 0.4 * np.sin(2 * np.pi * hour / 24)
            # Add weekly pattern
            day_of_week = timestamp.weekday()
            if day_of_week >= 5:  # Weekend
                base_consumption *= 0.8
            
            noise = np.random.normal(0, 0.02)
            consumption_value = max(0, base_consumption + noise)
            
            timestamps.append(timestamp)
            consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption
        })
    
    def create_pattern_break_data(self, samples=50):
        """Create data with pattern breaks."""
        timestamps = []
        consumption = []
        
        for i in range(samples):
            timestamp = datetime.now() - timedelta(hours=samples-i)
            hour = timestamp.hour
            
            if i < 10:  # Pattern break in first 10 samples
                consumption_value = np.random.uniform(0, 0.1)  # Random low values
            else:  # Normal pattern
                base_consumption = 0.4 + 0.4 * np.sin(2 * np.pi * hour / 24)
                consumption_value = max(0, base_consumption + np.random.normal(0, 0.02))
            
            timestamps.append(timestamp)
            consumption.append(consumption_value)
        
        return pd.DataFrame({
            'timestamp': timestamps,
            'active_energy_import': consumption
        })
    
    @patch('tensorflow.keras.models.Sequential.fit')
    @patch('tensorflow.keras.models.Sequential.predict')
    def test_lstm_training(self, mock_predict, mock_fit):
        """Test LSTM training (mocked to avoid actual training)."""
        # Mock the training process
        mock_fit.return_value = Mock()
        mock_predict.return_value = np.random.random((10, 1))
        
        training_data = self.create_pattern_data()
        
        success = self.detector.train(training_data)
        
        assert success is True
        assert self.detector.model is not None
    
    def test_insufficient_lstm_data(self):
        """Test LSTM training with insufficient data."""
        # Create very small dataset
        training_data = self.create_pattern_data(samples=10)
        
        success = self.detector.train(training_data)
        
        assert success is False
        assert self.detector.model is None
# End of conditional LSTM test class


class TestAnomalyDetectionOrchestrator:
    """Test the main anomaly detection orchestrator."""
    
    def setup_method(self):
        self.orchestrator = AnomalyDetectionOrchestrator()
        
    def create_training_datasets(self):
        """Create training datasets for multiple meters."""
        datasets = {}
        
        for i in range(3):
            meter_id = f"METER_{i:03d}"
            # Create normal consumption data
            timestamps = []
            consumption = []
            
            for j in range(100):
                timestamp = datetime.now() - timedelta(hours=100-j)
                hour = timestamp.hour
                base_consumption = 0.5 + 0.3 * np.sin(2 * np.pi * hour / 24)
                noise = np.random.normal(0, 0.05)
                consumption_value = max(0, base_consumption + noise)
                
                timestamps.append(timestamp)
                consumption.append(consumption_value)
            
            datasets[meter_id] = pd.DataFrame({
                'timestamp': timestamps,
                'active_energy_import': consumption,
                'power_factor': np.random.uniform(0.85, 0.95, 100),
                'voltage_l1': np.random.uniform(225, 235, 100)
            })
        
        return datasets
    
    def test_orchestrator_training(self):
        """Test orchestrator training process."""
        training_data = self.create_training_datasets()
        
        success = self.orchestrator.train_models(training_data)
        
        assert success is True
        assert self.orchestrator.is_trained is True
    
    def test_orchestrator_detection(self):
        """Test orchestrator detection process."""
        # Train first
        training_data = self.create_training_datasets()
        self.orchestrator.train_models(training_data)
        
        # Create test data
        meter_id = "METER_001"
        test_data = training_data[meter_id].copy()
        
        # Add some anomalies
        test_data.iloc[0, test_data.columns.get_loc('active_energy_import')] = 0.0
        test_data.iloc[1, test_data.columns.get_loc('active_energy_import')] = 2.0
        
        results = self.orchestrator.detect_anomalies(meter_id, test_data)
        
        assert 'isolation_forest' in results
        assert len(results['isolation_forest']) > 0
    
    def test_consensus_anomalies(self):
        """Test consensus anomaly detection."""
        # Create mock results
        if_results = [
            AnomalyResult(
                is_anomaly=True,
                anomaly_score=0.8,
                confidence=0.9,
                algorithm_used="isolation_forest"
            )
        ]
        
        detection_results = {
            'isolation_forest': if_results
        }
        
        consensus = self.orchestrator.get_consensus_anomalies(detection_results)
        
        assert len(consensus) > 0
        assert consensus[0].is_anomaly is True


if __name__ == "__main__":
    pytest.main([__file__])