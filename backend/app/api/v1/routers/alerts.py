"""
Alert management API endpoints.
Implements alert creation, management, investigation, and resolution.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import math

from app.core.logging import get_logger
from app.db.postgres import get_db
from app.crud.alert import AlertCRUD, FraudEvidenceCRUD, AlertNotificationCRUD
from app.schemas.alert import (
    AlertCreateRequest, AlertUpdateRequest, AlertResponse,
    FraudEvidenceCreateRequest, FraudEvidenceResponse,
    AlertListResponse, AlertSearchRequest, AlertInvestigationRequest,
    AlertAssignmentRequest, AlertResolutionRequest, AlertDashboardSummary,
    AlertEscalationResponse, AlertNotificationTriggerRequest
)
from app.models.alert import (
    AlertCreate, AlertUpdate, FraudEvidenceCreate, AlertStatus, AlertSeverity
)
from app.services.fraud_detection.alert_generator import RealTimeAlertGenerator
from app.services.notifications.notification_manager import (
    NotificationManager, NotificationRequest, NotificationPriority
)

logger = get_logger("edg.api.alerts")
router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.post("/", response_model=AlertResponse, status_code=status.HTTP_201_CREATED)
async def create_alert(
    alert_data: AlertCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new alert manually.
    
    Creates an alert with specified parameters and triggers notifications.
    """
    try:
        # Convert request to domain model
        alert_create = AlertCreate(**alert_data.dict())
        
        # Create alert
        alert = await AlertCRUD.create_alert(db, alert_create)
        
        # Send notifications if specified
        if alert_data.send_notifications:
            notification_manager = NotificationManager(db)
            
            notification_request = NotificationRequest(
                recipient_id=alert.assigned_to or "system_admin",
                recipient_type="operator",
                alert_type=alert.alert_type,
                severity=alert.severity,
                title=alert.title,
                message=alert.description,
                channels=["dashboard", "email"],
                alert_id=alert.alert_id,
                priority=NotificationPriority.HIGH if alert.severity in [
                    AlertSeverity.CRITICAL, AlertSeverity.HIGH
                ] else NotificationPriority.MEDIUM
            )
            
            await notification_manager.send_notification(notification_request)
        
        logger.info(f"Created alert", alert_id=alert.alert_id)
        
        return AlertResponse.model_validate(alert)
        
    except ValueError as e:
        logger.warning(f"Alert creation failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating alert: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create alert"
        )


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get alert information by ID.
    
    Returns detailed alert information including evidence and investigation status.
    """
    try:
        alert = await AlertCRUD.get_alert_by_id(db, alert_id)
        
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Build response with additional data
        response_data = AlertResponse.model_validate(alert)
        
        # Add evidence count
        evidence_items = await FraudEvidenceCRUD.get_evidence_by_alert(db, alert_id)
        response_data.evidence_count = len(evidence_items)
        
        # Add investigation status
        if alert.investigation_status:
            response_data.investigation_progress = alert.investigation_status
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve alert"
        )


@router.put("/{alert_id}", response_model=AlertResponse)
async def update_alert(
    alert_id: str,
    update_data: AlertUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update alert information and status.
    
    Updates the specified fields and returns the updated alert information.
    """
    try:
        # Filter out None values
        update_dict = update_data.dict(exclude_unset=True)
        
        if not update_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No update data provided"
            )
        
        # Convert to domain model
        alert_update = AlertUpdate(**update_dict)
        
        alert = await AlertCRUD.update_alert(db, alert_id, alert_update)
        
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Cancel escalation if alert is resolved
        if alert.status == AlertStatus.RESOLVED:
            alert_generator = RealTimeAlertGenerator()
            alert_generator.cancel_alert_escalation(alert_id)
        
        logger.info(f"Updated alert", alert_id=alert_id)
        
        return AlertResponse.model_validate(alert)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update alert"
        )


@router.get("/", response_model=AlertListResponse)
async def list_alerts(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    status_filter: Optional[str] = Query(None, description="Filter by status"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    alert_type: Optional[str] = Query(None, description="Filter by alert type"),
    assigned_to: Optional[str] = Query(None, description="Filter by assignee"),
    start_date: Optional[datetime] = Query(None, description="Filter from date"),
    end_date: Optional[datetime] = Query(None, description="Filter to date"),
    db: AsyncSession = Depends(get_db)
):
    """
    List alerts with pagination and filtering.
    
    Returns a paginated list of alerts with optional filtering by various criteria.
    """
    try:
        # Calculate offset
        offset = (page - 1) * page_size
        
        # Build query filters
        filters = {}
        if status_filter:
            filters["status"] = AlertStatus(status_filter)
        if severity:
            filters["severity"] = AlertSeverity(severity)
        if alert_type:
            filters["alert_type"] = alert_type
        if assigned_to:
            filters["assigned_to"] = assigned_to
        if start_date:
            filters["start_date"] = start_date
        if end_date:
            filters["end_date"] = end_date
        
        # Get alerts with pagination
        alerts, total_count = await AlertCRUD.get_alerts_paginated(
            db, offset, page_size, filters
        )
        
        # Convert to response models
        alert_responses = [AlertResponse.model_validate(alert) for alert in alerts]
        
        return AlertListResponse(
            alerts=alert_responses,
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total_count / page_size) if total_count > 0 else 0
        )
        
    except Exception as e:
        logger.error(f"Error listing alerts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list alerts"
        )


@router.post("/search", response_model=List[AlertResponse])
async def search_alerts(
    search_request: AlertSearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Search alerts by various criteria.
    
    Searches alerts by meter ID, customer ID, or alert content.
    """
    try:
        alerts = await AlertCRUD.search_alerts(
            db, search_request.search_term, search_request.limit
        )
        
        # Apply additional filters
        if search_request.alert_type:
            alerts = [a for a in alerts if a.alert_type.value == search_request.alert_type]
        
        if search_request.severity:
            alerts = [a for a in alerts if a.severity.value == search_request.severity]
        
        if search_request.status:
            alerts = [a for a in alerts if a.status.value == search_request.status]
        
        return [AlertResponse.model_validate(alert) for alert in alerts]
        
    except Exception as e:
        logger.error(f"Error searching alerts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search alerts"
        )


@router.post("/{alert_id}/assign", response_model=AlertResponse)
async def assign_alert(
    alert_id: str,
    assignment_data: AlertAssignmentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Assign alert to an operator or team.
    
    Updates alert assignment and sends notification to assignee.
    """
    try:
        # Update alert assignment
        alert_update = AlertUpdate(
            assigned_to=assignment_data.assigned_to,
            status=AlertStatus.IN_PROGRESS,
            investigation_notes=assignment_data.assignment_notes
        )
        
        alert = await AlertCRUD.update_alert(db, alert_id, alert_update)
        
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Send assignment notification
        notification_manager = NotificationManager(db)
        
        notification_request = NotificationRequest(
            recipient_id=assignment_data.assigned_to,
            recipient_type="operator",
            alert_type=alert.alert_type,
            severity=alert.severity,
            title=f"Alert Assigned: {alert.title}",
            message=f"You have been assigned alert {alert_id}. {assignment_data.assignment_notes or ''}",
            channels=["dashboard", "email"],
            alert_id=alert_id,
            priority=NotificationPriority.MEDIUM
        )
        
        await notification_manager.send_notification(notification_request)
        
        logger.info(
            f"Assigned alert to operator",
            alert_id=alert_id,
            assigned_to=assignment_data.assigned_to
        )
        
        return AlertResponse.model_validate(alert)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error assigning alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign alert"
        )


@router.post("/{alert_id}/investigate", response_model=AlertResponse)
async def start_investigation(
    alert_id: str,
    investigation_data: AlertInvestigationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Start investigation for an alert.
    
    Updates alert status and creates investigation record.
    """
    try:
        # Update alert status
        alert_update = AlertUpdate(
            status=AlertStatus.INVESTIGATING,
            investigation_status="investigation_started",
            investigation_notes=investigation_data.initial_notes,
            investigation_started_at=datetime.utcnow()
        )
        
        alert = await AlertCRUD.update_alert(db, alert_id, alert_update)
        
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Create investigation evidence if provided
        if investigation_data.evidence_items:
            for evidence_item in investigation_data.evidence_items:
                evidence_create = FraudEvidenceCreate(
                    alert_id=alert_id,
                    evidence_type=evidence_item.evidence_type,
                    evidence_data=evidence_item.evidence_data,
                    description=evidence_item.description,
                    collected_by=investigation_data.investigator_id,
                    collected_at=datetime.utcnow()
                )
                
                await FraudEvidenceCRUD.create_evidence(db, evidence_create)
        
        logger.info(
            f"Started investigation for alert",
            alert_id=alert_id,
            investigator=investigation_data.investigator_id
        )
        
        return AlertResponse.model_validate(alert)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting investigation for alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start investigation"
        )


@router.post("/{alert_id}/resolve", response_model=AlertResponse)
async def resolve_alert(
    alert_id: str,
    resolution_data: AlertResolutionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Resolve an alert with resolution details.
    
    Updates alert status to resolved and records resolution information.
    """
    try:
        # Update alert status
        alert_update = AlertUpdate(
            status=AlertStatus.RESOLVED,
            resolution=resolution_data.resolution,
            resolution_notes=resolution_data.resolution_notes,
            resolved_by=resolution_data.resolved_by,
            resolved_at=datetime.utcnow()
        )
        
        alert = await AlertCRUD.update_alert(db, alert_id, alert_update)
        
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Cancel escalation
        alert_generator = RealTimeAlertGenerator()
        alert_generator.cancel_alert_escalation(alert_id)
        
        # Send resolution notification if needed
        if alert.assigned_to and resolution_data.notify_assignee:
            notification_manager = NotificationManager(db)
            
            notification_request = NotificationRequest(
                recipient_id=alert.assigned_to,
                recipient_type="operator",
                alert_type=alert.alert_type,
                severity=AlertSeverity.LOW,
                title=f"Alert Resolved: {alert.title}",
                message=f"Alert {alert_id} has been resolved. Resolution: {resolution_data.resolution}",
                channels=["dashboard"],
                alert_id=alert_id,
                priority=NotificationPriority.LOW
            )
            
            await notification_manager.send_notification(notification_request)
        
        logger.info(
            f"Resolved alert",
            alert_id=alert_id,
            resolved_by=resolution_data.resolved_by,
            resolution=resolution_data.resolution
        )
        
        return AlertResponse.model_validate(alert)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to resolve alert"
        )


@router.post("/{alert_id}/evidence", response_model=FraudEvidenceResponse, status_code=status.HTTP_201_CREATED)
async def add_evidence(
    alert_id: str,
    evidence_data: FraudEvidenceCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Add evidence to an alert investigation.
    
    Creates evidence record linked to the alert.
    """
    try:
        # Verify alert exists
        alert = await AlertCRUD.get_alert_by_id(db, alert_id)
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        # Create evidence
        evidence_create = FraudEvidenceCreate(
            alert_id=alert_id,
            **evidence_data.dict()
        )
        
        evidence = await FraudEvidenceCRUD.create_evidence(db, evidence_create)
        
        logger.info(f"Added evidence to alert", alert_id=alert_id, evidence_id=evidence.evidence_id)
        
        return FraudEvidenceResponse.model_validate(evidence)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding evidence to alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add evidence"
        )


@router.get("/{alert_id}/evidence", response_model=List[FraudEvidenceResponse])
async def get_alert_evidence(
    alert_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all evidence for an alert.
    
    Returns a list of evidence items associated with the alert.
    """
    try:
        # Verify alert exists
        alert = await AlertCRUD.get_alert_by_id(db, alert_id)
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert {alert_id} not found"
            )
        
        evidence_items = await FraudEvidenceCRUD.get_evidence_by_alert(db, alert_id)
        
        return [FraudEvidenceResponse.model_validate(evidence) for evidence in evidence_items]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving evidence for alert {alert_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve evidence"
        )


@router.get("/dashboard/summary")
async def get_alert_dashboard_summary(
    time_range: str = Query("24h", description="Time range: 24h, 7d, or 30d"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get alert dashboard summary statistics.
    
    Returns summary statistics for dashboard display.
    """
    try:
        if time_range not in ["24h", "7d", "30d"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid time range. Use 24h, 7d, or 30d"
            )
        
        # Calculate time range
        if time_range == "24h":
            start_time = datetime.utcnow() - timedelta(hours=24)
        elif time_range == "7d":
            start_time = datetime.utcnow() - timedelta(days=7)
        else:  # 30d
            start_time = datetime.utcnow() - timedelta(days=30)
        
        # Get alert statistics
        stats = await AlertCRUD.get_alert_statistics(db, start_time)
        
        return {
            "time_range": time_range,
            "total_alerts": stats.get("total_alerts", 0),
            "critical_alerts": stats.get("critical_alerts", 0),
            "high_alerts": stats.get("high_alerts", 0),
            "resolved_alerts": stats.get("resolved_alerts", 0),
            "pending_alerts": stats.get("pending_alerts", 0),
            "fraud_alerts": stats.get("fraud_alerts", 0),
            "tamper_alerts": stats.get("tamper_alerts", 0),
            "avg_resolution_time_hours": stats.get("avg_resolution_time_hours", 0),
            "alert_trend": stats.get("alert_trend", []),
            "top_alert_types": stats.get("top_alert_types", [])
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting alert dashboard summary: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get dashboard summary"
        )


@router.get("/escalations/pending")
async def get_pending_escalations(
    db: AsyncSession = Depends(get_db)
):
    """
    Get alerts that need escalation.
    
    Returns alerts that have exceeded their SLA and need escalation.
    """
    try:
        alert_generator = RealTimeAlertGenerator()
        escalations = await alert_generator.check_escalations()
        
        return {
            "pending_escalations": len(escalations),
            "escalations": escalations
        }
        
    except Exception as e:
        logger.error(f"Error getting pending escalations: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get pending escalations"
        )