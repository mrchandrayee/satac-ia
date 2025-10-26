"""
Fraud Detection API endpoints.
Provides real-time fraud detection, batch processing, and system management.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import pandas as pd

from app.core.logging import get_logger
from app.db.postgres import get_db
from app.services.fraud_detection.fraud_detection_orchestrator import (
    FraudDetectionOrchestrator, FraudDetectionConfig, create_fraud_detection_orchestrator
)
from app.services.fraud_detection.anomaly_detector import BaselineProfileGenerator
from app.crud.meter import MeterConsumptionCRUD
from app.schemas.fraud_detection import (
    FraudDetectionRequest, FraudDetectionResponse,
    BatchFraudDetectionRequest, BatchFraudDetectionResponse,
    BaselineGenerationRequest, BaselineResponse,
    SystemStatusResponse, SystemConfigRequest
)

logger = get_logger("edg.api.fraud_detection")
router = APIRouter(prefix="/fraud-detection", tags=["fraud-detection"])

# Global fraud detection orchestrator instance
fraud_orchestrator: Optional[FraudDetectionOrchestrator] = None


async def get_fraud_orchestrator() -> FraudDetectionOrchestrator:
    """Get or create fraud detection orchestrator."""
    global fraud_orchestrator
    
    if fraud_orchestrator is None:
        fraud_orchestrator = create_fraud_detection_orchestrator()
        
        # Initialize with database session
        async with get_db() as db:
            await fraud_orchestrator.initialize_system(db)
    
    return fraud_orchestrator


@router.post("/analyze", response_model=FraudDetectionResponse)
async def analyze_meter_fraud(
    request: FraudDetectionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Analyze meter data for fraud detection.
    
    Performs real-time fraud detection analysis on meter consumption data.
    """
    try:
        # Get consumption data for the specified time range
        end_time = request.end_time or datetime.utcnow()
        start_time = request.start_time or (end_time - timedelta(hours=24))
        
        # Retrieve consumption data
        consumption_records = await MeterConsumptionCRUD.get_consumption_by_time_range(
            db, request.meter_id, start_time, end_time
        )
        
        if not consumption_records:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No consumption data found for meter {request.meter_id} in specified time range"
            )
        
        # Convert to DataFrame
        data = []
        for record in consumption_records:
            data.append({
                'timestamp': record.timestamp,
                'active_energy_import': record.active_energy_import,
                'active_energy_export': record.active_energy_export or 0,
                'reactive_energy_import': record.reactive_energy_import or 0,
                'reactive_energy_export': record.reactive_energy_export or 0,
                'active_power': record.active_power or 0,
                'reactive_power': record.reactive_power or 0,
                'apparent_power': record.apparent_power or 0,
                'power_factor': record.power_factor or 0.9,
                'frequency': record.frequency or 50.0,
                'voltage_l1': record.voltage_l1 or 230.0,
                'voltage_l2': record.voltage_l2 or 230.0,
                'voltage_l3': record.voltage_l3 or 230.0,
                'current_l1': record.current_l1 or 0,
                'current_l2': record.current_l2 or 0,
                'current_l3': record.current_l3 or 0
            })
        
        consumption_df = pd.DataFrame(data)
        consumption_df['timestamp'] = pd.to_datetime(consumption_df['timestamp'])
        consumption_df = consumption_df.sort_values('timestamp')
        
        # Process through fraud detection pipeline
        results = await orchestrator.process_meter_data(
            meter_id=request.meter_id,
            consumption_data=consumption_df,
            db_session=db,
            real_time=True
        )
        
        # Handle processing errors
        if "error" in results:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Fraud detection processing failed: {results['error']}"
            )
        
        logger.info(f"Fraud detection analysis completed for meter {request.meter_id}")
        
        return FraudDetectionResponse(**results)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in fraud detection analysis: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Fraud detection analysis failed"
        )


@router.post("/batch-analyze", response_model=BatchFraudDetectionResponse)
async def batch_analyze_fraud(
    request: BatchFraudDetectionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Perform batch fraud detection analysis on multiple meters.
    
    Analyzes multiple meters for fraud patterns in a single request.
    """
    try:
        if len(request.meter_ids) > 1000:  # Limit batch size
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Batch size cannot exceed 1000 meters"
            )
        
        # Process in background if requested
        if request.async_processing:
            background_tasks.add_task(
                _process_batch_fraud_detection,
                request.meter_ids,
                request.time_range_hours,
                db,
                orchestrator
            )
            
            return BatchFraudDetectionResponse(
                batch_id=f"batch_{datetime.utcnow().timestamp()}",
                status="processing",
                message="Batch fraud detection started in background",
                meters_requested=len(request.meter_ids),
                processing_started_at=datetime.utcnow()
            )
        
        # Process synchronously
        results = await orchestrator.batch_process_meters(
            meter_ids=request.meter_ids,
            db_session=db,
            time_range_hours=request.time_range_hours
        )
        
        # Handle processing errors
        if "error" in results:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Batch fraud detection failed: {results['error']}"
            )
        
        logger.info(f"Batch fraud detection completed for {len(request.meter_ids)} meters")
        
        return BatchFraudDetectionResponse(
            batch_id=f"batch_{results['batch_processing_timestamp'].timestamp()}",
            status="completed",
            message="Batch fraud detection completed successfully",
            **results
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in batch fraud detection: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Batch fraud detection failed"
        )


@router.post("/baseline/generate", response_model=BaselineResponse)
async def generate_baseline_profile(
    request: BaselineGenerationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Generate baseline consumption profile for a meter.
    
    Creates or updates the baseline profile used for anomaly detection.
    """
    try:
        # Get historical consumption data
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=request.days_lookback)
        
        consumption_records = await MeterConsumptionCRUD.get_consumption_by_time_range(
            db, request.meter_id, start_time, end_time
        )
        
        if not consumption_records:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No consumption data found for meter {request.meter_id}"
            )
        
        # Convert to DataFrame
        data = []
        for record in consumption_records:
            data.append({
                'timestamp': record.timestamp,
                'active_energy_import': record.active_energy_import,
                'active_energy_export': record.active_energy_export or 0,
                'power_factor': record.power_factor or 0.9,
                'voltage_l1': record.voltage_l1 or 230.0,
                'voltage_l2': record.voltage_l2 or 230.0,
                'voltage_l3': record.voltage_l3 or 230.0,
                'current_l1': record.current_l1 or 0,
                'current_l2': record.current_l2 or 0,
                'current_l3': record.current_l3 or 0
            })
        
        consumption_df = pd.DataFrame(data)
        consumption_df['timestamp'] = pd.to_datetime(consumption_df['timestamp'])
        
        # Generate baseline profile
        baseline_generator = BaselineProfileGenerator()
        baseline_profile = baseline_generator.generate_customer_baseline(
            meter_id=request.meter_id,
            consumption_data=consumption_df,
            days_lookback=request.days_lookback
        )
        
        logger.info(f"Generated baseline profile for meter {request.meter_id}")
        
        return BaselineResponse(
            meter_id=request.meter_id,
            baseline_profile=baseline_profile,
            generated_at=datetime.utcnow(),
            data_points_used=len(consumption_df),
            days_analyzed=request.days_lookback
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating baseline profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Baseline profile generation failed"
        )


@router.get("/baseline/{meter_id}", response_model=BaselineResponse)
async def get_baseline_profile(
    meter_id: str,
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Get existing baseline profile for a meter.
    
    Returns the current baseline profile if available.
    """
    try:
        baseline_profile = orchestrator.baseline_generator.get_baseline(meter_id)
        
        if not baseline_profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No baseline profile found for meter {meter_id}"
            )
        
        return BaselineResponse(
            meter_id=meter_id,
            baseline_profile=baseline_profile,
            generated_at=baseline_profile.get('generated_at'),
            data_points_used=baseline_profile.get('data_points', 0),
            days_analyzed=baseline_profile.get('period_days', 0)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving baseline profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve baseline profile"
        )


@router.get("/system/status", response_model=SystemStatusResponse)
async def get_system_status(
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Get fraud detection system status and statistics.
    
    Returns current system status, configuration, and processing statistics.
    """
    try:
        status_info = orchestrator.get_system_status()
        
        return SystemStatusResponse(**status_info)
        
    except Exception as e:
        logger.error(f"Error getting system status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get system status"
        )


@router.post("/system/configure")
async def configure_system(
    config_request: SystemConfigRequest,
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Update fraud detection system configuration.
    
    Updates system settings and parameters.
    """
    try:
        # Update configuration
        if config_request.anomaly_detection_enabled is not None:
            orchestrator.config.anomaly_detection_enabled = config_request.anomaly_detection_enabled
        
        if config_request.classification_enabled is not None:
            orchestrator.config.classification_enabled = config_request.classification_enabled
        
        if config_request.alert_generation_enabled is not None:
            orchestrator.config.alert_generation_enabled = config_request.alert_generation_enabled
        
        if config_request.min_confidence_threshold is not None:
            orchestrator.config.min_confidence_threshold = config_request.min_confidence_threshold
        
        if config_request.batch_size is not None:
            orchestrator.config.batch_size = config_request.batch_size
        
        logger.info("Fraud detection system configuration updated")
        
        return {
            "message": "Configuration updated successfully",
            "updated_at": datetime.utcnow(),
            "current_config": {
                "anomaly_detection_enabled": orchestrator.config.anomaly_detection_enabled,
                "classification_enabled": orchestrator.config.classification_enabled,
                "alert_generation_enabled": orchestrator.config.alert_generation_enabled,
                "min_confidence_threshold": orchestrator.config.min_confidence_threshold,
                "batch_size": orchestrator.config.batch_size
            }
        }
        
    except Exception as e:
        logger.error(f"Error updating system configuration: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update system configuration"
        )


@router.post("/system/retrain")
async def retrain_models(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    orchestrator: FraudDetectionOrchestrator = Depends(get_fraud_orchestrator)
):
    """
    Retrain fraud detection models with latest data.
    
    Initiates retraining of anomaly detection and classification models.
    """
    try:
        # Start retraining in background
        background_tasks.add_task(_retrain_fraud_models, db, orchestrator)
        
        return {
            "message": "Model retraining started in background",
            "started_at": datetime.utcnow(),
            "estimated_completion_time": datetime.utcnow() + timedelta(hours=2)
        }
        
    except Exception as e:
        logger.error(f"Error starting model retraining: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start model retraining"
        )


@router.get("/statistics")
async def get_fraud_statistics(
    time_range: str = Query("7d", description="Time range: 24h, 7d, or 30d"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get fraud detection statistics and metrics.
    
    Returns fraud detection performance metrics and trends.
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
        
        # Get fraud detection statistics from database
        # This would be implemented with proper CRUD operations
        statistics = {
            "time_range": time_range,
            "total_analyses": 0,
            "fraud_cases_detected": 0,
            "false_positive_rate": 0.0,
            "detection_accuracy": 0.0,
            "avg_processing_time_ms": 0.0,
            "top_fraud_types": [],
            "detection_trend": []
        }
        
        return statistics
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting fraud statistics: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get fraud statistics"
        )


async def _process_batch_fraud_detection(
    meter_ids: List[str],
    time_range_hours: int,
    db_session: AsyncSession,
    orchestrator: FraudDetectionOrchestrator
):
    """Background task for batch fraud detection processing."""
    try:
        logger.info(f"Starting background batch fraud detection for {len(meter_ids)} meters")
        
        results = await orchestrator.batch_process_meters(
            meter_ids=meter_ids,
            db_session=db_session,
            time_range_hours=time_range_hours
        )
        
        logger.info(f"Background batch fraud detection completed: {results.get('meters_processed', 0)} meters processed")
        
    except Exception as e:
        logger.error(f"Error in background batch fraud detection: {str(e)}")


async def _retrain_fraud_models(
    db_session: AsyncSession,
    orchestrator: FraudDetectionOrchestrator
):
    """Background task for model retraining."""
    try:
        logger.info("Starting fraud detection model retraining")
        
        success = await orchestrator.initialize_system(db_session)
        
        if success:
            logger.info("Fraud detection model retraining completed successfully")
        else:
            logger.error("Fraud detection model retraining failed")
        
    except Exception as e:
        logger.error(f"Error in model retraining: {str(e)}")