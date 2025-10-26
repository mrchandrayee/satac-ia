import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.mongo import mongo_db
from app.db.postgres import Base


@pytest.fixture(scope="module")
def test_client():
    """FastAPI test client fixture."""
    client = TestClient(app)
    yield client


@pytest.fixture(scope="module")
def mongo_database():
    """MongoDB test database fixture."""
    db = mongo_db.async_db
    yield db
    # Cleanup is handled by the MongoDB connection manager


@pytest_asyncio.fixture
async def test_db_session():
    """PostgreSQL test database session fixture."""
    # Use in-memory SQLite for testing
    TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"
    
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session
    AsyncSessionLocal = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with AsyncSessionLocal() as session:
        yield session
    
    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest.fixture
def sample_transformer_data():
    """Sample transformer data for testing."""
    return {
        "equipment_id": "TRF-TEST-001",
        "equipment_type": "transformer",
        "equipment_name": "Main Power Transformer #1",
        "manufacturer": "ABB",
        "model": "ONAN-132kV",
        "serial_number": "TRF-123456",
        "installation_date": "2020-01-15T00:00:00",
        "substation_name": "Conakry Central",
        "rated_voltage": 132.0,
        "rated_power": 50.0,
        "voltage_level": "high_voltage",
        "criticality_level": 1,
        "latitude": 9.5092,
        "longitude": -13.7122
    }


@pytest.fixture
def sample_generator_data():
    """Sample generator data for testing."""
    return {
        "equipment_id": "GEN-TEST-001",
        "equipment_type": "generator",
        "equipment_name": "Diesel Generator Unit #1",
        "manufacturer": "Caterpillar",
        "model": "C32-ACERT",
        "serial_number": "GEN-789012",
        "installation_date": "2019-06-01T00:00:00",
        "substation_name": "Tombo Power Station",
        "rated_voltage": 11.0,
        "rated_power": 15.0,
        "voltage_level": "medium_voltage",
        "criticality_level": 2,
        "latitude": 9.5092,
        "longitude": -13.7122
    }


@pytest.fixture
def sample_equipment_measurement_data():
    """Sample equipment measurement data for testing."""
    return {
        "voltage_l1": 132000.0,
        "voltage_l2": 131800.0,
        "voltage_l3": 132200.0,
        "current_l1": 150.5,
        "current_l2": 148.2,
        "current_l3": 152.1,
        "active_power": 35.2,
        "reactive_power": 8.5,
        "frequency": 50.0,
        "winding_temp_1": 65.5,
        "winding_temp_2": 67.2,
        "oil_temp_top": 45.8,
        "ambient_temperature": 28.5,
        "vibration_x": 2.1,
        "vibration_y": 1.8,
        "vibration_z": 2.3
    }


@pytest.fixture
def sample_maintenance_data():
    """Sample maintenance record data for testing."""
    return {
        "maintenance_type": "preventive",
        "description": "Annual preventive maintenance",
        "scheduled_date": "2024-01-15T08:00:00",
        "actual_start_date": "2024-01-15T08:30:00",
        "actual_end_date": "2024-01-15T16:00:00",
        "technician_name": "Jean Kourouma",
        "supervisor_name": "Mamadou Diallo",
        "work_performed": "Oil sampling, bushing inspection, tap changer maintenance",
        "parts_cost": 250000.0,
        "labor_cost": 150000.0,
        "total_cost": 400000.0
    }


@pytest.fixture
def sample_condition_assessment_data():
    """Sample condition assessment data for testing."""
    return {
        "assessment_date": "2024-01-20T10:00:00",
        "assessment_type": "routine",
        "assessor_name": "Ibrahim Sow",
        "overall_condition_score": 7.5,
        "health_index": 0.75,
        "remaining_life_years": 15.0,
        "electrical_condition": 8.0,
        "mechanical_condition": 7.0,
        "structural_condition": 8.5,
        "insulation_condition": 7.5,
        "failure_probability": 0.15,
        "consequence_of_failure": 8.0,
        "key_findings": "Equipment in good condition with minor oil degradation"
    }