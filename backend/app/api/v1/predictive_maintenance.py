"""
API endpoints for predictive maintenance and equipment monitoring.
Provides REST API for equipment health monitoring, status tracking, and maintenance management.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from ...db.postgres import get_db
from ...models.production_equipment import (
    EquipmentType, EquipmentStatus, EquipmentMeasurementCreate
)
from ...crud.production_equipment import ProductionEquipmentCRUD
from ...services.predictive_maintenance.equipment_health_monitor import (
    EquipmentHealthMonitor, HealthStatus, HealthMetrics
)
from ...services.predictive_maintenance.equipment_status_tracker import (
    EquipmentStatusTracker, StatusChangeType, EquipmentStatusSnapshot
)
from ...services.predictive_maintenance.iot_data_ingestion import (
    IoTDataIngestionService, SensorConfig, SensorType, DataProtocol
)
from ...services.predictive_maintenance.predictive_algorithms import (
    PredictiveMaintenanceAlgorithms,
    RULPrediction,
    FailurePrediction,
    MaintenanceRecommendation
)
from ...services.predictive_maintenance.maintenance_workflow import (
    MaintenanceWorkflowManager,
    WorkOrder,
    WorkOrderStatus,
    WorkOrderPriority,
    TaskStatus,
    WorkOrderTask,
    MaintenancePerformanceMetrics
)
from ...core.logging import get_logger
from ...schemas.maintenance_workflow import (
    WorkOrderCreateRequest,
    EmergencyWorkOrderRequest,
    WorkOrderAssignmentRequest,
    WorkOrderProgressUpdate,
    WorkOrderCompletionRequest,
    WorkOrderResponse,
    WorkOrderTaskResponse,
    MaintenancePerformanceResponse,
    WorkOrderSummaryResponse,
    MaintenanceHistoryResponse
)

logger = get_logger("edg.api.predictive_maintenance")

router = APIRouter(prefix="/predictive-maintenance", tags=["Predictive Maintenance"])

# Initialize services
health_monitor = EquipmentHealthMonitor()
status_tracker = EquipmentStatusTracker()
iot_service = IoTDataIngestionService(health_monitor)
predictive_algorithms = PredictiveMaintenanceAlgorithms()
workflow_manager = MaintenanceWorkflowManager()


# Pydantic models for API

class HealthMetricsResponse(BaseModel):
    """Response model for equipment health metrics."""
    equipment_id: str
    timestamp: datetime
    overall_health_score: float
    health_status: HealthStatus
    component_scores: Dict[str, float]
    anomalies: List[Dict[str, Any]]
    trend_indicators: Dict[str, float]
    recommendations: List[str]


class StatusSnapshotResponse(BaseModel):
    """Response model for equipment status snapshot."""
    equipment_id: str
    timestamp: datetime
    operational_status: EquipmentStatus
    health_status: HealthStatus
    health_score: float
    component_scores: Dict[str, float]
    active_anomalies: List[Dict[str, Any]]
    performance_metrics: Dict[str, float]
    last_maintenance: Optional[datetime]
    next_maintenance_due: Optional[datetime]
    uptime_hours: float
    availability_percent: float


class SensorDataRequest(BaseModel):
    """Request model for sensor data submission."""
    equipment_id: str = Field(..., description="Equipment identifier")
    timestamp: datetime = Field(..., description="Measurement timestamp")
    voltage_l1: Optional[float] = Field(None, description="L1 voltage in V")
    voltage_l2: Optional[float] = Field(None, description="L2 voltage in V")
    voltage_l3: Optional[float] = Field(None, description="L3 voltage in V")
    current_l1: Optional[float] = Field(None, description="L1 current in A")
    current_l2: Optional[float] = Field(None, description="L2 current in A")
    current_l3: Optional[float] = Field(None, description="L3 current in A")
    active_power: Optional[float] = Field(None, description="Active power in MW")
    reactive_power: Optional[float] = Field(None, description="Reactive power in MVAR")
    frequency: Optional[float] = Field(None, description="Frequency in Hz")
    winding_temp_1: Optional[float] = Field(None, description="Winding temperature 1 in °C")
    winding_temp_2: Optional[float] = Field(None, description="Winding temperature 2 in °C")
    oil_temp_top: Optional[float] = Field(None, description="Top oil temperature in °C")
    oil_temp_bottom: Optional[float] = Field(None, description="Bottom oil temperature in °C")
    ambient_temperature: Optional[float] = Field(None, description="Ambient temperature in °C")
    vibration_x: Optional[float] = Field(None, description="X-axis vibration in mm/s")
    vibration_y: Optional[float] = Field(None, description="Y-axis vibration in mm/s")
    vibration_z: Optional[float] = Field(None, description="Z-axis vibration in mm/s")
    bearing_temp_1: Optional[float] = Field(None, description="Bearing temperature 1 in °C")
    bearing_temp_2: Optional[float] = Field(None, description="Bearing temperature 2 in °C")
    hydrogen_ppm: Optional[float] = Field(None, description="Hydrogen concentration in ppm")
    methane_ppm: Optional[float] = Field(None, description="Methane concentration in ppm")
    ethane_ppm: Optional[float] = Field(None, description="Ethane concentration in ppm")
    ethylene_ppm: Optional[float] = Field(None, description="Ethylene concentration in ppm")
    acetylene_ppm: Optional[float] = Field(None, description="Acetylene concentration in ppm")
    carbon_monoxide_ppm: Optional[float] = Field(None, description="CO concentration in ppm")
    carbon_dioxide_ppm: Optional[float] = Field(None, description="CO2 concentration in ppm")
    insulation_resistance: Optional[float] = Field(None, description="Insulation resistance in MΩ")
    power_factor: Optional[float] = Field(None, description="Power factor")
    measurement_source: str = Field("api", description="Source of measurement")


class SensorConfigRequest(BaseModel):
    """Request model for sensor configuration."""
    sensor_id: str
    equipment_id: str
    sensor_type: SensorType
    protocol: DataProtocol
    endpoint: str
    polling_interval: int
    data_mapping: Dict[str, str]
    authentication: Optional[Dict[str, str]] = None
    enabled: bool = True


class HealthSummaryResponse(BaseModel):
    """Response model for equipment health summary."""
    total_equipment: int
    health_distribution: Dict[str, int]
    critical_equipment: List[Dict[str, Any]]
    maintenance_due: List[Dict[str, Any]]


# API Endpoints

@router.post("/sensor-data", response_model=HealthMetricsResponse)
async def submit_sensor_data(
    sensor_data: SensorDataRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Submit IoT sensor data for equipment health monitoring.
    
    This endpoint processes sensor measurements and returns health metrics
    including anomaly detection and maintenance recommendations.
    """
    try:
        # Convert to measurement create model
        measurement_data = EquipmentMeasurementCreate(**sensor_data.dict())
        
        # Process through health monitor
        health_metrics = await health_monitor.process_sensor_data(db, measurement_data)
        
        # Update status tracker
        status_changes = await status_tracker.update_equipment_status(
            db, sensor_data.equipment_id, health_metrics
        )
        
        logger.info(
            f"Processed sensor data",
            equipment_id=sensor_data.equipment_id,
            health_score=health_metrics.overall_health_score,
            anomalies=len(health_metrics.anomalies),
            status_changes=len(status_changes)
        )
        
        return HealthMetricsResponse(
            equipment_id=health_metrics.equipment_id,
            timestamp=health_metrics.timestamp,
            overall_health_score=health_metrics.overall_health_score,
            health_status=health_metrics.health_status,
            component_scores=health_metrics.component_scores,
            anomalies=health_metrics.anomalies,
            trend_indicators=health_metrics.trend_indicators,
            recommendations=health_metrics.recommendations
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing sensor data", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/health", response_model=HealthMetricsResponse)
async def get_equipment_health(
    equipment_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get current health metrics for specific equipment."""
    try:
        # Get latest measurements
        measurements = await EquipmentMeasurementCRUD.get_latest_measurements(
            db, equipment_id, 1
        )
        
        if not measurements:
            raise HTTPException(
                status_code=404, 
                detail=f"No measurements found for equipment {equipment_id}"
            )
        
        # Get current status from tracker
        current_status = status_tracker.get_current_status(equipment_id)
        
        if not current_status:
            raise HTTPException(
                status_code=404,
                detail=f"No status information found for equipment {equipment_id}"
            )
        
        return HealthMetricsResponse(
            equipment_id=equipment_id,
            timestamp=current_status.timestamp,
            overall_health_score=current_status.health_score,
            health_status=current_status.health_status,
            component_scores=current_status.component_scores,
            anomalies=current_status.active_anomalies,
            trend_indicators={},  # Would need to calculate from measurements
            recommendations=[]  # Would need to generate based on current status
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting equipment health", equipment_id=equipment_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/status", response_model=StatusSnapshotResponse)
async def get_equipment_status(
    equipment_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get current status snapshot for specific equipment."""
    try:
        current_status = status_tracker.get_current_status(equipment_id)
        
        if not current_status:
            raise HTTPException(
                status_code=404,
                detail=f"No status information found for equipment {equipment_id}"
            )
        
        return StatusSnapshotResponse(
            equipment_id=current_status.equipment_id,
            timestamp=current_status.timestamp,
            operational_status=current_status.operational_status,
            health_status=current_status.health_status,
            health_score=current_status.health_score,
            component_scores=current_status.component_scores,
            active_anomalies=current_status.active_anomalies,
            performance_metrics=current_status.performance_metrics,
            last_maintenance=current_status.last_maintenance,
            next_maintenance_due=current_status.next_maintenance_due,
            uptime_hours=current_status.uptime_hours,
            availability_percent=current_status.availability_percent
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting equipment status", equipment_id=equipment_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/status-history")
async def get_equipment_status_history(
    equipment_id: str,
    start_time: Optional[datetime] = Query(None, description="Start time for history"),
    end_time: Optional[datetime] = Query(None, description="End time for history"),
    change_types: Optional[List[StatusChangeType]] = Query(None, description="Filter by change types"),
    limit: int = Query(100, description="Maximum number of records")
):
    """Get equipment status change history."""
    try:
        # Set default time range if not provided
        if not end_time:
            end_time = datetime.utcnow()
        if not start_time:
            start_time = end_time - timedelta(days=7)
        
        history = await status_tracker.get_equipment_status_history(
            equipment_id, start_time, end_time, change_types
        )
        
        # Limit results
        history = history[:limit]
        
        return {
            "equipment_id": equipment_id,
            "period": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat()
            },
            "total_changes": len(history),
            "changes": [
                {
                    "timestamp": event.timestamp.isoformat(),
                    "change_type": event.change_type.value,
                    "previous_value": event.previous_value,
                    "new_value": event.new_value,
                    "severity": event.severity,
                    "description": event.description,
                    "metadata": event.metadata
                }
                for event in history
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting status history", equipment_id=equipment_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/health-summary", response_model=HealthSummaryResponse)
async def get_health_summary(
    substation_name: Optional[str] = Query(None, description="Filter by substation"),
    equipment_type: Optional[EquipmentType] = Query(None, description="Filter by equipment type"),
    db: AsyncSession = Depends(get_db)
):
    """Get health summary for equipment."""
    try:
        # Get equipment summary from status tracker
        equipment_summary = status_tracker.get_equipment_summary()
        
        # Get equipment due for maintenance
        maintenance_due = await ProductionEquipmentCRUD.get_equipment_due_for_maintenance(
            db, days_ahead=30
        )
        
        maintenance_due_list = [
            {
                "equipment_id": eq.equipment_id,
                "equipment_name": eq.equipment_name,
                "substation": eq.substation_name,
                "next_maintenance_due": eq.next_maintenance_due.isoformat() if eq.next_maintenance_due else None,
                "criticality_level": eq.criticality_level
            }
            for eq in maintenance_due
        ]
        
        return HealthSummaryResponse(
            total_equipment=equipment_summary["total_equipment"],
            health_distribution=equipment_summary["health_distribution"],
            critical_equipment=equipment_summary["critical_equipment"],
            maintenance_due=maintenance_due_list
        )
        
    except Exception as e:
        logger.error(f"Error getting health summary", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/sensors/register")
async def register_sensor(sensor_config: SensorConfigRequest):
    """Register a new IoT sensor for data collection."""
    try:
        config = SensorConfig(
            sensor_id=sensor_config.sensor_id,
            equipment_id=sensor_config.equipment_id,
            sensor_type=sensor_config.sensor_type,
            protocol=sensor_config.protocol,
            endpoint=sensor_config.endpoint,
            polling_interval=sensor_config.polling_interval,
            data_mapping=sensor_config.data_mapping,
            authentication=sensor_config.authentication,
            enabled=sensor_config.enabled
        )
        
        iot_service.register_sensor(config)
        
        return {
            "success": True,
            "message": f"Sensor {sensor_config.sensor_id} registered successfully",
            "sensor_id": sensor_config.sensor_id
        }
        
    except Exception as e:
        logger.error(f"Error registering sensor", sensor_id=sensor_config.sensor_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/sensors/{sensor_id}")
async def unregister_sensor(sensor_id: str):
    """Unregister an IoT sensor."""
    try:
        iot_service.unregister_sensor(sensor_id)
        
        return {
            "success": True,
            "message": f"Sensor {sensor_id} unregistered successfully"
        }
        
    except Exception as e:
        logger.error(f"Error unregistering sensor", sensor_id=sensor_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/sensors/status")
async def get_sensors_status():
    """Get status of all registered IoT sensors."""
    try:
        return iot_service.get_sensor_status()
        
    except Exception as e:
        logger.error(f"Error getting sensor status", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/sensors/{sensor_id}/test")
async def test_sensor_connection(sensor_id: str):
    """Test connection to a specific IoT sensor."""
    try:
        result = await iot_service.test_sensor_connection(sensor_id)
        return result
        
    except Exception as e:
        logger.error(f"Error testing sensor connection", sensor_id=sensor_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/equipment/{equipment_id}/simulate")
async def simulate_equipment_data(
    equipment_id: str,
    background_tasks: BackgroundTasks,
    duration_minutes: int = Query(60, description="Simulation duration in minutes"),
    db: AsyncSession = Depends(get_db)
):
    """Start sensor data simulation for testing purposes."""
    try:
        # Verify equipment exists
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
        if not equipment:
            raise HTTPException(status_code=404, detail=f"Equipment {equipment_id} not found")
        
        # Start simulation in background
        background_tasks.add_task(
            iot_service.simulate_sensor_data,
            db,
            equipment_id,
            duration_minutes
        )
        
        return {
            "success": True,
            "message": f"Started sensor data simulation for equipment {equipment_id}",
            "duration_minutes": duration_minutes
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error starting simulation", equipment_id=equipment_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/anomalies")
async def get_equipment_anomalies(
    equipment_id: str,
    start_time: Optional[datetime] = Query(None, description="Start time for anomaly search"),
    end_time: Optional[datetime] = Query(None, description="End time for anomaly search"),
    severity_threshold: float = Query(0.5, description="Minimum severity threshold")
):
    """Get anomalies detected for specific equipment."""
    try:
        # Set default time range
        if not end_time:
            end_time = datetime.utcnow()
        if not start_time:
            start_time = end_time - timedelta(days=7)
        
        # Get status history with anomaly events
        history = await status_tracker.get_equipment_status_history(
            equipment_id, start_time, end_time, [StatusChangeType.ANOMALY_DETECTED]
        )
        
        # Filter by severity
        anomalies = [
            {
                "timestamp": event.timestamp.isoformat(),
                "anomaly_type": event.new_value,
                "severity": event.severity,
                "description": event.description,
                "metadata": event.metadata
            }
            for event in history
            if event.severity >= severity_threshold
        ]
        
        return {
            "equipment_id": equipment_id,
            "period": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat()
            },
            "total_anomalies": len(anomalies),
            "anomalies": anomalies
        }
        
    except Exception as e:
        logger.error(f"Error getting equipment anomalies", equipment_id=equipment_id, error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/dashboard/overview")
async def get_dashboard_overview(
    db: AsyncSession = Depends(get_db)
):
    """Get overview data for predictive maintenance dashboard."""
    try:
        # Get equipment summary
        equipment_summary = status_tracker.get_equipment_summary()
        
        # Get critical equipment
        critical_equipment = await ProductionEquipmentCRUD.get_critical_equipment(db, 2)
        
        # Get maintenance due
        maintenance_due = await ProductionEquipmentCRUD.get_equipment_due_for_maintenance(db, 7)
        
        return {
            "summary": equipment_summary,
            "critical_equipment_count": len(critical_equipment),
            "maintenance_due_count": len(maintenance_due),
            "sensor_status": iot_service.get_sensor_status(),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting dashboard overview", error=str(e))
        raise HTTPException(status_code=500, detail="Internal server error")


# Additional Pydantic models for predictive algorithms

class RULPredictionResponse(BaseModel):
    """Response model for RUL prediction."""
    equipment_id: str
    prediction_date: datetime
    remaining_life_days: float
    confidence: float
    failure_mode: str
    contributing_factors: List[str]
    uncertainty_range: tuple[float, float]


class FailurePredictionResponse(BaseModel):
    """Response model for failure prediction."""
    equipment_id: str
    prediction_date: datetime
    failure_probability: float
    predicted_failure_time: datetime
    failure_mode: str
    warning_level: str
    confidence: float
    key_indicators: List[dict]


class MaintenanceRecommendationResponse(BaseModel):
    """Response model for maintenance recommendation."""
    equipment_id: str
    maintenance_type: str
    recommended_date: datetime
    priority: str
    estimated_duration_hours: float
    estimated_cost: float
    risk_if_deferred: float
    required_resources: List[str]
    maintenance_tasks: List[str]


class MaintenanceOptimizationRequest(BaseModel):
    """Request model for maintenance schedule optimization."""
    equipment_ids: List[str] = Field(..., min_items=1, max_items=100)
    planning_horizon_days: int = Field(90, ge=7, le=365)


# Predictive Algorithms Endpoints

@router.get("/equipment/{equipment_id}/rul-prediction", response_model=RULPredictionResponse)
async def get_rul_prediction(
    equipment_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get Remaining Useful Life (RUL) prediction for equipment.
    
    Args:
        equipment_id: Equipment identifier
        db: Database session
        
    Returns:
        RUL prediction with confidence and contributing factors
    """
    try:
        prediction = await predictive_algorithms.predict_remaining_useful_life(db, equipment_id)
        
        return RULPredictionResponse(
            equipment_id=prediction.equipment_id,
            prediction_date=prediction.prediction_date,
            remaining_life_days=prediction.remaining_life_days,
            confidence=prediction.confidence,
            failure_mode=prediction.failure_mode.value,
            contributing_factors=prediction.contributing_factors,
            uncertainty_range=prediction.uncertainty_range
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error predicting RUL for equipment {equipment_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/equipment/{equipment_id}/failure-prediction", response_model=Optional[FailurePredictionResponse])
async def get_failure_prediction(
    equipment_id: str,
    prediction_horizon_hours: int = Query(168, description="Prediction time horizon in hours"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get failure prediction for equipment within specified time horizon.
    
    Args:
        equipment_id: Equipment identifier
        prediction_horizon_hours: Prediction time horizon in hours
        db: Database session
        
    Returns:
        Failure prediction if failure is predicted, None otherwise
    """
    try:
        prediction = await predictive_algorithms.predict_failure(
            db, equipment_id, prediction_horizon_hours
        )
        
        if prediction is None:
            return None
        
        return FailurePredictionResponse(
            equipment_id=prediction.equipment_id,
            prediction_date=prediction.prediction_date,
            failure_probability=prediction.failure_probability,
            predicted_failure_time=prediction.predicted_failure_time,
            failure_mode=prediction.failure_mode.value,
            warning_level=prediction.warning_level,
            confidence=prediction.confidence,
            key_indicators=prediction.key_indicators
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error predicting failure for equipment {equipment_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.post("/maintenance-schedule/optimize", response_model=List[MaintenanceRecommendationResponse])
async def optimize_maintenance_schedule(
    request: MaintenanceOptimizationRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Optimize maintenance schedule for multiple equipment.
    
    Args:
        request: Optimization request with equipment IDs and planning horizon
        db: Database session
        
    Returns:
        List of maintenance recommendations optimized for resource constraints
    """
    try:
        recommendations = await predictive_algorithms.optimize_maintenance_schedule(
            db, request.equipment_ids, request.planning_horizon_days
        )
        
        return [
            MaintenanceRecommendationResponse(
                equipment_id=rec.equipment_id,
                maintenance_type=rec.maintenance_type.value,
                recommended_date=rec.recommended_date,
                priority=rec.priority.value,
                estimated_duration_hours=rec.estimated_duration_hours,
                estimated_cost=rec.estimated_cost,
                risk_if_deferred=rec.risk_if_deferred,
                required_resources=rec.required_resources,
                maintenance_tasks=rec.maintenance_tasks
            )
            for rec in recommendations
        ]
        
    except Exception as e:
        logger.error(f"Error optimizing maintenance schedule: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/equipment/{equipment_id}/maintenance-recommendations", response_model=List[MaintenanceRecommendationResponse])
async def get_equipment_maintenance_recommendations(
    equipment_id: str,
    planning_horizon_days: int = Query(90, description="Planning horizon in days"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get maintenance recommendations for a specific equipment.
    
    Args:
        equipment_id: Equipment identifier
        planning_horizon_days: Planning horizon in days
        db: Database session
        
    Returns:
        List of maintenance recommendations for the equipment
    """
    try:
        recommendations = await predictive_algorithms.optimize_maintenance_schedule(
            db, [equipment_id], planning_horizon_days
        )
        
        return [
            MaintenanceRecommendationResponse(
                equipment_id=rec.equipment_id,
                maintenance_type=rec.maintenance_type.value,
                recommended_date=rec.recommended_date,
                priority=rec.priority.value,
                estimated_duration_hours=rec.estimated_duration_hours,
                estimated_cost=rec.estimated_cost,
                risk_if_deferred=rec.risk_if_deferred,
                required_resources=rec.required_resources,
                maintenance_tasks=rec.maintenance_tasks
            )
            for rec in recommendations
        ]
        
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error getting maintenance recommendations for equipment {equipment_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


@router.get("/algorithms/status")
async def get_algorithms_status():
    """
    Get status and configuration of predictive maintenance algorithms.
    
    Returns:
        Algorithm configuration and status information
    """
    try:
        return {
            "status": "operational",
            "algorithms": {
                "rul_prediction": {
                    "supported_equipment_types": [et.value for et in predictive_algorithms.rul_models.keys()],
                    "model_count": len(predictive_algorithms.rul_models)
                },
                "failure_prediction": {
                    "supported_equipment_types": [et.value for et in predictive_algorithms.failure_models.keys()],
                    "model_count": len(predictive_algorithms.failure_models)
                },
                "maintenance_optimization": {
                    "supported_equipment_types": [et.value for et in predictive_algorithms.maintenance_costs.keys()],
                    "cost_models": len(predictive_algorithms.maintenance_costs)
                }
            },
            "features": [
                "Remaining Useful Life (RUL) prediction",
                "72-hour advance failure warning",
                "Maintenance schedule optimization",
                "Multi-equipment resource constraint handling",
                "Confidence scoring for all predictions",
                "Equipment-specific failure mode analysis"
            ]
        }
        
    except Exception as e:
        logger.error(f"Error getting algorithms status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )


# Maintenance Workflow Management Endpoints

# Work Order Management Endpoints

@router.post("/work-orders", response_model=WorkOrderResponse)
async def create_work_order(
    request: WorkOrderCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new work order for equipment maintenance.
    
    Args:
        request: Work order creation request
        db: Database session
        
    Returns:
        Created work order details
    """
    try:
        # Create maintenance recommendation from request
        from ...services.predictive_maintenance.predictive_algorithms import MaintenanceRecommendation
        from ...models.production_equipment import MaintenanceType
        
        recommendation = MaintenanceRecommendation(
            equipment_id=request.equipment_id,
            maintenance_type=MaintenanceType(request.maintenance_type),
            recommended_date=request.requested_date,
            priority=WorkOrderPriority(request.priority),
            estimated_duration_hours=8.0,  # Default
            estimated_cost=request.estimated_cost,
            risk_if_deferred=0.5,  # Default
            required_resources=[],
            maintenance_tasks=[]
        )
        
        work_order = await workflow_manager.generate_work_order_from_recommendation(
            db, recommendation, request.created_by
        )
        
        return WorkOrderResponse(
            work_order_id=work_order.work_order_id,
            equipment_id=work_order.equipment_id,
            equipment_name=work_order.equipment_name,
            substation_name=work_order.substation_name,
            maintenance_type=work_order.maintenance_type.value,
            priority=work_order.priority.value,
            status=work_order.status.value,
            title=work_order.title,
            description=work_order.description,
            requested_date=work_order.requested_date,
            scheduled_start_date=work_order.scheduled_start_date,
            scheduled_end_date=work_order.scheduled_end_date,
            actual_start_date=work_order.actual_start_date,
            actual_end_date=work_order.actual_end_date,
            assigned_supervisor=work_order.assigned_supervisor,
            assigned_technicians=work_order.assigned_technicians,
            estimated_total_hours=work_order.estimated_total_hours,
            estimated_cost=work_order.estimated_cost,
            completion_percentage=work_order.completion_percentage,
            actual_cost=work_order.actual_cost,
            created_at=work_order.created_at,
            updated_at=work_order.updated_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating work order: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/work-orders/emergency", response_model=WorkOrderResponse)
async def create_emergency_work_order(
    equipment_id: str,
    description: str,
    created_by: str,
    failure_details: Optional[Dict[str, Any]] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Create an emergency work order for equipment failure.
    
    Args:
        equipment_id: Equipment identifier
        description: Failure description
        created_by: User creating the work order
        failure_details: Additional failure information
        db: Database session
        
    Returns:
        Created emergency work order
    """
    try:
        work_order = await workflow_manager.create_emergency_work_order(
            db, equipment_id, description, created_by, failure_details
        )
        
        return WorkOrderResponse(
            work_order_id=work_order.work_order_id,
            equipment_id=work_order.equipment_id,
            equipment_name=work_order.equipment_name,
            substation_name=work_order.substation_name,
            maintenance_type=work_order.maintenance_type.value,
            priority=work_order.priority.value,
            status=work_order.status.value,
            title=work_order.title,
            description=work_order.description,
            requested_date=work_order.requested_date,
            scheduled_start_date=work_order.scheduled_start_date,
            scheduled_end_date=work_order.scheduled_end_date,
            actual_start_date=work_order.actual_start_date,
            actual_end_date=work_order.actual_end_date,
            assigned_supervisor=work_order.assigned_supervisor,
            assigned_technicians=work_order.assigned_technicians,
            estimated_total_hours=work_order.estimated_total_hours,
            estimated_cost=work_order.estimated_cost,
            completion_percentage=work_order.completion_percentage,
            actual_cost=work_order.actual_cost,
            created_at=work_order.created_at,
            updated_at=work_order.updated_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating emergency work order: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/work-orders", response_model=List[WorkOrderResponse])
async def get_work_orders(
    equipment_id: Optional[str] = Query(None, description="Filter by equipment ID"),
    status: Optional[str] = Query(None, description="Filter by status"),
    priority: Optional[str] = Query(None, description="Filter by priority"),
    limit: int = Query(50, description="Maximum number of work orders to return")
):
    """
    Get work orders with optional filters.
    
    Args:
        equipment_id: Optional equipment ID filter
        status: Optional status filter
        priority: Optional priority filter
        limit: Maximum number of results
        
    Returns:
        List of work orders matching filters
    """
    try:
        status_filter = WorkOrderStatus(status) if status else None
        priority_filter = WorkOrderPriority(priority) if priority else None
        
        work_orders = workflow_manager.get_active_work_orders(
            equipment_id=equipment_id,
            status=status_filter,
            priority=priority_filter
        )
        
        # Limit results
        work_orders = work_orders[:limit]
        
        return [
            WorkOrderResponse(
                work_order_id=wo.work_order_id,
                equipment_id=wo.equipment_id,
                equipment_name=wo.equipment_name,
                substation_name=wo.substation_name,
                maintenance_type=wo.maintenance_type.value,
                priority=wo.priority.value,
                status=wo.status.value,
                title=wo.title,
                description=wo.description,
                requested_date=wo.requested_date,
                scheduled_start_date=wo.scheduled_start_date,
                scheduled_end_date=wo.scheduled_end_date,
                actual_start_date=wo.actual_start_date,
                actual_end_date=wo.actual_end_date,
                assigned_supervisor=wo.assigned_supervisor,
                assigned_technicians=wo.assigned_technicians,
                estimated_total_hours=wo.estimated_total_hours,
                estimated_cost=wo.estimated_cost,
                completion_percentage=wo.completion_percentage,
                actual_cost=wo.actual_cost,
                created_at=wo.created_at,
                updated_at=wo.updated_at
            )
            for wo in work_orders
        ]
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting work orders: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/work-orders/{work_order_id}", response_model=WorkOrderResponse)
async def get_work_order(work_order_id: str):
    """
    Get specific work order by ID.
    
    Args:
        work_order_id: Work order identifier
        
    Returns:
        Work order details
    """
    try:
        work_order = workflow_manager.get_work_order(work_order_id)
        
        if not work_order:
            raise HTTPException(
                status_code=404,
                detail=f"Work order {work_order_id} not found"
            )
        
        return WorkOrderResponse(
            work_order_id=work_order.work_order_id,
            equipment_id=work_order.equipment_id,
            equipment_name=work_order.equipment_name,
            substation_name=work_order.substation_name,
            maintenance_type=work_order.maintenance_type.value,
            priority=work_order.priority.value,
            status=work_order.status.value,
            title=work_order.title,
            description=work_order.description,
            requested_date=work_order.requested_date,
            scheduled_start_date=work_order.scheduled_start_date,
            scheduled_end_date=work_order.scheduled_end_date,
            actual_start_date=work_order.actual_start_date,
            actual_end_date=work_order.actual_end_date,
            assigned_supervisor=work_order.assigned_supervisor,
            assigned_technicians=work_order.assigned_technicians,
            estimated_total_hours=work_order.estimated_total_hours,
            estimated_cost=work_order.estimated_cost,
            completion_percentage=work_order.completion_percentage,
            actual_cost=work_order.actual_cost,
            created_at=work_order.created_at,
            updated_at=work_order.updated_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting work order {work_order_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/work-orders/{work_order_id}/tasks", response_model=List[WorkOrderTaskResponse])
async def get_work_order_tasks(work_order_id: str):
    """
    Get tasks for a specific work order.
    
    Args:
        work_order_id: Work order identifier
        
    Returns:
        List of work order tasks
    """
    try:
        work_order = workflow_manager.get_work_order(work_order_id)
        
        if not work_order:
            raise HTTPException(
                status_code=404,
                detail=f"Work order {work_order_id} not found"
            )
        
        return [
            WorkOrderTaskResponse(
                task_id=task.task_id,
                description=task.description,
                estimated_duration_hours=task.estimated_duration_hours,
                required_skills=task.required_skills,
                required_resources=task.required_resources,
                safety_requirements=task.safety_requirements,
                status=task.status.value,
                assigned_to=task.assigned_to,
                actual_start_time=task.actual_start_time,
                actual_end_time=task.actual_end_time,
                notes=task.notes,
                completion_percentage=task.completion_percentage
            )
            for task in work_order.tasks
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting work order tasks: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/work-orders/{work_order_id}/assign", response_model=WorkOrderResponse)
async def assign_work_order(
    work_order_id: str,
    assignment: WorkOrderAssignmentRequest
):
    """
    Assign work order to maintenance team.
    
    Args:
        work_order_id: Work order identifier
        assignment: Assignment details
        
    Returns:
        Updated work order
    """
    try:
        work_order = await workflow_manager.assign_work_order(
            work_order_id,
            assignment.supervisor,
            assignment.technicians,
            assignment.scheduled_start,
            assignment.scheduled_end
        )
        
        return WorkOrderResponse(
            work_order_id=work_order.work_order_id,
            equipment_id=work_order.equipment_id,
            equipment_name=work_order.equipment_name,
            substation_name=work_order.substation_name,
            maintenance_type=work_order.maintenance_type.value,
            priority=work_order.priority.value,
            status=work_order.status.value,
            title=work_order.title,
            description=work_order.description,
            requested_date=work_order.requested_date,
            scheduled_start_date=work_order.scheduled_start_date,
            scheduled_end_date=work_order.scheduled_end_date,
            actual_start_date=work_order.actual_start_date,
            actual_end_date=work_order.actual_end_date,
            assigned_supervisor=work_order.assigned_supervisor,
            assigned_technicians=work_order.assigned_technicians,
            estimated_total_hours=work_order.estimated_total_hours,
            estimated_cost=work_order.estimated_cost,
            completion_percentage=work_order.completion_percentage,
            actual_cost=work_order.actual_cost,
            created_at=work_order.created_at,
            updated_at=work_order.updated_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error assigning work order: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/work-orders/{work_order_id}/progress", response_model=WorkOrderResponse)
async def update_work_order_progress(
    work_order_id: str,
    progress_update: WorkOrderProgressUpdate
):
    """
    Update work order progress and task status.
    
    Args:
        work_order_id: Work order identifier
        progress_update: Progress update details
        
    Returns:
        Updated work order
    """
    try:
        work_order = await workflow_manager.update_work_order_progress(
            work_order_id,
            progress_update.task_updates,
            progress_update.overall_notes
        )
        
        return WorkOrderResponse(
            work_order_id=work_order.work_order_id,
            equipment_id=work_order.equipment_id,
            equipment_name=work_order.equipment_name,
            substation_name=work_order.substation_name,
            maintenance_type=work_order.maintenance_type.value,
            priority=work_order.priority.value,
            status=work_order.status.value,
            title=work_order.title,
            description=work_order.description,
            requested_date=work_order.requested_date,
            scheduled_start_date=work_order.scheduled_start_date,
            scheduled_end_date=work_order.scheduled_end_date,
            actual_start_date=work_order.actual_start_date,
            actual_end_date=work_order.actual_end_date,
            assigned_supervisor=work_order.assigned_supervisor,
            assigned_technicians=work_order.assigned_technicians,
            estimated_total_hours=work_order.estimated_total_hours,
            estimated_cost=work_order.estimated_cost,
            completion_percentage=work_order.completion_percentage,
            actual_cost=work_order.actual_cost,
            created_at=work_order.created_at,
            updated_at=work_order.updated_at
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error updating work order progress: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.put("/work-orders/{work_order_id}/complete", response_model=Dict[str, Any])
async def complete_work_order(
    work_order_id: str,
    completion: WorkOrderCompletionRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Complete work order and create maintenance record.
    
    Args:
        work_order_id: Work order identifier
        completion: Completion details
        db: Database session
        
    Returns:
        Completion confirmation with maintenance record ID
    """
    try:
        maintenance_record = await workflow_manager.complete_work_order(
            db,
            work_order_id,
            completion.completion_notes,
            completion.parts_used,
            completion.actual_cost,
            completion.post_maintenance_condition
        )
        
        return {
            "success": True,
            "message": f"Work order {work_order_id} completed successfully",
            "maintenance_record_id": maintenance_record.maintenance_id,
            "work_order_id": work_order_id
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error completing work order: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/work-orders/prioritize", response_model=List[WorkOrderResponse])
async def prioritize_work_orders(
    work_order_ids: Optional[List[str]] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Prioritize work orders based on multiple criteria.
    
    Args:
        work_order_ids: Specific work orders to prioritize (None for all active)
        db: Database session
        
    Returns:
        List of work orders sorted by priority
    """
    try:
        prioritized_orders = await workflow_manager.prioritize_work_orders(
            db, work_order_ids
        )
        
        return [
            WorkOrderResponse(
                work_order_id=wo.work_order_id,
                equipment_id=wo.equipment_id,
                equipment_name=wo.equipment_name,
                substation_name=wo.substation_name,
                maintenance_type=wo.maintenance_type.value,
                priority=wo.priority.value,
                status=wo.status.value,
                title=wo.title,
                description=wo.description,
                requested_date=wo.requested_date,
                scheduled_start_date=wo.scheduled_start_date,
                scheduled_end_date=wo.scheduled_end_date,
                actual_start_date=wo.actual_start_date,
                actual_end_date=wo.actual_end_date,
                assigned_supervisor=wo.assigned_supervisor,
                assigned_technicians=wo.assigned_technicians,
                estimated_total_hours=wo.estimated_total_hours,
                estimated_cost=wo.estimated_cost,
                completion_percentage=wo.completion_percentage,
                actual_cost=wo.actual_cost,
                created_at=wo.created_at,
                updated_at=wo.updated_at
            )
            for wo in prioritized_orders
        ]
        
    except Exception as e:
        logger.error(f"Error prioritizing work orders: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/maintenance-performance", response_model=MaintenancePerformanceResponse)
async def get_maintenance_performance(
    equipment_id: str,
    start_date: Optional[datetime] = Query(None, description="Analysis period start"),
    end_date: Optional[datetime] = Query(None, description="Analysis period end"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get maintenance performance metrics for equipment.
    
    Args:
        equipment_id: Equipment identifier
        start_date: Analysis period start (defaults to 90 days ago)
        end_date: Analysis period end (defaults to now)
        db: Database session
        
    Returns:
        Maintenance performance metrics
    """
    try:
        # Set default date range if not provided
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(days=90)
        
        metrics = await workflow_manager.get_maintenance_performance_metrics(
            db, equipment_id, start_date, end_date
        )
        
        return MaintenancePerformanceResponse(
            equipment_id=metrics.equipment_id,
            period_start=metrics.period_start,
            period_end=metrics.period_end,
            total_maintenance_hours=metrics.total_maintenance_hours,
            planned_maintenance_hours=metrics.planned_maintenance_hours,
            unplanned_maintenance_hours=metrics.unplanned_maintenance_hours,
            mtbf_hours=metrics.mtbf_hours,
            mttr_hours=metrics.mttr_hours,
            availability_percentage=metrics.availability_percentage,
            total_maintenance_cost=metrics.total_maintenance_cost,
            cost_per_maintenance_hour=metrics.cost_per_maintenance_hour,
            parts_cost_percentage=metrics.parts_cost_percentage,
            labor_cost_percentage=metrics.labor_cost_percentage,
            schedule_compliance_percentage=metrics.schedule_compliance_percentage,
            first_time_fix_rate=metrics.first_time_fix_rate,
            preventive_maintenance_percentage=metrics.preventive_maintenance_percentage,
            repeat_failure_rate=metrics.repeat_failure_rate,
            maintenance_effectiveness=metrics.maintenance_effectiveness,
            condition_improvement_score=metrics.condition_improvement_score
        )
        
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting maintenance performance: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/work-orders/summary", response_model=WorkOrderSummaryResponse)
async def get_work_orders_summary():
    """
    Get summary statistics for work orders.
    
    Returns:
        Work order summary with status and priority distributions
    """
    try:
        all_work_orders = workflow_manager.get_active_work_orders()
        
        # Calculate status distribution
        status_distribution = {}
        for status in WorkOrderStatus:
            status_distribution[status.value] = len([
                wo for wo in all_work_orders if wo.status == status
            ])
        
        # Calculate priority distribution
        priority_distribution = {}
        for priority in WorkOrderPriority:
            priority_distribution[priority.value] = len([
                wo for wo in all_work_orders if wo.priority == priority
            ])
        
        # Calculate overdue count
        now = datetime.utcnow()
        overdue_count = len([
            wo for wo in all_work_orders
            if wo.scheduled_start_date and wo.scheduled_start_date < now
            and wo.status not in [WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED]
        ])
        
        # Calculate completion rate
        completed_orders = len([
            wo for wo in all_work_orders if wo.status == WorkOrderStatus.COMPLETED
        ])
        completion_rate = (completed_orders / len(all_work_orders) * 100) if all_work_orders else 0
        
        # Calculate average completion time
        completed_with_times = [
            wo for wo in all_work_orders
            if wo.status == WorkOrderStatus.COMPLETED
            and wo.actual_start_date and wo.actual_end_date
        ]
        
        if completed_with_times:
            total_hours = sum([
                (wo.actual_end_date - wo.actual_start_date).total_seconds() / 3600
                for wo in completed_with_times
            ])
            average_completion_time = total_hours / len(completed_with_times)
        else:
            average_completion_time = 0.0
        
        return WorkOrderSummaryResponse(
            total_work_orders=len(all_work_orders),
            status_distribution=status_distribution,
            priority_distribution=priority_distribution,
            overdue_count=overdue_count,
            completion_rate=completion_rate,
            average_completion_time_hours=average_completion_time
        )
        
    except Exception as e:
        logger.error(f"Error getting work orders summary: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/equipment/{equipment_id}/maintenance-history", response_model=List[MaintenanceHistoryResponse])
async def get_equipment_maintenance_history(
    equipment_id: str,
    start_date: Optional[datetime] = Query(None, description="History start date"),
    end_date: Optional[datetime] = Query(None, description="History end date"),
    maintenance_type: Optional[str] = Query(None, description="Filter by maintenance type"),
    limit: int = Query(50, description="Maximum number of records"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get maintenance history for specific equipment.
    
    Args:
        equipment_id: Equipment identifier
        start_date: History start date (defaults to 1 year ago)
        end_date: History end date (defaults to now)
        maintenance_type: Optional maintenance type filter
        limit: Maximum number of records
        db: Database session
        
    Returns:
        List of maintenance history records
    """
    try:
        from ...models.production_equipment import MaintenanceRecord
        from sqlalchemy import and_, desc
        
        # Set default date range
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            start_date = end_date - timedelta(days=365)
        
        # Build query
        query = select(MaintenanceRecord).where(
            and_(
                MaintenanceRecord.equipment_id == equipment_id,
                MaintenanceRecord.actual_start_date >= start_date,
                MaintenanceRecord.actual_start_date <= end_date
            )
        ).order_by(desc(MaintenanceRecord.actual_start_date))
        
        # Add maintenance type filter if specified
        if maintenance_type:
            from ...models.production_equipment import MaintenanceType
            query = query.where(MaintenanceRecord.maintenance_type == MaintenanceType(maintenance_type))
        
        # Execute query
        result = await db.execute(query.limit(limit))
        maintenance_records = result.scalars().all()
        
        return [
            MaintenanceHistoryResponse(
                maintenance_id=record.maintenance_id,
                equipment_id=record.equipment_id,
                maintenance_type=record.maintenance_type,
                work_order_number=record.work_order_number,
                description=record.description,
                scheduled_date=record.scheduled_date,
                actual_start_date=record.actual_start_date,
                actual_end_date=record.actual_end_date,
                duration_hours=record.duration_hours,
                technician_name=record.technician_name,
                supervisor_name=record.supervisor_name,
                work_performed=record.work_performed,
                parts_replaced=record.parts_replaced or [],
                total_cost=record.total_cost,
                post_maintenance_condition=record.post_maintenance_condition,
                status=record.status,
                created_at=record.created_at
            )
            for record in maintenance_records
        ]
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting maintenance history: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/maintenance-dashboard")
async def get_maintenance_dashboard(
    db: AsyncSession = Depends(get_db)
):
    """
    Get comprehensive maintenance dashboard data.
    
    Args:
        db: Database session
        
    Returns:
        Dashboard data including work orders, performance metrics, and alerts
    """
    try:
        # Get work order summary
        all_work_orders = workflow_manager.get_active_work_orders()
        
        # Get equipment due for maintenance
        maintenance_due = await ProductionEquipmentCRUD.get_equipment_due_for_maintenance(
            db, days_ahead=30
        )
        
        # Get critical equipment
        critical_equipment = await ProductionEquipmentCRUD.get_critical_equipment(db, 2)
        
        # Calculate key metrics
        active_work_orders = len([
            wo for wo in all_work_orders
            if wo.status in [WorkOrderStatus.ASSIGNED, WorkOrderStatus.IN_PROGRESS]
        ])
        
        emergency_work_orders = len([
            wo for wo in all_work_orders
            if wo.priority == WorkOrderPriority.EMERGENCY
            and wo.status not in [WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED]
        ])
        
        overdue_work_orders = len([
            wo for wo in all_work_orders
            if wo.scheduled_start_date and wo.scheduled_start_date < datetime.utcnow()
            and wo.status not in [WorkOrderStatus.COMPLETED, WorkOrderStatus.CANCELLED]
        ])
        
        return {
            "summary": {
                "total_work_orders": len(all_work_orders),
                "active_work_orders": active_work_orders,
                "emergency_work_orders": emergency_work_orders,
                "overdue_work_orders": overdue_work_orders,
                "equipment_due_maintenance": len(maintenance_due),
                "critical_equipment_count": len(critical_equipment)
            },
            "work_orders": {
                "recent": [
                    {
                        "work_order_id": wo.work_order_id,
                        "equipment_id": wo.equipment_id,
                        "equipment_name": wo.equipment_name,
                        "priority": wo.priority.value,
                        "status": wo.status.value,
                        "scheduled_start": wo.scheduled_start_date.isoformat() if wo.scheduled_start_date else None,
                        "completion_percentage": wo.completion_percentage
                    }
                    for wo in sorted(all_work_orders, key=lambda x: x.created_at, reverse=True)[:10]
                ]
            },
            "maintenance_due": [
                {
                    "equipment_id": eq.equipment_id,
                    "equipment_name": eq.equipment_name,
                    "substation": eq.substation_name,
                    "next_maintenance_due": eq.next_maintenance_due.isoformat() if eq.next_maintenance_due else None,
                    "criticality_level": eq.criticality_level,
                    "days_until_due": (eq.next_maintenance_due - datetime.utcnow()).days if eq.next_maintenance_due else None
                }
                for eq in maintenance_due[:10]
            ],
            "critical_equipment": [
                {
                    "equipment_id": eq.equipment_id,
                    "equipment_name": eq.equipment_name,
                    "substation": eq.substation_name,
                    "criticality_level": eq.criticality_level,
                    "status": eq.status.value
                }
                for eq in critical_equipment[:10]
            ],
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting maintenance dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


# Validation Framework Endpoints

class ValidationResultResponse(BaseModel):
    """Response model for validation results."""
    test_name: str
    metric: str
    value: float
    threshold: float
    passed: bool
    details: Dict[str, Any]
    timestamp: datetime


class ValidationSummaryResponse(BaseModel):
    """Response model for validation summary."""
    total_tests: int
    passed_tests: int
    failed_tests: int
    overall_pass_rate: float
    results: List[ValidationResultResponse]


@router.post("/validation/rul-predictions", response_model=List[ValidationResultResponse])
async def validate_rul_predictions(
    equipment_ids: Optional[List[str]] = None,
    validation_period_days: int = Query(365, description="Validation period in days"),
    db: AsyncSession = Depends(get_db)
):
    """
    Validate Remaining Useful Life (RUL) prediction accuracy.
    
    Args:
        equipment_ids: Specific equipment to validate (None for all)
        validation_period_days: Period to look back for validation data
        db: Database session
        
    Returns:
        List of validation results for RUL predictions
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        results = await validator.validate_rul_predictions(
            db, equipment_ids, validation_period_days
        )
        
        return [
            ValidationResultResponse(
                test_name=result.test_name,
                metric=result.metric.value,
                value=result.value,
                threshold=result.threshold,
                passed=result.passed,
                details=result.details,
                timestamp=result.timestamp
            )
            for result in results
        ]
        
    except Exception as e:
        logger.error(f"Error validating RUL predictions: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/validation/failure-predictions", response_model=List[ValidationResultResponse])
async def validate_failure_predictions(
    equipment_ids: Optional[List[str]] = None,
    validation_period_days: int = Query(365, description="Validation period in days"),
    prediction_horizon_hours: int = Query(72, description="Prediction horizon in hours"),
    db: AsyncSession = Depends(get_db)
):
    """
    Validate failure prediction accuracy (72-hour advance warning).
    
    Args:
        equipment_ids: Specific equipment to validate (None for all)
        validation_period_days: Period to look back for validation data
        prediction_horizon_hours: Prediction horizon in hours
        db: Database session
        
    Returns:
        List of validation results for failure predictions
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        results = await validator.validate_failure_predictions(
            db, equipment_ids, validation_period_days, prediction_horizon_hours
        )
        
        return [
            ValidationResultResponse(
                test_name=result.test_name,
                metric=result.metric.value,
                value=result.value,
                threshold=result.threshold,
                passed=result.passed,
                details=result.details,
                timestamp=result.timestamp
            )
            for result in results
        ]
        
    except Exception as e:
        logger.error(f"Error validating failure predictions: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/validation/maintenance-scheduling", response_model=List[ValidationResultResponse])
async def validate_maintenance_scheduling(
    equipment_ids: Optional[List[str]] = None,
    validation_period_days: int = Query(180, description="Validation period in days"),
    db: AsyncSession = Depends(get_db)
):
    """
    Validate maintenance scheduling optimization effectiveness.
    
    Args:
        equipment_ids: Specific equipment to validate (None for all)
        validation_period_days: Period to look back for validation data
        db: Database session
        
    Returns:
        List of validation results for maintenance scheduling
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        results = await validator.validate_maintenance_scheduling(
            db, equipment_ids, validation_period_days
        )
        
        return [
            ValidationResultResponse(
                test_name=result.test_name,
                metric=result.metric.value,
                value=result.value,
                threshold=result.threshold,
                passed=result.passed,
                details=result.details,
                timestamp=result.timestamp
            )
            for result in results
        ]
        
    except Exception as e:
        logger.error(f"Error validating maintenance scheduling: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/validation/health-monitoring", response_model=List[ValidationResultResponse])
async def validate_health_monitoring(
    equipment_ids: Optional[List[str]] = None,
    validation_period_days: int = Query(90, description="Validation period in days"),
    db: AsyncSession = Depends(get_db)
):
    """
    Validate equipment health monitoring accuracy.
    
    Args:
        equipment_ids: Specific equipment to validate (None for all)
        validation_period_days: Period to look back for validation data
        db: Database session
        
    Returns:
        List of validation results for health monitoring
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        results = await validator.validate_equipment_health_monitoring(
            db, equipment_ids, validation_period_days
        )
        
        return [
            ValidationResultResponse(
                test_name=result.test_name,
                metric=result.metric.value,
                value=result.value,
                threshold=result.threshold,
                passed=result.passed,
                details=result.details,
                timestamp=result.timestamp
            )
            for result in results
        ]
        
    except Exception as e:
        logger.error(f"Error validating health monitoring: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/validation/run-all", response_model=ValidationSummaryResponse)
async def run_all_validations(
    equipment_ids: Optional[List[str]] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Run all predictive maintenance validation tests.
    
    Args:
        equipment_ids: Specific equipment to validate (None for all)
        db: Database session
        
    Returns:
        Summary of all validation results
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        
        # Run all validation tests
        await validator.validate_rul_predictions(db, equipment_ids, 365)
        await validator.validate_failure_predictions(db, equipment_ids, 365, 72)
        await validator.validate_maintenance_scheduling(db, equipment_ids, 180)
        await validator.validate_equipment_health_monitoring(db, equipment_ids, 90)
        
        # Get summary
        summary = validator.get_validation_summary()
        
        return ValidationSummaryResponse(
            total_tests=summary["total_tests"],
            passed_tests=summary["passed_tests"],
            failed_tests=summary["failed_tests"],
            overall_pass_rate=summary["overall_pass_rate"],
            results=[
                ValidationResultResponse(
                    test_name=result["test_name"],
                    metric=result["metric"],
                    value=result["value"],
                    threshold=result["threshold"],
                    passed=result["passed"],
                    details={},
                    timestamp=datetime.fromisoformat(result["timestamp"])
                )
                for result in summary["results"]
            ]
        )
        
    except Exception as e:
        logger.error(f"Error running all validations: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/validation/summary", response_model=ValidationSummaryResponse)
async def get_validation_summary():
    """
    Get summary of the most recent validation results.
    
    Returns:
        Summary of validation results
    """
    try:
        from ...services.predictive_maintenance.validation_framework import PredictiveMaintenanceValidator
        
        validator = PredictiveMaintenanceValidator()
        summary = validator.get_validation_summary()
        
        return ValidationSummaryResponse(
            total_tests=summary["total_tests"],
            passed_tests=summary["passed_tests"],
            failed_tests=summary["failed_tests"],
            overall_pass_rate=summary["overall_pass_rate"],
            results=[
                ValidationResultResponse(
                    test_name=result["test_name"],
                    metric=result["metric"],
                    value=result["value"],
                    threshold=result["threshold"],
                    passed=result["passed"],
                    details={},
                    timestamp=datetime.fromisoformat(result["timestamp"])
                )
                for result in summary["results"]
            ]
        )
        
    except Exception as e:
        logger.error(f"Error getting validation summary: {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")