"""
Anomaly detection algorithms for fraud detection in SATAC-IA system.
Implements Isolation Forest and LSTM neural network for consumption pattern analysis.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import joblib
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Optional TensorFlow imports
try:
    from tensorflow.keras.models import Sequential, Model
    from tensorflow.keras.layers import LSTM, Dense, Dropout, Input
    from tensorflow.keras.optimizers import Adam
    from tensorflow.keras.callbacks import EarlyStopping
    TENSORFLOW_AVAILABLE = True
except ImportError:
    TENSORFLOW_AVAILABLE = False
    logger.warning("TensorFlow not available. LSTM-based anomaly detection will be disabled.")


@dataclass
class AnomalyResult:
    """Result of anomaly detection analysis."""
    is_anomaly: bool
    anomaly_score: float
    confidence: float
    algorithm_used: str
    baseline_value: Optional[float] = None
    detected_value: Optional[float] = None
    pattern_type: Optional[str] = None
    evidence: Optional[Dict[str, Any]] = None


class BaselineProfileGenerator:
    """
    Generates baseline consumption profiles for customers.
    Creates normal behavior patterns for anomaly detection.
    """
    
    def __init__(self):
        self.profiles = {}
        self.scaler = StandardScaler()
        
    def generate_customer_baseline(
        self, 
        meter_id: str, 
        consumption_data: pd.DataFrame,
        days_lookback: int = 30
    ) -> Dict[str, Any]:
        """
        Generate baseline consumption profile for a customer.
        
        Args:
            meter_id: Meter identifier
            consumption_data: Historical consumption data
            days_lookback: Number of days to use for baseline
            
        Returns:
            Dictionary containing baseline profile metrics
        """
        try:
            # Filter data for the lookback period
            cutoff_date = datetime.now() - timedelta(days=days_lookback)
            recent_data = consumption_data[
                consumption_data['timestamp'] >= cutoff_date
            ].copy()
            
            if len(recent_data) < 10:  # Minimum data points required
                logger.warning(f"Insufficient data for baseline generation: {meter_id}")
                return self._default_baseline()
            
            # Extract time-based features
            recent_data['hour'] = recent_data['timestamp'].dt.hour
            recent_data['day_of_week'] = recent_data['timestamp'].dt.dayofweek
            recent_data['is_weekend'] = recent_data['day_of_week'].isin([5, 6])
            
            # Calculate baseline metrics
            baseline = {
                'meter_id': meter_id,
                'generated_at': datetime.now(),
                'data_points': len(recent_data),
                'period_days': days_lookback,
                
                # Consumption statistics
                'avg_daily_consumption': recent_data.groupby(
                    recent_data['timestamp'].dt.date
                )['active_energy_import'].sum().mean(),
                
                'avg_hourly_consumption': recent_data['active_energy_import'].mean(),
                'std_hourly_consumption': recent_data['active_energy_import'].std(),
                'max_hourly_consumption': recent_data['active_energy_import'].max(),
                'min_hourly_consumption': recent_data['active_energy_import'].min(),
                
                # Time-based patterns
                'hourly_pattern': recent_data.groupby('hour')['active_energy_import'].mean().to_dict(),
                'daily_pattern': recent_data.groupby('day_of_week')['active_energy_import'].mean().to_dict(),
                'weekend_avg': recent_data[recent_data['is_weekend']]['active_energy_import'].mean(),
                'weekday_avg': recent_data[~recent_data['is_weekend']]['active_energy_import'].mean(),
                
                # Power quality patterns
                'avg_power_factor': recent_data['power_factor'].mean() if 'power_factor' in recent_data else None,
                'avg_voltage': recent_data[['voltage_l1', 'voltage_l2', 'voltage_l3']].mean().mean() if 'voltage_l1' in recent_data else None,
                
                # Variability metrics
                'consumption_cv': recent_data['active_energy_import'].std() / recent_data['active_energy_import'].mean() if recent_data['active_energy_import'].mean() > 0 else 0,
                'peak_to_avg_ratio': recent_data['active_energy_import'].max() / recent_data['active_energy_import'].mean() if recent_data['active_energy_import'].mean() > 0 else 0,
            }
            
            # Store profile for future use
            self.profiles[meter_id] = baseline
            
            logger.info(f"Generated baseline profile for meter {meter_id}")
            return baseline
            
        except Exception as e:
            logger.error(f"Error generating baseline for {meter_id}: {str(e)}")
            return self._default_baseline()
    
    def _default_baseline(self) -> Dict[str, Any]:
        """Return default baseline when data is insufficient."""
        return {
            'meter_id': None,
            'generated_at': datetime.now(),
            'data_points': 0,
            'avg_daily_consumption': 10.0,  # Default 10 kWh/day
            'avg_hourly_consumption': 0.42,  # Default hourly average
            'std_hourly_consumption': 0.2,
            'consumption_cv': 0.5,
            'peak_to_avg_ratio': 3.0,
        }
    
    def get_baseline(self, meter_id: str) -> Optional[Dict[str, Any]]:
        """Get stored baseline profile for a meter."""
        return self.profiles.get(meter_id)


class IsolationForestDetector:
    """
    Isolation Forest algorithm for consumption anomaly detection.
    Detects outliers in consumption patterns.
    """
    
    def __init__(self, contamination: float = 0.1, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = []
        
    def prepare_features(self, consumption_data: pd.DataFrame) -> np.ndarray:
        """
        Prepare features for Isolation Forest.
        
        Args:
            consumption_data: Consumption data DataFrame
            
        Returns:
            Feature matrix for anomaly detection
        """
        features_df = consumption_data.copy()
        
        # Time-based features
        features_df['hour'] = features_df['timestamp'].dt.hour
        features_df['day_of_week'] = features_df['timestamp'].dt.dayofweek
        features_df['is_weekend'] = features_df['day_of_week'].isin([5, 6]).astype(int)
        features_df['month'] = features_df['timestamp'].dt.month
        
        # Consumption features
        features_df['consumption_rate'] = features_df['active_energy_import']
        
        # Rolling statistics (if enough data)
        if len(features_df) >= 24:  # At least 24 hours of data
            features_df['consumption_24h_avg'] = features_df['active_energy_import'].rolling(24, min_periods=1).mean()
            features_df['consumption_24h_std'] = features_df['active_energy_import'].rolling(24, min_periods=1).std()
        else:
            features_df['consumption_24h_avg'] = features_df['active_energy_import']
            features_df['consumption_24h_std'] = 0
        
        # Power quality features (if available)
        if 'power_factor' in features_df.columns:
            features_df['power_factor_filled'] = features_df['power_factor'].fillna(0.9)
        else:
            features_df['power_factor_filled'] = 0.9
            
        if 'voltage_l1' in features_df.columns:
            features_df['avg_voltage'] = features_df[['voltage_l1', 'voltage_l2', 'voltage_l3']].mean(axis=1)
        else:
            features_df['avg_voltage'] = 230.0
        
        # Select features for model
        self.feature_names = [
            'hour', 'day_of_week', 'is_weekend', 'month',
            'consumption_rate', 'consumption_24h_avg', 'consumption_24h_std',
            'power_factor_filled', 'avg_voltage'
        ]
        
        feature_matrix = features_df[self.feature_names].fillna(0).values
        return feature_matrix
    
    def train(self, consumption_data: pd.DataFrame) -> bool:
        """
        Train the Isolation Forest model.
        
        Args:
            consumption_data: Historical consumption data for training
            
        Returns:
            True if training successful, False otherwise
        """
        try:
            if len(consumption_data) < 50:  # Minimum training data
                logger.warning("Insufficient data for Isolation Forest training")
                return False
            
            # Prepare features
            features = self.prepare_features(consumption_data)
            
            # Scale features
            features_scaled = self.scaler.fit_transform(features)
            
            # Train Isolation Forest
            self.model = IsolationForest(
                contamination=self.contamination,
                random_state=self.random_state,
                n_estimators=100
            )
            
            self.model.fit(features_scaled)
            
            logger.info(f"Isolation Forest trained with {len(consumption_data)} samples")
            return True
            
        except Exception as e:
            logger.error(f"Error training Isolation Forest: {str(e)}")
            return False
    
    def detect_anomalies(
        self, 
        consumption_data: pd.DataFrame,
        baseline: Optional[Dict[str, Any]] = None
    ) -> List[AnomalyResult]:
        """
        Detect anomalies in consumption data.
        
        Args:
            consumption_data: Data to analyze for anomalies
            baseline: Baseline profile for comparison
            
        Returns:
            List of anomaly detection results
        """
        if self.model is None:
            logger.error("Model not trained. Call train() first.")
            return []
        
        try:
            # Prepare features
            features = self.prepare_features(consumption_data)
            features_scaled = self.scaler.transform(features)
            
            # Predict anomalies
            anomaly_labels = self.model.predict(features_scaled)  # -1 for anomaly, 1 for normal
            anomaly_scores = self.model.decision_function(features_scaled)
            
            results = []
            for i, (label, score) in enumerate(zip(anomaly_labels, anomaly_scores)):
                is_anomaly = label == -1
                
                # Convert score to 0-1 range (lower scores indicate anomalies)
                normalized_score = max(0, min(1, (score + 0.5) / 1.0))
                confidence = 1 - normalized_score if is_anomaly else normalized_score
                
                # Get baseline comparison if available
                baseline_value = None
                detected_value = consumption_data.iloc[i]['active_energy_import']
                
                if baseline and 'avg_hourly_consumption' in baseline:
                    baseline_value = baseline['avg_hourly_consumption']
                
                # Determine pattern type
                pattern_type = self._classify_anomaly_pattern(
                    consumption_data.iloc[i], baseline, detected_value
                )
                
                result = AnomalyResult(
                    is_anomaly=is_anomaly,
                    anomaly_score=1 - normalized_score,  # Higher score = more anomalous
                    confidence=confidence,
                    algorithm_used="isolation_forest",
                    baseline_value=baseline_value,
                    detected_value=detected_value,
                    pattern_type=pattern_type,
                    evidence={
                        'feature_values': dict(zip(self.feature_names, features[i])),
                        'decision_score': float(score),
                        'timestamp': consumption_data.iloc[i]['timestamp']
                    }
                )
                
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Error detecting anomalies: {str(e)}")
            return []
    
    def _classify_anomaly_pattern(
        self, 
        data_point: pd.Series, 
        baseline: Optional[Dict[str, Any]], 
        detected_value: float
    ) -> str:
        """Classify the type of anomaly pattern detected."""
        if baseline is None:
            return "unknown"
        
        avg_consumption = baseline.get('avg_hourly_consumption', 0)
        std_consumption = baseline.get('std_hourly_consumption', 0)
        
        if detected_value > avg_consumption + 3 * std_consumption:
            return "high_consumption_spike"
        elif detected_value < avg_consumption - 2 * std_consumption:
            return "low_consumption_anomaly"
        elif detected_value < 0.1 * avg_consumption:
            return "near_zero_consumption"
        else:
            return "pattern_deviation"


# Conditional LSTM class definition
if TENSORFLOW_AVAILABLE:
    class LSTMPatternDetector:
        """
        LSTM neural network for consumption pattern recognition.
        Detects temporal anomalies in consumption sequences.
        """
        
        def __init__(self, sequence_length: int = 24, lstm_units: int = 50):
            self.sequence_length = sequence_length  # Hours of history to consider
            self.lstm_units = lstm_units
            self.model = None
            self.scaler = MinMaxScaler()
            self.threshold = 0.1  # Reconstruction error threshold
            
        def prepare_sequences(self, consumption_data: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
            """
            Prepare time sequences for LSTM training.
            
            Args:
                consumption_data: Time-series consumption data
                
            Returns:
                Tuple of (X, y) arrays for training
            """
            # Sort by timestamp
            data_sorted = consumption_data.sort_values('timestamp').copy()
            
            # Extract consumption values
            consumption_values = data_sorted['active_energy_import'].values.reshape(-1, 1)
            
            # Scale the data
            consumption_scaled = self.scaler.fit_transform(consumption_values)
            
            # Create sequences
            X, y = [], []
            for i in range(self.sequence_length, len(consumption_scaled)):
                X.append(consumption_scaled[i-self.sequence_length:i, 0])
                y.append(consumption_scaled[i, 0])
            
            return np.array(X), np.array(y)
        
        def build_model(self) -> Sequential:
            """Build LSTM autoencoder model."""
            model = Sequential([
                Input(shape=(self.sequence_length, 1)),
                LSTM(self.lstm_units, return_sequences=True),
                Dropout(0.2),
                LSTM(self.lstm_units // 2, return_sequences=False),
                Dropout(0.2),
                Dense(self.lstm_units // 2, activation='relu'),
                Dense(1, activation='linear')
            ])
            
            model.compile(
                optimizer=Adam(learning_rate=0.001),
                loss='mse',
                metrics=['mae']
            )
            
            return model
        
        def train(self, consumption_data: pd.DataFrame, epochs: int = 50) -> bool:
            """
            Train the LSTM model.
            
            Args:
                consumption_data: Historical consumption data
                epochs: Number of training epochs
                
            Returns:
                True if training successful, False otherwise
            """
            try:
                if len(consumption_data) < self.sequence_length * 3:
                    logger.warning("Insufficient data for LSTM training")
                    return False
                
                # Prepare sequences
                X, y = self.prepare_sequences(consumption_data)
                
                if len(X) < 10:
                    logger.warning("Not enough sequences for LSTM training")
                    return False
                
                # Reshape for LSTM input
                X = X.reshape((X.shape[0], X.shape[1], 1))
                
                # Build model
                self.model = self.build_model()
                
                # Train model
                early_stopping = EarlyStopping(
                    monitor='loss', 
                    patience=10, 
                    restore_best_weights=True
                )
                
                history = self.model.fit(
                    X, y,
                    epochs=epochs,
                    batch_size=32,
                    validation_split=0.2,
                    callbacks=[early_stopping],
                    verbose=0
                )
                
                # Calculate threshold based on training reconstruction error
                train_predictions = self.model.predict(X, verbose=0)
                train_errors = np.mean(np.square(y.reshape(-1, 1) - train_predictions), axis=1)
                self.threshold = np.percentile(train_errors, 95)  # 95th percentile as threshold
                
                logger.info(f"LSTM model trained with {len(X)} sequences, threshold: {self.threshold:.4f}")
                return True
                
            except Exception as e:
                logger.error(f"Error training LSTM model: {str(e)}")
                return False
    
        def detect_pattern_anomalies(
            self, 
            consumption_data: pd.DataFrame,
            baseline: Optional[Dict[str, Any]] = None
        ) -> List[AnomalyResult]:
            """
            Detect pattern anomalies using LSTM.
            
            Args:
                consumption_data: Data to analyze
                baseline: Baseline profile for comparison
                
            Returns:
                List of anomaly detection results
            """
            if self.model is None:
                logger.error("LSTM model not trained. Call train() first.")
                return []
            
            try:
                # Prepare sequences
                X, y_true = self.prepare_sequences(consumption_data)
                
                if len(X) == 0:
                    return []
                
                # Reshape for prediction
                X = X.reshape((X.shape[0], X.shape[1], 1))
                
                # Predict
                y_pred = self.model.predict(X, verbose=0)
                
                # Calculate reconstruction errors
                reconstruction_errors = np.mean(np.square(y_true.reshape(-1, 1) - y_pred), axis=1)
                
                results = []
                data_sorted = consumption_data.sort_values('timestamp')
                
                for i, error in enumerate(reconstruction_errors):
                    # Skip initial sequence_length points (no predictions available)
                    data_idx = i + self.sequence_length
                    
                    is_anomaly = error > self.threshold
                    anomaly_score = min(1.0, error / (self.threshold * 2))  # Normalize score
                    confidence = anomaly_score if is_anomaly else 1 - anomaly_score
                    
                    # Get actual values
                    detected_value = data_sorted.iloc[data_idx]['active_energy_import']
                    predicted_value = self.scaler.inverse_transform(y_pred[i].reshape(-1, 1))[0, 0]
                    
                    # Pattern classification
                    pattern_type = self._classify_lstm_pattern(error, self.threshold)
                    
                    result = AnomalyResult(
                        is_anomaly=is_anomaly,
                        anomaly_score=anomaly_score,
                        confidence=confidence,
                        algorithm_used="lstm_pattern",
                        baseline_value=predicted_value,
                        detected_value=detected_value,
                        pattern_type=pattern_type,
                        evidence={
                            'reconstruction_error': float(error),
                            'threshold': float(self.threshold),
                            'predicted_value': float(predicted_value),
                            'timestamp': data_sorted.iloc[data_idx]['timestamp']
                        }
                    )
                    
                    results.append(result)
                
                return results
                
            except Exception as e:
                logger.error(f"Error detecting LSTM pattern anomalies: {str(e)}")
                return []
    
        def _classify_lstm_pattern(self, error: float, threshold: float) -> str:
            """Classify LSTM pattern anomaly type."""
            if error > threshold * 3:
                return "severe_pattern_break"
            elif error > threshold * 2:
                return "significant_pattern_deviation"
            elif error > threshold:
                return "minor_pattern_anomaly"
            else:
                return "normal_pattern"
# End of LSTMPatternDetector class


class AnomalyDetectionOrchestrator:
    """
    Orchestrates multiple anomaly detection algorithms.
    Combines results from Isolation Forest and LSTM for comprehensive detection.
    """
    
    def __init__(self):
        self.baseline_generator = BaselineProfileGenerator()
        self.isolation_forest = IsolationForestDetector()
        self.lstm_detector = LSTMPatternDetector() if TENSORFLOW_AVAILABLE else None
        self.is_trained = False
    
    def train_models(self, training_data: Dict[str, pd.DataFrame]) -> bool:
        """
        Train all anomaly detection models.
        
        Args:
            training_data: Dictionary mapping meter_id to training data
            
        Returns:
            True if training successful
        """
        try:
            success_count = 0
            total_meters = len(training_data)
            
            for meter_id, data in training_data.items():
                logger.info(f"Training models for meter {meter_id}")
                
                # Generate baseline profile
                baseline = self.baseline_generator.generate_customer_baseline(meter_id, data)
                
                # Train Isolation Forest
                if self.isolation_forest.train(data):
                    success_count += 1
                
                # Train LSTM (requires more data)
                if len(data) >= 72 and self.lstm_detector:  # At least 3 days of hourly data
                    self.lstm_detector.train(data)
            
            self.is_trained = success_count > 0
            logger.info(f"Training completed. Success rate: {success_count}/{total_meters}")
            
            return self.is_trained
            
        except Exception as e:
            logger.error(f"Error training anomaly detection models: {str(e)}")
            return False
    
    def detect_anomalies(
        self, 
        meter_id: str, 
        consumption_data: pd.DataFrame,
        use_both_algorithms: bool = True
    ) -> Dict[str, List[AnomalyResult]]:
        """
        Detect anomalies using multiple algorithms.
        
        Args:
            meter_id: Meter identifier
            consumption_data: Data to analyze
            use_both_algorithms: Whether to use both IF and LSTM
            
        Returns:
            Dictionary with results from each algorithm
        """
        if not self.is_trained:
            logger.error("Models not trained. Call train_models() first.")
            return {}
        
        results = {}
        
        # Get baseline profile
        baseline = self.baseline_generator.get_baseline(meter_id)
        
        # Isolation Forest detection
        if_results = self.isolation_forest.detect_anomalies(consumption_data, baseline)
        results['isolation_forest'] = if_results
        
        # LSTM pattern detection (if requested and sufficient data)
        if use_both_algorithms and self.lstm_detector and len(consumption_data) >= self.lstm_detector.sequence_length:
            lstm_results = self.lstm_detector.detect_pattern_anomalies(consumption_data, baseline)
            results['lstm_pattern'] = lstm_results
        
        return results
    
    def get_consensus_anomalies(
        self, 
        detection_results: Dict[str, List[AnomalyResult]],
        consensus_threshold: float = 0.5
    ) -> List[AnomalyResult]:
        """
        Get consensus anomalies from multiple algorithms.
        
        Args:
            detection_results: Results from multiple algorithms
            consensus_threshold: Minimum agreement threshold
            
        Returns:
            List of consensus anomaly results
        """
        if not detection_results:
            return []
        
        # Align results by timestamp if possible
        consensus_results = []
        
        # For now, return anomalies detected by any algorithm with high confidence
        for algorithm, results in detection_results.items():
            for result in results:
                if result.is_anomaly and result.confidence >= consensus_threshold:
                    consensus_results.append(result)
        
        # Sort by anomaly score (highest first)
        consensus_results.sort(key=lambda x: x.anomaly_score, reverse=True)
        
        return consensus_results