"""
Unit tests for customer profile and segmentation models.
Tests customer models, relationships, and CRUD operations.
"""

import pytest
import pytest_asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.db.postgres import Base
from app.models.customer import (
    Customer, CustomerMeter, CustomerPreferences, CustomerConsumptionProfile, CustomerSegmentation,
    CustomerCreate, CustomerMeterAssignment, CustomerPreferencesUpdate, CustomerSegmentationData,
    CustomerType, ConnectionType, BehaviorSegment, NotificationFrequency
)
from app.models.meter import Meter, MeterStatus as MeterStatusEnum
from app.crud.customer import (
    CustomerCRUD, CustomerMeterCRUD, CustomerPreferencesCRUD, CustomerSegmentationCRUD,
    CustomerConsumptionProfileCRUD
)


# Test database configuration
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_customer.db"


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


class TestCustomerModel:
    """Test Customer SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_customer(self, async_session: AsyncSession):
        """Test creating a customer record."""
        customer = Customer(
            customer_id="CUST-001",
            account_number="ACC-123456",
            first_name="Amadou",
            last_name="Diallo",
            phone_number="224123456789",
            email="amadou.diallo@example.com",
            national_id="GN123456789",
            address_line1="Rue de la République",
            address_line2="Quartier Almamya",
            city="Conakry",
            region="Conakry",
            postal_code="001",
            latitude=9.5092,
            longitude=-13.7122,
            customer_type=CustomerType.RESIDENTIAL,
            connection_type=ConnectionType.SINGLE_PHASE,
            tariff_category="standard",
            billing_cycle="monthly",
            payment_method="mobile_money",
            credit_limit=500000.0
        )
        
        async_session.add(customer)
        await async_session.commit()
        await async_session.refresh(customer)
        
        assert customer.customer_id == "CUST-001"
        assert customer.account_number == "ACC-123456"
        assert customer.first_name == "Amadou"
        assert customer.last_name == "Diallo"
        assert customer.customer_type == CustomerType.RESIDENTIAL
        assert customer.is_active is True
        assert customer.registration_date is not None
        assert customer.last_updated is not None
    
    @pytest.mark.asyncio
    async def test_customer_relationships(self, async_session: AsyncSession):
        """Test customer relationships with preferences and meters."""
        # Create customer
        customer = Customer(
            customer_id="CUST-002",
            account_number="ACC-789012",
            first_name="Fatoumata",
            last_name="Camara",
            address_line1="Avenue de la République",
            city="Kankan",
            region="Kankan",
            customer_type=CustomerType.COMMERCIAL
        )
        async_session.add(customer)
        
        # Create preferences
        preferences = CustomerPreferences(
            customer_id="CUST-002",
            preferred_language="fr",
            sms_enabled=True,
            email_enabled=False,
            consumption_alerts=NotificationFrequency.DAILY
        )
        async_session.add(preferences)
        
        await async_session.commit()
        
        # Test relationship
        await async_session.refresh(customer)
        assert customer.preferences is not None
        assert customer.preferences.preferred_language == "fr"
        assert customer.preferences.consumption_alerts == NotificationFrequency.DAILY


class TestCustomerPreferencesModel:
    """Test CustomerPreferences SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_preferences(self, async_session: AsyncSession):
        """Test creating customer preferences."""
        # Create customer first
        customer = Customer(
            customer_id="CUST-PREF-001",
            account_number="ACC-PREF-123",
            first_name="Ibrahim",
            last_name="Sow",
            address_line1="Test Address",
            city="Labé",
            region="Labé",
            customer_type=CustomerType.RESIDENTIAL
        )
        async_session.add(customer)
        
        # Create preferences
        preferences = CustomerPreferences(
            customer_id="CUST-PREF-001",
            preferred_language="fr",
            timezone="Africa/Conakry",
            sms_enabled=True,
            email_enabled=True,
            push_enabled=False,
            voice_enabled=False,
            consumption_alerts=NotificationFrequency.WEEKLY,
            billing_alerts=NotificationFrequency.MONTHLY,
            maintenance_alerts=NotificationFrequency.IMMEDIATE,
            fraud_alerts=NotificationFrequency.IMMEDIATE,
            outage_alerts=NotificationFrequency.IMMEDIATE,
            quiet_hours_start="22:00",
            quiet_hours_end="07:00",
            marketing_consent=False,
            data_sharing_consent=True,
            high_consumption_threshold=100.0,
            unusual_pattern_sensitivity=0.8
        )
        
        async_session.add(preferences)
        await async_session.commit()
        await async_session.refresh(preferences)
        
        assert preferences.customer_id == "CUST-PREF-001"
        assert preferences.preferred_language == "fr"
        assert preferences.sms_enabled is True
        assert preferences.email_enabled is True
        assert preferences.consumption_alerts == NotificationFrequency.WEEKLY
        assert preferences.high_consumption_threshold == 100.0
        assert preferences.created_at is not None


class TestCustomerConsumptionProfileModel:
    """Test CustomerConsumptionProfile SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_consumption_profile(self, async_session: AsyncSession):
        """Test creating customer consumption profile."""
        # Create customer first
        customer = Customer(
            customer_id="CUST-PROF-001",
            account_number="ACC-PROF-123",
            first_name="Mariama",
            last_name="Barry",
            address_line1="Test Address",
            city="Boké",
            region="Boké",
            customer_type=CustomerType.RESIDENTIAL
        )
        async_session.add(customer)
        
        # Create consumption profile
        profile = CustomerConsumptionProfile(
            customer_id="CUST-PROF-001",
            avg_daily_consumption=25.5,
            avg_monthly_consumption=765.0,
            peak_consumption=8.2,
            min_consumption=0.5,
            peak_hours=[18, 19, 20, 21],
            consumption_variability=0.35,
            seasonal_pattern={
                "dry_season": {"avg": 30.0, "months": [11, 12, 1, 2, 3, 4]},
                "rainy_season": {"avg": 20.0, "months": [5, 6, 7, 8, 9, 10]}
            },
            weekly_pattern={
                "weekday_avg": 26.0,
                "weekend_avg": 24.0
            },
            load_factor=0.65,
            demand_factor=0.8,
            diversity_factor=0.7,
            consumption_efficiency_score=0.75,
            energy_waste_indicator=15.0,
            usage_consistency=0.8,
            response_to_pricing=0.6,
            conservation_behavior=0.7,
            profile_confidence=0.85,
            data_points_used=720,
            analysis_period_days=30
        )
        
        async_session.add(profile)
        await async_session.commit()
        await async_session.refresh(profile)
        
        assert profile.customer_id == "CUST-PROF-001"
        assert profile.avg_daily_consumption == 25.5
        assert profile.peak_hours == [18, 19, 20, 21]
        assert profile.load_factor == 0.65
        assert profile.consumption_efficiency_score == 0.75
        assert "dry_season" in profile.seasonal_pattern
        assert profile.last_analysis_date is not None


class TestCustomerSegmentationModel:
    """Test CustomerSegmentation SQLAlchemy model."""
    
    @pytest.mark.asyncio
    async def test_create_segmentation(self, async_session: AsyncSession):
        """Test creating customer segmentation."""
        # Create customer first
        customer = Customer(
            customer_id="CUST-SEG-001",
            account_number="ACC-SEG-123",
            first_name="Ousmane",
            last_name="Conte",
            address_line1="Test Address",
            city="Nzérékoré",
            region="Nzérékoré",
            customer_type=CustomerType.COMMERCIAL
        )
        async_session.add(customer)
        
        # Create segmentation
        segmentation = CustomerSegmentation(
            customer_id="CUST-SEG-001",
            behavior_segment=BehaviorSegment.HIGH_CONSUMER,
            segment_confidence=0.92,
            consumption_tier="high",
            consumption_percentile=85.0,
            peak_usage_segment="evening",
            weekend_behavior="similar",
            price_sensitivity=0.6,
            payment_behavior="prompt",
            app_usage_level="medium",
            alert_responsiveness=0.8,
            conservation_participation=0.4,
            household_size_estimate=6,
            appliance_ownership_score=0.75,
            segmentation_algorithm="kmeans",
            custom_segments={
                "business_type": "restaurant",
                "location_type": "urban",
                "growth_potential": "high"
            }
        )
        
        async_session.add(segmentation)
        await async_session.commit()
        await async_session.refresh(segmentation)
        
        assert segmentation.customer_id == "CUST-SEG-001"
        assert segmentation.behavior_segment == BehaviorSegment.HIGH_CONSUMER
        assert segmentation.segment_confidence == 0.92
        assert segmentation.consumption_tier == "high"
        assert segmentation.household_size_estimate == 6
        assert "business_type" in segmentation.custom_segments
        assert segmentation.last_segmentation_date is not None


class TestCustomerMeterModel:
    """Test CustomerMeter relationship model."""
    
    @pytest.mark.asyncio
    async def test_create_customer_meter_assignment(self, async_session: AsyncSession):
        """Test creating customer-meter assignment."""
        # Create customer
        customer = Customer(
            customer_id="CUST-MTR-001",
            account_number="ACC-MTR-123",
            first_name="Alseny",
            last_name="Bangoura",
            address_line1="Test Address",
            city="Kindia",
            region="Kindia",
            customer_type=CustomerType.RESIDENTIAL
        )
        async_session.add(customer)
        
        # Create meter
        meter = Meter(
            meter_id="MTR-CUST-001",
            serial_number="SN-CUST-123",
            manufacturer="TestCorp",
            model="TC-100",
            firmware_version="1.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        
        # Create assignment
        assignment = CustomerMeter(
            customer_id="CUST-MTR-001",
            meter_id="MTR-CUST-001",
            installation_date=datetime.utcnow(),
            is_primary=True,
            is_active=True,
            installation_location="Main entrance",
            installer_name="Jean Kourouma",
            installation_notes="Standard residential installation"
        )
        
        async_session.add(assignment)
        await async_session.commit()
        await async_session.refresh(assignment)
        
        assert assignment.customer_id == "CUST-MTR-001"
        assert assignment.meter_id == "MTR-CUST-001"
        assert assignment.is_primary is True
        assert assignment.is_active is True
        assert assignment.installer_name == "Jean Kourouma"
        assert assignment.created_at is not None


class TestCustomerCRUD:
    """Test CustomerCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_customer(self, async_session: AsyncSession):
        """Test creating customer with CRUD operations."""
        customer_data = CustomerCreate(
            customer_id="CUST-CRUD-001",
            account_number="ACC-CRUD-123",
            first_name="Mamadou",
            last_name="Diallo",
            phone_number="224987654321",
            email="mamadou.diallo@example.com",
            address_line1="Avenue Gamal Abdel Nasser",
            city="Conakry",
            region="Conakry",
            customer_type=CustomerType.RESIDENTIAL,
            connection_type=ConnectionType.SINGLE_PHASE,
            tariff_category="standard",
            latitude=9.5092,
            longitude=-13.7122
        )
        
        customer = await CustomerCRUD.create_customer(async_session, customer_data)
        
        assert customer.customer_id == "CUST-CRUD-001"
        assert customer.first_name == "Mamadou"
        assert customer.customer_type == CustomerType.RESIDENTIAL
        assert customer.is_active is True
        
        # Check that default preferences were created
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(
            async_session, "CUST-CRUD-001"
        )
        assert preferences is not None
        assert preferences.preferred_language == "fr"
    
    @pytest.mark.asyncio
    async def test_duplicate_customer_error(self, async_session: AsyncSession):
        """Test error when creating customer with duplicate ID."""
        customer_data = CustomerCreate(
            customer_id="CUST-DUP-001",
            account_number="ACC-DUP-123",
            first_name="Test",
            last_name="User",
            address_line1="Test Address",
            city="Test City",
            region="Test Region"
        )
        
        # Create first customer
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Try to create duplicate
        duplicate_data = CustomerCreate(
            customer_id="CUST-DUP-001",  # Same ID
            account_number="ACC-DUP-456",  # Different account
            first_name="Another",
            last_name="User",
            address_line1="Another Address",
            city="Another City",
            region="Another Region"
        )
        
        with pytest.raises(ValueError, match="already exists"):
            await CustomerCRUD.create_customer(async_session, duplicate_data)
    
    @pytest.mark.asyncio
    async def test_get_customer_by_id(self, async_session: AsyncSession):
        """Test getting customer by ID."""
        # Create customer
        customer_data = CustomerCreate(
            customer_id="CUST-GET-001",
            account_number="ACC-GET-123",
            first_name="Aissatou",
            last_name="Bah",
            address_line1="Test Address",
            city="Mamou",
            region="Mamou"
        )
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Retrieve customer
        retrieved = await CustomerCRUD.get_customer_by_id(async_session, "CUST-GET-001")
        
        assert retrieved is not None
        assert retrieved.customer_id == "CUST-GET-001"
        assert retrieved.first_name == "Aissatou"
        assert retrieved.preferences is not None  # Should load related data
    
    @pytest.mark.asyncio
    async def test_search_customers(self, async_session: AsyncSession):
        """Test customer search functionality."""
        # Create multiple customers
        customers_data = [
            ("CUST-SEARCH-001", "ACC-001", "Mohamed", "Camara", "224111111111"),
            ("CUST-SEARCH-002", "ACC-002", "Aminata", "Touré", "224222222222"),
            ("CUST-SEARCH-003", "ACC-003", "Ibrahima", "Sow", "224333333333")
        ]
        
        for cust_id, acc_num, first, last, phone in customers_data:
            customer_data = CustomerCreate(
                customer_id=cust_id,
                account_number=acc_num,
                first_name=first,
                last_name=last,
                phone_number=phone,
                address_line1="Test Address",
                city="Test City",
                region="Test Region"
            )
            await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Search by first name
        results = await CustomerCRUD.search_customers(async_session, "Mohamed")
        assert len(results) == 1
        assert results[0].first_name == "Mohamed"
        
        # Search by phone number
        results = await CustomerCRUD.search_customers(async_session, "224222")
        assert len(results) == 1
        assert results[0].first_name == "Aminata"
        
        # Search by account number
        results = await CustomerCRUD.search_customers(async_session, "ACC-003")
        assert len(results) == 1
        assert results[0].first_name == "Ibrahima"
    
    @pytest.mark.asyncio
    async def test_deactivate_customer(self, async_session: AsyncSession):
        """Test customer deactivation."""
        # Create customer
        customer_data = CustomerCreate(
            customer_id="CUST-DEACT-001",
            account_number="ACC-DEACT-123",
            first_name="Test",
            last_name="Deactivation",
            address_line1="Test Address",
            city="Test City",
            region="Test Region"
        )
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Deactivate customer
        deactivated = await CustomerCRUD.deactivate_customer(
            async_session, "CUST-DEACT-001"
        )
        
        assert deactivated is not None
        assert deactivated.is_active is False
        assert deactivated.last_updated is not None


class TestCustomerMeterCRUD:
    """Test CustomerMeterCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_assign_meter_to_customer(self, async_session: AsyncSession):
        """Test assigning meter to customer."""
        # Create customer
        customer_data = CustomerCreate(
            customer_id="CUST-ASSIGN-001",
            account_number="ACC-ASSIGN-123",
            first_name="Test",
            last_name="Assignment",
            address_line1="Test Address",
            city="Test City",
            region="Test Region"
        )
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Create meter
        meter = Meter(
            meter_id="MTR-ASSIGN-001",
            serial_number="SN-ASSIGN-123",
            manufacturer="TestCorp",
            model="TC-100",
            firmware_version="1.0.0",
            installation_date=datetime.utcnow(),
            status=MeterStatusEnum.ACTIVE
        )
        async_session.add(meter)
        await async_session.commit()
        
        # Assign meter to customer
        assignment_data = CustomerMeterAssignment(
            customer_id="CUST-ASSIGN-001",
            meter_id="MTR-ASSIGN-001",
            installation_date=datetime.utcnow(),
            is_primary=True,
            installation_location="Main entrance",
            installer_name="Test Installer"
        )
        
        assignment = await CustomerMeterCRUD.assign_meter_to_customer(
            async_session, assignment_data
        )
        
        assert assignment.customer_id == "CUST-ASSIGN-001"
        assert assignment.meter_id == "MTR-ASSIGN-001"
        assert assignment.is_primary is True
        assert assignment.is_active is True
    
    @pytest.mark.asyncio
    async def test_get_customer_meters(self, async_session: AsyncSession):
        """Test getting customer's assigned meters."""
        # Create customer
        customer_data = CustomerCreate(
            customer_id="CUST-METERS-001",
            account_number="ACC-METERS-123",
            first_name="Test",
            last_name="Meters",
            address_line1="Test Address",
            city="Test City",
            region="Test Region"
        )
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Create and assign multiple meters
        for i in range(3):
            meter = Meter(
                meter_id=f"MTR-MULTI-{i:03d}",
                serial_number=f"SN-MULTI-{i:03d}",
                manufacturer="TestCorp",
                model="TC-100",
                firmware_version="1.0.0",
                installation_date=datetime.utcnow(),
                status=MeterStatusEnum.ACTIVE
            )
            async_session.add(meter)
            
            assignment_data = CustomerMeterAssignment(
                customer_id="CUST-METERS-001",
                meter_id=f"MTR-MULTI-{i:03d}",
                installation_date=datetime.utcnow(),
                is_primary=(i == 0)  # First meter is primary
            )
            
            await CustomerMeterCRUD.assign_meter_to_customer(
                async_session, assignment_data
            )
        
        # Get customer meters
        meters = await CustomerMeterCRUD.get_customer_meters(
            async_session, "CUST-METERS-001"
        )
        
        assert len(meters) == 3
        assert meters[0].is_primary is True  # Primary meter should be first
        assert all(meter.is_active for meter in meters)


class TestCustomerSegmentationCRUD:
    """Test CustomerSegmentationCRUD operations."""
    
    @pytest.mark.asyncio
    async def test_create_segmentation(self, async_session: AsyncSession):
        """Test creating customer segmentation."""
        # Create customer
        customer_data = CustomerCreate(
            customer_id="CUST-SEG-CRUD-001",
            account_number="ACC-SEG-CRUD-123",
            first_name="Test",
            last_name="Segmentation",
            address_line1="Test Address",
            city="Test City",
            region="Test Region"
        )
        await CustomerCRUD.create_customer(async_session, customer_data)
        
        # Create segmentation
        segmentation_data = CustomerSegmentationData(
            behavior_segment=BehaviorSegment.MODERATE_CONSUMER,
            segment_confidence=0.85,
            consumption_tier="medium",
            consumption_percentile=60.0,
            peak_usage_segment="evening",
            price_sensitivity=0.7,
            app_usage_level="high",
            segmentation_algorithm="kmeans"
        )
        
        segmentation = await CustomerSegmentationCRUD.create_or_update_segmentation(
            async_session, "CUST-SEG-CRUD-001", segmentation_data
        )
        
        assert segmentation.customer_id == "CUST-SEG-CRUD-001"
        assert segmentation.behavior_segment == BehaviorSegment.MODERATE_CONSUMER
        assert segmentation.segment_confidence == 0.85
        assert segmentation.last_segmentation_date is not None
    
    @pytest.mark.asyncio
    async def test_get_customers_by_segment(self, async_session: AsyncSession):
        """Test getting customers by behavior segment."""
        # Create customers with different segments
        segments = [BehaviorSegment.HIGH_CONSUMER, BehaviorSegment.LOW_CONSUMER, BehaviorSegment.HIGH_CONSUMER]
        
        for i, segment in enumerate(segments):
            customer_data = CustomerCreate(
                customer_id=f"CUST-BY-SEG-{i:03d}",
                account_number=f"ACC-BY-SEG-{i:03d}",
                first_name=f"Customer{i}",
                last_name="Test",
                address_line1="Test Address",
                city="Test City",
                region="Test Region"
            )
            await CustomerCRUD.create_customer(async_session, customer_data)
            
            segmentation_data = CustomerSegmentationData(
                behavior_segment=segment,
                segment_confidence=0.9,
                segmentation_algorithm="test"
            )
            
            await CustomerSegmentationCRUD.create_or_update_segmentation(
                async_session, f"CUST-BY-SEG-{i:03d}", segmentation_data
            )
        
        # Get high consumers
        high_consumers = await CustomerSegmentationCRUD.get_customers_by_segment(
            async_session, BehaviorSegment.HIGH_CONSUMER, min_confidence=0.8
        )
        
        assert len(high_consumers) == 2
        assert all(seg.behavior_segment == BehaviorSegment.HIGH_CONSUMER for seg in high_consumers)
    
    @pytest.mark.asyncio
    async def test_get_segment_distribution(self, async_session: AsyncSession):
        """Test getting segment distribution."""
        # Create customers with various segments
        segments = [
            BehaviorSegment.HIGH_CONSUMER,
            BehaviorSegment.HIGH_CONSUMER,
            BehaviorSegment.MODERATE_CONSUMER,
            BehaviorSegment.LOW_CONSUMER
        ]
        
        for i, segment in enumerate(segments):
            customer_data = CustomerCreate(
                customer_id=f"CUST-DIST-{i:03d}",
                account_number=f"ACC-DIST-{i:03d}",
                first_name=f"Customer{i}",
                last_name="Distribution",
                address_line1="Test Address",
                city="Test City",
                region="Test Region"
            )
            await CustomerCRUD.create_customer(async_session, customer_data)
            
            segmentation_data = CustomerSegmentationData(
                behavior_segment=segment,
                segment_confidence=0.9,
                segmentation_algorithm="test"
            )
            
            await CustomerSegmentationCRUD.create_or_update_segmentation(
                async_session, f"CUST-DIST-{i:03d}", segmentation_data
            )
        
        # Get distribution
        distribution = await CustomerSegmentationCRUD.get_segment_distribution(async_session)
        
        assert distribution["high_consumer"] == 2
        assert distribution["moderate_consumer"] == 1
        assert distribution["low_consumer"] == 1


if __name__ == "__main__":
    pytest.main([__file__])