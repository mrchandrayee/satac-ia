"""
Real-time alert generation system for fraud detection.
Implements alert triggering, prioritization, routing, and escalation.
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import uuid

from ...models.alert import (
    Alert, AlertType, AlertSeverity, AlertStatus, FraudType,
    AlertCreate, FraudEvidenceCreate, NotificationCreate
)
from .anomaly_detector import AnomalyResult
from .fraud_classifier import FraudClassificationResult, FraudSeverity

logger = logging.getLogger(__name__)


class AlertPriority(str, Enum):
    """Alert priority levels for routing and escalation."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class EscalationLevel(int, Enum):
    """Escalation levels for alert management."""
    NONE = 0
    SUPERVISOR = 1
    MANAGER = 2
    DIRECTOR = 3


@dataclass
class AlertTriggerRule:
    """Rule for triggering alerts based on conditions."""
    rule_id: str
    name: str
    alert_type: AlertType
    conditions: Dict[str, Any]
    severity: AlertSeverity
    priority: AlertPriority
    auto_escalate: bool = False
    escalation_delay_minutes: int = 60
    notification_channels: List[str] = None
    
    def __post_init__(self):
        if self.notification_channels is None:
            self.notification_channels = ["dashboard", "email"]


@dataclass
class AlertContext:
    """Context information for alert generation."""
    meter_id: str
    customer_id: Optional[str]
    timestamp: datetime
    location: Optional[Tuple[float, float]]  # (latitude, longitude)
    consumption_data: Dict[str, Any]
    baseline_data: Optional[Dict[str, Any]]
    anomaly_results: List[AnomalyResult]
    classification_results: List[FraudClassificationResult]
    evidence_package: Dict[str, Any]


class AlertTriggerEngine:
    """
    Engine for triggering alerts based on AI model outputs.
    Evaluates conditions and generates appropriate alerts.
    """
    
    def __init__(self):
        self.trigger_rules = self._initialize_trigger_rules()
        self.alert_history = {}  # For duplicate suppression
        
    def _initialize_trigger_rules(self) -> List[AlertTriggerRule]:
        """Initialize default alert trigger rules."""
        rules = [
            # High confidence fraud detection
            AlertTriggerRule(
                rule_id="fraud_high_confidence",
                name="High Confidence Fraud Detection",
                alert_type=AlertType.FRAUD_DETECTION,
                conditions={
                    "classification_confidence": {"min": 0.8},
                    "anomaly_detected": True
                },
                severity=AlertSeverity.CRITICAL,
                priority=AlertPriority.CRITICAL,
                auto_escalate=True,
                escalation_delay_minutes=30,
                notification_channels=["dashboard", "email", "sms"]
            ),
            
            # Medium confidence fraud detection
            AlertTriggerRule(
                rule_id="fraud_medium_confidence",
                name="Medium Confidence Fraud Detection",
                alert_type=AlertType.FRAUD_DETECTION,
                conditions={
                    "classification_confidence": {"min": 0.6, "max": 0.8},
                    "evidence_score": {"min": 0.5}
                },
                severity=AlertSeverity.HIGH,
                priority=AlertPriority.HIGH,
                auto_escalate=True,
                escalation_delay_minutes=60,
                notification_channels=["dashboard", "email"]
            ),
            
            # Consumption anomaly
            AlertTriggerRule(
                rule_id="consumption_anomaly",
                name="Consumption Anomaly Detected",
                alert_type=AlertType.CONSUMPTION_ANOMALY,
                conditions={
                    "anomaly_score": {"min": 0.7},
                    "pattern_type": ["high_consumption_spike", "near_zero_consumption"]
                },
                severity=AlertSeverity.MEDIUM,
                priority=AlertPriority.MEDIUM,
                notification_channels=["dashboard"]
            ),
            
            # Tamper detection
            AlertTriggerRule(
                rule_id="tamper_detection",
                name="Meter Tamper Detected",
                alert_type=AlertType.TAMPER_DETECTION,
                conditions={
                    "fraud_type": ["meter_tampering", "meter_bypass", "magnetic_interference"],
                    "classification_confidence": {"min": 0.5}
                },
                severity=AlertSeverity.CRITICAL,
                priority=AlertPriority.CRITICAL,
                auto_escalate=True,
                escalation_delay_minutes=15,
                notification_channels=["dashboard", "email", "sms"]
            ),
            
            # Zero consumption pattern
            AlertTriggerRule(
                rule_id="zero_consumption",
                name="Suspicious Zero Consumption",
                alert_type=AlertType.CONSUMPTION_ANOMALY,
                conditions={
                    "zero_consumption_periods": {"min": 24},  # 24+ hours of zero consumption
                    "expected_consumption": {"min": 0.1}  # But consumption was expected
                },
                severity=AlertSeverity.HIGH,
                priority=AlertPriority.HIGH,
                notification_channels=["dashboard", "email"]
            ),
            
            # Power quality anomaly
            AlertTriggerRule(
                rule_id="power_quality_anomaly",
                name="Power Quality Anomaly",
                alert_type=AlertType.POWER_QUALITY,
                conditions={
                    "voltage_anomalies": {"min": 10},
                    "current_anomalies": {"min": 5}
                },
                severity=AlertSeverity.MEDIUM,
                priority=AlertPriority.MEDIUM,
                notification_channels=["dashboard"]
            )
        ]
        
        return rules
    
    def evaluate_triggers(self, context: AlertContext) -> List[AlertTriggerRule]:
        """
        Evaluate trigger rules against alert context.
        
        Args:
            context: Alert context with detection results
            
        Returns:
            List of triggered rules
        """
        triggered_rules = []
        
        for rule in self.trigger_rules:
            if self._evaluate_rule_conditions(rule, context):
                # Check for duplicate suppression
                if not self._is_duplicate_alert(rule, context):
                    triggered_rules.append(rule)
                    self._record_alert_history(rule, context)
        
        return triggered_rules
    
    def _evaluate_rule_conditions(self, rule: AlertTriggerRule, context: AlertContext) -> bool:
        """Evaluate if rule conditions are met."""
        conditions = rule.conditions
        
        try:
            # Check classification confidence
            if "classification_confidence" in conditions:
                max_confidence = 0
                if context.classification_results:
                    max_confidence = max(r.confidence for r in context.classification_results)
                
                conf_cond = conditions["classification_confidence"]
                if "min" in conf_cond and max_confidence < conf_cond["min"]:
                    return False
                if "max" in conf_cond and max_confidence > conf_cond["max"]:
                    return False
            
            # Check anomaly detection
            if "anomaly_detected" in conditions:
                has_anomaly = any(r.is_anomaly for r in context.anomaly_results)
                if conditions["anomaly_detected"] and not has_anomaly:
                    return False
            
            # Check anomaly score
            if "anomaly_score" in conditions:
                max_anomaly_score = 0
                if context.anomaly_results:
                    anomalies = [r for r in context.anomaly_results if r.is_anomaly]
                    if anomalies:
                        max_anomaly_score = max(r.anomaly_score for r in anomalies)
                
                score_cond = conditions["anomaly_score"]
                if "min" in score_cond and max_anomaly_score < score_cond["min"]:
                    return False
            
            # Check evidence score
            if "evidence_score" in conditions:
                max_evidence_score = 0
                if context.classification_results:
                    max_evidence_score = max(r.evidence_score for r in context.classification_results)
                
                evidence_cond = conditions["evidence_score"]
                if "min" in evidence_cond and max_evidence_score < evidence_cond["min"]:
                    return False
            
            # Check fraud type
            if "fraud_type" in conditions:
                detected_fraud_types = []
                if context.classification_results:
                    detected_fraud_types = [r.fraud_type.value for r in context.classification_results]
                
                required_types = conditions["fraud_type"]
                if not any(ft in detected_fraud_types for ft in required_types):
                    return False
            
            # Check pattern type
            if "pattern_type" in conditions:
                detected_patterns = []
                if context.anomaly_results:
                    detected_patterns = [r.pattern_type for r in context.anomaly_results if r.pattern_type]
                
                required_patterns = conditions["pattern_type"]
                if not any(pt in detected_patterns for pt in required_patterns):
                    return False
            
            # Check evidence package conditions
            evidence = context.evidence_package
            
            if "zero_consumption_periods" in conditions:
                zero_periods = evidence.get('detailed_evidence', {}).get(
                    'consumption_patterns', {}
                ).get('zero_consumption_periods', 0)
                
                zero_cond = conditions["zero_consumption_periods"]
                if "min" in zero_cond and zero_periods < zero_cond["min"]:
                    return False
            
            if "expected_consumption" in conditions:
                baseline = context.baseline_data
                if baseline:
                    expected = baseline.get('avg_hourly_consumption', 0)
                    exp_cond = conditions["expected_consumption"]
                    if "min" in exp_cond and expected < exp_cond["min"]:
                        return False
                else:
                    return False
            
            if "voltage_anomalies" in conditions:
                voltage_anomalies = evidence.get('detailed_evidence', {}).get(
                    'power_quality_anomalies', {}
                ).get('voltage_anomalies', 0)
                
                voltage_cond = conditions["voltage_anomalies"]
                if "min" in voltage_cond and voltage_anomalies < voltage_cond["min"]:
                    return False
            
            if "current_anomalies" in conditions:
                current_anomalies = evidence.get('detailed_evidence', {}).get(
                    'power_quality_anomalies', {}
                ).get('current_anomalies', 0)
                
                current_cond = conditions["current_anomalies"]
                if "min" in current_cond and current_anomalies < current_cond["min"]:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error evaluating rule conditions for {rule.rule_id}: {str(e)}")
            return False
    
    def _is_duplicate_alert(self, rule: AlertTriggerRule, context: AlertContext) -> bool:
        """Check if this alert is a duplicate within suppression window."""
        suppression_window = timedelta(hours=1)  # Default 1-hour suppression
        
        key = f"{rule.rule_id}_{context.meter_id}"
        
        if key in self.alert_history:
            last_alert_time = self.alert_history[key]
            if context.timestamp - last_alert_time < suppression_window:
                return True
        
        return False
    
    def _record_alert_history(self, rule: AlertTriggerRule, context: AlertContext):
        """Record alert in history for duplicate suppression."""
        key = f"{rule.rule_id}_{context.meter_id}"
        self.alert_history[key] = context.timestamp


class AlertPrioritizer:
    """
    Prioritizes alerts based on severity, impact, and business rules.
    """
    
    def __init__(self):
        self.priority_weights = {
            'severity': 0.4,
            'confidence': 0.3,
            'impact': 0.2,
            'urgency': 0.1
        }
    
    def calculate_priority_score(
        self, 
        rule: AlertTriggerRule, 
        context: AlertContext
    ) -> float:
        """
        Calculate priority score for alert routing.
        
        Args:
            rule: Triggered alert rule
            context: Alert context
            
        Returns:
            Priority score (0-1, higher is more urgent)
        """
        try:
            # Severity score
            severity_scores = {
                AlertSeverity.CRITICAL: 1.0,
                AlertSeverity.HIGH: 0.8,
                AlertSeverity.MEDIUM: 0.6,
                AlertSeverity.LOW: 0.4
            }
            severity_score = severity_scores.get(rule.severity, 0.5)
            
            # Confidence score
            confidence_score = 0
            if context.classification_results:
                confidence_score = max(r.confidence for r in context.classification_results)
            
            # Impact score (based on estimated losses)
            impact_score = self._calculate_impact_score(context)
            
            # Urgency score (based on fraud type and pattern)
            urgency_score = self._calculate_urgency_score(context)
            
            # Weighted priority score
            priority_score = (
                severity_score * self.priority_weights['severity'] +
                confidence_score * self.priority_weights['confidence'] +
                impact_score * self.priority_weights['impact'] +
                urgency_score * self.priority_weights['urgency']
            )
            
            return min(1.0, priority_score)
            
        except Exception as e:
            logger.error(f"Error calculating priority score: {str(e)}")
            return 0.5  # Default medium priority
    
    def _calculate_impact_score(self, context: AlertContext) -> float:
        """Calculate impact score based on estimated losses."""
        if not context.classification_results:
            return 0.3  # Default low impact
        
        max_loss = 0
        for result in context.classification_results:
            if result.estimated_loss_amount:
                max_loss = max(max_loss, result.estimated_loss_amount)
        
        # Normalize loss to 0-1 scale (assuming max significant loss is 10,000 GNF/day)
        impact_score = min(1.0, max_loss / 10000)
        return impact_score
    
    def _calculate_urgency_score(self, context: AlertContext) -> float:
        """Calculate urgency score based on fraud type and patterns."""
        urgency_score = 0.5  # Default medium urgency
        
        # High urgency fraud types
        high_urgency_types = [
            FraudType.METER_BYPASS,
            FraudType.METER_TAMPERING,
            FraudType.UNAUTHORIZED_CONNECTION
        ]
        
        if context.classification_results:
            for result in context.classification_results:
                if result.fraud_type in high_urgency_types:
                    urgency_score = max(urgency_score, 0.9)
                elif result.severity == FraudSeverity.CRITICAL:
                    urgency_score = max(urgency_score, 0.8)
        
        # Check for ongoing patterns
        if context.anomaly_results:
            pattern_types = [r.pattern_type for r in context.anomaly_results if r.pattern_type]
            if "severe_pattern_break" in pattern_types:
                urgency_score = max(urgency_score, 0.9)
        
        return urgency_score
    
    def prioritize_alerts(
        self, 
        triggered_rules: List[AlertTriggerRule], 
        context: AlertContext
    ) -> List[Tuple[AlertTriggerRule, float]]:
        """
        Prioritize list of triggered alerts.
        
        Args:
            triggered_rules: List of triggered alert rules
            context: Alert context
            
        Returns:
            List of (rule, priority_score) tuples, sorted by priority
        """
        prioritized = []
        
        for rule in triggered_rules:
            priority_score = self.calculate_priority_score(rule, context)
            prioritized.append((rule, priority_score))
        
        # Sort by priority score (highest first)
        prioritized.sort(key=lambda x: x[1], reverse=True)
        
        return prioritized


class AlertRouter:
    """
    Routes alerts to appropriate teams and systems based on type and priority.
    """
    
    def __init__(self):
        self.routing_rules = self._initialize_routing_rules()
    
    def _initialize_routing_rules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize alert routing rules."""
        return {
            AlertType.FRAUD_DETECTION.value: {
                "primary_team": "fraud_investigation",
                "secondary_team": "field_operations",
                "escalation_team": "security_manager",
                "notification_channels": ["dashboard", "email", "sms"],
                "sla_minutes": 120  # 2 hours response SLA
            },
            
            AlertType.TAMPER_DETECTION.value: {
                "primary_team": "field_operations",
                "secondary_team": "fraud_investigation",
                "escalation_team": "operations_manager",
                "notification_channels": ["dashboard", "email", "sms"],
                "sla_minutes": 60  # 1 hour response SLA
            },
            
            AlertType.CONSUMPTION_ANOMALY.value: {
                "primary_team": "customer_service",
                "secondary_team": "technical_support",
                "escalation_team": "customer_manager",
                "notification_channels": ["dashboard", "email"],
                "sla_minutes": 240  # 4 hours response SLA
            },
            
            AlertType.POWER_QUALITY.value: {
                "primary_team": "technical_support",
                "secondary_team": "field_operations",
                "escalation_team": "technical_manager",
                "notification_channels": ["dashboard"],
                "sla_minutes": 480  # 8 hours response SLA
            }
        }
    
    def route_alert(
        self, 
        rule: AlertTriggerRule, 
        context: AlertContext, 
        priority_score: float
    ) -> Dict[str, Any]:
        """
        Determine routing for an alert.
        
        Args:
            rule: Alert rule that was triggered
            context: Alert context
            priority_score: Calculated priority score
            
        Returns:
            Routing information dictionary
        """
        routing_rule = self.routing_rules.get(rule.alert_type.value, {})
        
        routing_info = {
            "alert_type": rule.alert_type.value,
            "priority_score": priority_score,
            "primary_team": routing_rule.get("primary_team", "general_operations"),
            "secondary_team": routing_rule.get("secondary_team"),
            "escalation_team": routing_rule.get("escalation_team"),
            "notification_channels": rule.notification_channels or routing_rule.get("notification_channels", ["dashboard"]),
            "sla_minutes": routing_rule.get("sla_minutes", 240),
            "auto_escalate": rule.auto_escalate,
            "escalation_delay_minutes": rule.escalation_delay_minutes
        }
        
        # Adjust routing based on priority
        if priority_score >= 0.9:  # Critical priority
            routing_info["notification_channels"] = ["dashboard", "email", "sms", "voice"]
            routing_info["sla_minutes"] = min(routing_info["sla_minutes"], 60)
        elif priority_score >= 0.7:  # High priority
            routing_info["notification_channels"] = ["dashboard", "email", "sms"]
            routing_info["sla_minutes"] = min(routing_info["sla_minutes"], 120)
        
        return routing_info


class AlertEscalationManager:
    """
    Manages alert escalation based on response times and severity.
    """
    
    def __init__(self):
        self.escalation_rules = self._initialize_escalation_rules()
        self.pending_escalations = {}
    
    def _initialize_escalation_rules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize escalation rules."""
        return {
            "fraud_investigation": {
                "level_1": {"delay_minutes": 60, "escalate_to": "fraud_supervisor"},
                "level_2": {"delay_minutes": 120, "escalate_to": "security_manager"},
                "level_3": {"delay_minutes": 240, "escalate_to": "operations_director"}
            },
            
            "field_operations": {
                "level_1": {"delay_minutes": 90, "escalate_to": "field_supervisor"},
                "level_2": {"delay_minutes": 180, "escalate_to": "operations_manager"},
                "level_3": {"delay_minutes": 360, "escalate_to": "operations_director"}
            },
            
            "customer_service": {
                "level_1": {"delay_minutes": 120, "escalate_to": "customer_supervisor"},
                "level_2": {"delay_minutes": 240, "escalate_to": "customer_manager"},
                "level_3": {"delay_minutes": 480, "escalate_to": "operations_director"}
            },
            
            "technical_support": {
                "level_1": {"delay_minutes": 180, "escalate_to": "technical_supervisor"},
                "level_2": {"delay_minutes": 360, "escalate_to": "technical_manager"},
                "level_3": {"delay_minutes": 720, "escalate_to": "operations_director"}
            }
        }
    
    def schedule_escalation(
        self, 
        alert_id: str, 
        routing_info: Dict[str, Any]
    ):
        """Schedule escalation for an alert."""
        if not routing_info.get("auto_escalate", False):
            return
        
        primary_team = routing_info["primary_team"]
        escalation_delay = routing_info["escalation_delay_minutes"]
        
        escalation_time = datetime.now() + timedelta(minutes=escalation_delay)
        
        self.pending_escalations[alert_id] = {
            "escalation_time": escalation_time,
            "current_level": 0,
            "primary_team": primary_team,
            "routing_info": routing_info
        }
        
        logger.info(f"Scheduled escalation for alert {alert_id} at {escalation_time}")
    
    def check_escalations(self) -> List[Dict[str, Any]]:
        """Check for alerts that need escalation."""
        current_time = datetime.now()
        escalations_needed = []
        
        for alert_id, escalation_info in list(self.pending_escalations.items()):
            if current_time >= escalation_info["escalation_time"]:
                escalation_needed = self._create_escalation(alert_id, escalation_info)
                if escalation_needed:
                    escalations_needed.append(escalation_needed)
                
                # Schedule next escalation level or remove if max level reached
                if escalation_info["current_level"] < 2:  # Max 3 levels (0, 1, 2)
                    self._schedule_next_escalation(alert_id, escalation_info)
                else:
                    del self.pending_escalations[alert_id]
        
        return escalations_needed
    
    def _create_escalation(self, alert_id: str, escalation_info: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Create escalation action."""
        primary_team = escalation_info["primary_team"]
        current_level = escalation_info["current_level"]
        
        escalation_rules = self.escalation_rules.get(primary_team, {})
        level_key = f"level_{current_level + 1}"
        
        if level_key not in escalation_rules:
            return None
        
        level_rule = escalation_rules[level_key]
        
        return {
            "alert_id": alert_id,
            "escalation_level": current_level + 1,
            "escalate_to": level_rule["escalate_to"],
            "escalation_reason": f"No response within {level_rule['delay_minutes']} minutes",
            "original_team": primary_team,
            "escalation_time": datetime.now()
        }
    
    def _schedule_next_escalation(self, alert_id: str, escalation_info: Dict[str, Any]):
        """Schedule next escalation level."""
        escalation_info["current_level"] += 1
        primary_team = escalation_info["primary_team"]
        
        escalation_rules = self.escalation_rules.get(primary_team, {})
        level_key = f"level_{escalation_info['current_level'] + 1}"
        
        if level_key in escalation_rules:
            delay_minutes = escalation_rules[level_key]["delay_minutes"]
            escalation_info["escalation_time"] = datetime.now() + timedelta(minutes=delay_minutes)
        else:
            # No more escalation levels
            del self.pending_escalations[alert_id]
    
    def cancel_escalation(self, alert_id: str):
        """Cancel escalation for resolved alert."""
        if alert_id in self.pending_escalations:
            del self.pending_escalations[alert_id]
            logger.info(f"Cancelled escalation for alert {alert_id}")


class RealTimeAlertGenerator:
    """
    Main orchestrator for real-time alert generation.
    Coordinates trigger evaluation, prioritization, routing, and escalation.
    """
    
    def __init__(self):
        self.trigger_engine = AlertTriggerEngine()
        self.prioritizer = AlertPrioritizer()
        self.router = AlertRouter()
        self.escalation_manager = AlertEscalationManager()
    
    async def process_fraud_detection_results(
        self,
        meter_id: str,
        customer_id: Optional[str],
        consumption_data: Dict[str, Any],
        baseline_data: Optional[Dict[str, Any]],
        anomaly_results: List[AnomalyResult],
        classification_results: List[FraudClassificationResult],
        evidence_package: Dict[str, Any],
        location: Optional[Tuple[float, float]] = None
    ) -> List[Dict[str, Any]]:
        """
        Process fraud detection results and generate alerts.
        
        Args:
            meter_id: Meter identifier
            customer_id: Customer identifier
            consumption_data: Current consumption data
            baseline_data: Baseline profile
            anomaly_results: Anomaly detection results
            classification_results: Fraud classification results
            evidence_package: Collected evidence
            location: Meter location coordinates
            
        Returns:
            List of generated alerts with routing information
        """
        try:
            # Create alert context
            context = AlertContext(
                meter_id=meter_id,
                customer_id=customer_id,
                timestamp=datetime.now(),
                location=location,
                consumption_data=consumption_data,
                baseline_data=baseline_data,
                anomaly_results=anomaly_results,
                classification_results=classification_results,
                evidence_package=evidence_package
            )
            
            # Evaluate trigger rules
            triggered_rules = self.trigger_engine.evaluate_triggers(context)
            
            if not triggered_rules:
                logger.info(f"No alert rules triggered for meter {meter_id}")
                return []
            
            # Prioritize alerts
            prioritized_alerts = self.prioritizer.prioritize_alerts(triggered_rules, context)
            
            # Generate alerts
            generated_alerts = []
            
            for rule, priority_score in prioritized_alerts:
                # Route alert
                routing_info = self.router.route_alert(rule, context, priority_score)
                
                # Create alert
                alert_data = await self._create_alert(rule, context, priority_score, routing_info)
                
                if alert_data:
                    generated_alerts.append(alert_data)
                    
                    # Schedule escalation if needed
                    self.escalation_manager.schedule_escalation(
                        alert_data["alert_id"], 
                        routing_info
                    )
            
            logger.info(f"Generated {len(generated_alerts)} alerts for meter {meter_id}")
            return generated_alerts
            
        except Exception as e:
            logger.error(f"Error processing fraud detection results: {str(e)}")
            return []
    
    async def _create_alert(
        self,
        rule: AlertTriggerRule,
        context: AlertContext,
        priority_score: float,
        routing_info: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Create alert with all necessary information."""
        try:
            alert_id = str(uuid.uuid4())
            
            # Determine fraud type and confidence
            fraud_type = None
            max_confidence = 0
            model_version = None
            detection_algorithm = "fraud_detection_ai"
            
            if context.classification_results:
                best_result = max(context.classification_results, key=lambda x: x.confidence)
                fraud_type = best_result.fraud_type.value
                max_confidence = best_result.confidence
                model_version = "fraud_classifier_v1.0"
            
            # Create alert title and description
            title = self._generate_alert_title(rule, context, fraud_type)
            description = self._generate_alert_description(rule, context, fraud_type)
            
            # Prepare evidence data
            evidence_data = {
                "classification_results": [
                    {
                        "fraud_type": r.fraud_type.value,
                        "confidence": r.confidence,
                        "severity": r.severity.value,
                        "evidence_score": r.evidence_score
                    } for r in context.classification_results
                ],
                "anomaly_results": [
                    {
                        "is_anomaly": r.is_anomaly,
                        "anomaly_score": r.anomaly_score,
                        "algorithm_used": r.algorithm_used,
                        "pattern_type": r.pattern_type
                    } for r in context.anomaly_results
                ],
                "evidence_summary": context.evidence_package.get("evidence_summary", {})
            }
            
            # Create alert data
            alert_data = {
                "alert_id": alert_id,
                "alert_type": rule.alert_type.value,
                "severity": rule.severity.value,
                "meter_id": context.meter_id,
                "customer_id": context.customer_id,
                "title": title,
                "description": description,
                "confidence_score": max_confidence,
                "model_version": model_version,
                "detection_algorithm": detection_algorithm,
                "evidence_data": evidence_data,
                "context_data": {
                    "consumption_data": context.consumption_data,
                    "baseline_data": context.baseline_data
                },
                "detected_at": context.timestamp,
                "priority_score": priority_score,
                "routing_info": routing_info
            }
            
            # Add location if available
            if context.location:
                alert_data["latitude"] = context.location[0]
                alert_data["longitude"] = context.location[1]
            
            return alert_data
            
        except Exception as e:
            logger.error(f"Error creating alert: {str(e)}")
            return None
    
    def _generate_alert_title(
        self, 
        rule: AlertTriggerRule, 
        context: AlertContext, 
        fraud_type: Optional[str]
    ) -> str:
        """Generate alert title based on rule and context."""
        if rule.alert_type == AlertType.FRAUD_DETECTION:
            if fraud_type:
                return f"Fraud Detected: {fraud_type.replace('_', ' ').title()} - Meter {context.meter_id}"
            else:
                return f"Fraud Detection Alert - Meter {context.meter_id}"
        elif rule.alert_type == AlertType.TAMPER_DETECTION:
            return f"Meter Tamper Detected - Meter {context.meter_id}"
        elif rule.alert_type == AlertType.CONSUMPTION_ANOMALY:
            return f"Consumption Anomaly - Meter {context.meter_id}"
        else:
            return f"{rule.name} - Meter {context.meter_id}"
    
    def _generate_alert_description(
        self, 
        rule: AlertTriggerRule, 
        context: AlertContext, 
        fraud_type: Optional[str]
    ) -> str:
        """Generate detailed alert description."""
        description_parts = []
        
        # Base description
        description_parts.append(f"Alert triggered by rule: {rule.name}")
        
        # Add classification information
        if context.classification_results:
            best_result = max(context.classification_results, key=lambda x: x.confidence)
            description_parts.append(
                f"Fraud type: {best_result.fraud_type.value.replace('_', ' ').title()}"
            )
            description_parts.append(f"Confidence: {best_result.confidence:.2%}")
            description_parts.append(f"Severity: {best_result.severity.value.title()}")
            
            if best_result.estimated_loss_amount:
                description_parts.append(
                    f"Estimated daily loss: {best_result.estimated_loss_amount:.0f} GNF"
                )
        
        # Add anomaly information
        anomalies = [r for r in context.anomaly_results if r.is_anomaly]
        if anomalies:
            max_anomaly = max(anomalies, key=lambda x: x.anomaly_score)
            description_parts.append(f"Anomaly detected: {max_anomaly.pattern_type or 'Unknown pattern'}")
            description_parts.append(f"Anomaly score: {max_anomaly.anomaly_score:.2f}")
        
        # Add evidence summary
        evidence_summary = context.evidence_package.get("evidence_summary", {})
        if evidence_summary.get("key_indicators"):
            indicators = ", ".join(evidence_summary["key_indicators"])
            description_parts.append(f"Key indicators: {indicators}")
        
        return " | ".join(description_parts)
    
    async def check_escalations(self) -> List[Dict[str, Any]]:
        """Check for alerts that need escalation."""
        return self.escalation_manager.check_escalations()
    
    def cancel_alert_escalation(self, alert_id: str):
        """Cancel escalation for a resolved alert."""
        self.escalation_manager.cancel_escalation(alert_id)