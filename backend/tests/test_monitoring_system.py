"""
Tests for the comprehensive monitoring and alerting system.
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta

from app.core.health_checks import HealthChecker, ComponentHealth, HealthStatus
from app.core.alerting import AlertManager, Alert, AlertSeverity, AlertChannel
from app.core.monitoring import (
    collect_system_metrics,
    record_meter_data_processed,
    record_fraud_alert,
    record_notification_sent,
    update_system_health
)


class TestHealthChecker:
    """Test health checking functionality."""
    
    @pytest.fixture
    def health_checker(self):
        return HealthChecker()
    
    @pytest.mark.asyncio
    async def test_postgresql_health_check_success(self, health_checker):
        """Test successful PostgreSQL health check."""
        with patch('asyncpg.connect') as mock_connect:
            mock_conn = AsyncMock()
            mock_connect.return_value = mock_conn
            mock_conn.fetchrow.return_value = {'size': '10 MB'}
            mock_conn.fetchval.side_effect = [5, 0]  # connections, long queries
            
            health = await health_checker.check_postgresql()
            
            assert health.name == "postgresql"
            assert health.status == HealthStatus.HEALTHY
            assert health.details["active_connections"] == 5
            assert health.details["long_running_queries"] == 0
    
    @pytest.mark.asyncio
    async def test_postgresql_health_check_degraded(self, health_checker):
        """Test degraded PostgreSQL health check."""
        with patch('asyncpg.connect') as mock_connect:
            mock_conn = AsyncMock()
            mock_connect.return_value = mock_conn
            mock_conn.fetchrow.return_value = {'size': '10 MB'}
            mock_conn.fetchval.side_effect = [150, 10]  # high connections, long queries
            
            health = await health_checker.check_postgresql()
            
            assert health.name == "postgresql"
            assert health.status == HealthStatus.DEGRADED
            assert "performance degraded" in health.message.lower()
    
    @pytest.mark.asyncio
    async def test_postgresql_health_check_failure(self, health_checker):
        """Test failed PostgreSQL health check."""
        with patch('asyncpg.connect', side_effect=Exception("Connection failed")):
            health = await health_checker.check_postgresql()
            
            assert health.name == "postgresql"
            assert health.status == HealthStatus.UNHEALTHY
            assert "Connection failed" in health.message
    
    @pytest.mark.asyncio
    async def test_mongodb_health_check_success(self, health_checker):
        """Test successful MongoDB health check."""
        with patch('motor.motor_asyncio.AsyncIOMotorClient') as mock_client_class:
            mock_client = AsyncMock()
            mock_client_class.return_value = mock_client
            
            # Mock server status and db stats
            mock_client.admin.command.side_effect = [
                {"version": "6.0", "uptime": 3600, "connections": {"current": 10, "available": 100}},
                {"dataSize": 1024 * 1024 * 50}  # 50 MB
            ]
            
            health = await health_checker.check_mongodb()
            
            assert health.name == "mongodb"
            assert health.status == HealthStatus.HEALTHY
            assert health.details["version"] == "6.0"
            assert health.details["connections_current"] == 10
    
    @pytest.mark.asyncio
    async def test_redis_health_check_success(self, health_checker):
        """Test successful Redis health check."""
        with patch('aioredis.from_url') as mock_redis:
            mock_redis_instance = AsyncMock()
            mock_redis.return_value = mock_redis_instance
            
            # Mock Redis info and operations
            mock_redis_instance.info.return_value = {
                "redis_version": "7.0",
                "uptime_in_seconds": 3600,
                "connected_clients": 5,
                "used_memory": 1024 * 1024 * 10,  # 10 MB
                "keyspace_hits": 1000,
                "keyspace_misses": 100
            }
            mock_redis_instance.get.return_value = b"test_value"
            
            health = await health_checker.check_redis()
            
            assert health.name == "redis"
            assert health.status == HealthStatus.HEALTHY
            assert health.details["version"] == "7.0"
            assert health.details["connected_clients"] == 5
    
    @pytest.mark.asyncio
    async def test_system_resources_check(self, health_checker):
        """Test system resources health check."""
        with patch('psutil.cpu_percent', return_value=50.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_usage') as mock_disk, \
             patch('psutil.getloadavg', return_value=(1.0, 1.5, 2.0)):
            
            # Mock memory and disk usage
            mock_memory.return_value = Mock(
                percent=60.0,
                available=1024**3 * 4,  # 4 GB
                total=1024**3 * 8       # 8 GB
            )
            mock_disk.return_value = Mock(
                used=1024**3 * 50,      # 50 GB
                free=1024**3 * 50,      # 50 GB
                total=1024**3 * 100     # 100 GB
            )
            
            health = await health_checker.check_system_resources()
            
            assert health.name == "system_resources"
            assert health.status == HealthStatus.HEALTHY
            assert health.details["cpu_percent"] == 50.0
            assert health.details["memory_percent"] == 60.0
    
    @pytest.mark.asyncio
    async def test_full_health_check(self, health_checker):
        """Test comprehensive health check."""
        with patch.object(health_checker, 'check_postgresql') as mock_pg, \
             patch.object(health_checker, 'check_mongodb') as mock_mongo, \
             patch.object(health_checker, 'check_redis') as mock_redis, \
             patch.object(health_checker, 'check_system_resources') as mock_system, \
             patch.object(health_checker, 'check_external_services') as mock_external:
            
            # Mock all health checks to return healthy status
            mock_pg.return_value = ComponentHealth("postgresql", HealthStatus.HEALTHY, "OK")
            mock_mongo.return_value = ComponentHealth("mongodb", HealthStatus.HEALTHY, "OK")
            mock_redis.return_value = ComponentHealth("redis", HealthStatus.HEALTHY, "OK")
            mock_system.return_value = ComponentHealth("system_resources", HealthStatus.HEALTHY, "OK")
            mock_external.return_value = ComponentHealth("external_services", HealthStatus.HEALTHY, "OK")
            
            result = await health_checker.perform_full_health_check()
            
            assert result["overall_status"] == "healthy"
            assert result["summary"]["total_components"] == 5
            assert result["summary"]["healthy"] == 5
            assert result["summary"]["degraded"] == 0
            assert result["summary"]["unhealthy"] == 0


class TestAlertManager:
    """Test alerting functionality."""
    
    @pytest.fixture
    def alert_manager(self):
        return AlertManager()
    
    @pytest.mark.asyncio
    async def test_create_alert(self, alert_manager):
        """Test alert creation."""
        alert = await alert_manager.create_alert(
            title="Test Alert",
            message="This is a test alert",
            component="test",
            severity=AlertSeverity.HIGH,
            details={"test": True}
        )
        
        assert alert.title == "Test Alert"
        assert alert.severity == AlertSeverity.HIGH
        assert alert.component == "test"
        assert alert.alert_id in alert_manager.active_alerts
        assert len(alert_manager.alert_history) == 1
    
    @pytest.mark.asyncio
    async def test_acknowledge_alert(self, alert_manager):
        """Test alert acknowledgment."""
        alert = await alert_manager.create_alert(
            title="Test Alert",
            message="Test message",
            component="test"
        )
        
        success = await alert_manager.acknowledge_alert(alert.alert_id, "test_user")
        
        assert success is True
        assert alert.acknowledged is True
    
    @pytest.mark.asyncio
    async def test_resolve_alert(self, alert_manager):
        """Test alert resolution."""
        alert = await alert_manager.create_alert(
            title="Test Alert",
            message="Test message",
            component="test"
        )
        
        success = await alert_manager.resolve_alert(alert.alert_id, "test_user")
        
        assert success is True
        assert alert.resolved is True
        assert alert.acknowledged is True
        assert alert.alert_id not in alert_manager.active_alerts
    
    @pytest.mark.asyncio
    async def test_email_alert_sending(self, alert_manager):
        """Test email alert sending."""
        alert = Alert(
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.CRITICAL,
            component="test"
        )
        
        with patch('smtplib.SMTP') as mock_smtp:
            mock_server = Mock()
            mock_smtp.return_value = mock_server
            
            success = await alert_manager.send_email_alert(alert, ["test@example.com"])
            
            assert success is True
            mock_server.send_message.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_webhook_alert_sending(self, alert_manager):
        """Test webhook alert sending."""
        alert = Alert(
            title="Test Alert",
            message="Test message",
            severity=AlertSeverity.HIGH,
            component="test"
        )
        
        with patch('aiohttp.ClientSession') as mock_session:
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_session.return_value.__aenter__.return_value.post.return_value.__aenter__.return_value = mock_response
            
            success = await alert_manager.send_webhook_alert(alert, ["http://example.com/webhook"])
            
            assert success is True
    
    def test_get_active_alerts_by_severity(self, alert_manager):
        """Test filtering active alerts by severity."""
        # Create alerts with different severities
        asyncio.run(alert_manager.create_alert("Critical Alert", "Critical", "test", severity=AlertSeverity.CRITICAL))
        asyncio.run(alert_manager.create_alert("High Alert", "High", "test", severity=AlertSeverity.HIGH))
        asyncio.run(alert_manager.create_alert("Medium Alert", "Medium", "test", severity=AlertSeverity.MEDIUM))
        
        critical_alerts = alert_manager.get_active_alerts(AlertSeverity.CRITICAL)
        high_alerts = alert_manager.get_active_alerts(AlertSeverity.HIGH)
        
        assert len(critical_alerts) == 1
        assert len(high_alerts) == 1
        assert critical_alerts[0].severity == AlertSeverity.CRITICAL
        assert high_alerts[0].severity == AlertSeverity.HIGH
    
    @pytest.mark.asyncio
    async def test_health_check_alert_handler(self, alert_manager):
        """Test health check alert handling."""
        health_status = {
            "components": {
                "postgresql": {
                    "status": "unhealthy",
                    "message": "Database connection failed",
                    "details": {"error": "Connection timeout"}
                },
                "redis": {
                    "status": "degraded",
                    "message": "High memory usage",
                    "details": {"memory_usage": "90%"}
                }
            }
        }
        
        await alert_manager.health_check_alert_handler(health_status)
        
        active_alerts = alert_manager.get_active_alerts()
        assert len(active_alerts) == 2
        
        # Check critical alert for PostgreSQL
        pg_alert = next((a for a in active_alerts if a.component == "postgresql"), None)
        assert pg_alert is not None
        assert pg_alert.severity == AlertSeverity.CRITICAL
        
        # Check high alert for Redis
        redis_alert = next((a for a in active_alerts if a.component == "redis"), None)
        assert redis_alert is not None
        assert redis_alert.severity == AlertSeverity.HIGH
    
    @pytest.mark.asyncio
    async def test_fraud_detection_alert_handler(self, alert_manager):
        """Test fraud detection alert handling."""
        await alert_manager.fraud_detection_alert_handler(0.15, 0.1)  # 15% fraud rate, 10% threshold
        
        active_alerts = alert_manager.get_active_alerts()
        assert len(active_alerts) == 1
        
        fraud_alert = active_alerts[0]
        assert fraud_alert.component == "fraud_detection"
        assert fraud_alert.severity == AlertSeverity.HIGH
        assert "High Fraud Detection Rate" in fraud_alert.title


class TestMonitoringMetrics:
    """Test monitoring metrics collection."""
    
    def test_record_meter_data_processed(self):
        """Test meter data processing metrics."""
        record_meter_data_processed("success")
        record_meter_data_processed("failed")
        
        # Metrics should be recorded (actual verification would require Prometheus client inspection)
        assert True  # Placeholder - in real tests, you'd check metric values
    
    def test_record_fraud_alert(self):
        """Test fraud alert metrics."""
        record_fraud_alert("tampering", "high")
        record_fraud_alert("consumption_anomaly", "medium")
        
        assert True  # Placeholder
    
    def test_record_notification_sent(self):
        """Test notification metrics."""
        record_notification_sent("email", "success")
        record_notification_sent("sms", "failed")
        
        assert True  # Placeholder
    
    def test_update_system_health(self):
        """Test system health metrics."""
        update_system_health("postgresql", True)
        update_system_health("redis", False)
        
        assert True  # Placeholder
    
    @pytest.mark.asyncio
    async def test_collect_system_metrics(self):
        """Test system metrics collection."""
        with patch('psutil.cpu_percent', return_value=50.0), \
             patch('psutil.virtual_memory') as mock_memory, \
             patch('psutil.disk_partitions', return_value=[]), \
             patch('psutil.net_io_counters') as mock_net:
            
            mock_memory.return_value = Mock(
                used=1024**3 * 4,
                available=1024**3 * 4,
                total=1024**3 * 8,
                percent=50.0
            )
            mock_net.return_value = Mock(
                bytes_sent=1024 * 1024,
                bytes_recv=2 * 1024 * 1024
            )
            
            await collect_system_metrics()
            
            # Metrics should be collected successfully
            assert True  # Placeholder


@pytest.mark.asyncio
async def test_monitoring_integration():
    """Test integration between health checks and alerting."""
    health_checker = HealthChecker()
    alert_manager = AlertManager()
    
    # Mock unhealthy component
    with patch.object(health_checker, 'check_postgresql') as mock_pg:
        mock_pg.return_value = ComponentHealth(
            "postgresql", 
            HealthStatus.UNHEALTHY, 
            "Connection failed",
            {"error": "Timeout"}
        )
        
        # Perform health check
        health_status = await health_checker.perform_full_health_check()
        
        # Handle alerts based on health status
        await alert_manager.health_check_alert_handler(health_status)
        
        # Verify alert was created
        active_alerts = alert_manager.get_active_alerts()
        assert len(active_alerts) == 1
        assert active_alerts[0].component == "postgresql"
        assert active_alerts[0].severity == AlertSeverity.CRITICAL