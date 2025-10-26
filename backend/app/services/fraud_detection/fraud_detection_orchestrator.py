"""
Fraud Detection Orchestrator for SATAC-IA System.
Coordinates anomaly detection, fraud classification, evidence collection, and alert generation.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import pandas as pd
from dataclasses import dataclass

from app.core.logging import get_logger
from app.db.postgres import get_db
from app.crud.meter import MeterConsumptionCRUD
from app.crud.customer import CustomerCRUD
from app.crud.alert import AlertCRUD
from app.services.fraud_detection.anomaly_detector import (
    AnomalyDetectionOrchestrator, BaselineProfileGenerator, AnomalyResult
)
from app.services.fraud_detection.fraud_classifier import (
    RandomForestFraudClassifier, FraudEvidenceCollector, FraudClassificationResult
)
from app.services.fraud_detection.alert_generator import (
    RealTimeAlertGenerator, AlertContext
)
from app.services.notifications.notification_manager import NotificationManager

logger = get_logger("edg.fraud_detection")


@dataclass
class FraudDetectionConfig:
    """Configuration for fraud detection system."""
    
    # Anomaly detection settings
    anomaly_detection_enabled: bool = True
    isolation_forest_contamination: float = 0.1
    lstm_sequence_length: int = 24
    
    # Classification settings
    classification_enabled: bool = True
    min_confidence_threshold: float = 0.5
    
    # Alert generation settings
    alert_generation_enabled: bool = True
    auto_escalation_enabled: bool = True
    
    # Processing settings
    batch_size: int = 100
    max_processing_time_minutes: int = 30
    
    # Data requirements
    min_data_points_for_baseline: int = 168  # 1 week of hourly data
    min_data_points_for_lstm: int = 72      # 3 days of hourly data


class FraudDetectionOrchestrator:
    """
    Main orchestrator for the fraud detection system.
    Coordinates all fraud detection components and manages the detection pipeline.
    """
    
    def __init__(self, config: Optional[FraudDetectionConfig] = None):
        """Initialize fraud detection orchestrator."""
        self.config = config or FraudDetectionConfig()
        
        # Initialize components
        self.anomaly_detector = AnomalyDetectionOrchestrator()
        self.fraud_classifier = RandomForestFraudClassifier()
        self.evidence_collector = FraudEvidenceCollector()
        self.alert_generator = RealTimeAlertGenerator()
        self.baseline_generator = BaselineProfileGenerator()
        
        # Training status
        self.is_trained = False
        self.last_training_time = None
        self.training_data_version = None
        
        # Processing metrics
        self.processing_stats = {
            "total_processed": 0,
            "anomalies_detected": 0,
            "fraud_cases_identified": 0,
            "alerts_generated": 0,
            "processing_errors": 0
        }
    
    async def initialize_system(self, db_session) -> bool:
        """
        Initialize the fraud detection system with training data.
        
        Args:
            db_session: Database session for data access
            
        Returns:
            True if initialization successful
        """
        try:
            logger.info("Initializing fraud detection system...")
            
            # Load training data
            training_data = await self._load_training_data(db_session)
            
            if not training_data:
                logger.warning("No training data available. Using default models.")
                return False
            
            # Train anomaly detection models
            if self.config.anomaly_detection_enabled:
                logger.info("Training anomaly detection models...")
                anomaly_success = self.anomaly_detector.train_models(training_data)
                
                if not anomaly_success:
                    logger.error("Failed to train anomaly detection models")
                    return False
            
            # Train fraud classification model
            if self.config.classification_enabled:
                logger.info("Training fraud classification model...")
                
                # Load labeled fraud data for classification training
                labeled_fraud_data = await self._load_labeled_fraud_data(db_session)
                
                if labeled_fraud_data:
                    classification_success = self.fraud_classifier.train(labeled_fraud_data)
                    
                    if not classification_success:
                        logger.warning("Failed to train fraud classifier. Using rule-based detection.")
                else:
                    logger.warning("No labeled fraud data available for classification training.")
            
            self.is_trained = True
            self.last_training_time = datetime.utcnow()
            
            logger.info("Fraud detection system initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing fraud detection system: {str(e)}")
            return False
    
    async def process_meter_data(
        self,
        meter_id: str,
        consumption_data: pd.DataFrame,
        db_session,
        real_time: bool = True
    ) -> Dict[str, Any]:
        """
        Process meter data through the fraud detection pipeline.
        
        Args:
            meter_id: Meter identifier
            consumption_data: Consumption data to analyze
            db_session: Database session
            real_time: Whether this is real-time processing
            
        Returns:
            Detection results and actions taken
        """
        start_time = datetime.utcnow()
        
        try:
            logger.info(f"Processing fraud detection for meter {meter_id}")
            
            # Validate input data
            if len(consumption_data) == 0:
                return {"error": "No consumption data provided"}
            
            # Get customer information
            customer_info = await self._get_customer_info(db_session, meter_id)
            
            # Generate or retrieve baseline profile
            baseline_profile = await self._get_baseline_profile(
                db_session, meter_id, consumption_data
            )
            
            # Step 1: Anomaly Detection
            anomaly_results = []
            if self.config.anomaly_detection_enabled and self.is_trained:
                anomaly_results = await self._detect_anomalies(
                    meter_id, consumption_data, baseline_profile
                )
            
            # Step 2: Fraud Classification
            classification_results = []
            if self.config.classification_enabled and self.fraud_classifier.is_trained:
                classification_results = await self._classify_fraud(
                    consumption_data, baseline_profile, anomaly_results
                )
            
            # Step 3: Evidence Collection
            evidence_package = {}
            if anomaly_results or classification_results:
                evidence_package = await self._collect_evidence(
                    meter_id, consumption_data, classification_results, 
                    anomaly_results, baseline_profile
                )
            
            # Step 4: Alert Generation
            generated_alerts = []
            if self.config.alert_generation_enabled and (anomaly_results or classification_results):
                generated_alerts = await self._generate_alerts(
                    meter_id, customer_info, consumption_data, baseline_profile,
                    anomaly_results, classification_results, evidence_package, db_session
                )
            
            # Update processing statistics
            self._update_processing_stats(anomaly_results, classification_results, generated_alerts)
            
            # Calculate processing time
            processing_time = (datetime.utcnow() - start_time).total_seconds()
            
            # Prepare results
            results = {
                "meter_id": meter_id,
                "processing_timestamp": start_time,
                "processing_time_seconds": processing_time,
                "data_points_processed": len(consumption_data),
                "baseline_available": baseline_profile is not None,
                "anomaly_detection": {
                    "enabled": self.config.anomaly_detection_enabled,
                    "anomalies_detected": len([r for r in anomaly_results if r.is_anomaly]),
                    "total_results": len(anomaly_results),
                    "results": [self._serialize_anomaly_result(r) for r in anomaly_results]
                },
                "fraud_classification": {
                    "enabled": self.config.classification_enabled,
                    "fraud_detected": len(classification_results) > 0,
                    "max_confidence": max([r.confidence for r in classification_results]) if classification_results else 0,
                    "results": [self._serialize_classification_result(r) for r in classification_results]
                },
                "evidence_collection": {
                    "evidence_collected": len(evidence_package) > 0,
                    "evidence_summary": evidence_package.get("evidence_summary", {})
                },
                "alert_generation": {
                    "enabled": self.config.alert_generation_enabled,
                    "alerts_generated": len(generated_alerts),
                    "alerts": generated_alerts
                },
                "recommendations": self._generate_recommendations(
                    anomaly_results, classification_results, evidence_package
                )
            }
            
            logger.info(
                f"Fraud detection completed for meter {meter_id}: "
                f"{len(anomaly_results)} anomalies, {len(classification_results)} classifications, "
                f"{len(generated_alerts)} alerts in {processing_time:.2f}s"
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Error processing fraud detection for meter {meter_id}: {str(e)}")
            self.processing_stats["processing_errors"] += 1
            
            return {
                "error": str(e),
                "meter_id": meter_id,
                "processing_timestamp": start_time
            }
    
    async def batch_process_meters(
        self,
        meter_ids: List[str],
        db_session,
        time_range_hours: int = 24
    ) -> Dict[str, Any]:
        """
        Process multiple meters in batch for fraud detection.
        
        Args:
            meter_ids: List of meter IDs to process
            db_session: Database session
            time_range_hours: Hours of data to analyze
            
        Returns:
            Batch processing results
        """
        start_time = datetime.utcnow()
        
        try:
            logger.info(f"Starting batch fraud detection for {len(meter_ids)} meters")
            
            # Process meters in batches
            batch_size = self.config.batch_size
            results = []
            errors = []
            
            for i in range(0, len(meter_ids), batch_size):
                batch_meter_ids = meter_ids[i:i + batch_size]
                
                # Process batch concurrently
                batch_tasks = []
                for meter_id in batch_meter_ids:
                    # Get consumption data for meter
                    consumption_data = await self._get_meter_consumption_data(
                        db_session, meter_id, time_range_hours
                    )
                    
                    if not consumption_data.empty:
                        task = self.process_meter_data(meter_id, consumption_data, db_session, False)
                        batch_tasks.append(task)
                
                # Wait for batch completion
                if batch_tasks:
                    batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
                    
                    for result in batch_results:
                        if isinstance(result, Exception):
                            errors.append(str(result))
                        else:
                            results.append(result)
                
                # Check processing time limit
                elapsed_time = (datetime.utcnow() - start_time).total_seconds() / 60
                if elapsed_time > self.config.max_processing_time_minutes:
                    logger.warning(f"Batch processing time limit exceeded: {elapsed_time:.1f} minutes")
                    break
            
            # Aggregate results
            total_processing_time = (datetime.utcnow() - start_time).total_seconds()
            
            summary = {
                "batch_processing_timestamp": start_time,
                "total_processing_time_seconds": total_processing_time,
                "meters_requested": len(meter_ids),
                "meters_processed": len(results),
                "processing_errors": len(errors),
                "total_anomalies": sum(r.get("anomaly_detection", {}).get("anomalies_detected", 0) for r in results),
                "total_fraud_cases": sum(1 for r in results if r.get("fraud_classification", {}).get("fraud_detected", False)),
                "total_alerts": sum(r.get("alert_generation", {}).get("alerts_generated", 0) for r in results),
                "results": results,
                "errors": errors
            }
            
            logger.info(
                f"Batch fraud detection completed: {len(results)}/{len(meter_ids)} meters processed "
                f"in {total_processing_time:.1f}s"
            )
            
            return summary
            
        except Exception as e:
            logger.error(f"Error in batch fraud detection: {str(e)}")
            return {
                "error": str(e),
                "batch_processing_timestamp": start_time
            }
    
    async def _load_training_data(self, db_session) -> Dict[str, pd.DataFrame]:
        """Load training data for anomaly detection models."""
        try:
            # Get list of meters with sufficient historical data
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            # This would be implemented with proper CRUD operations
            # For now, return empty dict to indicate no training data
            training_data = {}
            
            logger.info(f"Loaded training data for {len(training_data)} meters")
            return training_data
            
        except Exception as e:
            logger.error(f"Error loading training data: {str(e)}")
            return {}
    
    async def _load_labeled_fraud_data(self, db_session) -> List[Dict[str, Any]]:
        """Load labeled fraud data for classification training."""
        try:
            # This would load historical fraud cases with labels
            # For now, return empty list
            labeled_data = []
            
            logger.info(f"Loaded {len(labeled_data)} labeled fraud examples")
            return labeled_data
            
        except Exception as e:
            logger.error(f"Error loading labeled fraud data: {str(e)}")
            return []
    
    async def _get_customer_info(self, db_session, meter_id: str) -> Optional[Dict[str, Any]]:
        """Get customer information for a meter."""
        try:
            # Get customer associated with meter
            customer = await CustomerCRUD.get_customer_by_meter(db_session, meter_id)
            
            if customer:
                return {
                    "customer_id": customer.customer_id,
                    "customer_type": customer.customer_type,
                    "region": customer.region,
                    "location": (customer.latitude, customer.longitude) if customer.latitude else None
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting customer info for meter {meter_id}: {str(e)}")
            return None
    
    async def _get_baseline_profile(
        self, 
        db_session, 
        meter_id: str, 
        current_data: pd.DataFrame
    ) -> Optional[Dict[str, Any]]:
        """Get or generate baseline profile for meter."""
        try:
            # Check if we have a cached baseline
            baseline = self.baseline_generator.get_baseline(meter_id)
            
            if baseline:
                return baseline
            
            # Get historical data for baseline generation
            historical_data = await self._get_meter_consumption_data(
                db_session, meter_id, hours=24*30  # 30 days
            )
            
            if len(historical_data) >= self.config.min_data_points_for_baseline:
                baseline = self.baseline_generator.generate_customer_baseline(
                    meter_id, historical_data
                )
                return baseline
            
            # Use current data if no historical data available
            if len(current_data) >= 24:  # At least 24 hours
                baseline = self.baseline_generator.generate_customer_baseline(
                    meter_id, current_data, days_lookback=1
                )
                return baseline
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting baseline profile for meter {meter_id}: {str(e)}")
            return None
    
    async def _get_meter_consumption_data(
        self, 
        db_session, 
        meter_id: str, 
        hours: int = 24
    ) -> pd.DataFrame:
        """Get consumption data for a meter."""
        try:
            start_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Get consumption records
            consumption_records = await MeterConsumptionCRUD.get_consumption_by_time_range(
                db_session, meter_id, start_time, datetime.utcnow()
            )
            
            if not consumption_records:
                return pd.DataFrame()
            
            # Convert to DataFrame
            data = []
            for record in consumption_records:
                data.append({
                    'timestamp': record.timestamp,
                    'active_energy_import': record.active_energy_import,
                    'active_energy_export': record.active_energy_export or 0,
                    'reactive_energy_import': record.reactive_energy_import or 0,
                    'reactive_energy_export': record.reactive_energy_export or 0,
                    'active_power': record.active_power or 0,
                    'reactive_power': record.reactive_power or 0,
                    'apparent_power': record.apparent_power or 0,
                    'power_factor': record.power_factor or 0.9,
                    'frequency': record.frequency or 50.0,
                    'voltage_l1': record.voltage_l1 or 230.0,
                    'voltage_l2': record.voltage_l2 or 230.0,
                    'voltage_l3': record.voltage_l3 or 230.0,
                    'current_l1': record.current_l1 or 0,
                    'current_l2': record.current_l2 or 0,
                    'current_l3': record.current_l3 or 0
                })
            
            df = pd.DataFrame(data)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.sort_values('timestamp')
            
            return df
            
        except Exception as e:
            logger.error(f"Error getting consumption data for meter {meter_id}: {str(e)}")
            return pd.DataFrame()
    
    async def _detect_anomalies(
        self, 
        meter_id: str, 
        consumption_data: pd.DataFrame, 
        baseline_profile: Optional[Dict[str, Any]]
    ) -> List[AnomalyResult]:
        """Detect anomalies in consumption data."""
        try:
            detection_results = self.anomaly_detector.detect_anomalies(
                meter_id, consumption_data, use_both_algorithms=True
            )
            
            # Get consensus anomalies
            consensus_anomalies = self.anomaly_detector.get_consensus_anomalies(
                detection_results, consensus_threshold=0.6
            )
            
            return consensus_anomalies
            
        except Exception as e:
            logger.error(f"Error detecting anomalies for meter {meter_id}: {str(e)}")
            return []
    
    async def _classify_fraud(
        self,
        consumption_data: pd.DataFrame,
        baseline_profile: Optional[Dict[str, Any]],
        anomaly_results: List[AnomalyResult]
    ) -> List[FraudClassificationResult]:
        """Classify fraud types in consumption data."""
        try:
            if not self.fraud_classifier.is_trained:
                return []
            
            classification_results = self.fraud_classifier.classify_fraud(
                consumption_data, baseline_profile, anomaly_results
            )
            
            # Filter by confidence threshold
            filtered_results = [
                r for r in classification_results 
                if r.confidence >= self.config.min_confidence_threshold
            ]
            
            return filtered_results
            
        except Exception as e:
            logger.error(f"Error classifying fraud: {str(e)}")
            return []
    
    async def _collect_evidence(
        self,
        meter_id: str,
        consumption_data: pd.DataFrame,
        classification_results: List[FraudClassificationResult],
        anomaly_results: List[AnomalyResult],
        baseline_profile: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Collect evidence for fraud investigation."""
        try:
            evidence_package = self.evidence_collector.collect_evidence(
                meter_id, consumption_data, classification_results, 
                anomaly_results, baseline_profile
            )
            
            return evidence_package
            
        except Exception as e:
            logger.error(f"Error collecting evidence for meter {meter_id}: {str(e)}")
            return {}
    
    async def _generate_alerts(
        self,
        meter_id: str,
        customer_info: Optional[Dict[str, Any]],
        consumption_data: Dict[str, Any],
        baseline_profile: Optional[Dict[str, Any]],
        anomaly_results: List[AnomalyResult],
        classification_results: List[FraudClassificationResult],
        evidence_package: Dict[str, Any],
        db_session
    ) -> List[Dict[str, Any]]:
        """Generate alerts based on detection results."""
        try:
            customer_id = customer_info.get("customer_id") if customer_info else None
            location = customer_info.get("location") if customer_info else None
            
            # Convert consumption data to dict format
            consumption_dict = consumption_data.iloc[-1].to_dict() if hasattr(consumption_data, 'iloc') else consumption_data
            
            generated_alerts = await self.alert_generator.process_fraud_detection_results(
                meter_id=meter_id,
                customer_id=customer_id,
                consumption_data=consumption_dict,
                baseline_data=baseline_profile,
                anomaly_results=anomaly_results,
                classification_results=classification_results,
                evidence_package=evidence_package,
                location=location
            )
            
            # Store alerts in database
            for alert_data in generated_alerts:
                try:
                    await AlertCRUD.create_alert_from_detection(db_session, alert_data)
                except Exception as e:
                    logger.error(f"Error storing alert in database: {str(e)}")
            
            return generated_alerts
            
        except Exception as e:
            logger.error(f"Error generating alerts: {str(e)}")
            return []
    
    def _update_processing_stats(
        self,
        anomaly_results: List[AnomalyResult],
        classification_results: List[FraudClassificationResult],
        generated_alerts: List[Dict[str, Any]]
    ):
        """Update processing statistics."""
        self.processing_stats["total_processed"] += 1
        self.processing_stats["anomalies_detected"] += len([r for r in anomaly_results if r.is_anomaly])
        self.processing_stats["fraud_cases_identified"] += len(classification_results)
        self.processing_stats["alerts_generated"] += len(generated_alerts)
    
    def _serialize_anomaly_result(self, result: AnomalyResult) -> Dict[str, Any]:
        """Serialize anomaly result for JSON response."""
        return {
            "is_anomaly": result.is_anomaly,
            "anomaly_score": result.anomaly_score,
            "confidence": result.confidence,
            "algorithm_used": result.algorithm_used,
            "pattern_type": result.pattern_type,
            "baseline_value": result.baseline_value,
            "detected_value": result.detected_value
        }
    
    def _serialize_classification_result(self, result: FraudClassificationResult) -> Dict[str, Any]:
        """Serialize classification result for JSON response."""
        return {
            "fraud_type": result.fraud_type.value,
            "confidence": result.confidence,
            "severity": result.severity.value,
            "evidence_score": result.evidence_score,
            "estimated_loss_kwh": result.estimated_loss_kwh,
            "estimated_loss_amount": result.estimated_loss_amount
        }
    
    def _generate_recommendations(
        self,
        anomaly_results: List[AnomalyResult],
        classification_results: List[FraudClassificationResult],
        evidence_package: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations based on detection results."""
        recommendations = []
        
        # Anomaly-based recommendations
        anomalies = [r for r in anomaly_results if r.is_anomaly]
        if anomalies:
            high_score_anomalies = [r for r in anomalies if r.anomaly_score > 0.8]
            if high_score_anomalies:
                recommendations.append("Immediate field investigation recommended due to high anomaly scores")
            else:
                recommendations.append("Monitor consumption patterns closely for continued anomalies")
        
        # Classification-based recommendations
        if classification_results:
            high_confidence = [r for r in classification_results if r.confidence > 0.8]
            if high_confidence:
                recommendations.append("High confidence fraud detection - dispatch field team for verification")
            
            critical_severity = [r for r in classification_results if r.severity.value == "critical"]
            if critical_severity:
                recommendations.append("Critical fraud severity - escalate to security team immediately")
        
        # Evidence-based recommendations
        evidence_summary = evidence_package.get("evidence_summary", {})
        if evidence_summary.get("fraud_likelihood") == "high":
            recommendations.append("Strong evidence of fraud - initiate formal investigation")
        
        if not recommendations:
            recommendations.append("Continue normal monitoring - no immediate action required")
        
        return recommendations
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status and statistics."""
        return {
            "system_initialized": self.is_trained,
            "last_training_time": self.last_training_time,
            "configuration": {
                "anomaly_detection_enabled": self.config.anomaly_detection_enabled,
                "classification_enabled": self.config.classification_enabled,
                "alert_generation_enabled": self.config.alert_generation_enabled
            },
            "processing_statistics": self.processing_stats.copy(),
            "component_status": {
                "anomaly_detector_trained": self.anomaly_detector.is_trained,
                "fraud_classifier_trained": self.fraud_classifier.is_trained
            }
        }


# Factory function for creating fraud detection orchestrator
def create_fraud_detection_orchestrator(config: Optional[FraudDetectionConfig] = None) -> FraudDetectionOrchestrator:
    """Create fraud detection orchestrator with configuration."""
    return FraudDetectionOrchestrator(config)