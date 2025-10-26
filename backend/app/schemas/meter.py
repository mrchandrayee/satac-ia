"""
Pydantic schemas for meter management API endpoints.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator

from ..models.meter import MeterStatus as MeterStatusEnum


class MeterRegistrationRequest(BaseModel):
    """Request schema for registering a new meter."""
    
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
    network_address: Optional[str] = Field(None, max_length=100, description="Network address")
    sampling_rate_seconds: int = Field(60, gt=0, description="Sampling rate in seconds")
    
    @validator('meter_id')
    def validate_meter_id(cls, v):
        if not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError('Meter ID must contain only alphanumeric characters, hyphens, and underscores')
        return v


class MeterUpdateRequest(BaseModel):
    """Request schema for updating meter information."""
    
    firmware_version: Optional[str] = Field(None, min_length=1, max_length=50)
    status: Optional[str] = None
    
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    address: Optional[str] = Field(None, max_length=500)
    zone: Optional[str] = Field(None, max_length=100)
    
    communication_type: Optional[str] = None
    sim_card_number: Optional[str] = Field(None, max_length=20)
    network_address: Optional[str] = Field(None, max_length=100)
    sampling_rate_seconds: Optional[int] = Field(None, gt=0)
    
    last_maintenance: Optional[datetime] = None
    calibration_due_date: Optional[datetime] = None
    next_maintenance_date: Optional[datetime] = None


class MeterConfigurationRequest(BaseModel):
    """Request schema for meter configuration updates."""
    
    sampling_rate_seconds: Optional[int] = Field(None, gt=0, le=3600, description="Sampling rate in seconds")
    communication_protocol: Optional[str] = Field(None, description="Communication protocol")
    network_address: Optional[str] = Field(None, max_length=100, description="Network address")
    
    # Configuration parameters
    voltage_threshold_high: Optional[float] = Field(None, gt=0, description="High voltage threshold")
    voltage_threshold_low: Optional[float] = Field(None, gt=0, description="Low voltage threshold")
    current_threshold_high: Optional[float] = Field(None, gt=0, description="High current threshold")
    
    # Tamper detection settings
    tamper_sensitivity: Optional[float] = Field(None, ge=0, le=1, description="Tamper detection sensitivity")
    
    # Data transmission settings
    transmission_interval_minutes: Optional[int] = Field(None, gt=0, le=1440, description="Data transmission interval")
    batch_size: Optional[int] = Field(None, gt=0, le=1000, description="Batch size for data transmission")


class MeterResponse(BaseModel):
    """Response schema for meter information."""
    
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
    
    # Additional computed fields
    days_since_maintenance: Optional[int] = None
    communication_quality: Optional[float] = None
    last_reading_time: Optional[datetime] = None
    
    model_config = {"from_attributes": True}


class MeterStatusResponse(BaseModel):
    """Response schema for meter status information."""
    
    meter_id: str
    timestamp: datetime
    
    tamper_detected: bool
    tamper_type: Optional[str]
    
    signal_strength: Optional[float]
    communication_errors: int
    last_successful_communication: Optional[datetime]
    
    battery_level: Optional[float]
    internal_temperature: Optional[float]
    memory_usage: Optional[float]
    
    diagnostic_flags: Optional[Dict[str, Any]]
    error_codes: Optional[List[str]]
    
    model_config = {"from_attributes": True}


class MeterListResponse(BaseModel):
    """Response schema for meter list with pagination."""
    
    meters: List[MeterResponse]
    total_count: int
    page: int
    page_size: int
    total_pages: int


class MeterSearchRequest(BaseModel):
    """Request schema for meter search."""
    
    search_term: Optional[str] = Field(None, description="Search term for meter ID, serial, or address")
    zone: Optional[str] = None
    status: Optional[str] = None
    manufacturer: Optional[str] = None
    communication_type: Optional[str] = None
    limit: int = Field(50, ge=1, le=100, description="Maximum number of results")


class MeterHealthResponse(BaseModel):
    """Response schema for meter health information."""
    
    meter_id: str
    health_score: float
    health_status: str  # good, warning, critical
    
    # Health indicators
    communication_health: float
    data_quality_health: float
    hardware_health: float
    
    # Issues
    recent_issues: List[str]
    recommendations: List[str]
    
    last_assessment: datetime


class MeterMaintenanceResponse(BaseModel):
    """Response schema for meter maintenance information."""
    
    meter_id: str
    last_maintenance: Optional[datetime]
    next_maintenance_date: Optional[datetime]
    calibration_due_date: Optional[datetime]
    
    days_since_maintenance: Optional[int]
    days_until_maintenance: Optional[int]
    maintenance_priority: str  # low, medium, high, critical
    
    maintenance_history_count: int
    average_maintenance_interval_days: Optional[int]