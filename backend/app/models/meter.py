"""
Meter data models for SATAC-IA system.
Implements time-series database schema for consumption data and meter metadata.
"""

from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, JSON, ForeignKey, Index, DECIMAL, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, validator, Field
from enum import Enum
import os

# Conditionally import Geography based on database type
try:
    from geoalchemy2 import Geography
    HAS_GEOALCHEMY = True
except ImportError:
    HAS_GEOALCHEMY = False

from ..db.postgres import Base


class MeterStatus(str, Enum):
    """Meter operational status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"
    FAULTY = "faulty"
    TAMPERED = "tampered"


class ConnectionType(str, Enum):
    """Customer connection type enumeration."""
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"
    GOVERNMENT = "government"


# SQLAlchemy Models for Database

class Meter(Base):
    """
    Meter registration and metadata model.
    Enhanced to align with TimescaleDB schema for sensor integration.
    """
    __tablename__ = "meters"
    
    meter_id = Column(String(50), primary_key=True, index=True)
    serial_number = Column(String(100), unique=True, nullable=False, index=True)
    manufacturer = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    firmware_version = Column(String(50), nullable=False)
    installation_date = Column(DateTime, nullable=False)
    last_maintenance = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False, default=MeterStatus.ACTIVE)
    
    # Enhanced location information with PostGIS support (fallback to text for SQLite)
    if HAS_GEOALCHEMY and not os.getenv('TESTING', '').lower() == 'true':
        location = Column(Geography('POINT'), nullable=True)
    else:
        location = Column(String(100), nullable=True)  # Simple text for SQLite testing
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    address = Column(String(500), nullable=True)
    zone = Column(String(100), nullable=True)
    site_id = Column(Integer, nullable=True)  # Link to sites table
    
    # Enhanced technical specifications
    max_current = Column(DECIMAL(10,2), nullable=False, default=100.0)  # Amperes
    voltage_rating = Column(DECIMAL(10,2), nullable=False, default=230.0)  # Volts
    rated_power_kva = Column(DECIMAL(10,2), nullable=True)
    accuracy_class = Column(String(10), nullable=False, default="0.2")
    
    # Enhanced communication settings
    communication_type = Column(String(20), nullable=False, default="GPRS")
    communication_protocol = Column(String(50), nullable=True)  # modbus, opc_ua, mqtt, http
    sim_card_number = Column(String(20), nullable=True)
    network_address = Column(String(100), nullable=True)
    sampling_rate_seconds = Column(Integer, default=60)
    
    # Calibration and maintenance tracking
    calibration_due_date = Column(DateTime, nullable=True)
    next_maintenance_date = Column(DateTime, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    consumption_data = relationship("MeterConsumption", back_populates="meter")
    power_quality_data = relationship("PowerQuality", back_populates="meter")
    sensor_data = relationship("SensorData", back_populates="meter")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_meter_status_zone', 'status', 'zone'),
        Index('idx_meter_location', 'latitude', 'longitude'),
        Index('idx_meter_site', 'site_id'),
    )


class SensorData(Base):
    """
    Enhanced sensor data model for TimescaleDB integration.
    Stores time-series sensor measurements with improved structure.
    """
    __tablename__ = "time_series_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    time = Column(DateTime, nullable=False, index=True)
    sensor_id = Column(String(50), nullable=True)  # For future sensor expansion
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    parameter_name = Column(String(50), nullable=False)
    parameter_value = Column(DECIMAL(12,6), nullable=False)
    data_quality = Column(Integer, default=1)  # 0=bad, 1=good, 2=questionable
    unit = Column(String(20), nullable=True)
    processed_flag = Column(Boolean, default=False)
    anomaly_score = Column(DECIMAL(4,3), default=0)
    
    # Relationships
    meter = relationship("Meter", back_populates="sensor_data")
    
    # Indexes for time-series queries
    __table_args__ = (
        Index('idx_sensor_data_meter_time', 'meter_id', 'time'),
        Index('idx_sensor_data_param_time', 'parameter_name', 'time'),
        Index('idx_sensor_data_quality', 'data_quality'),
    )


class MeterConsumption(Base):
    """
    Time-series consumption data model.
    Stores meter readings and consumption measurements.
    """
    __tablename__ = "meter_consumption"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Energy readings (kWh)
    active_energy_import = Column(Float, nullable=False)
    active_energy_export = Column(Float, nullable=True, default=0.0)
    reactive_energy_import = Column(Float, nullable=True, default=0.0)
    reactive_energy_export = Column(Float, nullable=True, default=0.0)
    
    # Instantaneous values
    active_power = Column(Float, nullable=True)  # kW
    reactive_power = Column(Float, nullable=True)  # kVAR
    apparent_power = Column(Float, nullable=True)  # kVA
    power_factor = Column(Float, nullable=True)
    frequency = Column(Float, nullable=True)  # Hz
    
    # Voltage measurements (per phase)
    voltage_l1 = Column(Float, nullable=True)
    voltage_l2 = Column(Float, nullable=True)
    voltage_l3 = Column(Float, nullable=True)
    
    # Current measurements (per phase)
    current_l1 = Column(Float, nullable=True)
    current_l2 = Column(Float, nullable=True)
    current_l3 = Column(Float, nullable=True)
    
    # Data quality indicators
    data_quality_score = Column(Float, nullable=True, default=1.0)
    is_estimated = Column(Boolean, default=False)
    validation_flags = Column(JSON, nullable=True)
    
    # Communication metadata
    received_at = Column(DateTime, default=func.now())
    communication_quality = Column(Float, nullable=True)
    
    # Relationships
    meter = relationship("Meter", back_populates="consumption_data")
    
    # Indexes for time-series queries
    __table_args__ = (
        Index('idx_consumption_meter_time', 'meter_id', 'timestamp'),
        Index('idx_consumption_timestamp', 'timestamp'),
    )


class PowerQuality(Base):
    """
    Power quality measurements and events.
    Stores harmonic analysis and voltage events.
    """
    __tablename__ = "power_quality"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Harmonic distortion
    thd_voltage = Column(Float, nullable=True)  # Total Harmonic Distortion - Voltage
    thd_current = Column(Float, nullable=True)  # Total Harmonic Distortion - Current
    harmonics_data = Column(JSON, nullable=True)  # Detailed harmonic analysis
    
    # Voltage events
    voltage_sag_events = Column(Integer, default=0)
    voltage_swell_events = Column(Integer, default=0)
    voltage_interruption_events = Column(Integer, default=0)
    
    # Power quality indices
    voltage_unbalance = Column(Float, nullable=True)
    current_unbalance = Column(Float, nullable=True)
    flicker_severity = Column(Float, nullable=True)
    
    # Event details
    event_data = Column(JSON, nullable=True)
    
    # Relationships
    meter = relationship("Meter", back_populates="power_quality_data")
    
    # Indexes
    __table_args__ = (
        Index('idx_power_quality_meter_time', 'meter_id', 'timestamp'),
    )


class DataTransmissionLog(Base):
    """
    Data transmission monitoring for meter communications.
    Tracks transmission quality and communication issues.
    """
    __tablename__ = "data_transmission_logs"
    
    transmission_id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    transmission_time = Column(DateTime, nullable=False, index=True)
    data_packet_size_bytes = Column(Integer, nullable=True)
    transmission_protocol = Column(String(20), nullable=True)
    signal_strength_dbm = Column(DECIMAL(6,2), nullable=True)
    gateway_id = Column(String(100), nullable=True)
    success_flag = Column(Boolean, default=True)
    error_message = Column(Text, nullable=True)
    processing_time_ms = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=func.now())
    
    # Indexes
    __table_args__ = (
        Index('idx_transmission_logs_meter_time', 'meter_id', 'transmission_time'),
        Index('idx_transmission_logs_success', 'success_flag', 'transmission_time'),
    )


class MeterStatus(Base):
    """
    Meter status and diagnostic information.
    Stores tamper detection, communication status, and health indicators.
    """
    __tablename__ = "meter_status"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Tamper detection
    tamper_detected = Column(Boolean, default=False)
    tamper_type = Column(String(50), nullable=True)
    tamper_details = Column(JSON, nullable=True)
    
    # Communication status
    signal_strength = Column(Float, nullable=True)  # dBm
    communication_errors = Column(Integer, default=0)
    last_successful_communication = Column(DateTime, nullable=True)
    
    # Device health
    battery_level = Column(Float, nullable=True)  # Percentage
    internal_temperature = Column(Float, nullable=True)  # Celsius
    memory_usage = Column(Float, nullable=True)  # Percentage
    
    # Diagnostic flags
    diagnostic_flags = Column(JSON, nullable=True)
    error_codes = Column(JSON, nullable=True)
    
    # Indexes
    __table_args__ = (
        Index('idx_meter_status_meter_time', 'meter_id', 'timestamp'),
        Index('idx_meter_status_tamper', 'tamper_detected'),
    )


# Pydantic Models for API and Validation

class MeterReadingData(BaseModel):
    """Pydantic model for meter reading data validation."""
    
    active_energy_import: float = Field(..., ge=0, description="Active energy import in kWh")
    active_energy_export: Optional[float] = Field(0.0, ge=0, description="Active energy export in kWh")
    reactive_energy_import: Optional[float] = Field(0.0, ge=0, description="Reactive energy import in kVARh")
    reactive_energy_export: Optional[float] = Field(0.0, ge=0, description="Reactive energy export in kVARh")
    
    active_power: Optional[float] = Field(None, description="Active power in kW")
    reactive_power: Optional[float] = Field(None, description="Reactive power in kVAR")
    apparent_power: Optional[float] = Field(None, description="Apparent power in kVA")
    power_factor: Optional[float] = Field(None, ge=-1, le=1, description="Power factor")
    frequency: Optional[float] = Field(None, ge=45, le=65, description="Frequency in Hz")
    
    voltage_l1: Optional[float] = Field(None, ge=0, le=500, description="L1 voltage in V")
    voltage_l2: Optional[float] = Field(None, ge=0, le=500, description="L2 voltage in V")
    voltage_l3: Optional[float] = Field(None, ge=0, le=500, description="L3 voltage in V")
    
    current_l1: Optional[float] = Field(None, ge=0, description="L1 current in A")
    current_l2: Optional[float] = Field(None, ge=0, description="L2 current in A")
    current_l3: Optional[float] = Field(None, ge=0, description="L3 current in A")
    
    @validator('power_factor')
    def validate_power_factor(cls, v):
        if v is not None and (v < -1 or v > 1):
            raise ValueError('Power factor must be between -1 and 1')
        return v
    
    @validator('frequency')
    def validate_frequency(cls, v):
        if v is not None and (v < 45 or v > 65):
            raise ValueError('Frequency must be between 45 and 65 Hz')
        return v


class MeterRegistration(BaseModel):
    """Pydantic model for meter registration."""
    
    meter_id: str = Field(..., min_length=1, max_length=50, description="Unique meter identifier")
    serial_number: str = Field(..., min_length=1, max_length=100, description="Meter serial number")
    manufacturer: str = Field(..., min_length=1, max_length=100, description="Meter manufacturer")
    model: str = Field(..., min_length=1, max_length=100, description="Meter model")
    firmware_version: str = Field(..., min_length=1, max_length=50, description="Firmware version")
    
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude coordinate")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude coordinate")
    address: Optional[str] = Field(None, max_length=500, description="Installation address")
    zone: Optional[str] = Field(None, max_length=100, description="Service zone")
    
    max_current: float = Field(100.0, gt=0, description="Maximum current rating in A")
    voltage_rating: float = Field(230.0, gt=0, description="Voltage rating in V")
    accuracy_class: str = Field("0.2", description="Meter accuracy class")
    
    communication_type: str = Field("GPRS", description="Communication technology")
    sim_card_number: Optional[str] = Field(None, max_length=20, description="SIM card number")
    
    @validator('meter_id')
    def validate_meter_id(cls, v):
        if not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError('Meter ID must contain only alphanumeric characters, hyphens, and underscores')
        return v


class MeterConsumptionCreate(BaseModel):
    """Pydantic model for creating consumption records."""
    
    meter_id: str = Field(..., description="Meter identifier")
    timestamp: datetime = Field(..., description="Reading timestamp")
    readings: MeterReadingData = Field(..., description="Meter readings")
    
    data_quality_score: Optional[float] = Field(1.0, ge=0, le=1, description="Data quality score")
    is_estimated: bool = Field(False, description="Whether reading is estimated")
    communication_quality: Optional[float] = Field(None, ge=0, le=1, description="Communication quality")


class MeterStatusData(BaseModel):
    """Pydantic model for meter status information."""
    
    tamper_detected: bool = Field(False, description="Tamper detection flag")
    tamper_type: Optional[str] = Field(None, description="Type of tamper detected")
    
    signal_strength: Optional[float] = Field(None, description="Signal strength in dBm")
    communication_errors: int = Field(0, ge=0, description="Number of communication errors")
    
    battery_level: Optional[float] = Field(None, ge=0, le=100, description="Battery level percentage")
    internal_temperature: Optional[float] = Field(None, description="Internal temperature in Celsius")
    memory_usage: Optional[float] = Field(None, ge=0, le=100, description="Memory usage percentage")
    
    diagnostic_flags: Optional[Dict[str, Any]] = Field(None, description="Diagnostic flags")
    error_codes: Optional[List[str]] = Field(None, description="Error codes")


class MeterInfo(BaseModel):
    """Pydantic model for meter information response."""
    
    meter_id: str
    serial_number: str
    manufacturer: str
    model: str
    firmware_version: str
    status: str
    installation_date: datetime
    last_maintenance: Optional[datetime]
    
    latitude: Optional[float]
    longitude: Optional[float]
    address: Optional[str]
    zone: Optional[str]
    
    max_current: float
    voltage_rating: float
    accuracy_class: str
    communication_type: str
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True