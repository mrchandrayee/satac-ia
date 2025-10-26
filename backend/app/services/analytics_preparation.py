"""
Analytics preparation service for meter data.
Implements data aggregation, preprocessing, and feature engineering for AI models.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import func, text, and_
import json

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db
from app.db.mongo import get_database
from app.models.meter import MeterConsumption, MeterStatus, Meter
from app.services.message_queue import publish_analytics_data

logger = get_logger("edg.services.analytics_preparation")


class AnalyticsPreparationService:
    """
    Prepares meter data for analytics and AI model consumption.
    Implements feature engineering, data aggregation, and preprocessing.
    """
    
    def __init__(self):
        self.feature_windows = {
            'short_term': timedelta(hours=24),    # 24 hours for real-time features
            'medium_term': timedelta(days=7),     # 7 days for weekly patterns
            'long_term': timedelta(days=30),      # 30 days for monthly patterns
            'seasonal': timedelta(days=365)       # 365 days for seasonal patterns
        }
        
        self.aggregation_intervals = {
            'hourly': '1H',
            'daily': '1D',
            'weekly': '1W',
            'monthly': '1M'
        }
    
    async def prepare_analytics_data(self):
        """Run the complete analytics preparation process."""
        try:
            logger.info("Starting analytics data preparation")
            
            # Run preparation tasks
            await asyncio.gather(
                self._prepare_consumption_features(),
                self._prepare_behavioral_profiles(),
                self._prepare_fraud_detection_features(),
                self._prepare_load_forecasting_data(),
                self._prepare_equipment_health_features(),
                self._update_customer_segmentation()
            )
            
            logger.info("Analytics data preparation completed")
            
        except Exception as e:
            logger.error(f"Error in analytics preparation: {str(e)}")
            raise
    
    async def _prepare_consumption_features(self):
        """Prepare consumption-based features for analytics."""
        try:
            db = next(get_db())
            mongo_db = get_database()
            
            # Get active meters
            active_meters = db.query(Meter.meter_id).filter(
                Meter.status == 'active'
            ).all()
            
            for meter_tuple in active_meters:
                meter_id = meter_tuple[0]
                
                # Calculate consumption features
                features = await self._calculate_consumption_features(db, meter_id)
                
                if features:
                    # Store in MongoDB for analytics
                    await self._store_analytics_features(mongo_db, meter_id, 'consumption', features)
            
            db.close()
            logger.info(f"Prepared consumption features for {len(active_meters)} meters")
            
        except Exception as e:
            logger.error(f"Error preparing consumption features: {str(e)}")
            if 'db' in locals():
                db.close()
    
    async def _calculate_consumption_features(self, db: Session, meter_id: str) -> Dict[str, Any]:
        """Calculate consumption-based features for a specific meter."""
        try:
            current_time = datetime.utcnow()
            features = {}
            
            # Get recent consumption data
            recent_data = db.query(MeterConsumption).filter(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= current_time - self.feature_windows['long_term']
            ).order_by(MeterConsumption.timestamp.desc()).all()
            
            if not recent_data:
                return {}
            
            # Convert to DataFrame for easier processing
            df = pd.DataFrame([{
                'timestamp': record.timestamp,
                'active_energy_import': record.active_energy_import,
                'active_power': record.active_power or 0,
                'voltage_l1': record.voltage_l1 or 0,
                'current_l1': record.current_l1 or 0,
                'power_factor': record.power_factor or 0,
                'data_quality_score': record.data_quality_score or 1.0
            } for record in recent_data])
            
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp').sort_index()
            
            # Basic statistical features
            features.update(self._calculate_statistical_features(df))
            
            # Time-based features
            features.update(self._calculate_temporal_features(df))
            
            # Pattern-based features
            features.update(self._calculate_pattern_features(df))
            
            # Quality features
            features.update(self._calculate_quality_features(df))
            
            # Add metadata
            features['meter_id'] = meter_id
            features['feature_timestamp'] = current_time.isoformat()
            features['data_points_count'] = len(df)
            
            return features
            
        except Exception as e:
            logger.error(f"Error calculating consumption features for meter {meter_id}: {str(e)}")
            return {}
    
    def _calculate_statistical_features(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate statistical features from consumption data."""
        features = {}
        
        try:
            # Energy consumption statistics
            if 'active_energy_import' in df.columns:
                energy_diff = df['active_energy_import'].diff().dropna()
                features.update({
                    'energy_consumption_mean': float(energy_diff.mean()),
                    'energy_consumption_std': float(energy_diff.std()),
                    'energy_consumption_max': float(energy_diff.max()),
                    'energy_consumption_min': float(energy_diff.min()),
                    'energy_consumption_median': float(energy_diff.median()),
                    'energy_consumption_q75': float(energy_diff.quantile(0.75)),
                    'energy_consumption_q25': float(energy_diff.quantile(0.25))
                })
            
            # Power statistics
            if 'active_power' in df.columns:
                power_data = df['active_power'].dropna()
                features.update({
                    'power_mean': float(power_data.mean()),
                    'power_std': float(power_data.std()),
                    'power_max': float(power_data.max()),
                    'power_min': float(power_data.min()),
                    'power_median': float(power_data.median()),
                    'power_skewness': float(power_data.skew()),
                    'power_kurtosis': float(power_data.kurtosis())
                })
            
            # Voltage statistics
            if 'voltage_l1' in df.columns:
                voltage_data = df['voltage_l1'].dropna()
                if len(voltage_data) > 0:
                    features.update({
                        'voltage_mean': float(voltage_data.mean()),
                        'voltage_std': float(voltage_data.std()),
                        'voltage_max': float(voltage_data.max()),
                        'voltage_min': float(voltage_data.min()),
                        'voltage_stability': float(voltage_data.std() / voltage_data.mean() if voltage_data.mean() > 0 else 0)
                    })
            
            # Current statistics
            if 'current_l1' in df.columns:
                current_data = df['current_l1'].dropna()
                if len(current_data) > 0:
                    features.update({
                        'current_mean': float(current_data.mean()),
                        'current_std': float(current_data.std()),
                        'current_max': float(current_data.max()),
                        'current_load_factor': float(current_data.mean() / current_data.max() if current_data.max() > 0 else 0)
                    })
            
        except Exception as e:
            logger.error(f"Error calculating statistical features: {str(e)}")
        
        return features
    
    def _calculate_temporal_features(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate time-based features from consumption data."""
        features = {}
        
        try:
            # Hourly patterns
            if 'active_power' in df.columns:
                hourly_avg = df['active_power'].groupby(df.index.hour).mean()
                features.update({
                    'peak_hour': int(hourly_avg.idxmax()),
                    'off_peak_hour': int(hourly_avg.idxmin()),
                    'peak_to_average_ratio': float(hourly_avg.max() / hourly_avg.mean() if hourly_avg.mean() > 0 else 0),
                    'night_consumption_ratio': float(hourly_avg[0:6].mean() / hourly_avg.mean() if hourly_avg.mean() > 0 else 0)
                })
            
            # Daily patterns
            if len(df) > 7:
                daily_consumption = df['active_energy_import'].diff().groupby(df.index.date).sum()
                features.update({
                    'daily_consumption_std': float(daily_consumption.std()),
                    'daily_consumption_cv': float(daily_consumption.std() / daily_consumption.mean() if daily_consumption.mean() > 0 else 0)
                })
            
            # Weekly patterns
            if len(df) > 14:
                weekly_avg = df['active_power'].groupby(df.index.dayofweek).mean()
                features.update({
                    'weekday_avg_power': float(weekly_avg[0:5].mean()),
                    'weekend_avg_power': float(weekly_avg[5:7].mean()),
                    'weekend_to_weekday_ratio': float(weekly_avg[5:7].mean() / weekly_avg[0:5].mean() if weekly_avg[0:5].mean() > 0 else 0)
                })
            
        except Exception as e:
            logger.error(f"Error calculating temporal features: {str(e)}")
        
        return features
    
    def _calculate_pattern_features(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate pattern-based features for anomaly detection."""
        features = {}
        
        try:
            if 'active_power' in df.columns and len(df) > 24:
                power_data = df['active_power'].dropna()
                
                # Trend analysis
                if len(power_data) > 1:
                    trend_slope = np.polyfit(range(len(power_data)), power_data, 1)[0]
                    features['power_trend_slope'] = float(trend_slope)
                
                # Volatility measures
                rolling_std = power_data.rolling(window=24).std()
                features.update({
                    'power_volatility_mean': float(rolling_std.mean()),
                    'power_volatility_max': float(rolling_std.max()),
                    'volatility_trend': float(np.polyfit(range(len(rolling_std.dropna())), rolling_std.dropna(), 1)[0] if len(rolling_std.dropna()) > 1 else 0)
                })
                
                # Zero consumption periods
                zero_periods = (power_data == 0).sum()
                features.update({
                    'zero_consumption_ratio': float(zero_periods / len(power_data)),
                    'max_zero_period': int((power_data == 0).astype(int).groupby((power_data != 0).cumsum()).sum().max())
                })
                
                # Consumption regularity
                if len(power_data) > 48:
                    autocorr_24h = power_data.autocorr(lag=24)
                    features['daily_pattern_strength'] = float(autocorr_24h if not np.isnan(autocorr_24h) else 0)
            
        except Exception as e:
            logger.error(f"Error calculating pattern features: {str(e)}")
        
        return features
    
    def _calculate_quality_features(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate data quality features."""
        features = {}
        
        try:
            # Data completeness
            total_points = len(df)
            missing_points = df.isnull().sum().sum()
            features.update({
                'data_completeness': float((total_points * len(df.columns) - missing_points) / (total_points * len(df.columns))),
                'missing_data_ratio': float(missing_points / (total_points * len(df.columns)))
            })
            
            # Quality score statistics
            if 'data_quality_score' in df.columns:
                quality_scores = df['data_quality_score'].dropna()
                features.update({
                    'avg_quality_score': float(quality_scores.mean()),
                    'min_quality_score': float(quality_scores.min()),
                    'low_quality_ratio': float((quality_scores < 0.8).sum() / len(quality_scores))
                })
            
            # Data consistency
            if 'active_energy_import' in df.columns:
                energy_data = df['active_energy_import'].dropna()
                energy_diff = energy_data.diff().dropna()
                negative_diffs = (energy_diff < 0).sum()
                features.update({
                    'energy_regression_ratio': float(negative_diffs / len(energy_diff) if len(energy_diff) > 0 else 0),
                    'data_consistency_score': float(1.0 - (negative_diffs / len(energy_diff)) if len(energy_diff) > 0 else 1.0)
                })
            
        except Exception as e:
            logger.error(f"Error calculating quality features: {str(e)}")
        
        return features
    
    async def _prepare_behavioral_profiles(self):
        """Prepare customer behavioral profiles for segmentation."""
        try:
            db = next(get_db())
            mongo_db = get_database()
            
            # Get consumption patterns for all active meters
            current_time = datetime.utcnow()
            lookback_period = current_time - timedelta(days=30)
            
            # Query consumption data with customer information
            consumption_query = text("""
                SELECT 
                    mc.meter_id,
                    m.zone,
                    AVG(mc.active_power) as avg_power,
                    MAX(mc.active_power) as max_power,
                    STDDEV(mc.active_power) as power_std,
                    COUNT(*) as reading_count,
                    AVG(EXTRACT(hour FROM mc.timestamp)) as avg_consumption_hour,
                    SUM(CASE WHEN EXTRACT(dow FROM mc.timestamp) IN (0,6) THEN 1 ELSE 0 END) as weekend_readings,
                    SUM(CASE WHEN EXTRACT(hour FROM mc.timestamp) BETWEEN 18 AND 22 THEN 1 ELSE 0 END) as evening_readings
                FROM meter_consumption mc
                JOIN meters m ON mc.meter_id = m.meter_id
                WHERE mc.timestamp >= :lookback_period
                AND mc.active_power IS NOT NULL
                GROUP BY mc.meter_id, m.zone
                HAVING COUNT(*) >= 100
            """)
            
            result = db.execute(consumption_query, {'lookback_period': lookback_period})
            
            behavioral_profiles = []
            for row in result:
                profile = {
                    'meter_id': row.meter_id,
                    'zone': row.zone,
                    'avg_power': float(row.avg_power or 0),
                    'max_power': float(row.max_power or 0),
                    'power_variability': float(row.power_std or 0),
                    'reading_count': int(row.reading_count),
                    'avg_consumption_hour': float(row.avg_consumption_hour or 12),
                    'weekend_usage_ratio': float((row.weekend_readings or 0) / row.reading_count),
                    'evening_usage_ratio': float((row.evening_readings or 0) / row.reading_count),
                    'profile_timestamp': current_time.isoformat()
                }
                
                # Calculate behavioral segment
                profile['behavioral_segment'] = self._classify_behavioral_segment(profile)
                behavioral_profiles.append(profile)
            
            # Store behavioral profiles in MongoDB
            if behavioral_profiles:
                collection = mongo_db['customer_behavioral_profiles']
                # Remove old profiles
                collection.delete_many({'profile_timestamp': {'$lt': (current_time - timedelta(days=1)).isoformat()}})
                # Insert new profiles
                collection.insert_many(behavioral_profiles)
            
            db.close()
            logger.info(f"Prepared behavioral profiles for {len(behavioral_profiles)} customers")
            
        except Exception as e:
            logger.error(f"Error preparing behavioral profiles: {str(e)}")
            if 'db' in locals():
                db.close()
    
    def _classify_behavioral_segment(self, profile: Dict[str, Any]) -> str:
        """Classify customer into behavioral segment based on usage patterns."""
        try:
            avg_power = profile['avg_power']
            max_power = profile['max_power']
            variability = profile['power_variability']
            evening_ratio = profile['evening_usage_ratio']
            weekend_ratio = profile['weekend_usage_ratio']
            
            # Define segments based on consumption patterns
            if avg_power < 2:
                return 'low_consumer'
            elif avg_power > 10:
                return 'high_consumer'
            elif variability / avg_power > 0.5:
                return 'variable_consumer'
            elif evening_ratio > 0.4:
                return 'evening_peak_consumer'
            elif weekend_ratio > 0.3:
                return 'weekend_heavy_consumer'
            else:
                return 'regular_consumer'
                
        except Exception as e:
            logger.error(f"Error classifying behavioral segment: {str(e)}")
            return 'unknown'
    
    async def _prepare_fraud_detection_features(self):
        """Prepare features specifically for fraud detection models."""
        try:
            db = next(get_db())
            mongo_db = get_database()
            
            # Get meters with potential fraud indicators
            current_time = datetime.utcnow()
            lookback_period = current_time - timedelta(days=7)
            
            fraud_features_query = text("""
                SELECT 
                    mc.meter_id,
                    COUNT(*) as total_readings,
                    COUNT(CASE WHEN mc.active_power = 0 THEN 1 END) as zero_power_readings,
                    AVG(mc.active_power) as avg_power,
                    STDDEV(mc.active_power) as power_std,
                    MAX(mc.active_energy_import) - MIN(mc.active_energy_import) as energy_diff,
                    COUNT(CASE WHEN mc.data_quality_score < 0.5 THEN 1 END) as low_quality_readings,
                    AVG(ms.communication_errors) as avg_comm_errors,
                    COUNT(CASE WHEN ms.tamper_detected = true THEN 1 END) as tamper_events
                FROM meter_consumption mc
                LEFT JOIN meter_status ms ON mc.meter_id = ms.meter_id 
                    AND mc.timestamp = ms.timestamp
                WHERE mc.timestamp >= :lookback_period
                GROUP BY mc.meter_id
                HAVING COUNT(*) >= 50
            """)
            
            result = db.execute(fraud_features_query, {'lookback_period': lookback_period})
            
            fraud_features = []
            for row in result:
                features = {
                    'meter_id': row.meter_id,
                    'zero_consumption_ratio': float((row.zero_power_readings or 0) / row.total_readings),
                    'avg_power': float(row.avg_power or 0),
                    'power_variability': float(row.power_std or 0),
                    'energy_progression': float(row.energy_diff or 0),
                    'low_quality_ratio': float((row.low_quality_readings or 0) / row.total_readings),
                    'avg_communication_errors': float(row.avg_comm_errors or 0),
                    'tamper_event_count': int(row.tamper_events or 0),
                    'feature_timestamp': current_time.isoformat()
                }
                
                # Calculate fraud risk score
                features['fraud_risk_score'] = self._calculate_fraud_risk_score(features)
                fraud_features.append(features)
            
            # Store fraud features in MongoDB
            if fraud_features:
                collection = mongo_db['fraud_detection_features']
                # Remove old features
                collection.delete_many({'feature_timestamp': {'$lt': (current_time - timedelta(hours=6)).isoformat()}})
                # Insert new features
                collection.insert_many(fraud_features)
            
            db.close()
            logger.info(f"Prepared fraud detection features for {len(fraud_features)} meters")
            
        except Exception as e:
            logger.error(f"Error preparing fraud detection features: {str(e)}")
            if 'db' in locals():
                db.close()
    
    def _calculate_fraud_risk_score(self, features: Dict[str, Any]) -> float:
        """Calculate fraud risk score based on features."""
        try:
            risk_score = 0.0
            
            # High zero consumption ratio
            if features['zero_consumption_ratio'] > 0.5:
                risk_score += 0.4
            elif features['zero_consumption_ratio'] > 0.3:
                risk_score += 0.2
            
            # Low energy progression (possible tampering)
            if features['energy_progression'] < 10:
                risk_score += 0.3
            
            # High communication errors
            if features['avg_communication_errors'] > 5:
                risk_score += 0.2
            
            # Tamper events
            if features['tamper_event_count'] > 0:
                risk_score += 0.5
            
            # Low data quality
            if features['low_quality_ratio'] > 0.3:
                risk_score += 0.1
            
            return min(1.0, risk_score)
            
        except Exception as e:
            logger.error(f"Error calculating fraud risk score: {str(e)}")
            return 0.0
    
    async def _prepare_load_forecasting_data(self):
        """Prepare data for load forecasting models."""
        try:
            db = next(get_db())
            mongo_db = get_database()
            
            # Aggregate consumption data by zone and time
            current_time = datetime.utcnow()
            lookback_period = current_time - timedelta(days=30)
            
            load_data_query = text("""
                SELECT 
                    m.zone,
                    DATE_TRUNC('hour', mc.timestamp) as hour_timestamp,
                    AVG(mc.active_power) as avg_power,
                    SUM(mc.active_power) as total_power,
                    COUNT(*) as meter_count,
                    AVG(mc.voltage_l1) as avg_voltage,
                    STDDEV(mc.active_power) as power_std
                FROM meter_consumption mc
                JOIN meters m ON mc.meter_id = m.meter_id
                WHERE mc.timestamp >= :lookback_period
                AND mc.active_power IS NOT NULL
                AND m.zone IS NOT NULL
                GROUP BY m.zone, DATE_TRUNC('hour', mc.timestamp)
                ORDER BY m.zone, hour_timestamp
            """)
            
            result = db.execute(load_data_query, {'lookback_period': lookback_period})
            
            load_forecasting_data = []
            for row in result:
                data_point = {
                    'zone': row.zone,
                    'timestamp': row.hour_timestamp.isoformat(),
                    'avg_power': float(row.avg_power or 0),
                    'total_power': float(row.total_power or 0),
                    'meter_count': int(row.meter_count),
                    'avg_voltage': float(row.avg_voltage or 0),
                    'power_std': float(row.power_std or 0),
                    'hour_of_day': row.hour_timestamp.hour,
                    'day_of_week': row.hour_timestamp.weekday(),
                    'is_weekend': row.hour_timestamp.weekday() >= 5,
                    'preparation_timestamp': current_time.isoformat()
                }
                load_forecasting_data.append(data_point)
            
            # Store load forecasting data in MongoDB
            if load_forecasting_data:
                collection = mongo_db['load_forecasting_data']
                # Remove old data
                collection.delete_many({'preparation_timestamp': {'$lt': (current_time - timedelta(days=1)).isoformat()}})
                # Insert new data
                collection.insert_many(load_forecasting_data)
            
            db.close()
            logger.info(f"Prepared load forecasting data: {len(load_forecasting_data)} data points")
            
        except Exception as e:
            logger.error(f"Error preparing load forecasting data: {str(e)}")
            if 'db' in locals():
                db.close()
    
    async def _prepare_equipment_health_features(self):
        """Prepare features for equipment health monitoring."""
        try:
            db = next(get_db())
            mongo_db = get_database()
            
            # Get equipment health indicators
            current_time = datetime.utcnow()
            lookback_period = current_time - timedelta(days=7)
            
            health_query = text("""
                SELECT 
                    ms.meter_id,
                    AVG(ms.signal_strength) as avg_signal_strength,
                    AVG(ms.battery_level) as avg_battery_level,
                    AVG(ms.internal_temperature) as avg_temperature,
                    AVG(ms.memory_usage) as avg_memory_usage,
                    SUM(ms.communication_errors) as total_comm_errors,
                    COUNT(CASE WHEN ms.tamper_detected = true THEN 1 END) as tamper_count,
                    COUNT(*) as status_readings
                FROM meter_status ms
                WHERE ms.timestamp >= :lookback_period
                GROUP BY ms.meter_id
                HAVING COUNT(*) >= 10
            """)
            
            result = db.execute(health_query, {'lookback_period': lookback_period})
            
            health_features = []
            for row in result:
                features = {
                    'meter_id': row.meter_id,
                    'avg_signal_strength': float(row.avg_signal_strength or -70),
                    'avg_battery_level': float(row.avg_battery_level or 100),
                    'avg_temperature': float(row.avg_temperature or 25),
                    'avg_memory_usage': float(row.avg_memory_usage or 50),
                    'communication_error_rate': float((row.total_comm_errors or 0) / row.status_readings),
                    'tamper_event_rate': float((row.tamper_count or 0) / row.status_readings),
                    'feature_timestamp': current_time.isoformat()
                }
                
                # Calculate health score
                features['health_score'] = self._calculate_equipment_health_score(features)
                health_features.append(features)
            
            # Store equipment health features in MongoDB
            if health_features:
                collection = mongo_db['equipment_health_features']
                # Remove old features
                collection.delete_many({'feature_timestamp': {'$lt': (current_time - timedelta(hours=6)).isoformat()}})
                # Insert new features
                collection.insert_many(health_features)
            
            db.close()
            logger.info(f"Prepared equipment health features for {len(health_features)} meters")
            
        except Exception as e:
            logger.error(f"Error preparing equipment health features: {str(e)}")
            if 'db' in locals():
                db.close()
    
    def _calculate_equipment_health_score(self, features: Dict[str, Any]) -> float:
        """Calculate equipment health score."""
        try:
            health_score = 1.0
            
            # Signal strength impact
            if features['avg_signal_strength'] < -90:
                health_score *= 0.7
            elif features['avg_signal_strength'] < -80:
                health_score *= 0.9
            
            # Battery level impact
            if features['avg_battery_level'] < 20:
                health_score *= 0.5
            elif features['avg_battery_level'] < 50:
                health_score *= 0.8
            
            # Temperature impact
            if features['avg_temperature'] > 60 or features['avg_temperature'] < -10:
                health_score *= 0.6
            elif features['avg_temperature'] > 50 or features['avg_temperature'] < 0:
                health_score *= 0.8
            
            # Communication errors impact
            if features['communication_error_rate'] > 0.1:
                health_score *= 0.7
            elif features['communication_error_rate'] > 0.05:
                health_score *= 0.9
            
            # Tamper events impact
            if features['tamper_event_rate'] > 0:
                health_score *= 0.5
            
            return max(0.0, health_score)
            
        except Exception as e:
            logger.error(f"Error calculating equipment health score: {str(e)}")
            return 0.5
    
    async def _update_customer_segmentation(self):
        """Update customer segmentation based on latest analytics."""
        try:
            mongo_db = get_database()
            
            # Get behavioral profiles
            profiles_collection = mongo_db['customer_behavioral_profiles']
            profiles = list(profiles_collection.find({}, {'_id': 0}))
            
            if not profiles:
                return
            
            # Perform clustering analysis
            segmentation_results = await self._perform_customer_clustering(profiles)
            
            # Store segmentation results
            segmentation_collection = mongo_db['customer_segmentation']
            segmentation_collection.delete_many({})  # Clear old segmentation
            segmentation_collection.insert_many(segmentation_results)
            
            logger.info(f"Updated customer segmentation for {len(segmentation_results)} customers")
            
        except Exception as e:
            logger.error(f"Error updating customer segmentation: {str(e)}")
    
    async def _perform_customer_clustering(self, profiles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Perform customer clustering for segmentation."""
        try:
            # Convert to DataFrame
            df = pd.DataFrame(profiles)
            
            # Select features for clustering
            feature_columns = ['avg_power', 'power_variability', 'evening_usage_ratio', 'weekend_usage_ratio']
            features_df = df[feature_columns].fillna(0)
            
            # Simple rule-based segmentation (in production, use ML clustering)
            segmentation_results = []
            for _, row in df.iterrows():
                segment = self._classify_behavioral_segment(row.to_dict())
                
                segmentation_results.append({
                    'meter_id': row['meter_id'],
                    'zone': row['zone'],
                    'segment': segment,
                    'avg_power': row['avg_power'],
                    'power_variability': row['power_variability'],
                    'evening_usage_ratio': row['evening_usage_ratio'],
                    'weekend_usage_ratio': row['weekend_usage_ratio'],
                    'segmentation_timestamp': datetime.utcnow().isoformat()
                })
            
            return segmentation_results
            
        except Exception as e:
            logger.error(f"Error performing customer clustering: {str(e)}")
            return []
    
    async def _store_analytics_features(self, mongo_db, meter_id: str, feature_type: str, features: Dict[str, Any]):
        """Store analytics features in MongoDB."""
        try:
            collection_name = f'{feature_type}_features'
            collection = mongo_db[collection_name]
            
            # Remove old features for this meter
            collection.delete_many({
                'meter_id': meter_id,
                'feature_timestamp': {'$lt': (datetime.utcnow() - timedelta(hours=6)).isoformat()}
            })
            
            # Insert new features
            collection.insert_one(features)
            
        except Exception as e:
            logger.error(f"Error storing analytics features: {str(e)}")


# Global analytics preparation service instance
_analytics_preparation_service = AnalyticsPreparationService()


async def run_analytics_preparation():
    """Run analytics data preparation process."""
    await _analytics_preparation_service.prepare_analytics_data()


async def get_meter_analytics_features(meter_id: str, feature_type: str = 'consumption') -> Dict[str, Any]:
    """Get analytics features for a specific meter."""
    try:
        mongo_db = get_database()
        collection_name = f'{feature_type}_features'
        collection = mongo_db[collection_name]
        
        features = collection.find_one(
            {'meter_id': meter_id},
            {'_id': 0},
            sort=[('feature_timestamp', -1)]
        )
        
        return features or {}
        
    except Exception as e:
        logger.error(f"Error getting meter analytics features: {str(e)}")
        return {}