"""
Operational alerting system for SATAC-IA administrators.
Handles critical system alerts and notifications to operations team.
"""

import asyncio
import json
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from enum import Enum
import aiohttp
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from .config import settings
from .logging import get_logger
from .monitoring import record_notification_sent, record_error

logger = get_logger("satac.alerting")


class AlertSeverity(Enum):
    """Alert severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class AlertChannel(Enum):
    """Alert delivery channels."""
    EMAIL = "email"
    SMS = "sms"
    WEBHOOK = "webhook"
    SLACK = "slack"


class Alert:
    """System alert representation."""
    
    def __init__(self, 
                 title: str,
                 message: str,
                 severity: AlertSeverity,
                 component: str,
                 details: Dict[str, Any] = None,
                 alert_id: str = None):
        self.alert_id = alert_id or f"alert_{int(datetime.utcnow().timestamp())}"
        self.title = title
        self.message = message
        self.severity = severity
        self.component = component
        self.details = details or {}
        self.timestamp = datetime.utcnow()
        self.acknowledged = False
        self.resolved = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert alert to dictionary."""
        return {
            "alert_id": self.alert_id,
            "title": self.title,
            "message": self.message,
            "severity": self.severity.value,
            "component": self.component,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
            "acknowledged": self.acknowledged,
            "resolved": self.resolved
        }


class AlertManager:
    """Manages system alerts and notifications."""
    
    def __init__(self):
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.notification_channels = self._setup_notification_channels()
        self.alert_rules = self._setup_alert_rules()
        self.rate_limits = {}  # For preventing alert spam
    
    def _setup_notification_channels(self) -> Dict[AlertChannel, Dict[str, Any]]:
        """Setup notification channels configuration."""
        channels = {}
        
        # Email configuration
        channels[AlertChannel.EMAIL] = {
            "enabled": True,
            "smtp_server": "smtp.gmail.com",
            "smtp_port": 587,
            "username": "alerts@edg-guinea.com",
            "password": "your-email-password",  # Should be from environment
            "recipients": [
                "ops-team@edg-guinea.com",
                "admin@edg-guinea.com"
            ]
        }
        
        # SMS configuration (if gateway available)
        channels[AlertChannel.SMS] = {
            "enabled": bool(settings.sms_gateway_url),
            "gateway_url": settings.sms_gateway_url,
            "recipients": [
                "+224123456789",  # Operations manager
                "+224987654321"   # System administrator
            ]
        }
        
        # Webhook configuration
        channels[AlertChannel.WEBHOOK] = {
            "enabled": True,
            "urls": [
                "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK",
                "https://your-monitoring-system.com/webhook"
            ]
        }
        
        return channels
    
    def _setup_alert_rules(self) -> Dict[str, Dict[str, Any]]:
        """Setup alerting rules for different components."""
        return {
            "postgresql": {
                "unhealthy": {
                    "severity": AlertSeverity.CRITICAL,
                    "channels": [AlertChannel.EMAIL, AlertChannel.SMS, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 15
                },
                "degraded": {
                    "severity": AlertSeverity.HIGH,
                    "channels": [AlertChannel.EMAIL, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 30
                }
            },
            "mongodb": {
                "unhealthy": {
                    "severity": AlertSeverity.CRITICAL,
                    "channels": [AlertChannel.EMAIL, AlertChannel.SMS, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 15
                },
                "degraded": {
                    "severity": AlertSeverity.HIGH,
                    "channels": [AlertChannel.EMAIL, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 30
                }
            },
            "redis": {
                "unhealthy": {
                    "severity": AlertSeverity.HIGH,
                    "channels": [AlertChannel.EMAIL, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 20
                },
                "degraded": {
                    "severity": AlertSeverity.MEDIUM,
                    "channels": [AlertChannel.EMAIL],
                    "rate_limit_minutes": 60
                }
            },
            "system_resources": {
                "unhealthy": {
                    "severity": AlertSeverity.CRITICAL,
                    "channels": [AlertChannel.EMAIL, AlertChannel.SMS, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 10
                },
                "degraded": {
                    "severity": AlertSeverity.HIGH,
                    "channels": [AlertChannel.EMAIL, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 30
                }
            },
            "fraud_detection": {
                "high_fraud_rate": {
                    "severity": AlertSeverity.HIGH,
                    "channels": [AlertChannel.EMAIL, AlertChannel.WEBHOOK],
                    "rate_limit_minutes": 60
                }
            },
            "meter_communication": {
                "communication_failure": {
                    "severity": AlertSeverity.MEDIUM,
                    "channels": [AlertChannel.EMAIL],
                    "rate_limit_minutes": 120
                }
            }
        }
    
    def _should_send_alert(self, component: str, alert_type: str) -> bool:
        """Check if alert should be sent based on rate limiting."""
        rate_limit_key = f"{component}_{alert_type}"
        
        if rate_limit_key not in self.rate_limits:
            return True
        
        last_sent = self.rate_limits[rate_limit_key]
        rule = self.alert_rules.get(component, {}).get(alert_type, {})
        rate_limit_minutes = rule.get("rate_limit_minutes", 60)
        
        if datetime.utcnow() - last_sent > timedelta(minutes=rate_limit_minutes):
            return True
        
        return False
    
    async def send_email_alert(self, alert: Alert, recipients: List[str]) -> bool:
        """Send email alert."""
        try:
            config = self.notification_channels[AlertChannel.EMAIL]
            
            msg = MIMEMultipart()
            msg['From'] = config['username']
            msg['To'] = ', '.join(recipients)
            msg['Subject'] = f"[SATAC-IA {alert.severity.value.upper()}] {alert.title}"
            
            # Create email body
            body = f"""
SATAC-IA System Alert

Severity: {alert.severity.value.upper()}
Component: {alert.component}
Time: {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}

Message:
{alert.message}

Details:
{json.dumps(alert.details, indent=2)}

Alert ID: {alert.alert_id}

This is an automated message from the SATAC-IA monitoring system.
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            server = smtplib.SMTP(config['smtp_server'], config['smtp_port'])
            server.starttls()
            server.login(config['username'], config['password'])
            server.send_message(msg)
            server.quit()
            
            logger.info(f"Email alert sent for {alert.alert_id}")
            record_notification_sent("email", "success")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
            record_notification_sent("email", "failed")
            record_error("email_alert_send", "medium")
            return False
    
    async def send_sms_alert(self, alert: Alert, recipients: List[str]) -> bool:
        """Send SMS alert."""
        try:
            config = self.notification_channels[AlertChannel.SMS]
            
            if not config['enabled'] or not config['gateway_url']:
                return False
            
            message = f"SATAC-IA {alert.severity.value.upper()}: {alert.title} - {alert.message}"
            
            async with aiohttp.ClientSession() as session:
                for recipient in recipients:
                    payload = {
                        "to": recipient,
                        "message": message
                    }
                    
                    async with session.post(
                        f"{config['gateway_url']}/send",
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=30)
                    ) as response:
                        if response.status == 200:
                            logger.info(f"SMS alert sent to {recipient} for {alert.alert_id}")
                            record_notification_sent("sms", "success")
                        else:
                            logger.error(f"Failed to send SMS to {recipient}: {response.status}")
                            record_notification_sent("sms", "failed")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send SMS alert: {e}")
            record_notification_sent("sms", "failed")
            record_error("sms_alert_send", "medium")
            return False
    
    async def send_webhook_alert(self, alert: Alert, webhook_urls: List[str]) -> bool:
        """Send webhook alert."""
        try:
            payload = {
                "alert": alert.to_dict(),
                "system": "SATAC-IA",
                "environment": "production" if not settings.debug else "development"
            }
            
            async with aiohttp.ClientSession() as session:
                for url in webhook_urls:
                    try:
                        async with session.post(
                            url,
                            json=payload,
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as response:
                            if response.status in [200, 201, 202]:
                                logger.info(f"Webhook alert sent to {url} for {alert.alert_id}")
                                record_notification_sent("webhook", "success")
                            else:
                                logger.error(f"Webhook failed for {url}: {response.status}")
                                record_notification_sent("webhook", "failed")
                    except Exception as e:
                        logger.error(f"Webhook error for {url}: {e}")
                        record_notification_sent("webhook", "failed")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to send webhook alerts: {e}")
            record_error("webhook_alert_send", "medium")
            return False
    
    async def create_alert(self, 
                          title: str,
                          message: str,
                          component: str,
                          alert_type: str = "general",
                          severity: AlertSeverity = AlertSeverity.MEDIUM,
                          details: Dict[str, Any] = None) -> Alert:
        """Create and process a new alert."""
        
        alert = Alert(
            title=title,
            message=message,
            severity=severity,
            component=component,
            details=details
        )
        
        # Add to active alerts
        self.active_alerts[alert.alert_id] = alert
        self.alert_history.append(alert)
        
        # Keep only last 1000 alerts in history
        if len(self.alert_history) > 1000:
            self.alert_history = self.alert_history[-1000:]
        
        logger.info(f"Created alert {alert.alert_id}: {title}")
        
        # Send notifications if not rate limited
        if self._should_send_alert(component, alert_type):
            await self._send_alert_notifications(alert, component, alert_type)
            
            # Update rate limit
            rate_limit_key = f"{component}_{alert_type}"
            self.rate_limits[rate_limit_key] = datetime.utcnow()
        else:
            logger.info(f"Alert {alert.alert_id} rate limited, not sending notifications")
        
        return alert
    
    async def _send_alert_notifications(self, alert: Alert, component: str, alert_type: str):
        """Send alert notifications through configured channels."""
        rule = self.alert_rules.get(component, {}).get(alert_type, {})
        channels = rule.get("channels", [AlertChannel.EMAIL])
        
        # Send notifications concurrently
        tasks = []
        
        for channel in channels:
            config = self.notification_channels.get(channel, {})
            
            if not config.get("enabled", False):
                continue
            
            if channel == AlertChannel.EMAIL:
                recipients = config.get("recipients", [])
                if recipients:
                    tasks.append(self.send_email_alert(alert, recipients))
            
            elif channel == AlertChannel.SMS:
                recipients = config.get("recipients", [])
                if recipients:
                    tasks.append(self.send_sms_alert(alert, recipients))
            
            elif channel == AlertChannel.WEBHOOK:
                urls = config.get("urls", [])
                if urls:
                    tasks.append(self.send_webhook_alert(alert, urls))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str = "system") -> bool:
        """Acknowledge an alert."""
        if alert_id in self.active_alerts:
            self.active_alerts[alert_id].acknowledged = True
            logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")
            return True
        return False
    
    async def resolve_alert(self, alert_id: str, resolved_by: str = "system") -> bool:
        """Resolve an alert."""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.resolved = True
            alert.acknowledged = True
            
            # Remove from active alerts
            del self.active_alerts[alert_id]
            
            logger.info(f"Alert {alert_id} resolved by {resolved_by}")
            return True
        return False
    
    def get_active_alerts(self, severity: Optional[AlertSeverity] = None) -> List[Alert]:
        """Get active alerts, optionally filtered by severity."""
        alerts = list(self.active_alerts.values())
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        
        return sorted(alerts, key=lambda x: x.timestamp, reverse=True)
    
    def get_alert_history(self, limit: int = 100) -> List[Alert]:
        """Get alert history."""
        return sorted(self.alert_history[-limit:], key=lambda x: x.timestamp, reverse=True)
    
    async def health_check_alert_handler(self, health_status: Dict[str, Any]):
        """Handle alerts based on health check results."""
        components = health_status.get("components", {})
        
        for component_name, component_data in components.items():
            status = component_data.get("status")
            
            if status == "unhealthy":
                await self.create_alert(
                    title=f"{component_name.title()} Service Unhealthy",
                    message=component_data.get("message", "Service is not responding"),
                    component=component_name,
                    alert_type="unhealthy",
                    severity=AlertSeverity.CRITICAL,
                    details=component_data.get("details", {})
                )
            
            elif status == "degraded":
                await self.create_alert(
                    title=f"{component_name.title()} Service Degraded",
                    message=component_data.get("message", "Service performance is degraded"),
                    component=component_name,
                    alert_type="degraded",
                    severity=AlertSeverity.HIGH,
                    details=component_data.get("details", {})
                )
    
    async def fraud_detection_alert_handler(self, fraud_rate: float, threshold: float = 0.1):
        """Handle fraud detection rate alerts."""
        if fraud_rate > threshold:
            await self.create_alert(
                title="High Fraud Detection Rate",
                message=f"Fraud detection rate ({fraud_rate:.2%}) exceeds threshold ({threshold:.2%})",
                component="fraud_detection",
                alert_type="high_fraud_rate",
                severity=AlertSeverity.HIGH,
                details={"fraud_rate": fraud_rate, "threshold": threshold}
            )
    
    async def meter_communication_alert_handler(self, failed_meters: int, total_meters: int):
        """Handle meter communication failure alerts."""
        failure_rate = failed_meters / max(total_meters, 1)
        
        if failure_rate > 0.1:  # More than 10% failure rate
            await self.create_alert(
                title="High Meter Communication Failure Rate",
                message=f"{failed_meters} out of {total_meters} meters failed to communicate",
                component="meter_communication",
                alert_type="communication_failure",
                severity=AlertSeverity.MEDIUM,
                details={
                    "failed_meters": failed_meters,
                    "total_meters": total_meters,
                    "failure_rate": failure_rate
                }
            )


# Global alert manager instance
alert_manager = AlertManager()