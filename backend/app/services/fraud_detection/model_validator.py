"""
AI model validation and testing framework for fraud detection.
Implements model performance monitoring, test datasets, and A/B testing.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any, Union
from datetime import datetime, timedelta
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report, roc_auc_score, roc_curve
)
from sklearn.model_selection import cross_val_score, StratifiedKFold
import joblib
import logging
from dataclasses import dataclass, asdict
from enum import Enum
import json
import uuid

from .anomaly_detector import AnomalyDetectionOrchestrator, AnomalyResult
from .fraud_classifier import RandomForestFraudClassifier, FraudClassificationResult
from ...models.alert import FraudType

logger = logging.getLogger(__name__)


class ModelType(str, Enum):
    """Types of models in the fraud detection system."""
    ISOLATION_FOREST = "isolation_forest"
    LSTM_PATTERN = "lstm_pattern"
    FRAUD_CLASSIFIER = "fraud_classifier"
    ENSEMBLE = "ensemble"


class TestDatasetType(str, Enum):
    """Types of test datasets."""
    VALIDATION = "validation"
    HOLDOUT = "holdout"
    SYNTHETIC = "synthetic"
    PRODUCTION = "production"


@dataclass
class ModelPerformanceMetrics:
    """Performance metrics for fraud detection models."""
    model_type: ModelType
    model_version: str
    test_dataset_type: TestDatasetType
    evaluation_timestamp: datetime
    
    # Classification metrics
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    auc_score: Optional[float] = None
    
    # Anomaly detection metrics
    anomaly_detection_rate: Optional[float] = None
    false_positive_rate: Optional[float] = None
    false_negative_rate: Optional[float] = None
    
    # Business metrics
    fraud_detection_accuracy: Optional[float] = None
    estimated_loss_prevented: Optional[float] = None
    alert_precision: Optional[float] = None
    
    # Additional metrics
    confusion_matrix: Optional[List[List[int]]] = None
    classification_report: Optional[Dict[str, Any]] = None
    feature_importance: Optional[Dict[str, float]] = None
    
    # Performance characteristics
    inference_time_ms: Optional[float] = None
    memory_usage_mb: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return asdict(self)


@dataclass
class TestDataset:
    """Test dataset for model validation."""
    dataset_id: str
    dataset_type: TestDatasetType
    name: str
    description: str
    created_at: datetime
    
    # Data
    consumption_data: pd.DataFrame
    labels: Optional[pd.Series] = None  # True labels for supervised evaluation
    fraud_types: Optional[pd.Series] = None  # Fraud type labels
    baseline_profiles: Optional[Dict[str, Any]] = None
    
    # Metadata
    total_samples: int = 0
    fraud_samples: int = 0
    normal_samples: int = 0
    fraud_type_distribution: Optional[Dict[str, int]] = None
    
    def __post_init__(self):
        if self.total_samples == 0:
            self.total_samples = len(self.consumption_data)
        
        if self.labels is not None:
            self.fraud_samples = (self.labels == 1).sum()
            self.normal_samples = (self.labels == 0).sum()
        
        if self.fraud_types is not None:
            self.fraud_type_distribution = self.fraud_types.value_counts().to_dict()


class TestDatasetGenerator:
    """
    Generates test datasets for model validation.
    Creates synthetic and curated datasets for testing.
    """
    
    def __init__(self):
        self.synthetic_patterns = self._initialize_synthetic_patterns()
    
    def _initialize_synthetic_patterns(self) -> Dict[str, Dict[str, Any]]:
        """Initialize synthetic fraud patterns for dataset generation."""
        return {
            FraudType.METER_BYPASS.value: {
                "consumption_reduction": 0.8,  # 80% reduction
                "pattern_consistency": 0.9,
                "voltage_impact": False,
                "current_impact": True
            },
            
            FraudType.METER_TAMPERING.value: {
                "consumption_reduction": 0.6,  # 60% reduction
                "pattern_consistency": 0.7,
                "voltage_impact": True,
                "current_impact": True,
                "irregular_patterns": True
            },
            
            FraudType.MAGNETIC_INTERFERENCE.value: {
                "consumption_reduction": 0.4,  # 40% reduction
                "pattern_consistency": 0.5,
                "voltage_impact": False,
                "current_impact": False,
                "intermittent": True
            },
            
            FraudType.ENERGY_THEFT.value: {
                "consumption_reduction": 0.9,  # 90% reduction
                "pattern_consistency": 0.95,
                "zero_consumption_periods": True
            },
            
            FraudType.UNAUTHORIZED_CONNECTION.value: {
                "consumption_increase": 1.5,  # 50% increase
                "pattern_consistency": 0.8,
                "unusual_timing": True
            }
        }
    
    def generate_synthetic_dataset(
        self,
        base_consumption_data: pd.DataFrame,
        fraud_ratio: float = 0.3,
        dataset_size: int = 1000
    ) -> TestDataset:
        """
        Generate synthetic test dataset with known fraud patterns.
        
        Args:
            base_consumption_data: Normal consumption data to use as base
            fraud_ratio: Ratio of fraud samples to generate
            dataset_size: Total size of dataset to generate
            
        Returns:
            TestDataset with synthetic fraud patterns
        """
        try:
            logger.info(f"Generating synthetic dataset with {dataset_size} samples")
            
            # Calculate samples
            fraud_samples = int(dataset_size * fraud_ratio)
            normal_samples = dataset_size - fraud_samples
            
            # Generate normal samples
            normal_data = self._generate_normal_samples(base_consumption_data, normal_samples)
            
            # Generate fraud samples
            fraud_data, fraud_types = self._generate_fraud_samples(
                base_consumption_data, fraud_samples
            )
            
            # Combine datasets
            all_data = pd.concat([normal_data, fraud_data], ignore_index=True)
            
            # Create labels
            labels = pd.Series([0] * normal_samples + [1] * fraud_samples)
            fraud_type_labels = pd.Series([None] * normal_samples + fraud_types)
            
            # Shuffle data
            shuffle_idx = np.random.permutation(len(all_data))
            all_data = all_data.iloc[shuffle_idx].reset_index(drop=True)
            labels = labels.iloc[shuffle_idx].reset_index(drop=True)
            fraud_type_labels = fraud_type_labels.iloc[shuffle_idx].reset_index(drop=True)
            
            dataset = TestDataset(
                dataset_id=str(uuid.uuid4()),
                dataset_type=TestDatasetType.SYNTHETIC,
                name=f"Synthetic Dataset {datetime.now().strftime('%Y%m%d_%H%M%S')}",
                description=f"Synthetic dataset with {fraud_ratio:.1%} fraud ratio",
                created_at=datetime.now(),
                consumption_data=all_data,
                labels=labels,
                fraud_types=fraud_type_labels,
                total_samples=dataset_size,
                fraud_samples=fraud_samples,
                normal_samples=normal_samples
            )
            
            logger.info(f"Generated synthetic dataset: {normal_samples} normal, {fraud_samples} fraud samples")
            return dataset
            
        except Exception as e:
            logger.error(f"Error generating synthetic dataset: {str(e)}")
            raise
    
    def _generate_normal_samples(self, base_data: pd.DataFrame, num_samples: int) -> pd.DataFrame:
        """Generate normal consumption samples."""
        # Sample from base data with some variation
        if len(base_data) < num_samples:
            # Repeat base data if needed
            repeats = (num_samples // len(base_data)) + 1
            expanded_data = pd.concat([base_data] * repeats, ignore_index=True)
            sampled_data = expanded_data.sample(n=num_samples, random_state=42).reset_index(drop=True)
        else:
            sampled_data = base_data.sample(n=num_samples, random_state=42).reset_index(drop=True)
        
        # Add some natural variation
        noise_factor = 0.1
        for col in ['active_energy_import']:
            if col in sampled_data.columns:
                noise = np.random.normal(0, sampled_data[col].std() * noise_factor, len(sampled_data))
                sampled_data[col] = np.maximum(0, sampled_data[col] + noise)
        
        return sampled_data
    
    def _generate_fraud_samples(
        self, 
        base_data: pd.DataFrame, 
        num_samples: int
    ) -> Tuple[pd.DataFrame, List[str]]:
        """Generate fraud samples with different fraud patterns."""
        fraud_data_list = []
        fraud_types = []
        
        # Distribute fraud types
        fraud_type_list = list(self.synthetic_patterns.keys())
        samples_per_type = num_samples // len(fraud_type_list)
        remaining_samples = num_samples % len(fraud_type_list)
        
        for i, fraud_type in enumerate(fraud_type_list):
            type_samples = samples_per_type
            if i < remaining_samples:
                type_samples += 1
            
            if type_samples > 0:
                fraud_samples = self._generate_fraud_type_samples(
                    base_data, fraud_type, type_samples
                )
                fraud_data_list.append(fraud_samples)
                fraud_types.extend([fraud_type] * type_samples)
        
        fraud_data = pd.concat(fraud_data_list, ignore_index=True)
        return fraud_data, fraud_types
    
    def _generate_fraud_type_samples(
        self, 
        base_data: pd.DataFrame, 
        fraud_type: str, 
        num_samples: int
    ) -> pd.DataFrame:
        """Generate samples for a specific fraud type."""
        pattern = self.synthetic_patterns[fraud_type]
        
        # Sample base data
        if len(base_data) < num_samples:
            repeats = (num_samples // len(base_data)) + 1
            expanded_data = pd.concat([base_data] * repeats, ignore_index=True)
            sampled_data = expanded_data.sample(n=num_samples, random_state=42).reset_index(drop=True)
        else:
            sampled_data = base_data.sample(n=num_samples, random_state=42).reset_index(drop=True)
        
        # Apply fraud pattern
        if 'consumption_reduction' in pattern:
            reduction = pattern['consumption_reduction']
            sampled_data['active_energy_import'] *= (1 - reduction)
        
        if 'consumption_increase' in pattern:
            increase = pattern['consumption_increase']
            sampled_data['active_energy_import'] *= increase
        
        if pattern.get('zero_consumption_periods', False):
            # Set random periods to zero consumption
            zero_mask = np.random.random(len(sampled_data)) < 0.3
            sampled_data.loc[zero_mask, 'active_energy_import'] = 0
        
        if pattern.get('voltage_impact', False):
            # Simulate voltage anomalies
            voltage_cols = ['voltage_l1', 'voltage_l2', 'voltage_l3']
            for col in voltage_cols:
                if col in sampled_data.columns:
                    anomaly_mask = np.random.random(len(sampled_data)) < 0.2
                    sampled_data.loc[anomaly_mask, col] *= 0.8  # Voltage drop
        
        if pattern.get('current_impact', False):
            # Simulate current anomalies
            current_cols = ['current_l1', 'current_l2', 'current_l3']
            for col in current_cols:
                if col in sampled_data.columns:
                    anomaly_mask = np.random.random(len(sampled_data)) < 0.2
                    sampled_data.loc[anomaly_mask, col] *= 0.5  # Current reduction
        
        return sampled_data
    
    def create_validation_dataset(
        self,
        historical_data: pd.DataFrame,
        known_fraud_cases: List[Dict[str, Any]],
        validation_ratio: float = 0.2
    ) -> TestDataset:
        """Create validation dataset from historical data with known outcomes."""
        try:
            logger.info("Creating validation dataset from historical data")
            
            # This would typically involve:
            # 1. Extracting confirmed fraud cases from historical data
            # 2. Selecting representative normal consumption periods
            # 3. Creating balanced dataset with known labels
            
            # For now, create a simplified validation dataset
            dataset_size = min(len(historical_data), 500)
            sampled_data = historical_data.sample(n=dataset_size, random_state=42)
            
            # Create mock labels (in production, these would be real labels)
            labels = pd.Series(np.random.choice([0, 1], size=dataset_size, p=[0.8, 0.2]))
            
            dataset = TestDataset(
                dataset_id=str(uuid.uuid4()),
                dataset_type=TestDatasetType.VALIDATION,
                name=f"Validation Dataset {datetime.now().strftime('%Y%m%d_%H%M%S')}",
                description="Historical data with known fraud outcomes",
                created_at=datetime.now(),
                consumption_data=sampled_data,
                labels=labels
            )
            
            logger.info(f"Created validation dataset with {dataset_size} samples")
            return dataset
            
        except Exception as e:
            logger.error(f"Error creating validation dataset: {str(e)}")
            raise


class ModelPerformanceMonitor:
    """
    Monitors model performance in production and during validation.
    Tracks metrics and detects performance degradation.
    """
    
    def __init__(self):
        self.performance_history = []
        self.alert_thresholds = {
            'accuracy': 0.8,
            'precision': 0.7,
            'recall': 0.8,
            'f1_score': 0.75
        }
    
    def evaluate_anomaly_detection(
        self,
        model: AnomalyDetectionOrchestrator,
        test_dataset: TestDataset,
        model_version: str = "current"
    ) -> ModelPerformanceMetrics:
        """
        Evaluate anomaly detection model performance.
        
        Args:
            model: Trained anomaly detection model
            test_dataset: Test dataset with labels
            model_version: Version identifier for the model
            
        Returns:
            Performance metrics
        """
        try:
            logger.info(f"Evaluating anomaly detection model on {test_dataset.name}")
            
            # Get predictions for each meter (assuming single meter for simplicity)
            meter_id = "test_meter"
            detection_results = model.detect_anomalies(
                meter_id, 
                test_dataset.consumption_data,
                use_both_algorithms=True
            )
            
            # Extract predictions
            predictions = []
            confidence_scores = []
            
            if 'isolation_forest' in detection_results:
                if_results = detection_results['isolation_forest']
                for result in if_results:
                    predictions.append(1 if result.is_anomaly else 0)
                    confidence_scores.append(result.confidence)
            else:
                # Default predictions if no results
                predictions = [0] * len(test_dataset.consumption_data)
                confidence_scores = [0.5] * len(test_dataset.consumption_data)
            
            # Ensure same length as test data
            if len(predictions) != len(test_dataset.labels):
                predictions = predictions[:len(test_dataset.labels)]
                confidence_scores = confidence_scores[:len(test_dataset.labels)]
            
            # Calculate metrics
            y_true = test_dataset.labels.values
            y_pred = np.array(predictions)
            
            metrics = ModelPerformanceMetrics(
                model_type=ModelType.ISOLATION_FOREST,
                model_version=model_version,
                test_dataset_type=test_dataset.dataset_type,
                evaluation_timestamp=datetime.now()
            )
            
            if len(np.unique(y_true)) > 1:  # Need both classes for most metrics
                metrics.accuracy = accuracy_score(y_true, y_pred)
                metrics.precision = precision_score(y_true, y_pred, zero_division=0)
                metrics.recall = recall_score(y_true, y_pred, zero_division=0)
                metrics.f1_score = f1_score(y_true, y_pred, zero_division=0)
                
                # AUC score using confidence scores
                if len(confidence_scores) == len(y_true):
                    try:
                        metrics.auc_score = roc_auc_score(y_true, confidence_scores)
                    except ValueError:
                        metrics.auc_score = 0.5
                
                # Confusion matrix
                cm = confusion_matrix(y_true, y_pred)
                metrics.confusion_matrix = cm.tolist()
                
                # False positive/negative rates
                tn, fp, fn, tp = cm.ravel() if cm.size == 4 else (0, 0, 0, 0)
                metrics.false_positive_rate = fp / (fp + tn) if (fp + tn) > 0 else 0
                metrics.false_negative_rate = fn / (fn + tp) if (fn + tp) > 0 else 0
            
            # Anomaly detection specific metrics
            anomaly_count = sum(predictions)
            metrics.anomaly_detection_rate = anomaly_count / len(predictions) if predictions else 0
            
            logger.info(f"Anomaly detection evaluation completed: Accuracy={metrics.accuracy:.3f}")
            return metrics
            
        except Exception as e:
            logger.error(f"Error evaluating anomaly detection model: {str(e)}")
            raise
    
    def evaluate_fraud_classifier(
        self,
        model: RandomForestFraudClassifier,
        test_dataset: TestDataset,
        model_version: str = "current"
    ) -> ModelPerformanceMetrics:
        """
        Evaluate fraud classification model performance.
        
        Args:
            model: Trained fraud classifier
            test_dataset: Test dataset with fraud type labels
            model_version: Version identifier for the model
            
        Returns:
            Performance metrics
        """
        try:
            logger.info(f"Evaluating fraud classifier on {test_dataset.name}")
            
            if not model.is_trained:
                logger.warning("Fraud classifier not trained, returning default metrics")
                return ModelPerformanceMetrics(
                    model_type=ModelType.FRAUD_CLASSIFIER,
                    model_version=model_version,
                    test_dataset_type=test_dataset.dataset_type,
                    evaluation_timestamp=datetime.now(),
                    accuracy=0.0
                )
            
            # Get fraud predictions
            classification_results = model.classify_fraud(
                test_dataset.consumption_data,
                baseline=test_dataset.baseline_profiles
            )
            
            if not classification_results:
                logger.warning("No classification results, returning default metrics")
                return ModelPerformanceMetrics(
                    model_type=ModelType.FRAUD_CLASSIFIER,
                    model_version=model_version,
                    test_dataset_type=test_dataset.dataset_type,
                    evaluation_timestamp=datetime.now(),
                    accuracy=0.0
                )
            
            # Extract predictions and true labels
            y_pred_fraud = [1 if r.confidence > 0.5 else 0 for r in classification_results]
            y_true_fraud = test_dataset.labels.values[:len(y_pred_fraud)]
            
            # Calculate metrics
            metrics = ModelPerformanceMetrics(
                model_type=ModelType.FRAUD_CLASSIFIER,
                model_version=model_version,
                test_dataset_type=test_dataset.dataset_type,
                evaluation_timestamp=datetime.now()
            )
            
            if len(np.unique(y_true_fraud)) > 1:
                metrics.accuracy = accuracy_score(y_true_fraud, y_pred_fraud)
                metrics.precision = precision_score(y_true_fraud, y_pred_fraud, zero_division=0)
                metrics.recall = recall_score(y_true_fraud, y_pred_fraud, zero_division=0)
                metrics.f1_score = f1_score(y_true_fraud, y_pred_fraud, zero_division=0)
                
                # Confusion matrix
                cm = confusion_matrix(y_true_fraud, y_pred_fraud)
                metrics.confusion_matrix = cm.tolist()
                
                # Classification report
                report = classification_report(y_true_fraud, y_pred_fraud, output_dict=True)
                metrics.classification_report = report
            
            # Business metrics
            fraud_detected = sum(y_pred_fraud)
            total_fraud = sum(y_true_fraud)
            metrics.fraud_detection_accuracy = fraud_detected / total_fraud if total_fraud > 0 else 0
            
            # Feature importance
            if hasattr(model, 'feature_importance'):
                metrics.feature_importance = model.feature_importance
            
            logger.info(f"Fraud classifier evaluation completed: Accuracy={metrics.accuracy:.3f}")
            return metrics
            
        except Exception as e:
            logger.error(f"Error evaluating fraud classifier: {str(e)}")
            raise
    
    def monitor_production_performance(
        self,
        model_predictions: List[Dict[str, Any]],
        ground_truth: List[Dict[str, Any]],
        time_window: timedelta = timedelta(days=7)
    ) -> Dict[str, Any]:
        """
        Monitor model performance in production environment.
        
        Args:
            model_predictions: Recent model predictions
            ground_truth: Confirmed outcomes
            time_window: Time window for analysis
            
        Returns:
            Performance monitoring report
        """
        try:
            logger.info("Monitoring production model performance")
            
            # Filter recent data
            cutoff_time = datetime.now() - time_window
            recent_predictions = [
                p for p in model_predictions 
                if p.get('timestamp', datetime.min) >= cutoff_time
            ]
            recent_ground_truth = [
                gt for gt in ground_truth 
                if gt.get('timestamp', datetime.min) >= cutoff_time
            ]
            
            # Calculate performance metrics
            monitoring_report = {
                'monitoring_period': {
                    'start': cutoff_time.isoformat(),
                    'end': datetime.now().isoformat(),
                    'duration_days': time_window.days
                },
                'data_volume': {
                    'total_predictions': len(recent_predictions),
                    'confirmed_outcomes': len(recent_ground_truth),
                    'coverage_rate': len(recent_ground_truth) / len(recent_predictions) if recent_predictions else 0
                },
                'performance_trends': self._calculate_performance_trends(),
                'alert_quality': self._assess_alert_quality(recent_predictions, recent_ground_truth),
                'model_drift': self._detect_model_drift(recent_predictions),
                'recommendations': []
            }
            
            # Generate recommendations
            monitoring_report['recommendations'] = self._generate_recommendations(monitoring_report)
            
            return monitoring_report
            
        except Exception as e:
            logger.error(f"Error monitoring production performance: {str(e)}")
            return {}
    
    def _calculate_performance_trends(self) -> Dict[str, Any]:
        """Calculate performance trends over time."""
        if len(self.performance_history) < 2:
            return {"trend": "insufficient_data"}
        
        # Get recent metrics
        recent_metrics = self.performance_history[-5:]  # Last 5 evaluations
        
        # Calculate trends
        accuracy_trend = [m.accuracy for m in recent_metrics if m.accuracy is not None]
        precision_trend = [m.precision for m in recent_metrics if m.precision is not None]
        
        trends = {
            "accuracy_trend": "stable",
            "precision_trend": "stable",
            "overall_trend": "stable"
        }
        
        if len(accuracy_trend) >= 2:
            if accuracy_trend[-1] < accuracy_trend[0] - 0.05:
                trends["accuracy_trend"] = "declining"
            elif accuracy_trend[-1] > accuracy_trend[0] + 0.05:
                trends["accuracy_trend"] = "improving"
        
        return trends
    
    def _assess_alert_quality(
        self, 
        predictions: List[Dict[str, Any]], 
        ground_truth: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Assess quality of generated alerts."""
        if not predictions or not ground_truth:
            return {"alert_precision": 0, "alert_recall": 0}
        
        # Simplified alert quality assessment
        true_positives = len([p for p in predictions if p.get('confirmed', False)])
        false_positives = len([p for p in predictions if not p.get('confirmed', True)])
        
        alert_precision = true_positives / len(predictions) if predictions else 0
        
        return {
            "alert_precision": alert_precision,
            "total_alerts": len(predictions),
            "confirmed_alerts": true_positives,
            "false_alerts": false_positives
        }
    
    def _detect_model_drift(self, recent_predictions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Detect model drift in predictions."""
        if not recent_predictions:
            return {"drift_detected": False}
        
        # Simplified drift detection
        confidence_scores = [p.get('confidence', 0.5) for p in recent_predictions]
        avg_confidence = np.mean(confidence_scores)
        
        # Check if confidence is significantly different from expected
        expected_confidence = 0.7  # Expected average confidence
        drift_threshold = 0.2
        
        drift_detected = abs(avg_confidence - expected_confidence) > drift_threshold
        
        return {
            "drift_detected": drift_detected,
            "average_confidence": avg_confidence,
            "expected_confidence": expected_confidence,
            "confidence_deviation": abs(avg_confidence - expected_confidence)
        }
    
    def _generate_recommendations(self, monitoring_report: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on monitoring results."""
        recommendations = []
        
        # Check data coverage
        coverage_rate = monitoring_report.get('data_volume', {}).get('coverage_rate', 0)
        if coverage_rate < 0.1:
            recommendations.append("Increase ground truth data collection for better monitoring")
        
        # Check alert quality
        alert_quality = monitoring_report.get('alert_quality', {})
        alert_precision = alert_quality.get('alert_precision', 0)
        if alert_precision < 0.5:
            recommendations.append("Review alert thresholds to reduce false positives")
        
        # Check model drift
        model_drift = monitoring_report.get('model_drift', {})
        if model_drift.get('drift_detected', False):
            recommendations.append("Consider model retraining due to detected drift")
        
        # Check performance trends
        trends = monitoring_report.get('performance_trends', {})
        if trends.get('accuracy_trend') == 'declining':
            recommendations.append("Investigate accuracy decline and consider model updates")
        
        return recommendations
    
    def add_performance_record(self, metrics: ModelPerformanceMetrics):
        """Add performance metrics to history."""
        self.performance_history.append(metrics)
        
        # Keep only recent records (last 100)
        if len(self.performance_history) > 100:
            self.performance_history = self.performance_history[-100:]


class ABTestingFramework:
    """
    A/B testing framework for comparing different fraud detection models.
    Enables controlled experiments to evaluate model improvements.
    """
    
    def __init__(self):
        self.active_experiments = {}
        self.experiment_results = {}
    
    def create_experiment(
        self,
        experiment_name: str,
        model_a: Union[AnomalyDetectionOrchestrator, RandomForestFraudClassifier],
        model_b: Union[AnomalyDetectionOrchestrator, RandomForestFraudClassifier],
        test_dataset: TestDataset,
        traffic_split: float = 0.5,
        success_metrics: List[str] = None
    ) -> str:
        """
        Create A/B test experiment.
        
        Args:
            experiment_name: Name of the experiment
            model_a: Control model (current production model)
            model_b: Treatment model (new model to test)
            test_dataset: Dataset for testing
            traffic_split: Fraction of traffic for model B (0.0 to 1.0)
            success_metrics: Metrics to optimize for
            
        Returns:
            Experiment ID
        """
        try:
            experiment_id = str(uuid.uuid4())
            
            if success_metrics is None:
                success_metrics = ['accuracy', 'precision', 'recall', 'f1_score']
            
            experiment = {
                'experiment_id': experiment_id,
                'name': experiment_name,
                'model_a': model_a,
                'model_b': model_b,
                'test_dataset': test_dataset,
                'traffic_split': traffic_split,
                'success_metrics': success_metrics,
                'start_time': datetime.now(),
                'status': 'active',
                'results_a': [],
                'results_b': []
            }
            
            self.active_experiments[experiment_id] = experiment
            
            logger.info(f"Created A/B test experiment: {experiment_name} ({experiment_id})")
            return experiment_id
            
        except Exception as e:
            logger.error(f"Error creating A/B test experiment: {str(e)}")
            raise
    
    def run_experiment(
        self,
        experiment_id: str,
        performance_monitor: ModelPerformanceMonitor
    ) -> Dict[str, Any]:
        """
        Run A/B test experiment and collect results.
        
        Args:
            experiment_id: ID of experiment to run
            performance_monitor: Performance monitor for evaluation
            
        Returns:
            Experiment results
        """
        try:
            if experiment_id not in self.active_experiments:
                raise ValueError(f"Experiment {experiment_id} not found")
            
            experiment = self.active_experiments[experiment_id]
            logger.info(f"Running A/B test experiment: {experiment['name']}")
            
            # Evaluate Model A (Control)
            if isinstance(experiment['model_a'], AnomalyDetectionOrchestrator):
                metrics_a = performance_monitor.evaluate_anomaly_detection(
                    experiment['model_a'],
                    experiment['test_dataset'],
                    "model_a"
                )
            else:
                metrics_a = performance_monitor.evaluate_fraud_classifier(
                    experiment['model_a'],
                    experiment['test_dataset'],
                    "model_a"
                )
            
            # Evaluate Model B (Treatment)
            if isinstance(experiment['model_b'], AnomalyDetectionOrchestrator):
                metrics_b = performance_monitor.evaluate_anomaly_detection(
                    experiment['model_b'],
                    experiment['test_dataset'],
                    "model_b"
                )
            else:
                metrics_b = performance_monitor.evaluate_fraud_classifier(
                    experiment['model_b'],
                    experiment['test_dataset'],
                    "model_b"
                )
            
            # Compare results
            comparison = self._compare_models(metrics_a, metrics_b, experiment['success_metrics'])
            
            # Store results
            experiment_results = {
                'experiment_id': experiment_id,
                'experiment_name': experiment['name'],
                'model_a_metrics': metrics_a.to_dict(),
                'model_b_metrics': metrics_b.to_dict(),
                'comparison': comparison,
                'recommendation': self._generate_experiment_recommendation(comparison),
                'completed_at': datetime.now()
            }
            
            self.experiment_results[experiment_id] = experiment_results
            experiment['status'] = 'completed'
            
            logger.info(f"Completed A/B test experiment: {experiment['name']}")
            return experiment_results
            
        except Exception as e:
            logger.error(f"Error running A/B test experiment: {str(e)}")
            raise
    
    def _compare_models(
        self,
        metrics_a: ModelPerformanceMetrics,
        metrics_b: ModelPerformanceMetrics,
        success_metrics: List[str]
    ) -> Dict[str, Any]:
        """Compare two models based on success metrics."""
        comparison = {
            'winner': 'tie',
            'improvements': {},
            'degradations': {},
            'statistical_significance': {}
        }
        
        model_a_wins = 0
        model_b_wins = 0
        
        for metric in success_metrics:
            value_a = getattr(metrics_a, metric, None)
            value_b = getattr(metrics_b, metric, None)
            
            if value_a is not None and value_b is not None:
                improvement = value_b - value_a
                improvement_pct = (improvement / value_a * 100) if value_a != 0 else 0
                
                comparison['improvements'][metric] = {
                    'absolute': improvement,
                    'percentage': improvement_pct,
                    'model_a_value': value_a,
                    'model_b_value': value_b
                }
                
                # Determine winner for this metric
                if improvement > 0.01:  # 1% improvement threshold
                    model_b_wins += 1
                elif improvement < -0.01:  # 1% degradation threshold
                    model_a_wins += 1
                    comparison['degradations'][metric] = improvement_pct
        
        # Determine overall winner
        if model_b_wins > model_a_wins:
            comparison['winner'] = 'model_b'
        elif model_a_wins > model_b_wins:
            comparison['winner'] = 'model_a'
        
        return comparison
    
    def _generate_experiment_recommendation(self, comparison: Dict[str, Any]) -> str:
        """Generate recommendation based on experiment results."""
        winner = comparison['winner']
        improvements = comparison.get('improvements', {})
        degradations = comparison.get('degradations', {})
        
        if winner == 'model_b':
            # Check if improvements are significant
            significant_improvements = [
                metric for metric, data in improvements.items()
                if data['percentage'] > 5  # 5% improvement threshold
            ]
            
            if significant_improvements:
                return f"Deploy Model B - significant improvements in {', '.join(significant_improvements)}"
            else:
                return "Deploy Model B - marginal improvements detected"
        
        elif winner == 'model_a':
            return "Keep Model A - Model B shows degradation in key metrics"
        
        else:
            # Tie - look at specific metrics
            if any(data['percentage'] > 2 for data in improvements.values()):
                return "Consider deploying Model B - minor improvements with no significant degradations"
            else:
                return "Keep Model A - no significant difference detected"
    
    def get_experiment_results(self, experiment_id: str) -> Optional[Dict[str, Any]]:
        """Get results of completed experiment."""
        return self.experiment_results.get(experiment_id)
    
    def list_experiments(self) -> List[Dict[str, Any]]:
        """List all experiments with their status."""
        experiments = []
        
        for exp_id, exp in self.active_experiments.items():
            experiment_info = {
                'experiment_id': exp_id,
                'name': exp['name'],
                'status': exp['status'],
                'start_time': exp['start_time'],
                'traffic_split': exp['traffic_split']
            }
            
            if exp['status'] == 'completed' and exp_id in self.experiment_results:
                experiment_info['winner'] = self.experiment_results[exp_id]['comparison']['winner']
                experiment_info['recommendation'] = self.experiment_results[exp_id]['recommendation']
            
            experiments.append(experiment_info)
        
        return experiments


class ModelValidationOrchestrator:
    """
    Main orchestrator for model validation and testing.
    Coordinates dataset generation, performance monitoring, and A/B testing.
    """
    
    def __init__(self):
        self.dataset_generator = TestDatasetGenerator()
        self.performance_monitor = ModelPerformanceMonitor()
        self.ab_testing = ABTestingFramework()
        self.test_datasets = {}
    
    def create_comprehensive_test_suite(
        self,
        base_consumption_data: pd.DataFrame,
        historical_fraud_cases: List[Dict[str, Any]] = None
    ) -> Dict[str, TestDataset]:
        """
        Create comprehensive test suite with multiple datasets.
        
        Args:
            base_consumption_data: Normal consumption data
            historical_fraud_cases: Known fraud cases for validation
            
        Returns:
            Dictionary of test datasets
        """
        try:
            logger.info("Creating comprehensive test suite")
            
            test_suite = {}
            
            # Create synthetic datasets with different fraud ratios
            for fraud_ratio in [0.1, 0.3, 0.5]:
                dataset = self.dataset_generator.generate_synthetic_dataset(
                    base_consumption_data,
                    fraud_ratio=fraud_ratio,
                    dataset_size=500
                )
                dataset.name = f"Synthetic Dataset (Fraud Ratio: {fraud_ratio:.1%})"
                test_suite[f"synthetic_{int(fraud_ratio*100)}pct"] = dataset
                self.test_datasets[dataset.dataset_id] = dataset
            
            # Create validation dataset if historical data available
            if historical_fraud_cases:
                validation_dataset = self.dataset_generator.create_validation_dataset(
                    base_consumption_data,
                    historical_fraud_cases
                )
                test_suite["validation"] = validation_dataset
                self.test_datasets[validation_dataset.dataset_id] = validation_dataset
            
            logger.info(f"Created test suite with {len(test_suite)} datasets")
            return test_suite
            
        except Exception as e:
            logger.error(f"Error creating test suite: {str(e)}")
            raise
    
    def validate_model_performance(
        self,
        anomaly_detector: AnomalyDetectionOrchestrator,
        fraud_classifier: RandomForestFraudClassifier,
        test_datasets: Dict[str, TestDataset] = None
    ) -> Dict[str, List[ModelPerformanceMetrics]]:
        """
        Validate performance of fraud detection models.
        
        Args:
            anomaly_detector: Anomaly detection model
            fraud_classifier: Fraud classification model
            test_datasets: Test datasets to use (uses stored datasets if None)
            
        Returns:
            Performance metrics for each model and dataset
        """
        try:
            if test_datasets is None:
                test_datasets = self.test_datasets
            
            logger.info(f"Validating model performance on {len(test_datasets)} datasets")
            
            validation_results = {
                'anomaly_detection': [],
                'fraud_classification': []
            }
            
            for dataset_name, dataset in test_datasets.items():
                logger.info(f"Evaluating on dataset: {dataset_name}")
                
                # Evaluate anomaly detection
                if anomaly_detector.is_trained:
                    ad_metrics = self.performance_monitor.evaluate_anomaly_detection(
                        anomaly_detector, dataset
                    )
                    validation_results['anomaly_detection'].append(ad_metrics)
                    self.performance_monitor.add_performance_record(ad_metrics)
                
                # Evaluate fraud classification
                if fraud_classifier.is_trained:
                    fc_metrics = self.performance_monitor.evaluate_fraud_classifier(
                        fraud_classifier, dataset
                    )
                    validation_results['fraud_classification'].append(fc_metrics)
                    self.performance_monitor.add_performance_record(fc_metrics)
            
            logger.info("Model validation completed")
            return validation_results
            
        except Exception as e:
            logger.error(f"Error validating model performance: {str(e)}")
            raise
    
    def run_model_comparison_experiment(
        self,
        current_model: Union[AnomalyDetectionOrchestrator, RandomForestFraudClassifier],
        new_model: Union[AnomalyDetectionOrchestrator, RandomForestFraudClassifier],
        experiment_name: str,
        test_dataset_key: str = "synthetic_30pct"
    ) -> Dict[str, Any]:
        """
        Run A/B test to compare model versions.
        
        Args:
            current_model: Current production model
            new_model: New model to test
            experiment_name: Name for the experiment
            test_dataset_key: Key of test dataset to use
            
        Returns:
            Experiment results
        """
        try:
            if test_dataset_key not in self.test_datasets:
                raise ValueError(f"Test dataset {test_dataset_key} not found")
            
            test_dataset = self.test_datasets[test_dataset_key]
            
            # Create and run experiment
            experiment_id = self.ab_testing.create_experiment(
                experiment_name,
                current_model,
                new_model,
                test_dataset
            )
            
            results = self.ab_testing.run_experiment(
                experiment_id,
                self.performance_monitor
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error running model comparison experiment: {str(e)}")
            raise
    
    def generate_validation_report(self) -> Dict[str, Any]:
        """Generate comprehensive validation report."""
        try:
            report = {
                'report_timestamp': datetime.now().isoformat(),
                'test_datasets': {
                    'total_datasets': len(self.test_datasets),
                    'dataset_summary': []
                },
                'performance_history': {
                    'total_evaluations': len(self.performance_monitor.performance_history),
                    'recent_performance': []
                },
                'experiments': {
                    'total_experiments': len(self.ab_testing.active_experiments),
                    'completed_experiments': len(self.ab_testing.experiment_results),
                    'experiment_summary': self.ab_testing.list_experiments()
                },
                'recommendations': []
            }
            
            # Dataset summary
            for dataset_id, dataset in self.test_datasets.items():
                report['test_datasets']['dataset_summary'].append({
                    'dataset_id': dataset_id,
                    'name': dataset.name,
                    'type': dataset.dataset_type.value,
                    'total_samples': dataset.total_samples,
                    'fraud_samples': dataset.fraud_samples,
                    'created_at': dataset.created_at.isoformat()
                })
            
            # Recent performance
            recent_metrics = self.performance_monitor.performance_history[-10:]
            for metrics in recent_metrics:
                report['performance_history']['recent_performance'].append({
                    'model_type': metrics.model_type.value,
                    'accuracy': metrics.accuracy,
                    'precision': metrics.precision,
                    'recall': metrics.recall,
                    'f1_score': metrics.f1_score,
                    'evaluation_timestamp': metrics.evaluation_timestamp.isoformat()
                })
            
            # Generate recommendations
            report['recommendations'] = self._generate_validation_recommendations(report)
            
            return report
            
        except Exception as e:
            logger.error(f"Error generating validation report: {str(e)}")
            return {}
    
    def _generate_validation_recommendations(self, report: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on validation results."""
        recommendations = []
        
        # Check if we have enough test datasets
        if report['test_datasets']['total_datasets'] < 3:
            recommendations.append("Create additional test datasets for more comprehensive validation")
        
        # Check recent performance
        recent_performance = report['performance_history']['recent_performance']
        if recent_performance:
            avg_accuracy = np.mean([p['accuracy'] for p in recent_performance if p['accuracy']])
            if avg_accuracy < 0.8:
                recommendations.append("Model accuracy below threshold - consider retraining or tuning")
        
        # Check experiment results
        experiments = report['experiments']['experiment_summary']
        pending_experiments = [e for e in experiments if e['status'] == 'active']
        if len(pending_experiments) > 0:
            recommendations.append(f"Complete {len(pending_experiments)} pending experiments")
        
        return recommendations