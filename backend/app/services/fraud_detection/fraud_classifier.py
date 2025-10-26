"""
Fraud classification system for SATAC-IA.
Implements Random Forest classifier for fraud types and feature engineering pipeline.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix
import joblib
import logging
from dataclasses import dataclass
from enum import Enum

from ...models.alert import FraudType
from .anomaly_detector import AnomalyResult

logger = logging.getLogger(__name__)


class FraudSeverity(str, Enum):
    """Fraud severity levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class FraudClassificationResult:
    """Result of fraud classification analysis."""
    fraud_type: FraudType
    confidence: float
    severity: FraudSeverity
    evidence_score: float
    feature_importance: Dict[str, float]
    supporting_evidence: Dict[str, Any]
    estimated_loss_kwh: Optional[float] = None
    estimated_loss_amount: Optional[float] = None


class ConsumptionFeatureEngineer:
    """
    Feature engineering pipeline for consumption data analysis.
    Creates features for fraud detection and classification.
    """
    
    def __init__(self):
        self.scaler = StandardScaler()
        self.feature_names = []
        
    def extract_temporal_features(self, consumption_data: pd.DataFrame) -> pd.DataFrame:
        """Extract time-based features from consumption data."""
        features_df = consumption_data.copy()
        
        # Basic temporal features
        features_df['hour'] = features_df['timestamp'].dt.hour
        features_df['day_of_week'] = features_df['timestamp'].dt.dayofweek
        features_df['month'] = features_df['timestamp'].dt.month
        features_df['is_weekend'] = features_df['day_of_week'].isin([5, 6]).astype(int)
        features_df['is_night'] = features_df['hour'].isin(range(22, 24) + range(0, 6)).astype(int)
        features_df['is_peak_hour'] = features_df['hour'].isin([18, 19, 20, 21]).astype(int)
        
        # Seasonal features
        features_df['season'] = features_df['month'].map({
            12: 0, 1: 0, 2: 0,  # Dry season
            3: 1, 4: 1, 5: 1,   # Hot season
            6: 2, 7: 2, 8: 2,   # Rainy season
            9: 3, 10: 3, 11: 3  # Cool season
        })
        
        return features_df
    
    def extract_consumption_features(self, consumption_data: pd.DataFrame) -> pd.DataFrame:
        """Extract consumption-based features."""
        features_df = consumption_data.copy()
        
        # Basic consumption metrics
        features_df['consumption_rate'] = features_df['active_energy_import']
        features_df['consumption_log'] = np.log1p(features_df['active_energy_import'])
        
        # Rolling statistics (24-hour windows)
        if len(features_df) >= 24:
            features_df['consumption_24h_mean'] = features_df['active_energy_import'].rolling(24, min_periods=1).mean()
            features_df['consumption_24h_std'] = features_df['active_energy_import'].rolling(24, min_periods=1).std()
            features_df['consumption_24h_min'] = features_df['active_energy_import'].rolling(24, min_periods=1).min()
            features_df['consumption_24h_max'] = features_df['active_energy_import'].rolling(24, min_periods=1).max()
            features_df['consumption_24h_range'] = features_df['consumption_24h_max'] - features_df['consumption_24h_min']
        else:
            features_df['consumption_24h_mean'] = features_df['active_energy_import']
            features_df['consumption_24h_std'] = 0
            features_df['consumption_24h_min'] = features_df['active_energy_import']
            features_df['consumption_24h_max'] = features_df['active_energy_import']
            features_df['consumption_24h_range'] = 0
        
        # Consumption ratios and patterns
        features_df['consumption_to_24h_ratio'] = np.where(
            features_df['consumption_24h_mean'] > 0,
            features_df['active_energy_import'] / features_df['consumption_24h_mean'],
            1.0
        )
        
        # Zero consumption indicators
        features_df['is_zero_consumption'] = (features_df['active_energy_import'] == 0).astype(int)
        features_df['is_near_zero'] = (features_df['active_energy_import'] < 0.01).astype(int)
        
        # Consumption variability
        if len(features_df) >= 7:
            features_df['consumption_7d_cv'] = (
                features_df['active_energy_import'].rolling(7*24, min_periods=24).std() /
                features_df['active_energy_import'].rolling(7*24, min_periods=24).mean()
            ).fillna(0)
        else:
            features_df['consumption_7d_cv'] = 0
        
        return features_df
    
    def extract_power_quality_features(self, consumption_data: pd.DataFrame) -> pd.DataFrame:
        """Extract power quality features."""
        features_df = consumption_data.copy()
        
        # Power factor features
        if 'power_factor' in features_df.columns:
            features_df['power_factor_filled'] = features_df['power_factor'].fillna(0.9)
            features_df['low_power_factor'] = (features_df['power_factor_filled'] < 0.8).astype(int)
            features_df['power_factor_variation'] = features_df['power_factor_filled'].rolling(24, min_periods=1).std().fillna(0)
        else:
            features_df['power_factor_filled'] = 0.9
            features_df['low_power_factor'] = 0
            features_df['power_factor_variation'] = 0
        
        # Voltage features
        voltage_cols = ['voltage_l1', 'voltage_l2', 'voltage_l3']
        available_voltage_cols = [col for col in voltage_cols if col in features_df.columns]
        
        if available_voltage_cols:
            features_df['avg_voltage'] = features_df[available_voltage_cols].mean(axis=1)
            features_df['voltage_imbalance'] = features_df[available_voltage_cols].std(axis=1).fillna(0)
            features_df['low_voltage'] = (features_df['avg_voltage'] < 200).astype(int)
            features_df['high_voltage'] = (features_df['avg_voltage'] > 250).astype(int)
        else:
            features_df['avg_voltage'] = 230.0
            features_df['voltage_imbalance'] = 0
            features_df['low_voltage'] = 0
            features_df['high_voltage'] = 0
        
        # Current features
        current_cols = ['current_l1', 'current_l2', 'current_l3']
        available_current_cols = [col for col in current_cols if col in features_df.columns]
        
        if available_current_cols:
            features_df['avg_current'] = features_df[available_current_cols].mean(axis=1)
            features_df['current_imbalance'] = features_df[available_current_cols].std(axis=1).fillna(0)
            features_df['zero_current'] = (features_df['avg_current'] < 0.1).astype(int)
        else:
            features_df['avg_current'] = 0
            features_df['current_imbalance'] = 0
            features_df['zero_current'] = 0
        
        return features_df
    
    def extract_fraud_indicators(self, consumption_data: pd.DataFrame, baseline: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """Extract fraud-specific indicator features."""
        features_df = consumption_data.copy()
        
        # Baseline comparison features
        if baseline:
            avg_consumption = baseline.get('avg_hourly_consumption', 1.0)
            std_consumption = baseline.get('std_hourly_consumption', 0.1)
            
            features_df['consumption_z_score'] = (
                features_df['active_energy_import'] - avg_consumption
            ) / max(std_consumption, 0.01)
            
            features_df['below_baseline'] = (
                features_df['active_energy_import'] < avg_consumption * 0.5
            ).astype(int)
            
            features_df['far_below_baseline'] = (
                features_df['active_energy_import'] < avg_consumption * 0.1
            ).astype(int)
        else:
            features_df['consumption_z_score'] = 0
            features_df['below_baseline'] = 0
            features_df['far_below_baseline'] = 0
        
        # Sudden change indicators
        features_df['consumption_diff'] = features_df['active_energy_import'].diff().fillna(0)
        features_df['consumption_pct_change'] = features_df['active_energy_import'].pct_change().fillna(0)
        features_df['sudden_drop'] = (features_df['consumption_pct_change'] < -0.8).astype(int)
        features_df['sudden_spike'] = (features_df['consumption_pct_change'] > 5.0).astype(int)
        
        # Pattern break indicators
        if len(features_df) >= 24:
            # Compare current hour to same hour in previous days
            features_df['hour_of_day'] = features_df['timestamp'].dt.hour
            features_df['same_hour_avg'] = features_df.groupby('hour_of_day')['active_energy_import'].transform(
                lambda x: x.shift(24).rolling(7*24, min_periods=24).mean()
            ).fillna(features_df['active_energy_import'])
            
            features_df['hour_pattern_deviation'] = np.abs(
                features_df['active_energy_import'] - features_df['same_hour_avg']
            ) / (features_df['same_hour_avg'] + 0.01)
        else:
            features_df['same_hour_avg'] = features_df['active_energy_import']
            features_df['hour_pattern_deviation'] = 0
        
        # Tamper indicators
        features_df['power_consumption_mismatch'] = 0  # Placeholder for power vs consumption mismatch
        if 'avg_voltage' in features_df.columns and 'avg_current' in features_df.columns:
            expected_power = features_df['avg_voltage'] * features_df['avg_current'] / 1000  # kW
            actual_power = features_df.get('active_power', expected_power)
            features_df['power_consumption_mismatch'] = np.abs(expected_power - actual_power) / (expected_power + 0.01)
        
        return features_df
    
    def create_feature_matrix(
        self, 
        consumption_data: pd.DataFrame, 
        baseline: Optional[Dict[str, Any]] = None
    ) -> Tuple[np.ndarray, List[str]]:
        """
        Create complete feature matrix for fraud classification.
        
        Args:
            consumption_data: Raw consumption data
            baseline: Baseline profile for comparison
            
        Returns:
            Tuple of (feature_matrix, feature_names)
        """
        # Extract all feature types
        features_df = self.extract_temporal_features(consumption_data)
        features_df = self.extract_consumption_features(features_df)
        features_df = self.extract_power_quality_features(features_df)
        features_df = self.extract_fraud_indicators(features_df, baseline)
        
        # Select final features for classification
        self.feature_names = [
            # Temporal features
            'hour', 'day_of_week', 'month', 'is_weekend', 'is_night', 'is_peak_hour', 'season',
            
            # Consumption features
            'consumption_rate', 'consumption_log', 'consumption_24h_mean', 'consumption_24h_std',
            'consumption_24h_range', 'consumption_to_24h_ratio', 'is_zero_consumption', 'is_near_zero',
            'consumption_7d_cv',
            
            # Power quality features
            'power_factor_filled', 'low_power_factor', 'power_factor_variation',
            'avg_voltage', 'voltage_imbalance', 'low_voltage', 'high_voltage',
            'avg_current', 'current_imbalance', 'zero_current',
            
            # Fraud indicators
            'consumption_z_score', 'below_baseline', 'far_below_baseline',
            'consumption_diff', 'consumption_pct_change', 'sudden_drop', 'sudden_spike',
            'hour_pattern_deviation', 'power_consumption_mismatch'
        ]
        
        # Create feature matrix
        feature_matrix = features_df[self.feature_names].fillna(0).values
        
        return feature_matrix, self.feature_names


class RandomForestFraudClassifier:
    """
    Random Forest classifier for fraud type classification.
    Classifies different types of electricity fraud.
    """
    
    def __init__(self, n_estimators: int = 100, random_state: int = 42):
        self.n_estimators = n_estimators
        self.random_state = random_state
        self.model = None
        self.label_encoder = LabelEncoder()
        self.feature_engineer = ConsumptionFeatureEngineer()
        self.feature_importance = {}
        self.is_trained = False
        
    def prepare_training_data(
        self, 
        labeled_fraud_data: List[Dict[str, Any]]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare training data from labeled fraud examples.
        
        Args:
            labeled_fraud_data: List of fraud examples with labels
            
        Returns:
            Tuple of (X, y) for training
        """
        X_list = []
        y_list = []
        
        for fraud_example in labeled_fraud_data:
            consumption_data = fraud_example['consumption_data']
            fraud_type = fraud_example['fraud_type']
            baseline = fraud_example.get('baseline')
            
            # Extract features
            features, _ = self.feature_engineer.create_feature_matrix(consumption_data, baseline)
            
            # Add features for each data point
            for feature_row in features:
                X_list.append(feature_row)
                y_list.append(fraud_type)
        
        X = np.array(X_list)
        y = self.label_encoder.fit_transform(y_list)
        
        return X, y
    
    def train(self, labeled_fraud_data: List[Dict[str, Any]]) -> bool:
        """
        Train the Random Forest classifier.
        
        Args:
            labeled_fraud_data: Labeled training examples
            
        Returns:
            True if training successful
        """
        try:
            if len(labeled_fraud_data) < 10:
                logger.warning("Insufficient labeled data for training")
                return False
            
            # Prepare training data
            X, y = self.prepare_training_data(labeled_fraud_data)
            
            if len(X) < 50:
                logger.warning("Insufficient training samples")
                return False
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=self.random_state, stratify=y
            )
            
            # Train Random Forest
            self.model = RandomForestClassifier(
                n_estimators=self.n_estimators,
                random_state=self.random_state,
                class_weight='balanced',
                max_depth=10,
                min_samples_split=5,
                min_samples_leaf=2
            )
            
            self.model.fit(X_train, y_train)
            
            # Calculate feature importance
            feature_names = self.feature_engineer.feature_names
            self.feature_importance = dict(zip(
                feature_names, 
                self.model.feature_importances_
            ))
            
            # Evaluate on test set
            y_pred = self.model.predict(X_test)
            logger.info("Training completed. Classification report:")
            logger.info(classification_report(y_test, y_pred, 
                                           target_names=self.label_encoder.classes_))
            
            self.is_trained = True
            return True
            
        except Exception as e:
            logger.error(f"Error training fraud classifier: {str(e)}")
            return False
    
    def classify_fraud(
        self, 
        consumption_data: pd.DataFrame,
        baseline: Optional[Dict[str, Any]] = None,
        anomaly_results: Optional[List[AnomalyResult]] = None
    ) -> List[FraudClassificationResult]:
        """
        Classify fraud types in consumption data.
        
        Args:
            consumption_data: Data to analyze
            baseline: Baseline profile
            anomaly_results: Results from anomaly detection
            
        Returns:
            List of fraud classification results
        """
        if not self.is_trained:
            logger.error("Classifier not trained. Call train() first.")
            return []
        
        try:
            # Extract features
            features, _ = self.feature_engineer.create_feature_matrix(consumption_data, baseline)
            
            # Predict fraud types and probabilities
            predictions = self.model.predict(features)
            probabilities = self.model.predict_proba(features)
            
            results = []
            for i, (pred, probs) in enumerate(zip(predictions, probabilities)):
                # Get fraud type
                fraud_type = self.label_encoder.inverse_transform([pred])[0]
                confidence = np.max(probs)
                
                # Determine severity based on confidence and anomaly scores
                severity = self._determine_severity(confidence, anomaly_results, i)
                
                # Calculate evidence score
                evidence_score = self._calculate_evidence_score(
                    features[i], anomaly_results, i
                )
                
                # Get feature importance for this prediction
                top_features = self._get_top_features(features[i])
                
                # Estimate losses
                estimated_loss_kwh, estimated_loss_amount = self._estimate_losses(
                    consumption_data.iloc[i], baseline, fraud_type
                )
                
                # Create supporting evidence
                supporting_evidence = self._create_supporting_evidence(
                    consumption_data.iloc[i], features[i], anomaly_results, i
                )
                
                result = FraudClassificationResult(
                    fraud_type=FraudType(fraud_type),
                    confidence=confidence,
                    severity=severity,
                    evidence_score=evidence_score,
                    feature_importance=top_features,
                    supporting_evidence=supporting_evidence,
                    estimated_loss_kwh=estimated_loss_kwh,
                    estimated_loss_amount=estimated_loss_amount
                )
                
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Error classifying fraud: {str(e)}")
            return []
    
    def _determine_severity(
        self, 
        confidence: float, 
        anomaly_results: Optional[List[AnomalyResult]], 
        index: int
    ) -> FraudSeverity:
        """Determine fraud severity based on confidence and anomaly scores."""
        base_severity = confidence
        
        # Boost severity if anomaly detection also flagged this
        if anomaly_results and index < len(anomaly_results):
            anomaly_result = anomaly_results[index]
            if anomaly_result.is_anomaly:
                base_severity = min(1.0, base_severity + anomaly_result.anomaly_score * 0.3)
        
        if base_severity >= 0.9:
            return FraudSeverity.CRITICAL
        elif base_severity >= 0.7:
            return FraudSeverity.HIGH
        elif base_severity >= 0.5:
            return FraudSeverity.MEDIUM
        else:
            return FraudSeverity.LOW
    
    def _calculate_evidence_score(
        self, 
        features: np.ndarray, 
        anomaly_results: Optional[List[AnomalyResult]], 
        index: int
    ) -> float:
        """Calculate overall evidence score for fraud."""
        # Base score from feature values
        feature_names = self.feature_engineer.feature_names
        evidence_score = 0.0
        
        # Weight important fraud indicators
        fraud_indicators = {
            'is_zero_consumption': 0.3,
            'far_below_baseline': 0.25,
            'sudden_drop': 0.2,
            'power_consumption_mismatch': 0.15,
            'zero_current': 0.1
        }
        
        for i, feature_name in enumerate(feature_names):
            if feature_name in fraud_indicators and features[i] > 0:
                evidence_score += fraud_indicators[feature_name] * features[i]
        
        # Add anomaly detection evidence
        if anomaly_results and index < len(anomaly_results):
            anomaly_result = anomaly_results[index]
            if anomaly_result.is_anomaly:
                evidence_score += anomaly_result.anomaly_score * 0.3
        
        return min(1.0, evidence_score)
    
    def _get_top_features(self, features: np.ndarray, top_k: int = 5) -> Dict[str, float]:
        """Get top contributing features for this prediction."""
        feature_names = self.feature_engineer.feature_names
        feature_contributions = {}
        
        for i, (name, value) in enumerate(zip(feature_names, features)):
            importance = self.feature_importance.get(name, 0)
            contribution = importance * abs(value)
            feature_contributions[name] = contribution
        
        # Sort by contribution and return top k
        sorted_features = sorted(
            feature_contributions.items(), 
            key=lambda x: x[1], 
            reverse=True
        )
        
        return dict(sorted_features[:top_k])
    
    def _estimate_losses(
        self, 
        data_point: pd.Series, 
        baseline: Optional[Dict[str, Any]], 
        fraud_type: str
    ) -> Tuple[Optional[float], Optional[float]]:
        """Estimate energy and financial losses from fraud."""
        if not baseline:
            return None, None
        
        expected_consumption = baseline.get('avg_hourly_consumption', 0)
        actual_consumption = data_point['active_energy_import']
        
        # Estimate hourly loss
        hourly_loss_kwh = max(0, expected_consumption - actual_consumption)
        
        # Estimate daily loss (assuming pattern continues)
        daily_loss_kwh = hourly_loss_kwh * 24
        
        # Estimate financial loss (assuming 100 GNF per kWh)
        daily_loss_amount = daily_loss_kwh * 100  # GNF
        
        return daily_loss_kwh, daily_loss_amount
    
    def _create_supporting_evidence(
        self, 
        data_point: pd.Series, 
        features: np.ndarray, 
        anomaly_results: Optional[List[AnomalyResult]], 
        index: int
    ) -> Dict[str, Any]:
        """Create supporting evidence dictionary."""
        evidence = {
            'timestamp': data_point['timestamp'],
            'consumption_value': data_point['active_energy_import'],
            'key_indicators': {}
        }
        
        feature_names = self.feature_engineer.feature_names
        
        # Add key fraud indicators
        fraud_indicators = [
            'is_zero_consumption', 'far_below_baseline', 'sudden_drop',
            'power_consumption_mismatch', 'zero_current', 'low_voltage'
        ]
        
        for i, feature_name in enumerate(feature_names):
            if feature_name in fraud_indicators and features[i] > 0:
                evidence['key_indicators'][feature_name] = float(features[i])
        
        # Add anomaly detection evidence
        if anomaly_results and index < len(anomaly_results):
            anomaly_result = anomaly_results[index]
            evidence['anomaly_detection'] = {
                'is_anomaly': anomaly_result.is_anomaly,
                'anomaly_score': anomaly_result.anomaly_score,
                'algorithm': anomaly_result.algorithm_used
            }
        
        return evidence


class FraudEvidenceCollector:
    """
    Collects and organizes evidence for fraud cases.
    Builds comprehensive evidence packages for investigation.
    """
    
    def __init__(self):
        self.evidence_types = [
            'consumption_patterns',
            'power_quality_anomalies',
            'temporal_inconsistencies',
            'baseline_deviations',
            'technical_indicators'
        ]
    
    def collect_evidence(
        self, 
        meter_id: str,
        consumption_data: pd.DataFrame,
        classification_results: List[FraudClassificationResult],
        anomaly_results: List[AnomalyResult],
        baseline: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Collect comprehensive evidence for fraud case.
        
        Args:
            meter_id: Meter identifier
            consumption_data: Raw consumption data
            classification_results: Fraud classification results
            anomaly_results: Anomaly detection results
            baseline: Baseline profile
            
        Returns:
            Comprehensive evidence package
        """
        evidence_package = {
            'meter_id': meter_id,
            'collection_timestamp': datetime.now(),
            'evidence_summary': {},
            'detailed_evidence': {},
            'confidence_assessment': {}
        }
        
        # Collect consumption pattern evidence
        evidence_package['detailed_evidence']['consumption_patterns'] = \
            self._collect_consumption_evidence(consumption_data, baseline)
        
        # Collect power quality evidence
        evidence_package['detailed_evidence']['power_quality_anomalies'] = \
            self._collect_power_quality_evidence(consumption_data)
        
        # Collect temporal evidence
        evidence_package['detailed_evidence']['temporal_inconsistencies'] = \
            self._collect_temporal_evidence(consumption_data, baseline)
        
        # Collect classification evidence
        evidence_package['detailed_evidence']['fraud_classification'] = \
            self._collect_classification_evidence(classification_results)
        
        # Collect anomaly detection evidence
        evidence_package['detailed_evidence']['anomaly_detection'] = \
            self._collect_anomaly_evidence(anomaly_results)
        
        # Create evidence summary
        evidence_package['evidence_summary'] = self._create_evidence_summary(
            evidence_package['detailed_evidence']
        )
        
        # Assess overall confidence
        evidence_package['confidence_assessment'] = self._assess_confidence(
            classification_results, anomaly_results
        )
        
        return evidence_package
    
    def _collect_consumption_evidence(
        self, 
        consumption_data: pd.DataFrame, 
        baseline: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Collect consumption pattern evidence."""
        evidence = {
            'zero_consumption_periods': 0,
            'near_zero_periods': 0,
            'sudden_drops': 0,
            'consumption_statistics': {}
        }
        
        # Count zero and near-zero consumption periods
        evidence['zero_consumption_periods'] = (consumption_data['active_energy_import'] == 0).sum()
        evidence['near_zero_periods'] = (consumption_data['active_energy_import'] < 0.01).sum()
        
        # Count sudden drops
        pct_changes = consumption_data['active_energy_import'].pct_change()
        evidence['sudden_drops'] = (pct_changes < -0.8).sum()
        
        # Basic statistics
        evidence['consumption_statistics'] = {
            'mean': float(consumption_data['active_energy_import'].mean()),
            'std': float(consumption_data['active_energy_import'].std()),
            'min': float(consumption_data['active_energy_import'].min()),
            'max': float(consumption_data['active_energy_import'].max()),
            'total_periods': len(consumption_data)
        }
        
        # Baseline comparison
        if baseline:
            expected_avg = baseline.get('avg_hourly_consumption', 0)
            actual_avg = evidence['consumption_statistics']['mean']
            evidence['baseline_deviation'] = {
                'expected_avg': expected_avg,
                'actual_avg': actual_avg,
                'deviation_pct': ((actual_avg - expected_avg) / expected_avg * 100) if expected_avg > 0 else 0
            }
        
        return evidence
    
    def _collect_power_quality_evidence(self, consumption_data: pd.DataFrame) -> Dict[str, Any]:
        """Collect power quality evidence."""
        evidence = {
            'voltage_anomalies': 0,
            'current_anomalies': 0,
            'power_factor_issues': 0
        }
        
        # Voltage anomalies
        voltage_cols = ['voltage_l1', 'voltage_l2', 'voltage_l3']
        available_voltage_cols = [col for col in voltage_cols if col in consumption_data.columns]
        
        if available_voltage_cols:
            avg_voltage = consumption_data[available_voltage_cols].mean(axis=1)
            evidence['voltage_anomalies'] = ((avg_voltage < 200) | (avg_voltage > 250)).sum()
        
        # Current anomalies
        current_cols = ['current_l1', 'current_l2', 'current_l3']
        available_current_cols = [col for col in current_cols if col in consumption_data.columns]
        
        if available_current_cols:
            avg_current = consumption_data[available_current_cols].mean(axis=1)
            evidence['current_anomalies'] = (avg_current < 0.1).sum()
        
        # Power factor issues
        if 'power_factor' in consumption_data.columns:
            evidence['power_factor_issues'] = (consumption_data['power_factor'] < 0.8).sum()
        
        return evidence
    
    def _collect_temporal_evidence(
        self, 
        consumption_data: pd.DataFrame, 
        baseline: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Collect temporal inconsistency evidence."""
        evidence = {
            'night_consumption_anomalies': 0,
            'weekend_pattern_breaks': 0,
            'hourly_pattern_deviations': {}
        }
        
        # Night consumption anomalies (high consumption during night hours)
        consumption_data['hour'] = consumption_data['timestamp'].dt.hour
        night_hours = consumption_data['hour'].isin(range(22, 24) + range(0, 6))
        night_consumption = consumption_data[night_hours]['active_energy_import']
        
        if len(night_consumption) > 0:
            night_avg = night_consumption.mean()
            overall_avg = consumption_data['active_energy_import'].mean()
            if night_avg > overall_avg * 1.5:  # Night consumption 50% higher than average
                evidence['night_consumption_anomalies'] = len(night_consumption)
        
        # Hourly pattern analysis
        if baseline and 'hourly_pattern' in baseline:
            hourly_actual = consumption_data.groupby('hour')['active_energy_import'].mean()
            hourly_expected = baseline['hourly_pattern']
            
            for hour in hourly_actual.index:
                if hour in hourly_expected:
                    expected = hourly_expected[hour]
                    actual = hourly_actual[hour]
                    deviation = abs(actual - expected) / (expected + 0.01)
                    evidence['hourly_pattern_deviations'][str(hour)] = float(deviation)
        
        return evidence
    
    def _collect_classification_evidence(
        self, 
        classification_results: List[FraudClassificationResult]
    ) -> Dict[str, Any]:
        """Collect fraud classification evidence."""
        if not classification_results:
            return {}
        
        # Get the highest confidence result
        best_result = max(classification_results, key=lambda x: x.confidence)
        
        evidence = {
            'predicted_fraud_type': best_result.fraud_type.value,
            'confidence': best_result.confidence,
            'severity': best_result.severity.value,
            'evidence_score': best_result.evidence_score,
            'top_features': best_result.feature_importance,
            'estimated_losses': {
                'kwh': best_result.estimated_loss_kwh,
                'amount': best_result.estimated_loss_amount
            }
        }
        
        return evidence
    
    def _collect_anomaly_evidence(self, anomaly_results: List[AnomalyResult]) -> Dict[str, Any]:
        """Collect anomaly detection evidence."""
        if not anomaly_results:
            return {}
        
        anomalies = [r for r in anomaly_results if r.is_anomaly]
        
        evidence = {
            'total_anomalies': len(anomalies),
            'anomaly_rate': len(anomalies) / len(anomaly_results) if anomaly_results else 0,
            'algorithms_used': list(set(r.algorithm_used for r in anomaly_results)),
            'max_anomaly_score': max(r.anomaly_score for r in anomalies) if anomalies else 0,
            'pattern_types': list(set(r.pattern_type for r in anomalies if r.pattern_type))
        }
        
        return evidence
    
    def _create_evidence_summary(self, detailed_evidence: Dict[str, Any]) -> Dict[str, Any]:
        """Create high-level evidence summary."""
        summary = {
            'fraud_likelihood': 'low',
            'key_indicators': [],
            'evidence_strength': 0.0
        }
        
        # Analyze consumption evidence
        consumption_ev = detailed_evidence.get('consumption_patterns', {})
        if consumption_ev.get('zero_consumption_periods', 0) > 0:
            summary['key_indicators'].append('zero_consumption_detected')
        
        # Analyze classification evidence
        classification_ev = detailed_evidence.get('fraud_classification', {})
        if classification_ev.get('confidence', 0) > 0.7:
            summary['key_indicators'].append('high_confidence_classification')
            summary['fraud_likelihood'] = 'high'
        elif classification_ev.get('confidence', 0) > 0.5:
            summary['fraud_likelihood'] = 'medium'
        
        # Analyze anomaly evidence
        anomaly_ev = detailed_evidence.get('anomaly_detection', {})
        if anomaly_ev.get('anomaly_rate', 0) > 0.3:
            summary['key_indicators'].append('high_anomaly_rate')
        
        # Calculate overall evidence strength
        strength_factors = [
            classification_ev.get('confidence', 0) * 0.4,
            min(1.0, anomaly_ev.get('anomaly_rate', 0) * 2) * 0.3,
            min(1.0, consumption_ev.get('zero_consumption_periods', 0) / 10) * 0.3
        ]
        
        summary['evidence_strength'] = sum(strength_factors)
        
        return summary
    
    def _assess_confidence(
        self, 
        classification_results: List[FraudClassificationResult],
        anomaly_results: List[AnomalyResult]
    ) -> Dict[str, Any]:
        """Assess overall confidence in fraud detection."""
        assessment = {
            'overall_confidence': 0.0,
            'classification_confidence': 0.0,
            'anomaly_confidence': 0.0,
            'evidence_consistency': 0.0
        }
        
        # Classification confidence
        if classification_results:
            assessment['classification_confidence'] = max(r.confidence for r in classification_results)
        
        # Anomaly detection confidence
        if anomaly_results:
            anomalies = [r for r in anomaly_results if r.is_anomaly]
            if anomalies:
                assessment['anomaly_confidence'] = max(r.confidence for r in anomalies)
        
        # Evidence consistency (both methods agree)
        if assessment['classification_confidence'] > 0.5 and assessment['anomaly_confidence'] > 0.5:
            assessment['evidence_consistency'] = 1.0
        elif assessment['classification_confidence'] > 0.3 and assessment['anomaly_confidence'] > 0.3:
            assessment['evidence_consistency'] = 0.7
        else:
            assessment['evidence_consistency'] = 0.3
        
        # Overall confidence
        assessment['overall_confidence'] = (
            assessment['classification_confidence'] * 0.4 +
            assessment['anomaly_confidence'] * 0.3 +
            assessment['evidence_consistency'] * 0.3
        )
        
        return assessment