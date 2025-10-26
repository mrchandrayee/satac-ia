"""
Production equipment models for EDG-IA system.
Focuses on transformers, generator sets, and high-voltage transmission lines for predictive maintenance.
"""

from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, JSON, ForeignKey, Index, Text, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, validator, Field
from enum import Enum

from ..db.postgres import Base


class EquipmentType(str, Enum):
    """Equipment type enumeration."""
    TRANSFORMER = "transformer"
    GENERATOR = "generator"
    TRANSMISSION_LINE = "transmission_line"
    SWITCHGEAR = "switchgear"
    CIRCUIT_BREAKER = "circuit_breaker"
    PROTECTION_RELAY = "protection_relay"


class EquipmentStatus(str, Enum):
    """Equipment operational status enumeration."""
    OPERATIONAL = "operational"
    MAINTENANCE = "maintenance"
    FAULT = "fault"
    OUT_OF_SERVICE = "out_of_service"
    TESTING = "testing"
    STANDBY = "standby"


class TransformerType(str, Enum):
    """Transformer type enumeration."""
    POWER_TRANSFORMER = "power_transformer"
    DISTRIBUTION_TRANSFORMER = "distribution_transformer"
    INSTRUMENT_TRANSFORMER = "instrument_transformer"
    AUTO_TRANSFORMER = "auto_transformer"


class GeneratorType(str, Enum):
    """Generator type enumeration."""
    DIESEL_GENERATOR = "diesel_generator"
    GAS_TURBINE = "gas_turbine"
    STEAM_TURBINE = "steam_turbine"
    HYDRO_GENERATOR = "hydro_generator"
    WIND_GENERATOR = "wind_generator"
    SOLAR_INVERTER = "solar_inverter"


class VoltageLevel(str, Enum):
    """Voltage level classification."""
    LOW_VOLTAGE = "low_voltage"      # < 1kV
    MEDIUM_VOLTAGE = "medium_voltage" # 1kV - 35kV
    HIGH_VOLTAGE = "high_voltage"    # 35kV - 138kV
    EXTRA_HIGH_VOLTAGE = "extra_high_voltage"  # > 138kV


class MaintenanceType(str, Enum):
    """Maintenance type enumeration."""
    PREVENTIVE = "preventive"
    PREDICTIVE = "predictive"
    CORRECTIVE = "corrective"
    EMERGENCY = "emergency"
    CONDITION_BASED = "condition_based"


# SQLAlchemy Models for Database

class ProductionEquipment(Base):
    """
    Base production equipment model.
    Stores common information for all production equipment.
    """
    __tablename__ = "production_equipment"
    
    equipment_id = Column(String(50), primary_key=True, index=True)
    equipment_type = Column(SQLEnum(EquipmentType), nullable=False, index=True)
    equipment_name = Column(String(255), nullable=False)
    manufacturer = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    serial_number = Column(String(100), unique=True, nullable=False, index=True)
    
    # Installation information
    installation_date = Column(DateTime, nullable=False)
    commissioning_date = Column(DateTime, nullable=True)
    warranty_expiry = Column(DateTime, nullable=True)
    expected_life_years = Column(Integer, nullable=True)
    
    # Location information
    substation_name = Column(String(100), nullable=False, index=True)
    bay_number = Column(String(20), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    elevation = Column(Float, nullable=True)
    
    # Technical specifications
    rated_voltage = Column(Float, nullable=False)  # kV
    rated_power = Column(Float, nullable=True)     # MVA or MW
    rated_current = Column(Float, nullable=True)   # A
    voltage_level = Column(SQLEnum(VoltageLevel), nullable=False, index=True)
    
    # Operational status
    status = Column(SQLEnum(EquipmentStatus), nullable=False, default=EquipmentStatus.OPERATIONAL, index=True)
    criticality_level = Column(Integer, nullable=False, default=3)  # 1=Critical, 5=Low
    
    # Maintenance information
    last_maintenance_date = Column(DateTime, nullable=True)
    next_maintenance_due = Column(DateTime, nullable=True, index=True)
    maintenance_interval_days = Column(Integer, nullable=True)
    
    # Documentation
    technical_specifications = Column(JSON, nullable=True)
    maintenance_procedures = Column(JSON, nullable=True)
    spare_parts_list = Column(JSON, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    created_by = Column(String(100), nullable=True)
    
    # Relationships
    measurements = relationship("EquipmentMeasurement", back_populates="equipment")
    maintenance_records = relationship("MaintenanceRecord", back_populates="equipment")
    condition_assessments = relationship("ConditionAssessment", back_populates="equipment")
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_equipment_substation_type', 'substation_name', 'equipment_type'),
        Index('idx_equipment_status_criticality', 'status', 'criticality_level'),
        Index('idx_equipment_maintenance_due', 'next_maintenance_due'),
    )


class Transformer(Base):
    """
    Transformer-specific model.
    Stores detailed information about power and distribution transformers.
    """
    __tablename__ = "transformers"
    
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), primary_key=True)
    transformer_type = Column(SQLEnum(TransformerType), nullable=False, index=True)
    
    # Electrical specifications
    primary_voltage = Column(Float, nullable=False)    # kV
    secondary_voltage = Column(Float, nullable=False)  # kV
    tertiary_voltage = Column(Float, nullable=True)   # kV (for 3-winding transformers)
    rated_mva = Column(Float, nullable=False)          # MVA
    impedance_percent = Column(Float, nullable=True)   # %
    
    # Physical specifications
    cooling_type = Column(String(20), nullable=False, default="ONAN")  # Oil Natural Air Natural
    insulation_type = Column(String(50), nullable=False, default="mineral_oil")
    tank_type = Column(String(20), nullable=False, default="conservator")
    
    # Tap changer information
    has_oltc = Column(Boolean, default=False)  # On-Load Tap Changer
    oltc_type = Column(String(50), nullable=True)
    tap_positions = Column(Integer, nullable=True)
    current_tap_position = Column(Integer, nullable=True)
    
    # Oil and insulation
    oil_volume = Column(Float, nullable=True)  # Liters
    oil_type = Column(String(50), nullable=True)
    last_oil_test_date = Column(DateTime, nullable=True)
    next_oil_test_due = Column(DateTime, nullable=True)
    
    # Bushings
    hv_bushing_type = Column(String(50), nullable=True)
    lv_bushing_type = Column(String(50), nullable=True)
    bushing_last_inspection = Column(DateTime, nullable=True)
    
    # Protection and monitoring
    buchholz_relay = Column(Boolean, default=True)
    pressure_relief_device = Column(Boolean, default=True)
    temperature_monitoring = Column(Boolean, default=True)
    dissolved_gas_monitoring = Column(Boolean, default=False)
    
    # Relationships
    equipment = relationship("ProductionEquipment", foreign_keys=[equipment_id])
    
    # Indexes
    __table_args__ = (
        Index('idx_transformer_type_mva', 'transformer_type', 'rated_mva'),
        Index('idx_transformer_oltc', 'has_oltc'),
    )


class Generator(Base):
    """
    Generator-specific model.
    Stores detailed information about generators and generation units.
    """
    __tablename__ = "generators"
    
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), primary_key=True)
    generator_type = Column(SQLEnum(GeneratorType), nullable=False, index=True)
    
    # Electrical specifications
    rated_mw = Column(Float, nullable=False)           # MW
    rated_mvar = Column(Float, nullable=True)          # MVAR
    power_factor = Column(Float, nullable=True)
    efficiency = Column(Float, nullable=True)          # %
    
    # Mechanical specifications
    rated_speed = Column(Float, nullable=False)        # RPM
    number_of_poles = Column(Integer, nullable=True)
    rotor_type = Column(String(20), nullable=True)     # salient_pole, cylindrical
    
    # Fuel system (for thermal generators)
    fuel_type = Column(String(50), nullable=True)      # diesel, gas, coal, etc.
    fuel_consumption_rate = Column(Float, nullable=True)  # L/h or m³/h
    fuel_tank_capacity = Column(Float, nullable=True)  # Liters or m³
    
    # Cooling system
    cooling_system_type = Column(String(50), nullable=True)  # air, water, hydrogen
    cooling_water_flow_rate = Column(Float, nullable=True)   # L/min
    
    # Excitation system
    excitation_type = Column(String(50), nullable=True)  # static, brushless, etc.
    avr_type = Column(String(50), nullable=True)         # Automatic Voltage Regulator
    
    # Governor system
    governor_type = Column(String(50), nullable=True)
    droop_setting = Column(Float, nullable=True)         # %
    
    # Operating parameters
    min_load_mw = Column(Float, nullable=True)
    max_load_mw = Column(Float, nullable=True)
    startup_time_minutes = Column(Integer, nullable=True)
    shutdown_time_minutes = Column(Integer, nullable=True)
    
    # Maintenance intervals
    running_hours = Column(Float, default=0.0)
    last_major_overhaul = Column(DateTime, nullable=True)
    next_major_overhaul_hours = Column(Float, nullable=True)
    
    # Relationships
    equipment = relationship("ProductionEquipment", foreign_keys=[equipment_id])
    
    # Indexes
    __table_args__ = (
        Index('idx_generator_type_mw', 'generator_type', 'rated_mw'),
        Index('idx_generator_fuel_type', 'fuel_type'),
    )


class TransmissionLine(Base):
    """
    Transmission line model.
    Stores information about high-voltage transmission lines.
    """
    __tablename__ = "transmission_lines"
    
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), primary_key=True)
    line_name = Column(String(100), nullable=False, index=True)
    
    # Line configuration
    circuit_configuration = Column(String(20), nullable=False)  # single, double, triple
    number_of_circuits = Column(Integer, nullable=False, default=1)
    conductor_type = Column(String(50), nullable=False)
    conductor_size = Column(String(20), nullable=False)  # ACSR, AAAC, etc.
    
    # Electrical parameters
    positive_sequence_resistance = Column(Float, nullable=True)  # Ohm/km
    positive_sequence_reactance = Column(Float, nullable=True)   # Ohm/km
    zero_sequence_resistance = Column(Float, nullable=True)      # Ohm/km
    zero_sequence_reactance = Column(Float, nullable=True)       # Ohm/km
    charging_current = Column(Float, nullable=True)              # A/km
    
    # Physical specifications
    line_length_km = Column(Float, nullable=False)
    tower_type = Column(String(50), nullable=True)
    number_of_towers = Column(Integer, nullable=True)
    ground_wire_type = Column(String(50), nullable=True)
    
    # Terminals
    from_substation = Column(String(100), nullable=False, index=True)
    to_substation = Column(String(100), nullable=False, index=True)
    from_bay = Column(String(20), nullable=True)
    to_bay = Column(String(20), nullable=True)
    
    # Operating limits
    thermal_rating_summer = Column(Float, nullable=True)  # MVA
    thermal_rating_winter = Column(Float, nullable=True)  # MVA
    emergency_rating = Column(Float, nullable=True)       # MVA
    
    # Right of way information
    right_of_way_width = Column(Float, nullable=True)     # meters
    easement_status = Column(String(50), nullable=True)
    environmental_constraints = Column(JSON, nullable=True)
    
    # Protection zones
    protection_zone_1_reach = Column(Float, nullable=True)  # % of line length
    protection_zone_2_reach = Column(Float, nullable=True)  # % of line length
    
    # Relationships
    equipment = relationship("ProductionEquipment", foreign_keys=[equipment_id])
    
    # Indexes
    __table_args__ = (
        Index('idx_transmission_line_substations', 'from_substation', 'to_substation'),
        Index('idx_transmission_line_voltage_length', 'rated_voltage', 'line_length_km'),
    )


class EquipmentMeasurement(Base):
    """
    Time-series measurement data for production equipment.
    Stores operational parameters and sensor readings.
    """
    __tablename__ = "equipment_measurements"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Electrical measurements
    voltage_l1 = Column(Float, nullable=True)
    voltage_l2 = Column(Float, nullable=True)
    voltage_l3 = Column(Float, nullable=True)
    current_l1 = Column(Float, nullable=True)
    current_l2 = Column(Float, nullable=True)
    current_l3 = Column(Float, nullable=True)
    active_power = Column(Float, nullable=True)      # MW
    reactive_power = Column(Float, nullable=True)    # MVAR
    apparent_power = Column(Float, nullable=True)    # MVA
    power_factor = Column(Float, nullable=True)
    frequency = Column(Float, nullable=True)         # Hz
    load_factor = Column(Float, nullable=True)       # 0-1 scale
    
    # Temperature measurements
    winding_temp_1 = Column(Float, nullable=True)    # °C
    winding_temp_2 = Column(Float, nullable=True)    # °C
    winding_temp_3 = Column(Float, nullable=True)    # °C
    oil_temp_top = Column(Float, nullable=True)      # °C
    oil_temp_bottom = Column(Float, nullable=True)   # °C
    ambient_temperature = Column(Float, nullable=True) # °C
    
    # Mechanical measurements
    vibration_x = Column(Float, nullable=True)        # mm/s
    vibration_y = Column(Float, nullable=True)        # mm/s
    vibration_z = Column(Float, nullable=True)        # mm/s
    bearing_temp_1 = Column(Float, nullable=True)    # °C
    bearing_temp_2 = Column(Float, nullable=True)    # °C
    
    # Gas analysis (for transformers)
    hydrogen_ppm = Column(Float, nullable=True)
    methane_ppm = Column(Float, nullable=True)
    ethane_ppm = Column(Float, nullable=True)
    ethylene_ppm = Column(Float, nullable=True)
    acetylene_ppm = Column(Float, nullable=True)
    carbon_monoxide_ppm = Column(Float, nullable=True)
    carbon_dioxide_ppm = Column(Float, nullable=True)
    
    # Insulation measurements
    insulation_resistance = Column(Float, nullable=True)  # MΩ
    polarization_index = Column(Float, nullable=True)
    tan_delta = Column(Float, nullable=True)              # %
    
    # Additional measurements (JSON for flexibility)
    additional_measurements = Column(JSON, nullable=True)
    
    # Data quality
    data_quality_score = Column(Float, nullable=True, default=1.0)
    measurement_source = Column(String(50), nullable=True)  # SCADA, manual, sensor
    
    # Metadata
    received_at = Column(DateTime, default=func.now())
    
    # Relationships
    equipment = relationship("ProductionEquipment", back_populates="measurements")
    
    # Indexes for time-series queries
    __table_args__ = (
        Index('idx_measurement_equipment_time', 'equipment_id', 'timestamp'),
        Index('idx_measurement_timestamp', 'timestamp'),
        Index('idx_measurement_source', 'measurement_source'),
    )


class MaintenanceRecord(Base):
    """
    Maintenance record model.
    Tracks all maintenance activities on production equipment.
    """
    __tablename__ = "maintenance_records"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    maintenance_id = Column(String(50), unique=True, nullable=False, index=True)
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), nullable=False, index=True)
    
    # Maintenance details
    maintenance_type = Column(SQLEnum(MaintenanceType), nullable=False, index=True)
    work_order_number = Column(String(50), nullable=True, index=True)
    description = Column(Text, nullable=False)
    
    # Scheduling
    scheduled_date = Column(DateTime, nullable=True)
    actual_start_date = Column(DateTime, nullable=True)
    actual_end_date = Column(DateTime, nullable=True)
    duration_hours = Column(Float, nullable=True)
    
    # Personnel
    technician_name = Column(String(100), nullable=True)
    supervisor_name = Column(String(100), nullable=True)
    contractor_name = Column(String(100), nullable=True)
    
    # Work performed
    work_performed = Column(Text, nullable=True)
    parts_replaced = Column(JSON, nullable=True)
    parts_cost = Column(Float, nullable=True)
    labor_cost = Column(Float, nullable=True)
    total_cost = Column(Float, nullable=True)
    
    # Results
    pre_maintenance_condition = Column(String(50), nullable=True)
    post_maintenance_condition = Column(String(50), nullable=True)
    test_results = Column(JSON, nullable=True)
    recommendations = Column(Text, nullable=True)
    
    # Next maintenance
    next_maintenance_due = Column(DateTime, nullable=True)
    next_maintenance_type = Column(String(50), nullable=True)
    
    # Documentation
    photos = Column(JSON, nullable=True)  # List of photo URLs
    documents = Column(JSON, nullable=True)  # List of document URLs
    
    # Status
    status = Column(String(20), nullable=False, default="completed")
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    created_by = Column(String(100), nullable=True)
    
    # Relationships
    equipment = relationship("ProductionEquipment", back_populates="maintenance_records")
    
    # Indexes
    __table_args__ = (
        Index('idx_maintenance_equipment_date', 'equipment_id', 'actual_start_date'),
        Index('idx_maintenance_type_status', 'maintenance_type', 'status'),
        Index('idx_maintenance_work_order', 'work_order_number'),
    )


class ConditionAssessment(Base):
    """
    Equipment condition assessment model.
    Stores periodic condition assessments for predictive maintenance.
    """
    __tablename__ = "condition_assessments"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    assessment_id = Column(String(50), unique=True, nullable=False, index=True)
    equipment_id = Column(String(50), ForeignKey("production_equipment.equipment_id"), nullable=False, index=True)
    
    # Assessment details
    assessment_date = Column(DateTime, nullable=False, index=True)
    assessment_type = Column(String(50), nullable=False)  # routine, detailed, emergency
    assessor_name = Column(String(100), nullable=False)
    
    # Overall condition
    overall_condition_score = Column(Float, nullable=False)  # 1-10 scale
    health_index = Column(Float, nullable=True)  # 0-1 scale
    remaining_life_years = Column(Float, nullable=True)
    
    # Component assessments
    electrical_condition = Column(Float, nullable=True)    # 1-10 scale
    mechanical_condition = Column(Float, nullable=True)    # 1-10 scale
    structural_condition = Column(Float, nullable=True)    # 1-10 scale
    insulation_condition = Column(Float, nullable=True)    # 1-10 scale
    
    # Risk assessment
    failure_probability = Column(Float, nullable=True)     # 0-1 scale
    consequence_of_failure = Column(Float, nullable=True)  # 1-10 scale
    risk_score = Column(Float, nullable=True)              # probability × consequence
    
    # Findings and recommendations
    key_findings = Column(Text, nullable=True)
    defects_identified = Column(JSON, nullable=True)
    immediate_actions = Column(Text, nullable=True)
    recommended_actions = Column(JSON, nullable=True)
    
    # Test results
    electrical_tests = Column(JSON, nullable=True)
    mechanical_tests = Column(JSON, nullable=True)
    oil_analysis_results = Column(JSON, nullable=True)
    thermography_results = Column(JSON, nullable=True)
    
    # Next assessment
    next_assessment_due = Column(DateTime, nullable=True)
    next_assessment_type = Column(String(50), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    equipment = relationship("ProductionEquipment", back_populates="condition_assessments")
    
    # Indexes
    __table_args__ = (
        Index('idx_assessment_equipment_date', 'equipment_id', 'assessment_date'),
        Index('idx_assessment_condition_score', 'overall_condition_score'),
        Index('idx_assessment_risk_score', 'risk_score'),
    )


# Pydantic Models for API and Validation

class EquipmentCreate(BaseModel):
    """Pydantic model for creating production equipment."""
    
    equipment_id: str = Field(..., min_length=1, max_length=50)
    equipment_type: EquipmentType = Field(...)
    equipment_name: str = Field(..., min_length=1, max_length=255)
    manufacturer: str = Field(..., min_length=1, max_length=100)
    model: str = Field(..., min_length=1, max_length=100)
    serial_number: str = Field(..., min_length=1, max_length=100)
    
    installation_date: datetime = Field(...)
    commissioning_date: Optional[datetime] = Field(None)
    warranty_expiry: Optional[datetime] = Field(None)
    expected_life_years: Optional[int] = Field(None, gt=0)
    
    substation_name: str = Field(..., min_length=1, max_length=100)
    bay_number: Optional[str] = Field(None, max_length=20)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    elevation: Optional[float] = Field(None)
    
    rated_voltage: float = Field(..., gt=0)
    rated_power: Optional[float] = Field(None, gt=0)
    rated_current: Optional[float] = Field(None, gt=0)
    voltage_level: VoltageLevel = Field(...)
    
    criticality_level: int = Field(3, ge=1, le=5)
    maintenance_interval_days: Optional[int] = Field(None, gt=0)
    
    technical_specifications: Optional[Dict[str, Any]] = Field(None)
    maintenance_procedures: Optional[Dict[str, Any]] = Field(None)
    spare_parts_list: Optional[Dict[str, Any]] = Field(None)


class TransformerCreate(BaseModel):
    """Pydantic model for creating transformer-specific data."""
    
    equipment_id: str = Field(...)
    transformer_type: TransformerType = Field(...)
    
    primary_voltage: float = Field(..., gt=0)
    secondary_voltage: float = Field(..., gt=0)
    tertiary_voltage: Optional[float] = Field(None, gt=0)
    rated_mva: float = Field(..., gt=0)
    impedance_percent: Optional[float] = Field(None, gt=0)
    
    cooling_type: str = Field("ONAN")
    insulation_type: str = Field("mineral_oil")
    tank_type: str = Field("conservator")
    
    has_oltc: bool = Field(False)
    oltc_type: Optional[str] = Field(None)
    tap_positions: Optional[int] = Field(None, gt=0)
    current_tap_position: Optional[int] = Field(None)
    
    oil_volume: Optional[float] = Field(None, gt=0)
    oil_type: Optional[str] = Field(None)


class GeneratorCreate(BaseModel):
    """Pydantic model for creating generator-specific data."""
    
    equipment_id: str = Field(...)
    generator_type: GeneratorType = Field(...)
    
    rated_mw: float = Field(..., gt=0)
    rated_mvar: Optional[float] = Field(None, gt=0)
    power_factor: Optional[float] = Field(None, ge=0, le=1)
    efficiency: Optional[float] = Field(None, gt=0, le=100)
    
    rated_speed: float = Field(..., gt=0)
    number_of_poles: Optional[int] = Field(None, gt=0)
    rotor_type: Optional[str] = Field(None)
    
    fuel_type: Optional[str] = Field(None)
    fuel_consumption_rate: Optional[float] = Field(None, gt=0)
    fuel_tank_capacity: Optional[float] = Field(None, gt=0)
    
    min_load_mw: Optional[float] = Field(None, ge=0)
    max_load_mw: Optional[float] = Field(None, gt=0)
    startup_time_minutes: Optional[int] = Field(None, gt=0)


class TransmissionLineCreate(BaseModel):
    """Pydantic model for creating transmission line data."""
    
    equipment_id: str = Field(...)
    line_name: str = Field(..., min_length=1, max_length=100)
    
    circuit_configuration: str = Field(...)
    number_of_circuits: int = Field(1, gt=0)
    conductor_type: str = Field(...)
    conductor_size: str = Field(...)
    
    line_length_km: float = Field(..., gt=0)
    tower_type: Optional[str] = Field(None)
    number_of_towers: Optional[int] = Field(None, gt=0)
    
    from_substation: str = Field(..., min_length=1, max_length=100)
    to_substation: str = Field(..., min_length=1, max_length=100)
    from_bay: Optional[str] = Field(None)
    to_bay: Optional[str] = Field(None)
    
    thermal_rating_summer: Optional[float] = Field(None, gt=0)
    thermal_rating_winter: Optional[float] = Field(None, gt=0)
    emergency_rating: Optional[float] = Field(None, gt=0)


class EquipmentMeasurementCreate(BaseModel):
    """Pydantic model for creating equipment measurements."""
    
    equipment_id: str = Field(...)
    timestamp: datetime = Field(...)
    
    # Electrical measurements
    voltage_l1: Optional[float] = Field(None, gt=0)
    voltage_l2: Optional[float] = Field(None, gt=0)
    voltage_l3: Optional[float] = Field(None, gt=0)
    current_l1: Optional[float] = Field(None, ge=0)
    current_l2: Optional[float] = Field(None, ge=0)
    current_l3: Optional[float] = Field(None, ge=0)
    active_power: Optional[float] = Field(None)
    reactive_power: Optional[float] = Field(None)
    frequency: Optional[float] = Field(None, gt=0)
    load_factor: Optional[float] = Field(None, ge=0, le=1)
    
    # Temperature measurements
    winding_temp_1: Optional[float] = Field(None)
    winding_temp_2: Optional[float] = Field(None)
    oil_temp_top: Optional[float] = Field(None)
    ambient_temperature: Optional[float] = Field(None)
    
    # Mechanical measurements
    vibration_x: Optional[float] = Field(None, ge=0)
    vibration_y: Optional[float] = Field(None, ge=0)
    vibration_z: Optional[float] = Field(None, ge=0)
    
    # Additional measurements
    additional_measurements: Optional[Dict[str, Any]] = Field(None)
    measurement_source: str = Field("SCADA")


class MaintenanceRecordCreate(BaseModel):
    """Pydantic model for creating maintenance records."""
    
    equipment_id: str = Field(...)
    maintenance_type: MaintenanceType = Field(...)
    work_order_number: Optional[str] = Field(None)
    description: str = Field(..., min_length=1)
    
    scheduled_date: Optional[datetime] = Field(None)
    actual_start_date: Optional[datetime] = Field(None)
    actual_end_date: Optional[datetime] = Field(None)
    
    technician_name: Optional[str] = Field(None)
    supervisor_name: Optional[str] = Field(None)
    contractor_name: Optional[str] = Field(None)
    
    work_performed: Optional[str] = Field(None)
    parts_replaced: Optional[List[Dict[str, Any]]] = Field(None)
    parts_cost: Optional[float] = Field(None, ge=0)
    labor_cost: Optional[float] = Field(None, ge=0)
    total_cost: Optional[float] = Field(None, ge=0)
    
    recommendations: Optional[str] = Field(None)


class ConditionAssessmentCreate(BaseModel):
    """Pydantic model for creating condition assessments."""
    
    equipment_id: str = Field(...)
    assessment_date: datetime = Field(...)
    assessment_type: str = Field(...)
    assessor_name: str = Field(..., min_length=1)
    
    overall_condition_score: float = Field(..., ge=1, le=10)
    health_index: Optional[float] = Field(None, ge=0, le=1)
    remaining_life_years: Optional[float] = Field(None, gt=0)
    
    electrical_condition: Optional[float] = Field(None, ge=1, le=10)
    mechanical_condition: Optional[float] = Field(None, ge=1, le=10)
    structural_condition: Optional[float] = Field(None, ge=1, le=10)
    insulation_condition: Optional[float] = Field(None, ge=1, le=10)
    
    failure_probability: Optional[float] = Field(None, ge=0, le=1)
    consequence_of_failure: Optional[float] = Field(None, ge=1, le=10)
    
    key_findings: Optional[str] = Field(None)
    immediate_actions: Optional[str] = Field(None)
    recommended_actions: Optional[List[Dict[str, Any]]] = Field(None)


class EquipmentInfo(BaseModel):
    """Pydantic model for equipment information response."""
    
    equipment_id: str
    equipment_type: EquipmentType
    equipment_name: str
    manufacturer: str
    model: str
    serial_number: str
    
    installation_date: datetime
    substation_name: str
    rated_voltage: float
    voltage_level: VoltageLevel
    status: EquipmentStatus
    criticality_level: int
    
    last_maintenance_date: Optional[datetime]
    next_maintenance_due: Optional[datetime]
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True