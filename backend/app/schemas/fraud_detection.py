"""
Pydantic schemas for fraud detection API.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from enum import Enum


class FraudDetectionRequest(BaseModel):
    """Request model for fraud detection analysis."""
    
    meter_id: str = Field(..., description="Meter identifier to analyze")
    start_time: Optional[datetime] = Field(None, description="Start time for analysis (defaults to 24h ago)")
    end_time: Optional[datetime] = Field(None, description="End time for analysis (defaults to now)")
    include_baseline: bool = Field(True, description="Whether to include baseline comparison")
    
    @validator('end_time')
    def validate_end_time(cls, v, values):
        if v and 'start_time' in values and values['start_time']:
            if v <= values['start_time']:
                raise ValueError('end_time must be after start_time')
        return v


class BatchFraudDetectionRequest(BaseModel):
    """Request model for batch fraud detection analysis."""
    
    meter_ids: List[str] = Field(..., description="List of meter IDs to analyze", max_items=1000)
    time_range_hours: int = Field(24, description="Hours of data to analyze", ge=1, le=168)
    async_processing: bool = Field(False, description="Whether to process asynchronously")
    
    @validator('meter_ids')
    def validate_meter_ids(cls, v):
        if not v:
            raise ValueError('At least one meter ID is required')
        if len(set(v)) != len(v):
            raise ValueError('Duplicate meter IDs are not allowed')
        return v


class BaselineGenerationRequest(BaseModel):
    """Request model for baseline profile generation."""
    
    meter_id: str = Field(..., description="Meter identifier")
    days_lookback: int = Field(30, description="Number of days to use for baseline", ge=7, le=90)
    force_regenerate: bool = Field(False, description="Force regeneration even if baseline exists")


class SystemConfigRequest(BaseModel):
    """Request model for system configuration updates."""
    
    anomaly_detection_enabled: Optional[bool] = Field(None, description="Enable/disable anomaly detection")
    classification_enabled: Optional[bool] = Field(None, description="Enable/disable fraud classification")
    alert_generation_enabled: Optional[bool] = Field(None, description="Enable/disable alert generation")
    min_confidence_threshold: Optional[float] = Field(None, description="Minimum confidence threshold", ge=0.0, le=1.0)
    batch_size: Optional[int] = Field(None, description="Batch processing size", ge=10, le=1000)


class AnomalyResultResponse(BaseModel):
    """Response model for anomaly detection result."""
    
    is_anomaly: bool = Field(..., description="Whether an anomaly was detected")
    anomaly_score: float = Field(..., description="Anomaly score (0-1)")
    confidence: float = Field(..., description="Confidence in detection (0-1)")
    algorithm_used: str = Field(..., description="Algorithm used for detection")
    pattern_type: Optional[str] = Field(None, description="Type of anomaly pattern")
    baseline_value: Optional[float] = Field(None, description="Expected baseline value")
    detected_value: Optional[float] = Field(None, description="Actual detected value")


class ClassificationResultResponse(BaseModel):
    """Response model for fraud classification result."""
    
    fraud_type: str = Field(..., description="Type of fraud detected")
    confidence: float = Field(..., description="Classification confidence (0-1)")
    severity: str = Field(..., description="Fraud severity level")
    evidence_score: float = Field(..., description="Evidence strength score (0-1)")
    estimated_loss_kwh: Optional[float] = Field(None, description="Estimated energy loss in kWh")
    estimated_loss_amount: Optional[float] = Field(None, description="Estimated financial loss")


class EvidenceSummaryResponse(BaseModel):
    """Response model for evidence summary."""
    
    fraud_likelihood: str = Field(..., description="Overall fraud likelihood assessment")
    key_indicators: List[str] = Field(..., description="Key fraud indicators found")
    evidence_strength: float = Field(..., description="Overall evidence strength (0-1)")


class AlertResponse(BaseModel):
    """Response model for generated alert."""
    
    alert_id: str = Field(..., description="Unique alert identifier")
    alert_type: str = Field(..., description="Type of alert")
    severity: str = Field(..., description="Alert severity level")
    title: str = Field(..., description="Alert title")
    description: str = Field(..., description="Alert description")
    priority_score: float = Field(..., description="Alert priority score")
    routing_info: Dict[str, Any] = Field(..., description="Alert routing information")


class RecommendationResponse(BaseModel):
    """Response model for recommendations."""
    
    recommendations: List[str] = Field(..., description="List of recommended actions")


class FraudDetectionResponse(BaseModel):
    """Response model for fraud detection analysis."""
    
    meter_id: str = Field(..., description="Meter identifier")
    processing_timestamp: datetime = Field(..., description="When processing occurred")
    processing_time_seconds: float = Field(..., description="Processing time in seconds")
    data_points_processed: int = Field(..., description="Number of data points analyzed")
    baseline_available: bool = Field(..., description="Whether baseline profile was available")
    
    # Anomaly detection results
    anomaly_detection: Dict[str, Any] = Field(..., description="Anomaly detection results")
    
    # Fraud classification results
    fraud_classification: Dict[str, Any] = Field(..., description="Fraud classification results")
    
    # Evidence collection results
    evidence_collection: Dict[str, Any] = Field(..., description="Evidence collection results")
    
    # Alert generation results
    alert_generation: Dict[str, Any] = Field(..., description="Alert generation results")
    
    # Recommendations
    recommendations: List[str] = Field(..., description="Recommended actions")


class BatchFraudDetectionResponse(BaseModel):
    """Response model for batch fraud detection analysis."""
    
    batch_id: str = Field(..., description="Unique batch identifier")
    status: str = Field(..., description="Batch processing status")
    message: str = Field(..., description="Status message")
    meters_requested: int = Field(..., description="Number of meters requested")
    meters_processed: Optional[int] = Field(None, description="Number of meters processed")
    processing_errors: Optional[int] = Field(None, description="Number of processing errors")
    total_anomalies: Optional[int] = Field(None, description="Total anomalies detected")
    total_fraud_cases: Optional[int] = Field(None, description="Total fraud cases identified")
    total_alerts: Optional[int] = Field(None, description="Total alerts generated")
    processing_started_at: datetime = Field(..., description="When processing started")
    processing_completed_at: Optional[datetime] = Field(None, description="When processing completed")
    total_processing_time_seconds: Optional[float] = Field(None, description="Total processing time")
    results: Optional[List[FraudDetectionResponse]] = Field(None, description="Individual meter results")
    errors: Optional[List[str]] = Field(None, description="Processing errors")


class BaselineResponse(BaseModel):
    """Response model for baseline profile."""
    
    meter_id: str = Field(..., description="Meter identifier")
    baseline_profile: Dict[str, Any] = Field(..., description="Baseline profile data")
    generated_at: Optional[datetime] = Field(None, description="When baseline was generated")
    data_points_used: int = Field(..., description="Number of data points used")
    days_analyzed: int = Field(..., description="Number of days analyzed")


class SystemStatusResponse(BaseModel):
    """Response model for system status."""
    
    system_initialized: bool = Field(..., description="Whether system is initialized")
    last_training_time: Optional[datetime] = Field(None, description="Last model training time")
    configuration: Dict[str, Any] = Field(..., description="Current system configuration")
    processing_statistics: Dict[str, Any] = Field(..., description="Processing statistics")
    component_status: Dict[str, Any] = Field(..., description="Component status information")


class FraudStatisticsResponse(BaseModel):
    """Response model for fraud detection statistics."""
    
    time_range: str = Field(..., description="Time range for statistics")
    total_analyses: int = Field(..., description="Total fraud analyses performed")
    fraud_cases_detected: int = Field(..., description="Number of fraud cases detected")
    false_positive_rate: float = Field(..., description="False positive rate")
    detection_accuracy: float = Field(..., description="Detection accuracy")
    avg_processing_time_ms: float = Field(..., description="Average processing time in milliseconds")
    top_fraud_types: List[Dict[str, Any]] = Field(..., description="Most common fraud types")
    detection_trend: List[Dict[str, Any]] = Field(..., description="Detection trend over time")


# Alert-related schemas
class AlertCreateRequest(BaseModel):
    """Request model for creating alerts."""
    
    alert_type: str = Field(..., description="Type of alert")
    severity: str = Field(..., description="Alert severity")
    meter_id: str = Field(..., description="Associated meter ID")
    customer_id: Optional[str] = Field(None, description="Associated customer ID")
    title: str = Field(..., description="Alert title")
    description: str = Field(..., description="Alert description")
    confidence_score: Optional[float] = Field(None, description="Detection confidence")
    evidence_data: Optional[Dict[str, Any]] = Field(None, description="Supporting evidence")
    send_notifications: bool = Field(True, description="Whether to send notifications")


class AlertUpdateRequest(BaseModel):
    """Request model for updating alerts."""
    
    status: Optional[str] = Field(None, description="Alert status")
    assigned_to: Optional[str] = Field(None, description="Assigned operator")
    investigation_notes: Optional[str] = Field(None, description="Investigation notes")
    resolution: Optional[str] = Field(None, description="Resolution type")
    resolution_notes: Optional[str] = Field(None, description="Resolution notes")


class AlertResponse(BaseModel):
    """Response model for alert information."""
    
    alert_id: str = Field(..., description="Alert identifier")
    alert_type: str = Field(..., description="Alert type")
    severity: str = Field(..., description="Alert severity")
    status: str = Field(..., description="Alert status")
    meter_id: str = Field(..., description="Associated meter ID")
    customer_id: Optional[str] = Field(None, description="Associated customer ID")
    title: str = Field(..., description="Alert title")
    description: str = Field(..., description="Alert description")
    confidence_score: Optional[float] = Field(None, description="Detection confidence")
    assigned_to: Optional[str] = Field(None, description="Assigned operator")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")
    resolved_at: Optional[datetime] = Field(None, description="Resolution timestamp")
    evidence_count: Optional[int] = Field(None, description="Number of evidence items")
    investigation_progress: Optional[str] = Field(None, description="Investigation status")


class AlertListResponse(BaseModel):
    """Response model for alert list."""
    
    alerts: List[AlertResponse] = Field(..., description="List of alerts")
    total_count: int = Field(..., description="Total number of alerts")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")


class AlertSearchRequest(BaseModel):
    """Request model for alert search."""
    
    search_term: str = Field(..., description="Search term")
    alert_type: Optional[str] = Field(None, description="Filter by alert type")
    severity: Optional[str] = Field(None, description="Filter by severity")
    status: Optional[str] = Field(None, description="Filter by status")
    limit: int = Field(50, description="Maximum results to return", ge=1, le=100)


class AlertAssignmentRequest(BaseModel):
    """Request model for alert assignment."""
    
    assigned_to: str = Field(..., description="Operator to assign alert to")
    assignment_notes: Optional[str] = Field(None, description="Assignment notes")


class AlertInvestigationRequest(BaseModel):
    """Request model for starting alert investigation."""
    
    investigator_id: str = Field(..., description="Investigator identifier")
    initial_notes: Optional[str] = Field(None, description="Initial investigation notes")
    evidence_items: Optional[List[Dict[str, Any]]] = Field(None, description="Initial evidence items")


class AlertResolutionRequest(BaseModel):
    """Request model for alert resolution."""
    
    resolution: str = Field(..., description="Resolution type")
    resolution_notes: Optional[str] = Field(None, description="Resolution notes")
    resolved_by: str = Field(..., description="Resolver identifier")
    notify_assignee: bool = Field(True, description="Whether to notify assignee")


class FraudEvidenceCreateRequest(BaseModel):
    """Request model for creating fraud evidence."""
    
    evidence_type: str = Field(..., description="Type of evidence")
    evidence_data: Dict[str, Any] = Field(..., description="Evidence data")
    description: Optional[str] = Field(None, description="Evidence description")
    collected_by: str = Field(..., description="Evidence collector")
    collected_at: datetime = Field(default_factory=datetime.utcnow, description="Collection timestamp")


class FraudEvidenceResponse(BaseModel):
    """Response model for fraud evidence."""
    
    evidence_id: str = Field(..., description="Evidence identifier")
    alert_id: str = Field(..., description="Associated alert ID")
    evidence_type: str = Field(..., description="Type of evidence")
    evidence_data: Dict[str, Any] = Field(..., description="Evidence data")
    description: Optional[str] = Field(None, description="Evidence description")
    collected_by: str = Field(..., description="Evidence collector")
    collected_at: datetime = Field(..., description="Collection timestamp")
    verified: bool = Field(False, description="Whether evidence is verified")
    verified_by: Optional[str] = Field(None, description="Verifier identifier")
    verified_at: Optional[datetime] = Field(None, description="Verification timestamp")