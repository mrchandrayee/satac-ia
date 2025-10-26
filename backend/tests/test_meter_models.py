"""
Unit tests for meter data models and CRUD operations.
Tests database models, relationships, and CRUD functionality.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text

from app.db.postgres import Base
from app.models.meter import (
    Meter, MeterConsumption, PowerQuality, MeterStatusRecord,
    MeterRegistration, MeterConsumptionCreate, MeterReadingData,
    MeterStatus as MeterStatusEnum, ConnectionType
)
from app.crud.meter import MeterCRUD, MeterConsumptionCRUD, MeterStatusCRUD


# Test database configuration
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_meter.db"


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


class TestMeterModel:
    """Test Meter SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_meter(self, async_session: AsyncSession):
        """Test creating a meter record."""
        meter = Meter(
            meter_id="MTR-001",
            serial_number="SN123456789",
            manufacturer="TestCorp",
            model="TC-100",
            firmware_version="1.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE,
            latitude=9.5092,
            longitude=-13.7122,
            address="123 Test Street, Conakry",
            zone="Zone-A",
            max_current=100.0,
            voltage_rating=230.0,
            accuracy_class="0.2",
            communication_type="GPRS",
            sim_card_number="224123456789"
        )
        
        async_session.add(meter)
        await async_session.commit()
        await async_session.refresh(meter)
        
        assert meter.meter_id == "MTR-001"
        assert meter.serial_number == "SN123456789"
        assert meter.manufacturer == "TestCorp"
        assert meter.status == MeterStatusEnum.ACTIVE
        assert meter.created_at is not None
        assert meter.updated_at is not None
    
    @pytest.mark.asyncio
    async def test_meter_relationships(self, async_session: AsyncSession):
        """Test meter relationships with consumption data."""
        # Create meter
        meter = Meter(
            meter_id="MTR-002",
            serial_number="SN987654321",
            manufacturer="TestCorp",
            model="TC-200",
            firmware_version="2.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create consumption record
        consumption = MeterConsumption(
            meter_id="MTR-002",
            timestamp=datetime.utcnow(),
            active_energy_import=1234.5,
            voltage_l1=230.0,
            current_l1=22.6,
            data_quality_score=1.0
        )
        async_session.add(consumption)
        
        await async_session.commit()
        
        # Test relationship
        await async_session.refresh(meter)
        assert len(meter.consumption_data) == 1
        assert meter.consumption_data[0].active_energy_import == 1234.5


class TestMeterConsumptionModel:
    """Test MeterConsumption SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_consumption_record(self, async_session: AsyncSession):
        """Test creating a consumption record."""
        # First create a meter
        meter = Meter(
            meter_id="MTR-003",
            serial_number="SN111222333",
            manufacturer="TestCorp",
            model="TC-300",
            firmware_version="3.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create consumption record
        consumption = MeterConsumption(
            meter_id="MTR-003",
            timestamp=datetime.utcnow(),
            active_energy_import=2500.75,
            active_energy_export=10.25,
            reactive_energy_import=150.0,
            active_power=12.5,
            reactive_power=3.2,
            apparent_power=13.0,
            power_factor=0.96,
            frequency=50.0,
            voltage_l1=229.5,
            voltage_l2=230.2,
            voltage_l3=231.0,
            current_l1=54.3,
            current_l2=55.1,
            current_l3=53.8,
            data_quality_score=0.95,
            is_estimated=False,
            validation_flags={"range_check": "passed"},
            communication_quality=0.98
        )
        
        async_session.add(consumption)
        await async_session.commit()
        await async_session.refresh(consumption)
        
        assert consumption.meter_id == "MTR-003"
        assert consumption.active_energy_import == 2500.75
        assert consumption.power_factor == 0.96
        assert consumption.data_quality_score == 0.95
        assert consumption.validation_flags == {"range_check": "passed"}
        assert consumption.received_at is not None
    
    @pytest.mark.asyncio
    async def test_consumption_time_series_ordering(self, async_session: AsyncSession):
        """Test time series ordering of consumption records."""
        # Create meter
        meter = Meter(
            meter_id="MTR-004",
            serial_number="SN444555666",
            manufacturer="TestCorp",
            model="TC-400",
            firmware_version="4.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create multiple consumption records with different timestamps
        base_time = datetime.utcnow()
        for i in range(5):
            consumption = MeterConsumption(
                meter_id="MTR-004",
                timestamp=base_time + timedelta(minutes=i * 15),
                active_energy_import=1000.0 + (i * 10),
                data_quality_score=1.0
            )
            async_session.add(consumption)
        
        await async_session.commit()
        
        # Query records ordered by timestamp
        from sqlalchemy import select, desc
        result = await async_session.execute(
            select(MeterConsumption)
            .where(MeterConsumption.meter_id == "MTR-004")
            .order_by(desc(MeterConsumption.timestamp))
        )
        records = result.scalars().all()
        
        assert len(records) == 5
        assert records[0].active_energy_import == 1040.0  # Latest record
        assert records[-1].active_energy_import == 1000.0  # Earliest record


class TestPowerQualityModel:
    """Test PowerQuality SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_power_quality_record(self, async_session: AsyncSession):
        """Test creating a power quality record."""
        # Create meter
        meter = Meter(
            meter_id="MTR-005",
            serial_number="SN777888999",
            manufacturer="TestCorp",
            model="TC-500",
            firmware_version="5.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create power quality record
        power_quality = PowerQuality(
            meter_id="MTR-005",
            timestamp=datetime.utcnow(),
            thd_voltage=2.5,
            thd_current=3.2,
            harmonics_data={
                "voltage_harmonics": [1.0, 0.05, 0.03, 0.02],
                "current_harmonics": [1.0, 0.08, 0.04, 0.03]
            },
            voltage_sag_events=2,
            voltage_swell_events=1,
            voltage_interruption_events=0,
            voltage_unbalance=1.2,
            current_unbalance=0.8,
            flicker_severity=0.5,
            event_data={
                "sag_details": [
                    {"timestamp": "2024-01-01T10:00:00", "duration": 150, "magnitude": 0.85}
                ]
            }
        )
        
        async_session.add(power_quality)
        await async_session.commit()
        await async_session.refresh(power_quality)
        
        assert power_quality.meter_id == "MTR-005"
        assert power_quality.thd_voltage == 2.5
        assert power_quality.voltage_sag_events == 2
        assert "voltage_harmonics" in power_quality.harmonics_data
        assert len(power_quality.event_data["sag_details"]) == 1


class TestMeterStatusModel:
    """Test MeterStatus SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_meter_status_record(self, async_session: AsyncSession):
        """Test creating a meter status record."""
        # Create meter
        meter = Meter(
            meter_id="MTR-006",
            serial_number="SN000111222",
            manufacturer="TestCorp",
            model="TC-600",
            firmware_version="6.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create status record
        status = MeterStatusRecord(
            meter_id="MTR-006",
            timestamp=datetime.utcnow(),
            tamper_detected=True,
            tamper_type="magnetic_interference",
            tamper_details={
                "detection_method": "magnetic_sensor",
                "confidence": 0.95,
                "duration": 300
            },
            signal_strength=-75.5,
            communication_errors=2,
            last_successful_communication=datetime.utcnow() - timedelta(minutes=30),
            battery_level=78.5,
            internal_temperature=32.1,
            memory_usage=65.2,
            diagnostic_flags={
                "self_test": "passed",
                "calibration": "due",
                "firmware_update": "available"
            },
            error_codes=["E001", "W005"]
        )
        
        async_session.add(status)
        await async_session.commit()
        await async_session.refresh(status)
        
        assert status.meter_id == "MTR-006"
        assert status.tamper_detected is True
        assert status.tamper_type == "magnetic_interference"
        assert status.battery_level == 78.5
        assert "detection_method" in status.tamper_details
        assert len(status.error_codes) == 2


class TestMeterCRUD:
    """Test MeterCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_meter_registration(self, async_session: AsyncSession):
        """Test creating meter registration."""
        meter_data = MeterRegistration(
            meter_id="MTR-CRUD-001",
            serial_number="SN-CRUD-123",
            manufacturer="CRUDCorp",
            model="CRUD-100",
            firmware_version="1.0.0",
            latitude=9.5092,
            longitude=-13.7122,
            address="CRUD Test Address",
            zone="CRUD-Zone",
            max_current=80.0,
            voltage_rating=220.0,
            accuracy_class="0.5",
            communication_type="LTE",
            sim_card_number="224987654321"
        )
        
        meter = await MeterCRUD.create_meter(async_session, meter_data)
        
        assert meter.meter_id == "MTR-CRUD-001"
        assert meter.serial_number == "SN-CRUD-123"
        assert meter.manufacturer == "CRUDCorp"
        assert meter.status == MeterStatusEnum.ACTIVE
        assert meter.installation_date is not None
    
    @pytest.mark.asyncio
    async def test_get_meter_by_id(self, async_session: AsyncSession):
        """Test getting meter by ID."""
        # First create a meter
        meter_data = MeterRegistration(
            meter_id="MTR-CRUD-002",
            serial_number="SN-CRUD-456",
            manufacturer="CRUDCorp",
            model="CRUD-200",
            firmware_version="2.0.0"
        )
        created_meter = await MeterCRUD.create_meter(async_session, meter_data)
        
        # Retrieve the meter
        retrieved_meter = await MeterCRUD.get_meter_by_id(async_session, "MTR-CRUD-002")
        
        assert retrieved_meter is not None
        assert retrieved_meter.meter_id == "MTR-CRUD-002"
        assert retrieved_meter.serial_number == "SN-CRUD-456"
    
    @pytest.mark.asyncio
    async def test_duplicate_meter_id_error(self, async_session: AsyncSession):
        """Test error when creating meter with duplicate ID."""
        meter_data = MeterRegistration(
            meter_id="MTR-DUPLICATE",
            serial_number="SN-UNIQUE-1",
            manufacturer="TestCorp",
            model="TC-100",
            firmware_version="1.0.0"
        )
        
        # Create first meter
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Try to create duplicate
        duplicate_data = MeterRegistration(
            meter_id="MTR-DUPLICATE",  # Same ID
            serial_number="SN-UNIQUE-2",  # Different serial
            manufacturer="TestCorp",
            model="TC-100",
            firmware_version="1.0.0"
        )
        
        with pytest.raises(ValueError, match="already exists"):
            await MeterCRUD.create_meter(async_session, duplicate_data)
    
    @pytest.mark.asyncio
    async def test_update_meter_status(self, async_session: AsyncSession):
        """Test updating meter status."""
        # Create meter
        meter_data = MeterRegistration(
            meter_id="MTR-STATUS-001",
            serial_number="SN-STATUS-123",
            manufacturer="StatusCorp",
            model="ST-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Update status
        updated_meter = await MeterCRUD.update_meter_status(
            async_session, "MTR-STATUS-001", MeterStatusEnum.MAINTENANCE
        )
        
        assert updated_meter is not None
        assert updated_meter.status == MeterStatusEnum.MAINTENANCE
        assert updated_meter.updated_at is not None
    
    @pytest.mark.asyncio
    async def test_get_meters_by_zone(self, async_session: AsyncSession):
        """Test getting meters by zone."""
        # Create meters in different zones
        for i in range(3):
            meter_data = MeterRegistration(
                meter_id=f"MTR-ZONE-{i:03d}",
                serial_number=f"SN-ZONE-{i:03d}",
                manufacturer="ZoneCorp",
                model="ZC-100",
                firmware_version="1.0.0",
                zone="TestZone" if i < 2 else "OtherZone"
            )
            await MeterCRUD.create_meter(async_session, meter_data)
        
        # Get meters from TestZone
        zone_meters = await MeterCRUD.get_meters_by_zone(async_session, "TestZone")
        
        assert len(zone_meters) == 2
        assert all(meter.zone == "TestZone" for meter in zone_meters)


class TestMeterConsumptionCRUD:
    """Test MeterConsumptionCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_consumption_record(self, async_session: AsyncSession):
        """Test creating consumption record with validation."""
        # Create meter first
        meter_data = MeterRegistration(
            meter_id="MTR-CONS-001",
            serial_number="SN-CONS-123",
            manufacturer="ConsCorp",
            model="CC-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Create consumption record
        reading_data = MeterReadingData(
            active_energy_import=1500.0,
            voltage_l1=230.0,
            current_l1=25.0,
            frequency=50.0,
            power_factor=0.95
        )
        
        consumption_data = MeterConsumptionCreate(
            meter_id="MTR-CONS-001",
            timestamp=datetime.utcnow(),
            readings=reading_data,
            communication_quality=0.98
        )
        
        consumption = await MeterConsumptionCRUD.create_consumption_record(
            async_session, consumption_data, validate_data=True
        )
        
        assert consumption.meter_id == "MTR-CONS-001"
        assert consumption.active_energy_import == 1500.0
        assert consumption.data_quality_score > 0.0
        assert consumption.communication_quality == 0.98
    
    @pytest.mark.asyncio
    async def test_get_latest_reading(self, async_session: AsyncSession):
        """Test getting latest consumption reading."""
        # Create meter
        meter_data = MeterRegistration(
            meter_id="MTR-LATEST-001",
            serial_number="SN-LATEST-123",
            manufacturer="LatestCorp",
            model="LC-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Create multiple consumption records
        base_time = datetime.utcnow()
        for i in range(3):
            reading_data = MeterReadingData(
                active_energy_import=1000.0 + (i * 100),
                voltage_l1=230.0
            )
            
            consumption_data = MeterConsumptionCreate(
                meter_id="MTR-LATEST-001",
                timestamp=base_time + timedelta(hours=i),
                readings=reading_data
            )
            
            await MeterConsumptionCRUD.create_consumption_record(
                async_session, consumption_data, validate_data=False
            )
        
        # Get latest reading
        latest = await MeterConsumptionCRUD.get_latest_reading(
            async_session, "MTR-LATEST-001"
        )
        
        assert latest is not None
        assert latest.active_energy_import == 1200.0  # Latest value
    
    @pytest.mark.asyncio
    async def test_get_daily_consumption(self, async_session: AsyncSession):
        """Test getting daily consumption summary."""
        # Create meter
        meter_data = MeterRegistration(
            meter_id="MTR-DAILY-001",
            serial_number="SN-DAILY-123",
            manufacturer="DailyCorp",
            model="DC-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Create consumption records for a day
        target_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        # First reading of the day
        first_reading = MeterReadingData(
            active_energy_import=1000.0,
            voltage_l1=230.0
        )
        first_consumption = MeterConsumptionCreate(
            meter_id="MTR-DAILY-001",
            timestamp=target_date + timedelta(hours=1),
            readings=first_reading
        )
        await MeterConsumptionCRUD.create_consumption_record(
            async_session, first_consumption, validate_data=False
        )
        
        # Last reading of the day
        last_reading = MeterReadingData(
            active_energy_import=1050.0,  # 50 kWh consumed
            voltage_l1=230.0
        )
        last_consumption = MeterConsumptionCreate(
            meter_id="MTR-DAILY-001",
            timestamp=target_date + timedelta(hours=23),
            readings=last_reading
        )
        await MeterConsumptionCRUD.create_consumption_record(
            async_session, last_consumption, validate_data=False
        )
        
        # Get daily consumption
        daily_summary = await MeterConsumptionCRUD.get_daily_consumption(
            async_session, "MTR-DAILY-001", target_date
        )
        
        assert daily_summary["data_available"] is True
        assert daily_summary["consumption"] == 50.0
        assert daily_summary["reading_count"] == 2


class TestMeterStatusCRUD:
    """Test MeterStatusCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_status_record(self, async_session: AsyncSession):
        """Test creating meter status record."""
        # Create meter
        meter_data = MeterRegistration(
            meter_id="MTR-STAT-001",
            serial_number="SN-STAT-123",
            manufacturer="StatCorp",
            model="SC-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Create status record
        status_data = {
            "tamper_detected": False,
            "battery_level": 85.0,
            "signal_strength": -70.0,
            "internal_temperature": 25.0,
            "communication_errors": 0,
            "diagnostic_flags": {"self_test": "passed"}
        }
        
        status = await MeterStatusCRUD.create_status_record(
            async_session, "MTR-STAT-001", datetime.utcnow(), status_data
        )
        
        assert status.meter_id == "MTR-STAT-001"
        assert status.battery_level == 85.0
        assert status.tamper_detected is False
        assert status.diagnostic_flags == {"self_test": "passed"}
    
    @pytest.mark.asyncio
    async def test_tamper_detection_updates_meter_status(self, async_session: AsyncSession):
        """Test that tamper detection updates meter status."""
        # Create meter
        meter_data = MeterRegistration(
            meter_id="MTR-TAMPER-001",
            serial_number="SN-TAMPER-123",
            manufacturer="TamperCorp",
            model="TC-100",
            firmware_version="1.0.0"
        )
        await MeterCRUD.create_meter(async_session, meter_data)
        
        # Create status record with tamper detection
        status_data = {
            "tamper_detected": True,
            "tamper_type": "magnetic_interference",
            "battery_level": 85.0
        }
        
        await MeterStatusCRUD.create_status_record(
            async_session, "MTR-TAMPER-001", datetime.utcnow(), status_data
        )
        
        # Check that meter status was updated
        meter = await MeterCRUD.get_meter_by_id(async_session, "MTR-TAMPER-001")
        assert meter.status == MeterStatusEnum.TAMPERED
    
    @pytest.mark.asyncio
    async def test_get_tampered_meters(self, async_session: AsyncSession):
        """Test getting meters with recent tamper detection."""
        # Create meters and status records
        for i in range(3):
            meter_data = MeterRegistration(
                meter_id=f"MTR-TAMP-{i:03d}",
                serial_number=f"SN-TAMP-{i:03d}",
                manufacturer="TampCorp",
                model="TC-100",
                firmware_version="1.0.0"
            )
            await MeterCRUD.create_meter(async_session, meter_data)
            
            # Only first two have tamper detection
            status_data = {
                "tamper_detected": i < 2,
                "battery_level": 85.0
            }
            
            await MeterStatusCRUD.create_status_record(
                async_session, f"MTR-TAMP-{i:03d}", datetime.utcnow(), status_data
            )
        
        # Get tampered meters
        tampered = await MeterStatusCRUD.get_tampered_meters(async_session, hours_back=24)
        
        assert len(tampered) == 2
        assert all(status.tamper_detected for status in tampered)


if __name__ == "__main__":
    pytest.main([__file__])