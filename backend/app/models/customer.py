"""
Customer profile and segmentation models for SATAC-IA system.
Implements customer demographics, preferences, and behavioral segmentation.
"""

from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, JSON, ForeignKey, Index, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, validator, Field
from enum import Enum

from ..db.postgres import Base


class CustomerType(str, Enum):
    """Customer type enumeration."""
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"
    GOVERNMENT = "government"
    AGRICULTURAL = "agricultural"


class ConnectionType(str, Enum):
    """Connection type enumeration."""
    SINGLE_PHASE = "single_phase"
    THREE_PHASE = "three_phase"
    HIGH_VOLTAGE = "high_voltage"


class BehaviorSegment(str, Enum):
    """Customer behavior segment enumeration."""
    LOW_CONSUMER = "low_consumer"
    MODERATE_CONSUMER = "moderate_consumer"
    HIGH_CONSUMER = "high_consumer"
    VARIABLE_CONSUMER = "variable_consumer"
    PEAK_CONSUMER = "peak_consumer"
    OFF_PEAK_CONSUMER = "off_peak_consumer"
    SEASONAL_CONSUMER = "seasonal_consumer"
    EFFICIENT_CONSUMER = "efficient_consumer"


class NotificationChannel(str, Enum):
    """Notification channel enumeration."""
    SMS = "sms"
    EMAIL = "email"
    PUSH = "push"
    VOICE = "voice"


class NotificationFrequency(str, Enum):
    """Notification frequency enumeration."""
    IMMEDIATE = "immediate"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    NEVER = "never"


# SQLAlchemy Models for Database

class Customer(Base):
    """
    Customer profile model.
    Stores customer demographic information and account details.
    """
    __tablename__ = "customers"
    
    customer_id = Column(String(50), primary_key=True, index=True)
    account_number = Column(String(50), unique=True, nullable=False, index=True)
    
    # Personal information
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    phone_number = Column(String(20), nullable=True, index=True)
    email = Column(String(255), nullable=True, index=True)
    national_id = Column(String(50), nullable=True, unique=True)
    
    # Address information
    address_line1 = Column(String(255), nullable=False)
    address_line2 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=False)
    region = Column(String(100), nullable=False)
    postal_code = Column(String(20), nullable=True)
    country = Column(String(100), default="Guinea")
    
    # Location coordinates
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    
    # Customer classification
    customer_type = Column(SQLEnum(CustomerType), nullable=False, default=CustomerType.RESIDENTIAL)
    connection_type = Column(SQLEnum(ConnectionType), nullable=False, default=ConnectionType.SINGLE_PHASE)
    tariff_category = Column(String(50), nullable=False, default="standard")
    
    # Account status
    is_active = Column(Boolean, default=True)
    registration_date = Column(DateTime, default=func.now())
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Billing information
    billing_cycle = Column(String(20), default="monthly")
    payment_method = Column(String(50), nullable=True)
    credit_limit = Column(Float, nullable=True)
    
    # Relationships
    meters = relationship("CustomerMeter", back_populates="customer")
    preferences = relationship("CustomerPreferences", back_populates="customer", uselist=False)
    consumption_profile = relationship("CustomerConsumptionProfile", back_populates="customer", uselist=False)
    segmentation = relationship("CustomerSegmentation", back_populates="customer", uselist=False)
    
    # Indexes for performance
    __table_args__ = (
        Index('idx_customer_type_region', 'customer_type', 'region'),
        Index('idx_customer_location', 'latitude', 'longitude'),
        Index('idx_customer_active', 'is_active'),
    )


class CustomerMeter(Base):
    """
    Customer-meter relationship mapping.
    Links customers to their associated meters.
    """
    __tablename__ = "customer_meters"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False, index=True)
    meter_id = Column(String(50), ForeignKey("meters.meter_id"), nullable=False, index=True)
    
    # Relationship details
    installation_date = Column(DateTime, nullable=False)
    removal_date = Column(DateTime, nullable=True)
    is_primary = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    
    # Installation details
    installation_location = Column(String(255), nullable=True)
    installer_name = Column(String(100), nullable=True)
    installation_notes = Column(String(500), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    customer = relationship("Customer", back_populates="meters")
    meter = relationship("Meter")
    
    # Indexes
    __table_args__ = (
        Index('idx_customer_meter_active', 'customer_id', 'is_active'),
        Index('idx_meter_customer_active', 'meter_id', 'is_active'),
    )


class CustomerPreferences(Base):
    """
    Customer notification and communication preferences.
    Stores customer preferences for alerts and communications.
    """
    __tablename__ = "customer_preferences"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False, unique=True, index=True)
    
    # Notification preferences
    preferred_language = Column(String(10), default="fr")  # French default for Guinea
    timezone = Column(String(50), default="Africa/Conakry")
    
    # Communication channels
    sms_enabled = Column(Boolean, default=True)
    email_enabled = Column(Boolean, default=False)
    push_enabled = Column(Boolean, default=True)
    voice_enabled = Column(Boolean, default=False)
    
    # Notification frequencies
    consumption_alerts = Column(SQLEnum(NotificationFrequency), default=NotificationFrequency.DAILY)
    billing_alerts = Column(SQLEnum(NotificationFrequency), default=NotificationFrequency.MONTHLY)
    maintenance_alerts = Column(SQLEnum(NotificationFrequency), default=NotificationFrequency.IMMEDIATE)
    fraud_alerts = Column(SQLEnum(NotificationFrequency), default=NotificationFrequency.IMMEDIATE)
    outage_alerts = Column(SQLEnum(NotificationFrequency), default=NotificationFrequency.IMMEDIATE)
    
    # Quiet hours
    quiet_hours_start = Column(String(5), default="22:00")  # HH:MM format
    quiet_hours_end = Column(String(5), default="07:00")
    
    # Marketing preferences
    marketing_consent = Column(Boolean, default=False)
    data_sharing_consent = Column(Boolean, default=False)
    
    # Consumption thresholds
    high_consumption_threshold = Column(Float, nullable=True)  # kWh per day
    unusual_pattern_sensitivity = Column(Float, default=0.8)  # 0.0 to 1.0
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    customer = relationship("Customer", back_populates="preferences")


class CustomerConsumptionProfile(Base):
    """
    Customer consumption profile and patterns.
    Stores analyzed consumption behavior and patterns.
    """
    __tablename__ = "customer_consumption_profiles"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False, unique=True, index=True)
    
    # Basic consumption statistics
    avg_daily_consumption = Column(Float, nullable=True)  # kWh
    avg_monthly_consumption = Column(Float, nullable=True)  # kWh
    peak_consumption = Column(Float, nullable=True)  # kW
    min_consumption = Column(Float, nullable=True)  # kW
    
    # Consumption patterns
    peak_hours = Column(JSON, nullable=True)  # List of peak consumption hours
    consumption_variability = Column(Float, nullable=True)  # Coefficient of variation
    seasonal_pattern = Column(JSON, nullable=True)  # Monthly consumption patterns
    weekly_pattern = Column(JSON, nullable=True)  # Day-of-week patterns
    
    # Load profile characteristics
    load_factor = Column(Float, nullable=True)  # Average load / Peak load
    demand_factor = Column(Float, nullable=True)  # Maximum demand / Connected load
    diversity_factor = Column(Float, nullable=True)  # Sum of individual peaks / Group peak
    
    # Efficiency metrics
    consumption_efficiency_score = Column(Float, nullable=True)  # 0.0 to 1.0
    energy_waste_indicator = Column(Float, nullable=True)  # Estimated waste percentage
    
    # Behavioral indicators
    usage_consistency = Column(Float, nullable=True)  # How consistent usage patterns are
    response_to_pricing = Column(Float, nullable=True)  # Response to time-of-use pricing
    conservation_behavior = Column(Float, nullable=True)  # Conservation behavior score
    
    # Analysis metadata
    profile_confidence = Column(Float, default=0.0)  # Confidence in profile accuracy
    last_analysis_date = Column(DateTime, nullable=True)
    data_points_used = Column(Integer, default=0)
    analysis_period_days = Column(Integer, default=30)
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    customer = relationship("Customer", back_populates="consumption_profile")


class CustomerSegmentation(Base):
    """
    Customer behavioral segmentation.
    Stores customer segment assignments and characteristics.
    """
    __tablename__ = "customer_segmentation"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String(50), ForeignKey("customers.customer_id"), nullable=False, unique=True, index=True)
    
    # Primary segmentation
    behavior_segment = Column(SQLEnum(BehaviorSegment), nullable=False, index=True)
    segment_confidence = Column(Float, default=0.0)  # 0.0 to 1.0
    
    # Consumption-based segments
    consumption_tier = Column(String(20), nullable=True)  # low, medium, high, very_high
    consumption_percentile = Column(Float, nullable=True)  # 0.0 to 100.0
    
    # Time-based segments
    peak_usage_segment = Column(String(20), nullable=True)  # morning, afternoon, evening, night
    weekend_behavior = Column(String(20), nullable=True)  # similar, different, higher, lower
    
    # Economic segments
    price_sensitivity = Column(Float, nullable=True)  # 0.0 to 1.0
    payment_behavior = Column(String(20), nullable=True)  # prompt, delayed, irregular
    
    # Engagement segments
    app_usage_level = Column(String(20), nullable=True)  # high, medium, low, none
    alert_responsiveness = Column(Float, nullable=True)  # 0.0 to 1.0
    conservation_participation = Column(Float, nullable=True)  # 0.0 to 1.0
    
    # Demographic segments
    household_size_estimate = Column(Integer, nullable=True)
    appliance_ownership_score = Column(Float, nullable=True)  # Estimated appliance ownership
    
    # Segmentation metadata
    segmentation_algorithm = Column(String(50), default="kmeans")
    last_segmentation_date = Column(DateTime, nullable=True)
    segment_stability = Column(Float, nullable=True)  # How stable the segment assignment is
    
    # Custom segments
    custom_segments = Column(JSON, nullable=True)  # Additional custom segmentation
    
    # Metadata
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    # Relationships
    customer = relationship("Customer", back_populates="segmentation")
    
    # Indexes
    __table_args__ = (
        Index('idx_segment_behavior', 'behavior_segment'),
        Index('idx_segment_tier', 'consumption_tier'),
    )


# Pydantic Models for API and Validation

class CustomerCreate(BaseModel):
    """Pydantic model for creating customer profiles."""
    
    customer_id: str = Field(..., min_length=1, max_length=50, description="Unique customer identifier")
    account_number: str = Field(..., min_length=1, max_length=50, description="Customer account number")
    
    first_name: str = Field(..., min_length=1, max_length=100, description="Customer first name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Customer last name")
    phone_number: Optional[str] = Field(None, max_length=20, description="Phone number")
    email: Optional[str] = Field(None, max_length=255, description="Email address")
    national_id: Optional[str] = Field(None, max_length=50, description="National ID number")
    
    address_line1: str = Field(..., min_length=1, max_length=255, description="Primary address")
    address_line2: Optional[str] = Field(None, max_length=255, description="Secondary address")
    city: str = Field(..., min_length=1, max_length=100, description="City")
    region: str = Field(..., min_length=1, max_length=100, description="Region")
    postal_code: Optional[str] = Field(None, max_length=20, description="Postal code")
    
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude coordinate")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude coordinate")
    
    customer_type: CustomerType = Field(CustomerType.RESIDENTIAL, description="Customer type")
    connection_type: ConnectionType = Field(ConnectionType.SINGLE_PHASE, description="Connection type")
    tariff_category: str = Field("standard", description="Tariff category")
    
    billing_cycle: str = Field("monthly", description="Billing cycle")
    payment_method: Optional[str] = Field(None, description="Preferred payment method")
    credit_limit: Optional[float] = Field(None, ge=0, description="Credit limit")
    
    @validator('email')
    def validate_email(cls, v):
        if v and '@' not in v:
            raise ValueError('Invalid email format')
        return v
    
    @validator('phone_number')
    def validate_phone(cls, v):
        if v and not v.replace('+', '').replace('-', '').replace(' ', '').isdigit():
            raise ValueError('Phone number must contain only digits, spaces, hyphens, and plus sign')
        return v


class CustomerMeterAssignment(BaseModel):
    """Pydantic model for customer-meter assignments."""
    
    customer_id: str = Field(..., description="Customer identifier")
    meter_id: str = Field(..., description="Meter identifier")
    installation_date: datetime = Field(..., description="Installation date")
    is_primary: bool = Field(True, description="Whether this is the primary meter")
    installation_location: Optional[str] = Field(None, description="Installation location details")
    installer_name: Optional[str] = Field(None, description="Installer name")
    installation_notes: Optional[str] = Field(None, description="Installation notes")


class CustomerPreferencesUpdate(BaseModel):
    """Pydantic model for updating customer preferences."""
    
    preferred_language: Optional[str] = Field("fr", description="Preferred language code")
    timezone: Optional[str] = Field("Africa/Conakry", description="Customer timezone")
    
    sms_enabled: Optional[bool] = Field(True, description="Enable SMS notifications")
    email_enabled: Optional[bool] = Field(False, description="Enable email notifications")
    push_enabled: Optional[bool] = Field(True, description="Enable push notifications")
    voice_enabled: Optional[bool] = Field(False, description="Enable voice notifications")
    
    consumption_alerts: Optional[NotificationFrequency] = Field(NotificationFrequency.DAILY)
    billing_alerts: Optional[NotificationFrequency] = Field(NotificationFrequency.MONTHLY)
    maintenance_alerts: Optional[NotificationFrequency] = Field(NotificationFrequency.IMMEDIATE)
    fraud_alerts: Optional[NotificationFrequency] = Field(NotificationFrequency.IMMEDIATE)
    outage_alerts: Optional[NotificationFrequency] = Field(NotificationFrequency.IMMEDIATE)
    
    quiet_hours_start: Optional[str] = Field("22:00", pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    quiet_hours_end: Optional[str] = Field("07:00", pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
    
    marketing_consent: Optional[bool] = Field(False, description="Marketing consent")
    data_sharing_consent: Optional[bool] = Field(False, description="Data sharing consent")
    
    high_consumption_threshold: Optional[float] = Field(None, ge=0, description="High consumption threshold in kWh/day")
    unusual_pattern_sensitivity: Optional[float] = Field(0.8, ge=0, le=1, description="Unusual pattern sensitivity")


class CustomerSegmentationData(BaseModel):
    """Pydantic model for customer segmentation data."""
    
    behavior_segment: BehaviorSegment = Field(..., description="Primary behavior segment")
    segment_confidence: float = Field(..., ge=0, le=1, description="Segmentation confidence")
    
    consumption_tier: Optional[str] = Field(None, description="Consumption tier")
    consumption_percentile: Optional[float] = Field(None, ge=0, le=100, description="Consumption percentile")
    
    peak_usage_segment: Optional[str] = Field(None, description="Peak usage time segment")
    weekend_behavior: Optional[str] = Field(None, description="Weekend behavior pattern")
    
    price_sensitivity: Optional[float] = Field(None, ge=0, le=1, description="Price sensitivity score")
    payment_behavior: Optional[str] = Field(None, description="Payment behavior pattern")
    
    app_usage_level: Optional[str] = Field(None, description="App usage level")
    alert_responsiveness: Optional[float] = Field(None, ge=0, le=1, description="Alert responsiveness score")
    conservation_participation: Optional[float] = Field(None, ge=0, le=1, description="Conservation participation score")
    
    household_size_estimate: Optional[int] = Field(None, ge=1, description="Estimated household size")
    appliance_ownership_score: Optional[float] = Field(None, ge=0, le=1, description="Appliance ownership score")
    
    segmentation_algorithm: str = Field("kmeans", description="Segmentation algorithm used")
    custom_segments: Optional[Dict[str, Any]] = Field(None, description="Custom segmentation data")


class CustomerInfo(BaseModel):
    """Pydantic model for customer information response."""
    
    customer_id: str
    account_number: str
    first_name: str
    last_name: str
    phone_number: Optional[str]
    email: Optional[str]
    
    address_line1: str
    city: str
    region: str
    customer_type: CustomerType
    connection_type: ConnectionType
    tariff_category: str
    
    is_active: bool
    registration_date: datetime
    last_updated: datetime
    
    # Related data
    meter_count: Optional[int] = None
    behavior_segment: Optional[BehaviorSegment] = None
    avg_monthly_consumption: Optional[float] = None
    
    class Config:
        from_attributes = True


class CustomerConsumptionSummary(BaseModel):
    """Pydantic model for customer consumption summary."""
    
    customer_id: str
    avg_daily_consumption: Optional[float]
    avg_monthly_consumption: Optional[float]
    peak_consumption: Optional[float]
    consumption_variability: Optional[float]
    load_factor: Optional[float]
    consumption_efficiency_score: Optional[float]
    behavior_segment: Optional[BehaviorSegment]
    consumption_tier: Optional[str]
    last_analysis_date: Optional[datetime]
    
    class Config:
        from_attributes = True