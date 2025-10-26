"""
Unit tests for alert and notification models.
Tests alert models, fraud evidence, notification tracking, and CRUD operations.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.db.postgres import Base
from app.models.alert import (
    Alert, FraudEvidence, AlertNotification, NotificationTemplate, AlertRule,
    AlertCreate, FraudEvidenceCreate, NotificationCreate, AlertUpdate,
    AlertType, AlertSeverity, AlertStatus, FraudType, NotificationChannel, NotificationStatus
)
from app.models.meter import Meter, MeterStatus as MeterStatusEnum
from app.models.customer import Customer, CustomerType
from app.crud.alert import AlertCRUD, FraudEvidenceCRUD, AlertNotificationCRUD


# Test database configuration
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_alert.db"


@pytest_asyncio.fixture
async def async_session():
    """Create async database session for testing."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    AsyncSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with AsyncSessionLocal() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest_asyncio.fixture
async def sample_meter(async_session: AsyncSession):
    """Create a sample meter for testing."""
    meter = Meter(
        meter_id="MTR-ALERT-001",
        serial_number="SN-ALERT-123",
        manufacturer="AlertCorp",
        model="AC-100",
        firmware_version="1.0.0",
        installation_date=datetime.utcnow(),
        status=MeterStatusEnum.ACTIVE
    )
    async_session.add(meter)
    await async_session.commit()
    await async_session.refresh(meter)
    return meter


@pytest_asyncio.fixture
async def sample_customer(async_session: AsyncSession):
    """Create a sample customer for testing."""
    customer = Customer(
        customer_id="CUST-ALERT-001",
        account_number="ACC-ALERT-123",
        first_name="Alert",
        last_name="Customer",
        address_line1="Alert Street",
        city="Alert City",
        region="Alert Region",
        customer_type=CustomerType.RESIDENTIAL
    )
    async_session.add(customer)
    await async_session.commit()
    await async_session.refresh(customer)
    return customer


class TestAlertModel:
    """Test Alert SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_alert(self, async_session: AsyncSession, sample_meter: Meter, sample_customer: Customer):
        """Test creating an alert record."""
        alert = Alert(
            alert_id="ALT-20241026-TEST001",
            alert_type=AlertType.FRAUD_DETECTION,
            severity=AlertSeverity.HIGH,
            status=AlertStatus.OPEN,
            meter_id=sample_meter.meter_id,
            customer_id=sample_customer.customer_id,
            source_system="SATAC-IA",
            title="Suspected Energy Theft",
            description="Unusual consumption pattern detected indicating possible energy theft",
            details={
                "pattern_type": "consumption_drop",
                "confidence": 0.85,
                "duration_hours": 72
            },
            confidence_score=0.85,
            model_version="fraud_v1.2",
            detection_algorithm="isolation_forest",
            evidence_data={
                "baseline_consumption": 25.5,
                "current_consumption": 5.2,
                "deviation_percentage": 79.6
            },
            context_data={
                "weather_conditions": "normal",
                "holiday_period": False,
                "maintenance_scheduled": False
            },
            latitude=sample_meter.latitude,
            longitude=sample_meter.longitude,
            location_description="Residential area, Zone A",
            detected_at=datetime.utcnow(),
            first_occurrence=datetime.utcnow() - timedelta(hours=72),
            last_occurrence=datetime.utcnow(),
            occurrence_count=3,
            priority_score=0.8
        )
        
        async_session.add(alert)
        await async_session.commit()
        await async_session.refresh(alert)
        
        assert alert.alert_id == "ALT-20241026-TEST001"
        assert alert.alert_type == AlertType.FRAUD_DETECTION
        assert alert.severity == AlertSeverity.HIGH
        assert alert.status == AlertStatus.OPEN
        assert alert.confidence_score == 0.85
        assert alert.occurrence_count == 3
        assert "pattern_type" in alert.details
        assert "baseline_consumption" in alert.evidence_data
        assert alert.created_at is not None
    
    @pytest.mark.asyncio
    async def test_alert_relationships(self, async_session: AsyncSession, sample_meter: Meter):
        """Test alert relationships with meter and notifications."""
        # Create alert
        alert = Alert(
            alert_id="ALT-REL-001",
            alert_type=AlertType.TAMPER_DETECTION,
            severity=AlertSeverity.CRITICAL,
            meter_id=sample_meter.meter_id,
            title="Tamper Detected",
            description="Magnetic interference detected",
            detected_at=datetime.utcnow()
        )
        async_session.add(alert)
        
        # Create notification
        notification = AlertNotification(
            notification_id="NOT-REL-001",
            alert_id="ALT-REL-001",
            recipient_type="operator",
            recipient_id="OP-001",
            recipient_contact="operator@edg.gn",
            channel=NotificationChannel.EMAIL,
            message_body="Tamper detected on meter",
            scheduled_at=datetime.utcnow()
        )
        async_session.add(notification)
        
        await async_session.commit()
        
        # Test relationships
        await async_session.refresh(alert)
        assert alert.meter is not None
        assert alert.meter.meter_id == sample_meter.meter_id
        assert len(alert.notifications) == 1
        assert alert.notifications[0].channel == NotificationChannel.EMAIL


class TestFraudEvidenceModel:
    """Test FraudEvidence SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_fraud_evidence(self, async_session: AsyncSession, sample_meter: Meter):
        """Test creating fraud evidence record."""
        # Create alert first
        alert = Alert(
            alert_id="ALT-FRAUD-001",
            alert_type=AlertType.FRAUD_DETECTION,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Fraud Alert",
            description="Fraud detected",
            detected_at=datetime.utcnow()
        )
        async_session.add(alert)
        await async_session.commit()
        
        # Create fraud evidence
        evidence = FraudEvidence(
            alert_id="ALT-FRAUD-001",
            meter_id=sample_meter.meter_id,
            fraud_type=FraudType.METER_BYPASS,
            fraud_confidence=0.92,
            evidence_type="consumption_analysis",
            evidence_description="Significant drop in consumption without corresponding load reduction",
            evidence_data={
                "consumption_before": [25.5, 26.2, 24.8, 25.9],
                "consumption_after": [2.1, 1.8, 2.3, 1.9],
                "load_profile": "unchanged",
                "weather_normalized": True
            },
            baseline_data={
                "avg_daily_consumption": 25.1,
                "consumption_pattern": "residential_normal",
                "seasonal_factor": 1.0
            },
            anomaly_data={
                "anomaly_score": 0.95,
                "anomaly_duration": 168,  # hours
                "anomaly_magnitude": 0.92
            },
            statistical_analysis={
                "z_score": -8.5,
                "p_value": 0.001,
                "confidence_interval": [0.88, 0.96]
            },
            pattern_type="sudden_drop",
            pattern_duration=168,  # 7 days in hours
            pattern_frequency=1.0,  # continuous
            estimated_loss_kwh=350.0,
            estimated_loss_amount=87500.0,  # GNF
            impact_period_start=datetime.utcnow() - timedelta(days=7),
            impact_period_end=datetime.utcnow(),
            detection_method="isolation_forest_v2",
            model_version="fraud_detection_v1.3"
        )
        
        async_session.add(evidence)
        await async_session.commit()
        await async_session.refresh(evidence)
        
        assert evidence.alert_id == "ALT-FRAUD-001"
        assert evidence.fraud_type == FraudType.METER_BYPASS
        assert evidence.fraud_confidence == 0.92
        assert evidence.estimated_loss_kwh == 350.0
        assert evidence.pattern_type == "sudden_drop"
        assert "consumption_before" in evidence.evidence_data
        assert "z_score" in evidence.statistical_analysis
        assert evidence.is_verified is False
        assert evidence.detection_timestamp is not None
    
    @pytest.mark.asyncio
    async def test_verify_fraud_evidence(self, async_session: AsyncSession, sample_meter: Meter):
        """Test verifying fraud evidence."""
        # Create alert and evidence
        alert = Alert(
            alert_id="ALT-VERIFY-001",
            alert_type=AlertType.FRAUD_DETECTION,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Fraud Alert",
            description="Fraud detected",
            detected_at=datetime.utcnow()
        )
        async_session.add(alert)
        
        evidence = FraudEvidence(
            alert_id="ALT-VERIFY-001",
            meter_id=sample_meter.meter_id,
            fraud_type=FraudType.ENERGY_THEFT,
            fraud_confidence=0.88,
            evidence_type="field_inspection",
            evidence_description="Physical evidence of tampering",
            evidence_data={"inspection_photos": ["photo1.jpg", "photo2.jpg"]},
            detection_method="field_inspection"
        )
        async_session.add(evidence)
        await async_session.commit()
        await async_session.refresh(evidence)
        
        # Verify evidence
        evidence.is_verified = True
        evidence.verified_by = "Inspector John Doe"
        evidence.verified_at = datetime.utcnow()
        evidence.verification_notes = "Physical tampering confirmed during field inspection"
        
        await async_session.commit()
        await async_session.refresh(evidence)
        
        assert evidence.is_verified is True
        assert evidence.verified_by == "Inspector John Doe"
        assert evidence.verification_notes is not None
        assert evidence.verified_at is not None


class TestAlertNotificationModel:
    """Test AlertNotification SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_notification(self, async_session: AsyncSession, sample_meter: Meter):
        """Test creating alert notification."""
        # Create alert first
        alert = Alert(
            alert_id="ALT-NOT-001",
            alert_type=AlertType.HIGH_CONSUMPTION,
            severity=AlertSeverity.MEDIUM,
            meter_id=sample_meter.meter_id,
            title="High Consumption Alert",
            description="Consumption above threshold",
            detected_at=datetime.utcnow()
        )
        async_session.add(alert)
        await async_session.commit()
        
        # Create notification
        notification = AlertNotification(
            notification_id="NOT-TEST-001",
            alert_id="ALT-NOT-001",
            recipient_type="customer",
            recipient_id="CUST-001",
            recipient_contact="224123456789",
            channel=NotificationChannel.SMS,
            status=NotificationStatus.PENDING,
            subject=None,  # SMS doesn't have subject
            message_body="Votre consommation d'électricité est élevée aujourd'hui. Vérifiez vos appareils.",
            message_template="high_consumption_sms_fr",
            language="fr",
            scheduled_at=datetime.utcnow(),
            delivery_attempts=0,
            max_attempts=3
        )
        
        async_session.add(notification)
        await async_session.commit()
        await async_session.refresh(notification)
        
        assert notification.notification_id == "NOT-TEST-001"
        assert notification.alert_id == "ALT-NOT-001"
        assert notification.channel == NotificationChannel.SMS
        assert notification.status == NotificationStatus.PENDING
        assert notification.language == "fr"
        assert notification.delivery_attempts == 0
        assert notification.created_at is not None
    
    @pytest.mark.asyncio
    async def test_notification_delivery_tracking(self, async_session: AsyncSession, sample_meter: Meter):
        """Test notification delivery status tracking."""
        # Create alert and notification
        alert = Alert(
            alert_id="ALT-TRACK-001",
            alert_type=AlertType.OUTAGE_DETECTION,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Power Outage",
            description="Power outage detected",
            detected_at=datetime.utcnow()
        )
        async_session.add(alert)
        
        notification = AlertNotification(
            notification_id="NOT-TRACK-001",
            alert_id="ALT-TRACK-001",
            recipient_type="customer",
            recipient_id="CUST-001",
            recipient_contact="customer@example.com",
            channel=NotificationChannel.EMAIL,
            message_body="Power outage notification",
            scheduled_at=datetime.utcnow()
        )
        async_session.add(notification)
        await async_session.commit()
        
        # Simulate delivery progression
        notification.status = NotificationStatus.SENT
        notification.sent_at = datetime.utcnow()
        notification.external_message_id = "ext-msg-123"
        await async_session.commit()
        
        notification.status = NotificationStatus.DELIVERED
        notification.delivered_at = datetime.utcnow()
        await async_session.commit()
        
        notification.status = NotificationStatus.READ
        notification.read_at = datetime.utcnow()
        await async_session.commit()
        
        await async_session.refresh(notification)
        
        assert notification.status == NotificationStatus.READ
        assert notification.sent_at is not None
        assert notification.delivered_at is not None
        assert notification.read_at is not None
        assert notification.external_message_id == "ext-msg-123"


class TestNotificationTemplateModel:
    """Test NotificationTemplate SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_notification_template(self, async_session: AsyncSession):
        """Test creating notification template."""
        template = NotificationTemplate(
            template_name="fraud_alert_sms_fr",
            alert_type=AlertType.FRAUD_DETECTION,
            channel=NotificationChannel.SMS,
            language="fr",
            subject_template=None,  # SMS doesn't have subject
            body_template="ALERTE: Fraude détectée sur votre compteur {meter_id}. Consommation anormale: {anomaly_description}. Contactez EDG: 622-000-000",
            is_active=True,
            priority=1,
            supports_personalization=True,
            required_variables=["meter_id", "anomaly_description"],
            created_by="system_admin"
        )
        
        async_session.add(template)
        await async_session.commit()
        await async_session.refresh(template)
        
        assert template.template_name == "fraud_alert_sms_fr"
        assert template.alert_type == AlertType.FRAUD_DETECTION
        assert template.channel == NotificationChannel.SMS
        assert template.language == "fr"
        assert template.is_active is True
        assert "meter_id" in template.required_variables
        assert template.created_at is not None


class TestAlertRuleModel:
    """Test AlertRule SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_alert_rule(self, async_session: AsyncSession):
        """Test creating alert rule."""
        rule = AlertRule(
            rule_name="high_consumption_residential",
            alert_type=AlertType.HIGH_CONSUMPTION,
            conditions={
                "customer_type": "residential",
                "consumption_threshold": 50.0,
                "threshold_type": "daily_kwh",
                "comparison": "greater_than"
            },
            threshold_values={
                "warning_threshold": 40.0,
                "critical_threshold": 60.0,
                "baseline_period_days": 30
            },
            is_active=True,
            severity=AlertSeverity.MEDIUM,
            auto_acknowledge=False,
            auto_resolve_after=1440,  # 24 hours
            notify_immediately=True,
            notification_channels=["sms", "email"],
            escalation_rules={
                "escalate_after_minutes": 60,
                "escalation_levels": [
                    {"level": 1, "notify": ["customer_service"]},
                    {"level": 2, "notify": ["supervisor", "technical_team"]}
                ]
            },
            suppress_duplicates=True,
            suppression_window=60,  # 1 hour
            max_alerts_per_hour=3,
            auto_assign=True,
            assignment_rules={
                "assign_to_zone_operator": True,
                "fallback_to_general_queue": True
            },
            created_by="rule_admin"
        )
        
        async_session.add(rule)
        await async_session.commit()
        await async_session.refresh(rule)
        
        assert rule.rule_name == "high_consumption_residential"
        assert rule.alert_type == AlertType.HIGH_CONSUMPTION
        assert rule.is_active is True
        assert rule.severity == AlertSeverity.MEDIUM
        assert "consumption_threshold" in rule.conditions
        assert "warning_threshold" in rule.threshold_values
        assert len(rule.notification_channels) == 2
        assert rule.created_at is not None


class TestAlertCRUD:
    """Test AlertCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_alert(self, async_session: AsyncSession, sample_meter: Meter, sample_customer: Customer):
        """Test creating alert with CRUD operations."""
        alert_data = AlertCreate(
            alert_type=AlertType.POWER_QUALITY,
            severity=AlertSeverity.MEDIUM,
            meter_id=sample_meter.meter_id,
            customer_id=sample_customer.customer_id,
            title="Voltage Fluctuation Detected",
            description="Voltage levels outside normal range detected",
            details={
                "voltage_l1": 195.5,
                "voltage_l2": 198.2,
                "voltage_l3": 192.8,
                "normal_range": "220V ±10%"
            },
            confidence_score=0.78,
            detection_algorithm="voltage_monitor",
            evidence_data={
                "measurement_count": 15,
                "duration_minutes": 45,
                "severity_score": 0.6
            },
            detected_at=datetime.utcnow()
        )
        
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        assert alert.alert_type == AlertType.POWER_QUALITY
        assert alert.severity == AlertSeverity.MEDIUM
        assert alert.meter_id == sample_meter.meter_id
        assert alert.status == AlertStatus.OPEN
        assert alert.occurrence_count == 1
        assert alert.priority_score > 0.0
        assert "ALT-" in alert.alert_id
    
    @pytest.mark.asyncio
    async def test_duplicate_alert_suppression(self, async_session: AsyncSession, sample_meter: Meter):
        """Test duplicate alert suppression."""
        alert_data = AlertCreate(
            alert_type=AlertType.COMMUNICATION_FAILURE,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Communication Lost",
            description="Meter not responding",
            detected_at=datetime.utcnow()
        )
        
        # Create first alert
        first_alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        # Create duplicate alert (same type, same meter, within suppression window)
        alert_data.detected_at = datetime.utcnow() + timedelta(minutes=30)
        second_alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        # Should return the same alert with updated occurrence count
        assert first_alert.alert_id == second_alert.alert_id
        assert second_alert.occurrence_count == 2
        assert second_alert.last_occurrence > second_alert.first_occurrence
    
    @pytest.mark.asyncio
    async def test_update_alert_status(self, async_session: AsyncSession, sample_meter: Meter):
        """Test updating alert status."""
        # Create alert
        alert_data = AlertCreate(
            alert_type=AlertType.EQUIPMENT_FAILURE,
            severity=AlertSeverity.CRITICAL,
            meter_id=sample_meter.meter_id,
            title="Equipment Failure",
            description="Critical equipment failure detected",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        # Update alert status
        update_data = AlertUpdate(
            status=AlertStatus.ACKNOWLEDGED,
            assigned_to="technician_001",
            resolution_notes="Assigned to field technician for investigation"
        )
        
        updated_alert = await AlertCRUD.update_alert(
            async_session, alert.alert_id, update_data, "operator_001"
        )
        
        assert updated_alert.status == AlertStatus.ACKNOWLEDGED
        assert updated_alert.assigned_to == "technician_001"
        assert updated_alert.acknowledged_by == "operator_001"
        assert updated_alert.acknowledged_at is not None
        assert updated_alert.assigned_at is not None
    
    @pytest.mark.asyncio
    async def test_get_high_priority_alerts(self, async_session: AsyncSession, sample_meter: Meter):
        """Test getting high priority alerts."""
        # Create alerts with different priorities
        alert_types_severities = [
            (AlertType.FRAUD_DETECTION, AlertSeverity.CRITICAL),
            (AlertType.HIGH_CONSUMPTION, AlertSeverity.LOW),
            (AlertType.TAMPER_DETECTION, AlertSeverity.HIGH),
            (AlertType.POWER_QUALITY, AlertSeverity.MEDIUM)
        ]
        
        for alert_type, severity in alert_types_severities:
            alert_data = AlertCreate(
                alert_type=alert_type,
                severity=severity,
                meter_id=sample_meter.meter_id,
                title=f"{alert_type.value} Alert",
                description=f"{alert_type.value} detected",
                detected_at=datetime.utcnow()
            )
            await AlertCRUD.create_alert(async_session, alert_data)
        
        # Get high priority alerts
        high_priority = await AlertCRUD.get_high_priority_alerts(
            async_session, priority_threshold=0.7
        )
        
        # Should include critical and high severity alerts
        assert len(high_priority) >= 2
        assert all(alert.priority_score >= 0.7 for alert in high_priority)
        assert all(alert.status == AlertStatus.OPEN for alert in high_priority)


class TestFraudEvidenceCRUD:
    """Test FraudEvidenceCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_fraud_evidence(self, async_session: AsyncSession, sample_meter: Meter):
        """Test creating fraud evidence with CRUD operations."""
        # Create alert first
        alert_data = AlertCreate(
            alert_type=AlertType.FRAUD_DETECTION,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Fraud Detected",
            description="Suspicious consumption pattern",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        # Create fraud evidence
        evidence_data = FraudEvidenceCreate(
            alert_id=alert.alert_id,
            meter_id=sample_meter.meter_id,
            fraud_type=FraudType.CURRENT_TRANSFORMER_BYPASS,
            fraud_confidence=0.89,
            evidence_type="current_analysis",
            evidence_description="Current readings inconsistent with power consumption",
            evidence_data={
                "current_readings": [0.5, 0.6, 0.4, 0.7],
                "power_readings": [12.5, 13.2, 11.8, 14.1],
                "expected_current": [54.3, 57.4, 51.3, 61.3]
            },
            detection_method="current_power_correlation_analysis",
            estimated_loss_kwh=450.0,
            estimated_loss_amount=112500.0
        )
        
        evidence = await FraudEvidenceCRUD.create_fraud_evidence(
            async_session, evidence_data
        )
        
        assert evidence.alert_id == alert.alert_id
        assert evidence.fraud_type == FraudType.CURRENT_TRANSFORMER_BYPASS
        assert evidence.fraud_confidence == 0.89
        assert evidence.estimated_loss_kwh == 450.0
        assert "current_readings" in evidence.evidence_data
        assert evidence.is_verified is False
    
    @pytest.mark.asyncio
    async def test_verify_evidence(self, async_session: AsyncSession, sample_meter: Meter):
        """Test verifying fraud evidence."""
        # Create alert and evidence
        alert_data = AlertCreate(
            alert_type=AlertType.FRAUD_DETECTION,
            severity=AlertSeverity.HIGH,
            meter_id=sample_meter.meter_id,
            title="Fraud Detected",
            description="Fraud detected",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        evidence_data = FraudEvidenceCreate(
            alert_id=alert.alert_id,
            meter_id=sample_meter.meter_id,
            fraud_type=FraudType.UNAUTHORIZED_CONNECTION,
            fraud_confidence=0.95,
            evidence_type="field_inspection",
            evidence_description="Unauthorized connection found",
            evidence_data={"photos": ["evidence1.jpg"]},
            detection_method="field_inspection"
        )
        evidence = await FraudEvidenceCRUD.create_fraud_evidence(
            async_session, evidence_data
        )
        
        # Verify evidence
        verified_evidence = await FraudEvidenceCRUD.verify_evidence(
            async_session, evidence.id, "inspector_001", "Physical evidence confirmed"
        )
        
        assert verified_evidence.is_verified is True
        assert verified_evidence.verified_by == "inspector_001"
        assert verified_evidence.verification_notes == "Physical evidence confirmed"
        assert verified_evidence.verified_at is not None


class TestAlertNotificationCRUD:
    """Test AlertNotificationCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_notification(self, async_session: AsyncSession, sample_meter: Meter):
        """Test creating notification with CRUD operations."""
        # Create alert first
        alert_data = AlertCreate(
            alert_type=AlertType.BILLING_ANOMALY,
            severity=AlertSeverity.MEDIUM,
            meter_id=sample_meter.meter_id,
            title="Billing Anomaly",
            description="Unusual billing pattern detected",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        # Create notification
        notification_data = NotificationCreate(
            alert_id=alert.alert_id,
            recipient_type="customer",
            recipient_id="CUST-001",
            recipient_contact="customer@example.com",
            channel=NotificationChannel.EMAIL,
            subject="Billing Anomaly Notification",
            message_body="We detected an unusual pattern in your electricity billing.",
            language="en"
        )
        
        notification = await AlertNotificationCRUD.create_notification(
            async_session, notification_data
        )
        
        assert notification.alert_id == alert.alert_id
        assert notification.channel == NotificationChannel.EMAIL
        assert notification.status == NotificationStatus.PENDING
        assert notification.delivery_attempts == 0
        assert "NOT-" in notification.notification_id
    
    @pytest.mark.asyncio
    async def test_update_notification_status(self, async_session: AsyncSession, sample_meter: Meter):
        """Test updating notification delivery status."""
        # Create alert and notification
        alert_data = AlertCreate(
            alert_type=AlertType.SYSTEM_ERROR,
            severity=AlertSeverity.LOW,
            meter_id=sample_meter.meter_id,
            title="System Error",
            description="Minor system error",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        notification_data = NotificationCreate(
            alert_id=alert.alert_id,
            recipient_type="operator",
            recipient_id="OP-001",
            recipient_contact="224987654321",
            channel=NotificationChannel.SMS,
            message_body="System error notification"
        )
        notification = await AlertNotificationCRUD.create_notification(
            async_session, notification_data
        )
        
        # Update to sent status
        updated_notification = await AlertNotificationCRUD.update_notification_status(
            async_session,
            notification.notification_id,
            NotificationStatus.SENT,
            external_message_id="sms-123456"
        )
        
        assert updated_notification.status == NotificationStatus.SENT
        assert updated_notification.sent_at is not None
        assert updated_notification.external_message_id == "sms-123456"
        
        # Update to delivered status
        delivered_notification = await AlertNotificationCRUD.update_notification_status(
            async_session,
            notification.notification_id,
            NotificationStatus.DELIVERED
        )
        
        assert delivered_notification.status == NotificationStatus.DELIVERED
        assert delivered_notification.delivered_at is not None
    
    @pytest.mark.asyncio
    async def test_failed_notification_retry(self, async_session: AsyncSession, sample_meter: Meter):
        """Test failed notification retry logic."""
        # Create alert and notification
        alert_data = AlertCreate(
            alert_type=AlertType.VOLTAGE_EVENT,
            severity=AlertSeverity.MEDIUM,
            meter_id=sample_meter.meter_id,
            title="Voltage Event",
            description="Voltage event detected",
            detected_at=datetime.utcnow()
        )
        alert = await AlertCRUD.create_alert(async_session, alert_data)
        
        notification_data = NotificationCreate(
            alert_id=alert.alert_id,
            recipient_type="customer",
            recipient_id="CUST-001",
            recipient_contact="invalid@email.com",
            channel=NotificationChannel.EMAIL,
            message_body="Voltage event notification",
            max_attempts=3
        )
        notification = await AlertNotificationCRUD.create_notification(
            async_session, notification_data
        )
        
        # Simulate failed delivery
        failed_notification = await AlertNotificationCRUD.update_notification_status(
            async_session,
            notification.notification_id,
            NotificationStatus.FAILED,
            error_code="INVALID_EMAIL",
            error_message="Email address not valid"
        )
        
        assert failed_notification.status == NotificationStatus.PENDING  # Should retry
        assert failed_notification.delivery_attempts == 1
        assert failed_notification.retry_after is not None
        assert failed_notification.error_code == "INVALID_EMAIL"
        
        # Simulate second failure
        await AlertNotificationCRUD.update_notification_status(
            async_session,
            notification.notification_id,
            NotificationStatus.FAILED,
            error_code="INVALID_EMAIL"
        )
        
        # Simulate third failure (max attempts reached)
        final_failed = await AlertNotificationCRUD.update_notification_status(
            async_session,
            notification.notification_id,
            NotificationStatus.FAILED,
            error_code="INVALID_EMAIL"
        )
        
        assert final_failed.status == NotificationStatus.FAILED  # No more retries
        assert final_failed.delivery_attempts == 3


if __name__ == "__main__":
    pytest.main([__file__])