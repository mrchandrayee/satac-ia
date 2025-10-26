"""
Alert management API schemas.
Pydantic models for alert creation, updates, and responses.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

from app.models.alert import AlertType, AlertSeverity, AlertStatus, FraudType


class AlertCreateRequest(BaseModel):
    """Request model for creating alerts."""
    
    alert_type: AlertType = Field(..., description="Type of alert")
    severity: AlertSeverity = Field(..., description="Alert severity")
    
    meter_id: Optional[str] = Field(None, description="Associated meter ID")
    customer_id: Optional[str] = Field(None, description="Associated customer ID")
    source_system: str = Field("SATAC-IA", description="Source system")
    
    title: str = Field(..., min_length=1, max_length=255, description="Alert title")
    description: str = Field(..., min_length=1, description="Alert description")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional alert details")
    
    confidence_score: Optional[float] = Field(None, ge=0, le=1, description="AI confidence score")
    model_version: Optional[str] = Field(None, description="AI model version")
    detection_algorithm: Optional[str] = Field(None, description="Detection algorithm used")
    
    evidence_data: Optional[Dict[str, Any]] = Field(None, description="Supporting evidence")
    context_data: Optional[Dict[str, Any]] = Field(None, description="Context information")
    
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude")
    location_description: Optional[str] = Field(None, description="Location description")
    
    detected_at: datetime = Field(default_factory=datetime.utcnow, description="Detection timestamp")
    first_occurrence: Optional[datetime] = Field(None, description="First occurrence time")
    
    priority_score: Optional[float] = Field(None, ge=0, le=1, description="Priority score")
    send_notifications: bool = Field(True, description="Whether to send notifications")


class AlertUpdateRequest(BaseModel):
    """Request model for updating alerts."""
    
    status: Optional[AlertStatus] = Field(None, description="Alert status")
    assigned_to: Optional[str] = Field(None, description="Assigned operator")
    resolution_notes: Optional[str] = Field(None, description="Resolution notes")
    priority_score: Optional[float] = Field(None, ge=0, le=1, description="Priority score")
    escalation_level: Optional[int] = Field(None, ge=0, description="Escalation level")
    investigation_notes: Optional[str] = Field(None, description="Investigation notes")


class AlertResponse(BaseModel):
    """Response model for alert information."""
    
    alert_id: str
    alert_type: AlertType
    severity: AlertSeverity
    status: AlertStatus
    
    meter_id: Optional[str]
    customer_id: Optional[str]
    source_system: str
    
    title: str
    description: str
    details: Optional[Dict[str, Any]]
    
    confidence_score: Optional[float]
    detection_algorithm: Optional[str]
    model_version: Optional[str]
    
    latitude: Optional[float]
    longitude: Optional[float]
    location_description: Optional[str]
    
    detected_at: datetime
    first_occurrence: Optional[datetime]
    last_occurrence: Optional[datetime]
    occurrence_count: int
    
    assigned_to: Optional[str]
    assigned_at: Optional[datetime]
    acknowledged_by: Optional[str]
    acknowledged_at: Optional[datetime]
    resolved_by: Optional[str]
    resolved_at: Optional[datetime]
    
    priority_score: Optional[float]
    escalation_level: int
    
    created_at: datetime
    updated_at: datetime
    
    # Additional fields for API responses
    evidence_count: Optional[int] = Field(None, description="Number of evidence items")
    investigation_progress: Optional[str] = Field(None, description="Investigation status")
    
    class Config:
        from_attributes = True


class AlertListResponse(BaseModel):
    """Response model for alert list."""
    
    alerts: List[AlertResponse] = Field(..., description="List of alerts")
    total_count: int = Field(..., description="Total number of alerts")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")


class AlertSearchRequest(BaseModel):
    """Request model for searching alerts."""
    
    search_term: str = Field(..., min_length=1, description="Search term")
    alert_type: Optional[str] = Field(None, description="Filter by alert type")
    severity: Optional[str] = Field(None, description="Filter by severity")
    status: Optional[str] = Field(None, description="Filter by status")
    limit: int = Field(50, ge=1, le=100, description="Maximum results")


class AlertAssignmentRequest(BaseModel):
    """Request model for assigning alerts."""
    
    assigned_to: str = Field(..., description="Operator or team to assign to")
    assignment_notes: Optional[str] = Field(None, description="Assignment notes")


class EvidenceItem(BaseModel):
    """Evidence item for investigation."""
    
    evidence_type: str = Field(..., description="Type of evidence")
    evidence_data: Dict[str, Any] = Field(..., description="Evidence data")
    description: str = Field(..., description="Evidence description")


class AlertInvestigationRequest(BaseModel):
    """Request model for starting alert investigation."""
    
    investigator_id: str = Field(..., description="ID of investigator")
    initial_notes: Optional[str] = Field(None, description="Initial investigation notes")
    evidence_items: Optional[List[EvidenceItem]] = Field(None, description="Initial evidence")


class AlertResolutionRequest(BaseModel):
    """Request model for resolving alerts."""
    
    resolution: str = Field(..., description="Resolution type or category")
    resolution_notes: str = Field(..., description="Detailed resolution notes")
    resolved_by: str = Field(..., description="ID of person resolving")
    notify_assignee: bool = Field(True, description="Whether to notify assignee")


class FraudEvidenceCreateRequest(BaseModel):
    """Request model for creating fraud evidence."""
    
    meter_id: str = Field(..., description="Associated meter ID")
    fraud_type: FraudType = Field(..., description="Type of fraud detected")
    fraud_confidence: float = Field(..., ge=0, le=1, description="Fraud detection confidence")
    
    evidence_type: str = Field(..., description="Type of evidence")
    evidence_description: str = Field(..., description="Evidence description")
    evidence_data: Dict[str, Any] = Field(..., description="Raw evidence data")
    
    baseline_data: Optional[Dict[str, Any]] = Field(None, description="Baseline behavior data")
    anomaly_data: Optional[Dict[str, Any]] = Field(None, description="Anomaly data")
    statistical_analysis: Optional[Dict[str, Any]] = Field(None, description="Statistical analysis")
    
    pattern_type: Optional[str] = Field(None, description="Pattern type")
    pattern_duration: Optional[int] = Field(None, ge=0, description="Pattern duration in minutes")
    pattern_frequency: Optional[float] = Field(None, ge=0, description="Pattern frequency per day")
    
    estimated_loss_kwh: Optional[float] = Field(None, ge=0, description="Estimated energy loss in kWh")
    estimated_loss_amount: Optional[float] = Field(None, ge=0, description="Estimated financial loss")
    impact_period_start: Optional[datetime] = Field(None, description="Impact period start")
    impact_period_end: Optional[datetime] = Field(None, description="Impact period end")
    
    detection_method: str = Field(..., description="Detection method used")
    model_version: Optional[str] = Field(None, description="Model version")


class FraudEvidenceResponse(BaseModel):
    """Response model for fraud evidence."""
    
    id: int
    alert_id: str
    meter_id: str
    
    fraud_type: FraudType
    fraud_confidence: float
    
    evidence_type: str
    evidence_description: str
    evidence_data: Dict[str, Any]
    
    baseline_data: Optional[Dict[str, Any]]
    anomaly_data: Optional[Dict[str, Any]]
    statistical_analysis: Optional[Dict[str, Any]]
    
    pattern_type: Optional[str]
    pattern_duration: Optional[int]
    pattern_frequency: Optional[float]
    
    estimated_loss_kwh: Optional[float]
    estimated_loss_amount: Optional[float]
    impact_period_start: Optional[datetime]
    impact_period_end: Optional[datetime]
    
    detection_method: str
    model_version: Optional[str]
    detection_timestamp: datetime
    
    is_verified: bool
    verified_by: Optional[str]
    verified_at: Optional[datetime]
    verification_notes: Optional[str]
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AlertNotificationTriggerRequest(BaseModel):
    """Request model for triggering alert notifications."""
    
    alert_id: str = Field(..., description="Alert ID")
    notification_channels: List[str] = Field(..., description="Notification channels")
    recipient_ids: List[str] = Field(..., description="Recipient IDs")
    custom_message: Optional[str] = Field(None, description="Custom notification message")
    priority: str = Field("medium", description="Notification priority")


class AlertEscalationResponse(BaseModel):
    """Response model for alert escalation information."""
    
    alert_id: str
    escalation_level: int
    escalate_to: str
    escalation_reason: str
    original_team: str
    escalation_time: datetime


class AlertStatisticsResponse(BaseModel):
    """Response model for alert statistics."""
    
    time_range: str
    total_alerts: int
    critical_alerts: int
    high_alerts: int
    resolved_alerts: int
    pending_alerts: int
    fraud_alerts: int
    tamper_alerts: int
    avg_resolution_time_hours: float
    alert_trend: List[Dict[str, Any]]
    top_alert_types: List[Dict[str, Any]]


class AlertDashboardSummary(BaseModel):
    """Dashboard summary for alerts."""
    
    time_range: str
    total_alerts: int
    critical_alerts: int
    high_alerts: int
    resolved_alerts: int
    pending_alerts: int
    fraud_alerts: int
    tamper_alerts: int
    avg_resolution_time_hours: float
    alert_trend: List[Dict[str, Any]]
    top_alert_types: List[Dict[str, Any]]