#!/usr/bin/env python3
"""
Demonstration script for the SATAC-IA monitoring and alerting system.
This script shows the key features of the monitoring implementation.
"""

import asyncio
import sys
import os
from datetime import datetime

# Add the backend app to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.core.health_checks import HealthChecker, HealthStatus
from app.core.alerting import AlertManager, AlertSeverity
from app.core.monitoring import (
    record_meter_data_processed,
    record_fraud_alert,
    record_notification_sent,
    update_system_health,
    collect_system_metrics
)


async def demonstrate_health_checks():
    """Demonstrate health checking functionality."""
    print("=" * 60)
    print("SATAC-IA MONITORING SYSTEM DEMONSTRATION")
    print("=" * 60)
    print()
    
    print("1. HEALTH CHECKING SYSTEM")
    print("-" * 30)
    
    health_checker = HealthChecker()
    
    # Note: These will fail in demo mode without actual database connections
    # but will show the structure and error handling
    
    print("Testing PostgreSQL health check...")
    try:
        pg_health = await health_checker.check_postgresql()
        print(f"  Status: {pg_health.status.value}")
        print(f"  Message: {pg_health.message}")
        print(f"  Response Time: {pg_health.response_time:.3f}s")
    except Exception as e:
        print(f"  Expected failure (no database): {e}")
    
    print("\nTesting system resources health check...")
    try:
        system_health = await health_checker.check_system_resources()
        print(f"  Status: {system_health.status.value}")
        print(f"  Message: {system_health.message}")
        print(f"  CPU Usage: {system_health.details.get('cpu_percent', 'N/A')}%")
        print(f"  Memory Usage: {system_health.details.get('memory_percent', 'N/A')}%")
        print(f"  Response Time: {system_health.response_time:.3f}s")
    except Exception as e:
        print(f"  Error: {e}")
    
    print()


async def demonstrate_alerting():
    """Demonstrate alerting functionality."""
    print("2. ALERTING SYSTEM")
    print("-" * 30)
    
    alert_manager = AlertManager()
    
    # Create test alerts
    print("Creating test alerts...")
    
    # Critical alert
    critical_alert = await alert_manager.create_alert(
        title="Database Connection Failed",
        message="PostgreSQL database is not responding",
        component="postgresql",
        alert_type="unhealthy",
        severity=AlertSeverity.CRITICAL,
        details={"error": "Connection timeout", "attempts": 3}
    )
    print(f"  Created CRITICAL alert: {critical_alert.alert_id}")
    
    # High severity alert
    high_alert = await alert_manager.create_alert(
        title="High CPU Usage",
        message="CPU usage is above 85% for 5 minutes",
        component="system_resources",
        alert_type="degraded",
        severity=AlertSeverity.HIGH,
        details={"cpu_percent": 87.5, "duration_minutes": 5}
    )
    print(f"  Created HIGH alert: {high_alert.alert_id}")
    
    # Medium severity alert
    medium_alert = await alert_manager.create_alert(
        title="High Fraud Detection Rate",
        message="Fraud detection rate is above normal threshold",
        component="fraud_detection",
        alert_type="high_fraud_rate",
        severity=AlertSeverity.MEDIUM,
        details={"fraud_rate": 0.12, "threshold": 0.10}
    )
    print(f"  Created MEDIUM alert: {medium_alert.alert_id}")
    
    # Show active alerts
    active_alerts = alert_manager.get_active_alerts()
    print(f"\nActive alerts: {len(active_alerts)}")
    for alert in active_alerts:
        print(f"  - {alert.severity.value.upper()}: {alert.title}")
    
    # Demonstrate alert acknowledgment
    print(f"\nAcknowledging alert: {critical_alert.alert_id}")
    await alert_manager.acknowledge_alert(critical_alert.alert_id, "demo_user")
    print("  Alert acknowledged")
    
    # Demonstrate alert resolution
    print(f"\nResolving alert: {high_alert.alert_id}")
    await alert_manager.resolve_alert(high_alert.alert_id, "demo_user")
    print("  Alert resolved")
    
    # Show updated active alerts
    active_alerts = alert_manager.get_active_alerts()
    print(f"\nActive alerts after resolution: {len(active_alerts)}")
    for alert in active_alerts:
        print(f"  - {alert.severity.value.upper()}: {alert.title}")
    
    print()


def demonstrate_metrics():
    """Demonstrate metrics collection."""
    print("3. METRICS COLLECTION")
    print("-" * 30)
    
    print("Recording business metrics...")
    
    # Meter data processing metrics
    record_meter_data_processed("success")
    record_meter_data_processed("success")
    record_meter_data_processed("failed")
    print("  Recorded meter data processing metrics")
    
    # Fraud detection metrics
    record_fraud_alert("tampering", "high")
    record_fraud_alert("consumption_anomaly", "medium")
    print("  Recorded fraud detection metrics")
    
    # Notification metrics
    record_notification_sent("email", "success")
    record_notification_sent("sms", "success")
    record_notification_sent("email", "failed")
    print("  Recorded notification delivery metrics")
    
    # System health metrics
    update_system_health("postgresql", True)
    update_system_health("mongodb", True)
    update_system_health("redis", False)
    print("  Updated system health metrics")
    
    print()


async def demonstrate_integration():
    """Demonstrate integration between health checks and alerting."""
    print("4. HEALTH CHECK & ALERTING INTEGRATION")
    print("-" * 30)
    
    health_checker = HealthChecker()
    alert_manager = AlertManager()
    
    # Simulate health check results
    simulated_health_status = {
        "overall_status": "degraded",
        "components": {
            "postgresql": {
                "status": "unhealthy",
                "message": "Database connection failed",
                "details": {"error": "Connection timeout", "attempts": 3}
            },
            "redis": {
                "status": "degraded",
                "message": "High memory usage",
                "details": {"memory_usage_percent": 92}
            },
            "mongodb": {
                "status": "healthy",
                "message": "MongoDB operational",
                "details": {"connections": 15}
            }
        }
    }
    
    print("Processing simulated health check results...")
    await alert_manager.health_check_alert_handler(simulated_health_status)
    
    # Show generated alerts
    active_alerts = alert_manager.get_active_alerts()
    print(f"Generated {len(active_alerts)} alerts from health check:")
    for alert in active_alerts:
        print(f"  - {alert.severity.value.upper()}: {alert.title} ({alert.component})")
    
    print()


def show_configuration_summary():
    """Show monitoring configuration summary."""
    print("5. MONITORING CONFIGURATION SUMMARY")
    print("-" * 30)
    
    print("Prometheus Metrics:")
    print("  - HTTP request metrics (count, duration, size)")
    print("  - System resource metrics (CPU, memory, disk)")
    print("  - Database connection metrics")
    print("  - Business logic metrics (fraud alerts, meter data)")
    print("  - Application error metrics")
    print("  - Queue size and processing metrics")
    
    print("\nHealth Checks:")
    print("  - PostgreSQL database connectivity and performance")
    print("  - MongoDB connectivity and resource usage")
    print("  - Redis connectivity and memory usage")
    print("  - System resources (CPU, memory, disk)")
    print("  - External service connectivity")
    
    print("\nAlert Channels:")
    print("  - Email notifications (SMTP)")
    print("  - SMS notifications (via gateway)")
    print("  - Webhook notifications (Slack, etc.)")
    print("  - Prometheus Alertmanager integration")
    
    print("\nAlert Rules:")
    print("  - System resource thresholds")
    print("  - Database health and performance")
    print("  - Application error rates")
    print("  - Business metric anomalies")
    print("  - Service availability")
    
    print("\nDashboards:")
    print("  - Grafana system overview dashboard")
    print("  - Real-time metrics visualization")
    print("  - Alert management interface")
    print("  - Historical trend analysis")
    
    print()


async def main():
    """Main demonstration function."""
    print(f"Starting SATAC-IA Monitoring System Demo at {datetime.now()}")
    print()
    
    try:
        await demonstrate_health_checks()
        await demonstrate_alerting()
        demonstrate_metrics()
        await demonstrate_integration()
        show_configuration_summary()
        
        print("=" * 60)
        print("DEMONSTRATION COMPLETED SUCCESSFULLY")
        print("=" * 60)
        print()
        print("Key Features Implemented:")
        print("✓ Comprehensive health checking for all system components")
        print("✓ Multi-channel alerting system with rate limiting")
        print("✓ Prometheus metrics collection and monitoring")
        print("✓ Grafana dashboard configuration")
        print("✓ Alertmanager integration for operational alerts")
        print("✓ API endpoints for monitoring and alert management")
        print("✓ Integration with existing SATAC-IA system")
        print()
        print("Next Steps:")
        print("1. Configure email/SMS credentials in alerting.py")
        print("2. Deploy monitoring stack with docker-compose")
        print("3. Import Grafana dashboard configuration")
        print("4. Test alert delivery channels")
        print("5. Set up production monitoring schedules")
        
    except Exception as e:
        print(f"Demo error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())