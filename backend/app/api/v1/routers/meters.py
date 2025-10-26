"""
Meter management API endpoints.
Implements meter registration, configuration, and status management.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import math

from app.core.logging import get_logger
from app.db.postgres import get_db
from app.crud.meter import MeterCRUD, MeterConsumptionCRUD, MeterStatusCRUD
from app.crud.customer import CustomerMeterCRUD
from app.schemas.meter import (
    MeterRegistrationRequest, MeterUpdateRequest, MeterConfigurationRequest,
    MeterResponse, MeterStatusResponse, MeterListResponse, MeterSearchRequest,
    MeterHealthResponse, MeterMaintenanceResponse
)
from app.models.meter import MeterRegistration

logger = get_logger("edg.api.meters")
router = APIRouter(prefix="/meters", tags=["meters"])


@router.post("/", response_model=MeterResponse, status_code=status.HTTP_201_CREATED)
async def register_meter(
    meter_data: MeterRegistrationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new meter in the system.
    
    Creates a meter registration with technical specifications and location information.
    """
    try:
        # Convert request to domain model
        meter_registration = MeterRegistration(**meter_data.dict())
        
        # Create meter
        meter = await MeterCRUD.create_meter(db, meter_registration)
        
        logger.info(f"Registered new meter", meter_id=meter.meter_id)
        
        return MeterResponse.model_validate(meter)
        
    except ValueError as e:
        logger.warning(f"Meter registration failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error registering meter: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register meter"
        )


@router.get("/{meter_id}", response_model=MeterResponse)
async def get_meter(
    meter_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get meter information by ID.
    
    Returns detailed meter information including technical specifications and status.
    """
    try:
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Build response with additional computed fields
        response_data = MeterResponse.model_validate(meter)
        
        # Add computed fields
        if meter.last_maintenance:
            days_since_maintenance = (datetime.utcnow() - meter.last_maintenance).days
            response_data.days_since_maintenance = days_since_maintenance
        
        # Get latest status for communication quality
        latest_status = await MeterStatusCRUD.get_latest_status(db, meter_id)
        if latest_status:
            response_data.communication_quality = latest_status.signal_strength
        
        # Get latest reading time
        latest_reading = await MeterConsumptionCRUD.get_latest_reading(db, meter_id)
        if latest_reading:
            response_data.last_reading_time = latest_reading.timestamp
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve meter"
        )


@router.put("/{meter_id}", response_model=MeterResponse)
async def update_meter(
    meter_id: str,
    update_data: MeterUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update meter information and configuration.
    
    Updates the specified fields and returns the updated meter information.
    """
    try:
        # Filter out None values
        update_dict = update_data.dict(exclude_unset=True)
        
        if not update_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No update data provided"
            )
        
        # Get existing meter
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Update meter fields
        for field, value in update_dict.items():
            if hasattr(meter, field):
                setattr(meter, field, value)
        
        meter.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(meter)
        
        logger.info(f"Updated meter", meter_id=meter_id)
        
        return MeterResponse.model_validate(meter)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update meter"
        )


@router.post("/{meter_id}/configure", response_model=MeterResponse)
async def configure_meter(
    meter_id: str,
    config_data: MeterConfigurationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update meter configuration parameters.
    
    Updates operational parameters like sampling rate, thresholds, and communication settings.
    """
    try:
        # Get existing meter
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Update configuration fields
        config_dict = config_data.dict(exclude_unset=True)
        for field, value in config_dict.items():
            if hasattr(meter, field):
                setattr(meter, field, value)
        
        meter.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(meter)
        
        logger.info(f"Updated meter configuration", meter_id=meter_id)
        
        return MeterResponse.model_validate(meter)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error configuring meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to configure meter"
        )


@router.get("/", response_model=MeterListResponse)
async def list_meters(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    zone: Optional[str] = Query(None, description="Filter by zone"),
    status: Optional[str] = Query(None, description="Filter by status"),
    manufacturer: Optional[str] = Query(None, description="Filter by manufacturer"),
    db: AsyncSession = Depends(get_db)
):
    """
    List meters with pagination and filtering.
    
    Returns a paginated list of meters with optional filtering by zone, status, and manufacturer.
    """
    try:
        # Calculate offset
        offset = (page - 1) * page_size
        
        # Get meters by zone if specified
        if zone:
            meters = await MeterCRUD.get_meters_by_zone(db, zone, status)
        else:
            # For now, return empty list if no zone specified
            # In production, implement proper pagination in CRUD
            meters = []
        
        # Apply additional filters
        if manufacturer:
            meters = [m for m in meters if m.manufacturer.lower() == manufacturer.lower()]
        
        # Apply pagination
        total_count = len(meters)
        paginated_meters = meters[offset:offset + page_size]
        
        # Convert to response models
        meter_responses = [MeterResponse.model_validate(meter) for meter in paginated_meters]
        
        return MeterListResponse(
            meters=meter_responses,
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total_count / page_size) if total_count > 0 else 0
        )
        
    except Exception as e:
        logger.error(f"Error listing meters: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list meters"
        )


@router.post("/search", response_model=List[MeterResponse])
async def search_meters(
    search_request: MeterSearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Search meters by various criteria.
    
    Searches meters by ID, serial number, or address.
    """
    try:
        meters = []
        
        # Search by meter ID or serial number if search term provided
        if search_request.search_term:
            # Try to find by meter ID first
            meter = await MeterCRUD.get_meter_by_id(db, search_request.search_term)
            if meter:
                meters.append(meter)
            else:
                # Try to find by serial number
                meter = await MeterCRUD.get_meter_by_serial(db, search_request.search_term)
                if meter:
                    meters.append(meter)
        
        # Apply additional filters
        if search_request.zone:
            zone_meters = await MeterCRUD.get_meters_by_zone(db, search_request.zone, search_request.status)
            if not search_request.search_term:
                meters = zone_meters
            else:
                # Intersect with zone results
                zone_meter_ids = {m.meter_id for m in zone_meters}
                meters = [m for m in meters if m.meter_id in zone_meter_ids]
        
        if search_request.manufacturer:
            meters = [m for m in meters if m.manufacturer.lower() == search_request.manufacturer.lower()]
        
        if search_request.communication_type:
            meters = [m for m in meters if m.communication_type.lower() == search_request.communication_type.lower()]
        
        # Limit results
        meters = meters[:search_request.limit]
        
        return [MeterResponse.model_validate(meter) for meter in meters]
        
    except Exception as e:
        logger.error(f"Error searching meters: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search meters"
        )


@router.get("/{meter_id}/status", response_model=MeterStatusResponse)
async def get_meter_status(
    meter_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get current meter status and diagnostic information.
    
    Returns the latest status record including tamper detection, communication quality, and health indicators.
    """
    try:
        # Verify meter exists
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Get latest status
        status = await MeterStatusCRUD.get_latest_status(db, meter_id)
        
        if not status:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No status information available for meter {meter_id}"
            )
        
        return MeterStatusResponse.model_validate(status)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving status for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve meter status"
        )


@router.get("/{meter_id}/health", response_model=MeterHealthResponse)
async def get_meter_health(
    meter_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get meter health assessment and recommendations.
    
    Returns a comprehensive health score and recommendations based on recent performance.
    """
    try:
        # Verify meter exists
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Get latest status for health assessment
        status = await MeterStatusCRUD.get_latest_status(db, meter_id)
        
        # Calculate health scores (simplified implementation)
        communication_health = 1.0
        data_quality_health = 1.0
        hardware_health = 1.0
        
        if status:
            # Communication health based on signal strength and errors
            if status.signal_strength:
                communication_health = max(0.0, min(1.0, (status.signal_strength + 100) / 50))
            if status.communication_errors > 10:
                communication_health *= 0.5
            
            # Hardware health based on battery and temperature
            if status.battery_level and status.battery_level < 20:
                hardware_health *= 0.6
            if status.internal_temperature and (status.internal_temperature > 60 or status.internal_temperature < -10):
                hardware_health *= 0.7
        
        # Get recent data quality
        recent_readings = await MeterConsumptionCRUD.get_low_quality_readings(db, threshold=0.8, hours_back=24)
        meter_low_quality = [r for r in recent_readings if r.meter_id == meter_id]
        if meter_low_quality:
            data_quality_health = max(0.3, 1.0 - (len(meter_low_quality) / 24))
        
        # Overall health score
        health_score = (communication_health + data_quality_health + hardware_health) / 3
        
        # Determine health status
        if health_score >= 0.8:
            health_status = "good"
        elif health_score >= 0.6:
            health_status = "warning"
        else:
            health_status = "critical"
        
        # Generate issues and recommendations
        issues = []
        recommendations = []
        
        if communication_health < 0.7:
            issues.append("Poor communication quality")
            recommendations.append("Check antenna and signal strength")
        
        if data_quality_health < 0.7:
            issues.append("Data quality issues detected")
            recommendations.append("Verify meter calibration")
        
        if hardware_health < 0.7:
            issues.append("Hardware health concerns")
            recommendations.append("Schedule maintenance inspection")
        
        if status and status.tamper_detected:
            issues.append("Tamper detection active")
            recommendations.append("Investigate potential tampering")
        
        return MeterHealthResponse(
            meter_id=meter_id,
            health_score=health_score,
            health_status=health_status,
            communication_health=communication_health,
            data_quality_health=data_quality_health,
            hardware_health=hardware_health,
            recent_issues=issues,
            recommendations=recommendations,
            last_assessment=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error assessing health for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assess meter health"
        )


@router.get("/{meter_id}/maintenance", response_model=MeterMaintenanceResponse)
async def get_meter_maintenance_info(
    meter_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get meter maintenance information and scheduling.
    
    Returns maintenance history, schedules, and priority assessment.
    """
    try:
        # Verify meter exists
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter {meter_id} not found"
            )
        
        # Calculate maintenance metrics
        days_since_maintenance = None
        days_until_maintenance = None
        
        if meter.last_maintenance:
            days_since_maintenance = (datetime.utcnow() - meter.last_maintenance).days
        
        if meter.next_maintenance_date:
            days_until_maintenance = (meter.next_maintenance_date - datetime.utcnow()).days
        
        # Determine maintenance priority
        maintenance_priority = "low"
        
        if days_since_maintenance and days_since_maintenance > 365:
            maintenance_priority = "high"
        elif days_since_maintenance and days_since_maintenance > 180:
            maintenance_priority = "medium"
        
        if days_until_maintenance and days_until_maintenance < 30:
            maintenance_priority = "high"
        elif days_until_maintenance and days_until_maintenance < 90:
            maintenance_priority = "medium"
        
        # Check for critical issues that require immediate maintenance
        status = await MeterStatusCRUD.get_latest_status(db, meter_id)
        if status and (status.tamper_detected or (status.battery_level and status.battery_level < 10)):
            maintenance_priority = "critical"
        
        return MeterMaintenanceResponse(
            meter_id=meter_id,
            last_maintenance=meter.last_maintenance,
            next_maintenance_date=meter.next_maintenance_date,
            calibration_due_date=meter.calibration_due_date,
            days_since_maintenance=days_since_maintenance,
            days_until_maintenance=days_until_maintenance,
            maintenance_priority=maintenance_priority,
            maintenance_history_count=0,  # Would need separate maintenance history table
            average_maintenance_interval_days=365  # Default annual maintenance
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving maintenance info for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve maintenance information"
        )


@router.get("/serial/{serial_number}", response_model=MeterResponse)
async def get_meter_by_serial(
    serial_number: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get meter information by serial number.
    """
    try:
        meter = await MeterCRUD.get_meter_by_serial(db, serial_number)
        
        if not meter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter with serial number {serial_number} not found"
            )
        
        return MeterResponse.model_validate(meter)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving meter by serial {serial_number}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve meter"
        )