"""
Monitoring and health check API endpoints.
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.core.health_checks import health_checker, HealthStatus
from app.core.alerting import alert_manager, AlertSeverity
from app.core.monitoring import (
    collect_system_metrics, 
    record_error,
    update_system_health
)
from app.api.v1.dependencies import get_current_user
from app.core.logging import get_logger

logger = get_logger("satac.monitoring_api")
router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/health")
async def get_health_status():
    """Get comprehensive system health status."""
    try:
        health_status = await health_checker.perform_full_health_check()
        return health_status
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        record_error("health_check_api", "high")
        raise HTTPException(status_code=500, detail="Health check failed")


@router.get("/health/{component}")
async def get_component_health(component: str):
    """Get health status for a specific component."""
    try:
        component_health = health_checker.get_component_health(component)
        
        if not component_health:
            raise HTTPException(status_code=404, detail=f"Component '{component}' not found")
        
        return component_health.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Component health check failed for {component}: {e}")
        record_error("component_health_check_api", "medium")
        raise HTTPException(status_code=500, detail="Component health check failed")


@router.post("/health/check")
async def trigger_health_check(background_tasks: BackgroundTasks):
    """Trigger an immediate health check."""
    try:
        background_tasks.add_task(health_checker.perform_full_health_check)
        return {"message": "Health check triggered", "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        logger.error(f"Failed to trigger health check: {e}")
        record_error("trigger_health_check_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to trigger health check")


@router.get("/metrics/system")
async def get_system_metrics():
    """Get current system metrics."""
    try:
        await collect_system_metrics()
        return {"message": "System metrics collected", "timestamp": datetime.utcnow().isoformat()}
    except Exception as e:
        logger.error(f"Failed to collect system metrics: {e}")
        record_error("system_metrics_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to collect system metrics")


@router.get("/alerts")
async def get_active_alerts(
    severity: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get active alerts, optionally filtered by severity."""
    try:
        severity_filter = None
        if severity:
            try:
                severity_filter = AlertSeverity(severity.lower())
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid severity: {severity}")
        
        alerts = alert_manager.get_active_alerts(severity_filter)
        return {
            "alerts": [alert.to_dict() for alert in alerts],
            "count": len(alerts),
            "timestamp": datetime.utcnow().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get active alerts: {e}")
        record_error("get_alerts_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to get alerts")


@router.get("/alerts/history")
async def get_alert_history(
    limit: int = 100,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get alert history."""
    try:
        if limit > 1000:
            limit = 1000
        
        alerts = alert_manager.get_alert_history(limit)
        return {
            "alerts": [alert.to_dict() for alert in alerts],
            "count": len(alerts),
            "limit": limit,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to get alert history: {e}")
        record_error("get_alert_history_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to get alert history")


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Acknowledge an alert."""
    try:
        success = await alert_manager.acknowledge_alert(alert_id, current_user.get("username", "unknown"))
        
        if not success:
            raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found")
        
        return {
            "message": f"Alert {alert_id} acknowledged",
            "acknowledged_by": current_user.get("username", "unknown"),
            "timestamp": datetime.utcnow().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to acknowledge alert {alert_id}: {e}")
        record_error("acknowledge_alert_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to acknowledge alert")


@router.post("/alerts/{alert_id}/resolve")
async def resolve_alert(
    alert_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Resolve an alert."""
    try:
        success = await alert_manager.resolve_alert(alert_id, current_user.get("username", "unknown"))
        
        if not success:
            raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found")
        
        return {
            "message": f"Alert {alert_id} resolved",
            "resolved_by": current_user.get("username", "unknown"),
            "timestamp": datetime.utcnow().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve alert {alert_id}: {e}")
        record_error("resolve_alert_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to resolve alert")


@router.post("/alerts/webhook/sms")
async def sms_webhook_handler(alert_data: Dict[str, Any]):
    """Handle SMS webhook from Alertmanager."""
    try:
        # This endpoint receives alerts from Alertmanager for SMS notifications
        alerts = alert_data.get("alerts", [])
        
        for alert in alerts:
            if alert.get("status") == "firing":
                # Send SMS for critical alerts
                labels = alert.get("labels", {})
                annotations = alert.get("annotations", {})
                
                if labels.get("severity") == "critical":
                    await alert_manager.create_alert(
                        title=annotations.get("summary", "Critical Alert"),
                        message=annotations.get("description", "Critical system alert"),
                        component=labels.get("component", "unknown"),
                        alert_type="webhook_critical",
                        severity=AlertSeverity.CRITICAL,
                        details={"source": "alertmanager", "alert_data": alert}
                    )
        
        return {"message": "SMS webhook processed", "alerts_processed": len(alerts)}
    except Exception as e:
        logger.error(f"SMS webhook processing failed: {e}")
        record_error("sms_webhook_api", "medium")
        raise HTTPException(status_code=500, detail="SMS webhook processing failed")


@router.post("/alerts/test")
async def create_test_alert(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Create a test alert for testing the alerting system."""
    try:
        alert = await alert_manager.create_alert(
            title="Test Alert",
            message="This is a test alert to verify the alerting system is working",
            component="test",
            alert_type="test",
            severity=AlertSeverity.INFO,
            details={
                "created_by": current_user.get("username", "unknown"),
                "test": True
            }
        )
        
        return {
            "message": "Test alert created",
            "alert_id": alert.alert_id,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Failed to create test alert: {e}")
        record_error("create_test_alert_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to create test alert")


@router.get("/status")
async def get_monitoring_status():
    """Get overall monitoring system status."""
    try:
        # Get health checker status
        all_health = health_checker.get_all_component_health()
        
        # Get alert manager status
        active_alerts = alert_manager.get_active_alerts()
        critical_alerts = [a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]
        
        # Calculate uptime and other metrics
        status = {
            "monitoring_system": "operational",
            "health_checks": {
                "total_components": len(all_health),
                "healthy_components": sum(1 for h in all_health.values() if h.status == HealthStatus.HEALTHY),
                "last_check": max([h.last_check for h in all_health.values()]).isoformat() if all_health else None
            },
            "alerts": {
                "active_alerts": len(active_alerts),
                "critical_alerts": len(critical_alerts),
                "alert_history_size": len(alert_manager.alert_history)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return status
    except Exception as e:
        logger.error(f"Failed to get monitoring status: {e}")
        record_error("monitoring_status_api", "medium")
        raise HTTPException(status_code=500, detail="Failed to get monitoring status")