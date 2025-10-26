"""
Fraud detection service package for SATAC-IA system.
Provides AI-powered fraud detection capabilities including anomaly detection,
fraud classification, alert generation, and model validation.
"""

from .anomaly_detector import (
    AnomalyDetectionOrchestrator,
    AnomalyResult,
    BaselineProfileGenerator,
    IsolationForestDetector,
    LSTMPatternDetector
)

from .fraud_classifier import (
    RandomForestFraudClassifier,
    FraudClassificationResult,
    FraudSeverity,
    ConsumptionFeatureEngineer,
    FraudEvidenceCollector
)

from .alert_generator import (
    RealTimeAlertGenerator,
    AlertContext,
    AlertTriggerEngine,
    AlertPrioritizer,
    AlertRouter,
    AlertEscalationManager
)

from .model_validator import (
    ModelValidationOrchestrator,
    ModelPerformanceMonitor,
    TestDatasetGenerator,
    ABTestingFramework,
    ModelPerformanceMetrics,
    TestDataset
)

__all__ = [
    # Anomaly Detection
    "AnomalyDetectionOrchestrator",
    "AnomalyResult", 
    "BaselineProfileGenerator",
    "IsolationForestDetector",
    "LSTMPatternDetector",
    
    # Fraud Classification
    "RandomForestFraudClassifier",
    "FraudClassificationResult",
    "FraudSeverity",
    "ConsumptionFeatureEngineer",
    "FraudEvidenceCollector",
    
    # Alert Generation
    "RealTimeAlertGenerator",
    "AlertContext",
    "AlertTriggerEngine", 
    "AlertPrioritizer",
    "AlertRouter",
    "AlertEscalationManager",
    
    # Model Validation
    "ModelValidationOrchestrator",
    "ModelPerformanceMonitor",
    "TestDatasetGenerator",
    "ABTestingFramework",
    "ModelPerformanceMetrics",
    "TestDataset"
]