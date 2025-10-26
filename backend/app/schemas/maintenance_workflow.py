"""
Pydantic schemas for maintenance workflow management.
Defines request and response models for work order operations.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class WorkOrderStatusEnum(str, Enum):
    """Work order status enumeration."""
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class WorkOrderPriorityEnum(str, Enum):
    """Work order priority enumeration."""
    EMERGENCY = "emergency"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    PLANNED = "planned"


class TaskStatusEnum(str, Enum):
    """Task status enumeration."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class MaintenanceTypeEnum(str, Enum):
    """Maintenance type enumeration."""
    PREVENTIVE = "preventive"
    PREDICTIVE = "predictive"
    CORRECTIVE = "corrective"
    EMERGENCY = "emergency"


# Request Schemas

class WorkOrderCreateRequest(BaseModel):
    """Request schema for creating a work order."""
    equipment_id: str = Field(..., description="Equipment identifier")
    maintenance_type: MaintenanceTypeEnum = Field(..., description="Type of maintenance")
    priority: WorkOrderPriorityEnum = Field(..., description="Work order priority")
    title: str = Field(..., min_length=1, max_length=200, description="Work order title")
    description: str = Field(..., min_length=1, description="Work order description")
    requested_date: datetime = Field(..., description="Requested completion date")
    estimated_cost: Optional[float] = Field(0.0, ge=0, description="Estimated cost")
    created_by: str = Field("system", description="User creating the work order")

    class Config:
        schema_extra = {
            "example": {
                "equipment_id": "TRF-001",
                "maintenance_type": "preventive",
                "priority": "medium",
                "title": "Quarterly transformer maintenance",
                "description": "Routine preventive maintenance including oil testing and insulation checks",
                "requested_date": "2024-01-15T08:00:00Z",
                "estimated_cost": 2500.0,
                "created_by": "maintenance_manager"
            }
        }


class EmergencyWorkOrderRequest(BaseModel):
    """Request schema for creating an emergency work order."""
    equipment_id: str = Field(..., description="Equipment identifier")
    description: str = Field(..., min_length=1, description="Failure description")
    created_by: str = Field(..., description="User creating the work order")
    failure_details: Optional[Dict[str, Any]] = Field(None, description="Additional failure information")

    class Config:
        schema_extra = {
            "example": {
                "equipment_id": "TRF-001",
                "description": "Transformer overheating detected - immediate attention required",
                "created_by": "operator_john",
                "failure_details": {
                    "temperature": 95.5,
                    "alarm_time": "2024-01-10T14:30:00Z",
                    "severity": "critical"
                }
            }
        }


class WorkOrderAssignmentRequest(BaseModel):
    """Request schema for work order assignment."""
    supervisor: str = Field(..., description="Assigned supervisor")
    technicians: List[str] = Field(..., min_items=1, description="List of assigned technicians")
    scheduled_start: datetime = Field(..., description="Scheduled start time")
    scheduled_end: datetime = Field(..., description="Scheduled end time")

    class Config:
        schema_extra = {
            "example": {
                "supervisor": "supervisor_smith",
                "technicians": ["tech_alice", "tech_bob"],
                "scheduled_start": "2024-01-15T08:00:00Z",
                "scheduled_end": "2024-01-15T16:00:00Z"
            }
        }


class TaskProgressUpdate(BaseModel):
    """Schema for individual task progress update."""
    task_id: str = Field(..., description="Task identifier")
    status: Optional[TaskStatusEnum] = Field(None, description="Task status")
    completion_percentage: Optional[float] = Field(None, ge=0, le=100, description="Completion percentage")
    actual_start_time: Optional[datetime] = Field(None, description="Actual start time")
    actual_end_time: Optional[datetime] = Field(None, description="Actual end time")
    notes: Optional[str] = Field(None, description="Task notes")


class WorkOrderProgressUpdate(BaseModel):
    """Request schema for work order progress update."""
    task_updates: List[TaskProgressUpdate] = Field(..., description="List of task updates")
    overall_notes: Optional[str] = Field(None, description="Overall progress notes")

    class Config:
        schema_extra = {
            "example": {
                "task_updates": [
                    {
                        "task_id": "WO-20240115-T001",
                        "status": "completed",
                        "completion_percentage": 100.0,
                        "actual_start_time": "2024-01-15T08:00:00Z",
                        "actual_end_time": "2024-01-15T10:00:00Z",
                        "notes": "Visual inspection completed - no issues found"
                    }
                ],
                "overall_notes": "Work progressing as scheduled"
            }
        }


class PartUsed(BaseModel):
    """Schema for parts used in maintenance."""
    part_number: str = Field(..., description="Part number")
    description: str = Field(..., description="Part description")
    quantity: int = Field(..., ge=1, description="Quantity used")
    unit_cost: float = Field(..., ge=0, description="Unit cost")
    total_cost: float = Field(..., ge=0, description="Total cost")


class WorkOrderCompletionRequest(BaseModel):
    """Request schema for work order completion."""
    completion_notes: str = Field(..., min_length=1, description="Work completion notes")
    parts_used: List[PartUsed] = Field(default_factory=list, description="List of parts used")
    actual_cost: float = Field(..., ge=0, description="Actual total cost")
    post_maintenance_condition: str = Field(..., description="Equipment condition after maintenance")

    class Config:
        schema_extra = {
            "example": {
                "completion_notes": "All maintenance tasks completed successfully. Transformer is operating within normal parameters.",
                "parts_used": [
                    {
                        "part_number": "OIL-001",
                        "description": "Transformer oil",
                        "quantity": 50,
                        "unit_cost": 15.0,
                        "total_cost": 750.0
                    }
                ],
                "actual_cost": 2750.0,
                "post_maintenance_condition": "excellent"
            }
        }


# Response Schemas

class WorkOrderTaskResponse(BaseModel):
    """Response schema for work order task."""
    task_id: str
    description: str
    estimated_duration_hours: float
    required_skills: List[str]
    required_resources: List[Dict[str, Any]]
    safety_requirements: List[str]
    status: TaskStatusEnum
    assigned_to: Optional[str]
    actual_start_time: Optional[datetime]
    actual_end_time: Optional[datetime]
    notes: Optional[str]
    completion_percentage: float

    class Config:
        use_enum_values = True


class WorkOrderResponse(BaseModel):
    """Response schema for work order."""
    work_order_id: str
    equipment_id: str
    equipment_name: str
    substation_name: str
    maintenance_type: MaintenanceTypeEnum
    priority: WorkOrderPriorityEnum
    status: WorkOrderStatusEnum
    title: str
    description: str
    requested_date: datetime
    scheduled_start_date: Optional[datetime]
    scheduled_end_date: Optional[datetime]
    actual_start_date: Optional[datetime]
    actual_end_date: Optional[datetime]
    assigned_supervisor: Optional[str]
    assigned_technicians: List[str]
    estimated_total_hours: float
    estimated_cost: float
    completion_percentage: float
    actual_cost: float
    created_at: datetime
    updated_at: datetime

    class Config:
        use_enum_values = True


class MaintenancePerformanceResponse(BaseModel):
    """Response schema for maintenance performance metrics."""
    equipment_id: str
    period_start: datetime
    period_end: datetime
    total_maintenance_hours: float
    planned_maintenance_hours: float
    unplanned_maintenance_hours: float
    mtbf_hours: float = Field(..., description="Mean Time Between Failures")
    mttr_hours: float = Field(..., description="Mean Time To Repair")
    availability_percentage: float
    total_maintenance_cost: float
    cost_per_maintenance_hour: float
    parts_cost_percentage: float
    labor_cost_percentage: float
    schedule_compliance_percentage: float
    first_time_fix_rate: float
    preventive_maintenance_percentage: float
    repeat_failure_rate: float
    maintenance_effectiveness: float
    condition_improvement_score: float

    class Config:
        schema_extra = {
            "example": {
                "equipment_id": "TRF-001",
                "period_start": "2023-10-01T00:00:00Z",
                "period_end": "2023-12-31T23:59:59Z",
                "total_maintenance_hours": 24.0,
                "planned_maintenance_hours": 20.0,
                "unplanned_maintenance_hours": 4.0,
                "mtbf_hours": 2160.0,
                "mttr_hours": 4.0,
                "availability_percentage": 99.8,
                "total_maintenance_cost": 5500.0,
                "cost_per_maintenance_hour": 229.17,
                "parts_cost_percentage": 35.0,
                "labor_cost_percentage": 65.0,
                "schedule_compliance_percentage": 95.0,
                "first_time_fix_rate": 90.0,
                "preventive_maintenance_percentage": 83.3,
                "repeat_failure_rate": 5.0,
                "maintenance_effectiveness": 92.0,
                "condition_improvement_score": 8.5
            }
        }


class WorkOrderSummaryResponse(BaseModel):
    """Response schema for work order summary."""
    total_work_orders: int
    status_distribution: Dict[str, int]
    priority_distribution: Dict[str, int]
    overdue_count: int
    completion_rate: float
    average_completion_time_hours: float

    class Config:
        schema_extra = {
            "example": {
                "total_work_orders": 45,
                "status_distribution": {
                    "draft": 2,
                    "approved": 5,
                    "assigned": 8,
                    "in_progress": 12,
                    "completed": 18
                },
                "priority_distribution": {
                    "emergency": 1,
                    "high": 8,
                    "medium": 20,
                    "low": 12,
                    "planned": 4
                },
                "overdue_count": 3,
                "completion_rate": 85.7,
                "average_completion_time_hours": 6.5
            }
        }


class MaintenanceHistoryResponse(BaseModel):
    """Response schema for maintenance history."""
    maintenance_id: str
    equipment_id: str
    maintenance_type: MaintenanceTypeEnum
    work_order_number: str
    description: str
    scheduled_date: Optional[datetime]
    actual_start_date: Optional[datetime]
    actual_end_date: Optional[datetime]
    duration_hours: Optional[float]
    technician_name: Optional[str]
    supervisor_name: Optional[str]
    work_performed: Optional[str]
    parts_replaced: List[Dict[str, Any]]
    total_cost: Optional[float]
    post_maintenance_condition: Optional[str]
    status: str
    created_at: datetime

    class Config:
        use_enum_values = True