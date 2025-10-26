"""
Pydantic schemas for customer management API endpoints.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, validator

from ..models.customer import (
    CustomerType, ConnectionType, BehaviorSegment, 
    NotificationFrequency, NotificationChannel
)


class CustomerCreateRequest(BaseModel):
    """Request schema for creating a new customer."""
    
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


class CustomerUpdateRequest(BaseModel):
    """Request schema for updating customer information."""
    
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    phone_number: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=255)
    
    address_line1: Optional[str] = Field(None, min_length=1, max_length=255)
    address_line2: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, min_length=1, max_length=100)
    region: Optional[str] = Field(None, min_length=1, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    
    customer_type: Optional[CustomerType] = None
    connection_type: Optional[ConnectionType] = None
    tariff_category: Optional[str] = None
    
    billing_cycle: Optional[str] = None
    payment_method: Optional[str] = None
    credit_limit: Optional[float] = Field(None, ge=0)


class CustomerMeterAssignmentRequest(BaseModel):
    """Request schema for assigning a meter to a customer."""
    
    meter_id: str = Field(..., description="Meter identifier")
    installation_date: datetime = Field(..., description="Installation date")
    is_primary: bool = Field(True, description="Whether this is the primary meter")
    installation_location: Optional[str] = Field(None, description="Installation location details")
    installer_name: Optional[str] = Field(None, description="Installer name")
    installation_notes: Optional[str] = Field(None, description="Installation notes")


class CustomerPreferencesRequest(BaseModel):
    """Request schema for updating customer preferences."""
    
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


class NotificationChannelPreferences(BaseModel):
    """Schema for notification channel preferences."""
    
    channel: NotificationChannel = Field(..., description="Notification channel")
    enabled: bool = Field(True, description="Whether the channel is enabled")
    verified: bool = Field(False, description="Whether the channel is verified")
    contact_info: Optional[str] = Field(None, description="Contact information for the channel")


class NotificationTypePreferences(BaseModel):
    """Schema for notification type preferences."""
    
    notification_type: str = Field(..., description="Type of notification")
    frequency: NotificationFrequency = Field(..., description="Notification frequency")
    channels: List[NotificationChannel] = Field(default_factory=list, description="Preferred channels for this notification type")
    enabled: bool = Field(True, description="Whether this notification type is enabled")


class CommunicationOptInRequest(BaseModel):
    """Request schema for communication opt-in/opt-out management."""
    
    communication_type: str = Field(..., description="Type of communication (alerts, marketing, surveys, etc.)")
    opt_in: bool = Field(..., description="Whether to opt in (True) or opt out (False)")
    channels: Optional[List[NotificationChannel]] = Field(None, description="Specific channels to opt in/out for")
    reason: Optional[str] = Field(None, description="Reason for opting out")


class PreferencesBulkUpdateRequest(BaseModel):
    """Request schema for bulk preference updates."""
    
    notification_channels: Optional[List[NotificationChannelPreferences]] = None
    notification_types: Optional[List[NotificationTypePreferences]] = None
    communication_opt_ins: Optional[Dict[str, bool]] = Field(None, description="Communication type opt-in status")
    global_opt_out: Optional[bool] = Field(None, description="Global opt-out from all communications")


class CustomerPreferencesDetailedResponse(BaseModel):
    """Detailed response schema for customer preferences."""
    
    customer_id: str
    preferred_language: str
    timezone: str
    
    # Channel preferences
    notification_channels: List[NotificationChannelPreferences]
    
    # Notification type preferences
    notification_types: List[NotificationTypePreferences]
    
    # Communication opt-ins
    communication_opt_ins: Dict[str, bool] = Field(default_factory=dict)
    global_opt_out: bool = Field(False, description="Global opt-out status")
    
    # Quiet hours
    quiet_hours_start: str
    quiet_hours_end: str
    
    # Consent management
    marketing_consent: bool
    data_sharing_consent: bool
    consent_timestamp: Optional[datetime] = None
    
    # Consumption preferences
    high_consumption_threshold: Optional[float]
    unusual_pattern_sensitivity: float
    
    # Metadata
    created_at: datetime
    updated_at: datetime
    
    model_config = {"from_attributes": True}


class CustomerResponse(BaseModel):
    """Response schema for customer information."""
    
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
    
    # Related data counts
    meter_count: Optional[int] = None
    behavior_segment: Optional[BehaviorSegment] = None
    avg_monthly_consumption: Optional[float] = None
    
    model_config = {"from_attributes": True}


class CustomerMeterResponse(BaseModel):
    """Response schema for customer-meter assignments."""
    
    id: int
    customer_id: str
    meter_id: str
    installation_date: datetime
    removal_date: Optional[datetime]
    is_primary: bool
    is_active: bool
    installation_location: Optional[str]
    installer_name: Optional[str]
    installation_notes: Optional[str]
    
    model_config = {"from_attributes": True}


class CustomerPreferencesResponse(BaseModel):
    """Response schema for customer preferences."""
    
    customer_id: str
    preferred_language: str
    timezone: str
    
    sms_enabled: bool
    email_enabled: bool
    push_enabled: bool
    voice_enabled: bool
    
    consumption_alerts: NotificationFrequency
    billing_alerts: NotificationFrequency
    maintenance_alerts: NotificationFrequency
    fraud_alerts: NotificationFrequency
    outage_alerts: NotificationFrequency
    
    quiet_hours_start: str
    quiet_hours_end: str
    
    marketing_consent: bool
    data_sharing_consent: bool
    
    high_consumption_threshold: Optional[float]
    unusual_pattern_sensitivity: float
    
    created_at: datetime
    updated_at: datetime
    
    model_config = {"from_attributes": True}


class CustomerListResponse(BaseModel):
    """Response schema for customer list with pagination."""
    
    customers: List[CustomerResponse]
    total_count: int
    page: int
    page_size: int
    total_pages: int


class CustomerSearchRequest(BaseModel):
    """Request schema for customer search."""
    
    search_term: str = Field(..., min_length=1, description="Search term")
    customer_type: Optional[CustomerType] = None
    region: Optional[str] = None
    is_active: Optional[bool] = True
    limit: int = Field(50, ge=1, le=100, description="Maximum number of results")