"""
Maintenance workflow management service for EDG-IA system.
Handles work order generation, assignment, prioritization, and performance tracking.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc, asc
from sqlalchemy.orm import selectinload
import uuid
import json

from ...models.production_equipment import (
    ProductionEquipment, MaintenanceRecord, MaintenanceType, EquipmentStatus,
    ConditionAssessment, EquipmentType
)
from ...crud.production_equipment import ProductionEquipmentCRUD
from ...core.logging import get_logger
from .predictive_algorithms import PredictiveMaintenanceAlgorithms, MaintenanceRecommendation

logger = get_logger("edg.maintenance_workflow")


class WorkOrderStatus(str, Enum):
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


class WorkOrderPriority(str, Enum):
    """Work order priority enumeration."""
    EMERGENCY = "emergency"      # Immediate action required
    HIGH = "high"               # Within 24 hours
    MEDIUM = "medium"           # Within 1 week
    LOW = "low"                 # Within 1 month
    PLANNED = "planned"         # Scheduled maintenance


class TaskStatus(str, Enum):
    """Individual task status enumeration."""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class ResourceType(str, Enum):
    """Resource type enumeration."""
    TECHNICIAN = "technician"
    SUPERVISOR = "supervisor"
    CONTRACTOR = "contractor"
    EQUIPMENT = "equipment"
    SPARE_PART = "spare_part"
    TOOL = "tool"
    VEHICLE = "vehicle"


@dataclass
class WorkOrderTask:
    """Individual maintenance task within a work order."""
    task_id: str
    description: str
    estimated_duration_hours: float
    required_skills: List[str]
    required_resources: List[Dict[str, Any]]
    safety_requirements: List[str]
    status: TaskStatus = TaskStatus.NOT_STARTED
    assigned_to: Optional[str] = None
    actual_start_time: Optional[datetime] = None
    actual_end_time: Optional[datetime] = None
    notes: Optional[str] = None
    completion_percentage: float = 0.0


@dataclass
class WorkOrder:
    """Work order data structure."""
    work_order_id: str
    equipment_id: str
    equipment_name: str
    substation_name: str
    maintenance_type: MaintenanceType
    priority: WorkOrderPriority
    status: WorkOrderStatus
    title: str
    description: str
    
    # Scheduling
    requested_date: datetime
    scheduled_start_date: Optional[datetime] = None
    scheduled_end_date: Optional[datetime] = None
    actual_start_date: Optional[datetime] = None
    actual_end_date: Optional[datetime] = None
    
    # Assignment
    assigned_supervisor: Optional[str] = None
    assigned_technicians: List[str] = field(default_factory=list)
    contractor_name: Optional[str] = None
    
    # Tasks and resources
    tasks: List[WorkOrderTask] = field(default_factory=list)
    required_resources: List[Dict[str, Any]] = field(default_factory=list)
    estimated_total_hours: float = 0.0
    estimated_cost: float = 0.0
    
    # Safety and compliance
    safety_requirements: List[str] = field(default_factory=list)
    permits_required: List[str] = field(default_factory=list)
    isolation_requirements: List[str] = field(default_factory=list)
    
    # Progress tracking
    completion_percentage: float = 0.0
    actual_cost: float = 0.0
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    created_by: str = "system"
    updated_at: datetime = field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


@dataclass
class MaintenancePerformanceMetrics:
    """Performance metrics for maintenance operations."""
    equipment_id: str
    period_start: datetime
    period_end: datetime
    
    # Reliability metrics
    total_maintenance_hours: float
    planned_maintenance_hours: float
    unplanned_maintenance_hours: float
    mtbf_hours: float  # Mean Time Between Failures
    mttr_hours: float  # Mean Time To Repair
    availability_percentage: float
    
    # Cost metrics
    total_maintenance_cost: float
    cost_per_maintenance_hour: float
    parts_cost_percentage: float
    labor_cost_percentage: float
    
    # Efficiency metrics
    schedule_compliance_percentage: float
    first_time_fix_rate: float
    preventive_maintenance_percentage: float
    
    # Quality metrics
    repeat_failure_rate: float
    maintenance_effectiveness: float
    condition_improvement_score: float


class MaintenanceWorkflowManager:
    """
    Manages maintenance workflows including work order generation,
    assignment, prioritization, and performance tracking.
    """
    
    def __init__(self):
        self.predictive_algorithms = PredictiveMaintenanceAlgorithms()
        self.active_work_orders: Dict[str, WorkOrder] = {}
        self.resource_availability: Dict[str, Dict[str, Any]] = {}
        
    async def generate_work_order_from_recommendation(
        self,
        db: AsyncSession,
        recommendation: MaintenanceRecommendation,
        created_by: str = "system"
    ) -> WorkOrder:
        """
        Generate a work order from a maintenance recommendation.
        
        Args:
            db: Database session
            recommendation: Maintenance recommendation from predictive algorithms
            created_by: User who created the work order
            
        Returns:
            Generated work order
        """
        try:
            # Get equipment details
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(
                db, recommendation.equipment_id
            )
            
            if not equipment:
                raise ValueError(f"Equipment {recommendation.equipment_id} not found")
            
            # Generate work order ID
            work_order_id = f"WO-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
            
            # Determine priority based on recommendation
            priority = self._determine_priority(recommendation)
            
            # Generate tasks based on maintenance type and equipment
            tasks = await self._generate_maintenance_tasks(
                db, equipment, recommendation.maintenance_type
            )
            
            # Calculate total estimated hours and cost
            total_hours = sum(task.estimated_duration_hours for task in tasks)
            
            # Create work order
            work_order = WorkOrder(
                work_order_id=work_order_id,
                equipment_id=recommendation.equipment_id,
                equipment_name=equipment.equipment_name,
                substation_name=equipment.substation_name,
                maintenance_type=recommendation.maintenance_type,
                priority=priority,
                status=WorkOrderStatus.DRAFT,
                title=f"{recommendation.maintenance_type.value.title()} - {equipment.equipment_name}",
                description=f"Maintenance work order generated from predictive analysis",
                requested_date=recommendation.recommended_date,
                tasks=tasks,
                required_resources=recommendation.required_resources,
                estimated_total_hours=total_hours,
                estimated_cost=recommendation.estimated_cost,
                created_by=created_by
            )
            
            # Add safety requirements based on equipment type
            work_order.safety_requirements = self._get_safety_requirements(equipment)
            work_order.permits_required = self._get_required_permits(equipment)
            work_order.isolation_requirements = self._get_isolation_requirements(equipment)
            
            # Store in active work orders
            self.active_work_orders[work_order_id] = work_order
            
            logger.info(
                f"Generated work order {work_order_id}",
                equipment_id=recommendation.equipment_id,
                maintenance_type=recommendation.maintenance_type.value,
                priority=priority.value,
                estimated_hours=total_hours
            )
            
            return work_order
            
        except Exception as e:
            logger.error(f"Error generating work order: {str(e)}")
            raise
    
    async def create_emergency_work_order(
        self,
        db: AsyncSession,
        equipment_id: str,
        description: str,
        created_by: str,
        failure_details: Optional[Dict[str, Any]] = None
    ) -> WorkOrder:
        """
        Create an emergency work order for equipment failure.
        
        Args:
            db: Database session
            equipment_id: Equipment identifier
            description: Failure description
            created_by: User who created the work order
            failure_details: Additional failure information
            
        Returns:
            Emergency work order
        """
        try:
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
            
            if not equipment:
                raise ValueError(f"Equipment {equipment_id} not found")
            
            work_order_id = f"EMG-{datetime.utcnow().strftime('%Y%m%d%H%M')}-{str(uuid.uuid4())[:6].upper()}"
            
            # Create emergency tasks
            emergency_tasks = [
                WorkOrderTask(
                    task_id=f"{work_order_id}-T001",
                    description="Initial assessment and safety isolation",
                    estimated_duration_hours=1.0,
                    required_skills=["electrical_safety", "assessment"],
                    required_resources=[{"type": "technician", "count": 1}],
                    safety_requirements=["lockout_tagout", "ppe_required"]
                ),
                WorkOrderTask(
                    task_id=f"{work_order_id}-T002",
                    description="Fault diagnosis and root cause analysis",
                    estimated_duration_hours=2.0,
                    required_skills=["troubleshooting", "testing"],
                    required_resources=[{"type": "test_equipment", "count": 1}],
                    safety_requirements=["ppe_required"]
                ),
                WorkOrderTask(
                    task_id=f"{work_order_id}-T003",
                    description="Emergency repair or temporary fix",
                    estimated_duration_hours=4.0,
                    required_skills=["repair", "electrical"],
                    required_resources=[{"type": "spare_parts", "count": 1}],
                    safety_requirements=["lockout_tagout", "ppe_required"]
                )
            ]
            
            work_order = WorkOrder(
                work_order_id=work_order_id,
                equipment_id=equipment_id,
                equipment_name=equipment.equipment_name,
                substation_name=equipment.substation_name,
                maintenance_type=MaintenanceType.EMERGENCY,
                priority=WorkOrderPriority.EMERGENCY,
                status=WorkOrderStatus.APPROVED,  # Emergency orders are auto-approved
                title=f"EMERGENCY - {equipment.equipment_name}",
                description=description,
                requested_date=datetime.utcnow(),
                scheduled_start_date=datetime.utcnow(),
                tasks=emergency_tasks,
                estimated_total_hours=7.0,
                safety_requirements=self._get_safety_requirements(equipment),
                permits_required=["emergency_work_permit"],
                isolation_requirements=self._get_isolation_requirements(equipment),
                created_by=created_by,
                notes=json.dumps(failure_details) if failure_details else None
            )
            
            self.active_work_orders[work_order_id] = work_order
            
            logger.warning(
                f"Created emergency work order {work_order_id}",
                equipment_id=equipment_id,
                description=description
            )
            
            return work_order
            
        except Exception as e:
            logger.error(f"Error creating emergency work order: {str(e)}")
            raise
    
    async def prioritize_work_orders(
        self,
        db: AsyncSession,
        work_order_ids: Optional[List[str]] = None
    ) -> List[WorkOrder]:
        """
        Prioritize work orders based on multiple criteria.
        
        Args:
            db: Database session
            work_order_ids: Specific work orders to prioritize (None for all active)
            
        Returns:
            List of work orders sorted by priority
        """
        try:
            # Get work orders to prioritize
            if work_order_ids:
                work_orders = [
                    self.active_work_orders[wo_id] 
                    for wo_id in work_order_ids 
                    if wo_id in self.active_work_orders
                ]
            else:
                work_orders = [
                    wo for wo in self.active_work_orders.values()
                    if wo.status in [WorkOrderStatus.APPROVED, WorkOrderStatus.ASSIGNED]
                ]
            
            # Calculate priority scores
            prioritized_orders = []
            
            for work_order in work_orders:
                priority_score = await self._calculate_priority_score(db, work_order)
                prioritized_orders.append((work_order, priority_score))
            
            # Sort by priority score (higher is more urgent)
            prioritized_orders.sort(key=lambda x: x[1], reverse=True)
            
            # Update work order priorities if needed
            for i, (work_order, score) in enumerate(prioritized_orders):
                new_priority = self._score_to_priority(score)
                if new_priority != work_order.priority:
                    work_order.priority = new_priority
                    work_order.updated_at = datetime.utcnow()
                    
                    logger.info(
                        f"Updated work order priority",
                        work_order_id=work_order.work_order_id,
                        old_priority=work_order.priority.value,
                        new_priority=new_priority.value,
                        score=score
                    )
            
            return [wo for wo, _ in prioritized_orders]
            
        except Exception as e:
            logger.error(f"Error prioritizing work orders: {str(e)}")
            raise
    
    async def assign_work_order(
        self,
        work_order_id: str,
        supervisor: str,
        technicians: List[str],
        scheduled_start: datetime,
        scheduled_end: datetime
    ) -> WorkOrder:
        """
        Assign work order to maintenance team.
        
        Args:
            work_order_id: Work order identifier
            supervisor: Assigned supervisor
            technicians: List of assigned technicians
            scheduled_start: Scheduled start time
            scheduled_end: Scheduled end time
            
        Returns:
            Updated work order
        """
        try:
            if work_order_id not in self.active_work_orders:
                raise ValueError(f"Work order {work_order_id} not found")
            
            work_order = self.active_work_orders[work_order_id]
            
            # Validate assignment
            if work_order.status not in [WorkOrderStatus.APPROVED, WorkOrderStatus.ASSIGNED]:
                raise ValueError(f"Work order {work_order_id} cannot be assigned in status {work_order.status}")
            
            # Update assignment
            work_order.assigned_supervisor = supervisor
            work_order.assigned_technicians = technicians
            work_order.scheduled_start_date = scheduled_start
            work_order.scheduled_end_date = scheduled_end
            work_order.status = WorkOrderStatus.ASSIGNED
            work_order.updated_at = datetime.utcnow()
            
            # Assign individual tasks
            for i, task in enumerate(work_order.tasks):
                if i < len(technicians):
                    task.assigned_to = technicians[i]
            
            logger.info(
                f"Assigned work order {work_order_id}",
                supervisor=supervisor,
                technicians=technicians,
                scheduled_start=scheduled_start.isoformat()
            )
            
            return work_order
            
        except Exception as e:
            logger.error(f"Error assigning work order: {str(e)}")
            raise
    
    async def update_work_order_progress(
        self,
        work_order_id: str,
        task_updates: List[Dict[str, Any]],
        overall_notes: Optional[str] = None
    ) -> WorkOrder:
        """
        Update work order progress and task status.
        
        Args:
            work_order_id: Work order identifier
            task_updates: List of task status updates
            overall_notes: Overall progress notes
            
        Returns:
            Updated work order
        """
        try:
            if work_order_id not in self.active_work_orders:
                raise ValueError(f"Work order {work_order_id} not found")
            
            work_order = self.active_work_orders[work_order_id]
            
            # Update individual tasks
            for update in task_updates:
                task_id = update.get("task_id")
                task = next((t for t in work_order.tasks if t.task_id == task_id), None)
                
                if task:
                    if "status" in update:
                        task.status = TaskStatus(update["status"])
                    if "completion_percentage" in update:
                        task.completion_percentage = update["completion_percentage"]
                    if "actual_start_time" in update:
                        task.actual_start_time = update["actual_start_time"]
                    if "actual_end_time" in update:
                        task.actual_end_time = update["actual_end_time"]
                    if "notes" in update:
                        task.notes = update["notes"]
            
            # Calculate overall completion percentage
            if work_order.tasks:
                total_completion = sum(task.completion_percentage for task in work_order.tasks)
                work_order.completion_percentage = total_completion / len(work_order.tasks)
            
            # Update work order status based on progress
            if work_order.completion_percentage == 100:
                work_order.status = WorkOrderStatus.COMPLETED
                work_order.actual_end_date = datetime.utcnow()
            elif work_order.completion_percentage > 0:
                if work_order.status == WorkOrderStatus.ASSIGNED:
                    work_order.status = WorkOrderStatus.IN_PROGRESS
                    work_order.actual_start_date = datetime.utcnow()
            
            # Update notes
            if overall_notes:
                work_order.notes = overall_notes
            
            work_order.updated_at = datetime.utcnow()
            
            logger.info(
                f"Updated work order progress",
                work_order_id=work_order_id,
                completion_percentage=work_order.completion_percentage,
                status=work_order.status.value
            )
            
            return work_order
            
        except Exception as e:
            logger.error(f"Error updating work order progress: {str(e)}")
            raise
    
    async def complete_work_order(
        self,
        db: AsyncSession,
        work_order_id: str,
        completion_notes: str,
        parts_used: List[Dict[str, Any]],
        actual_cost: float,
        post_maintenance_condition: str
    ) -> MaintenanceRecord:
        """
        Complete work order and create maintenance record.
        
        Args:
            db: Database session
            work_order_id: Work order identifier
            completion_notes: Work completion notes
            parts_used: List of parts used
            actual_cost: Actual maintenance cost
            post_maintenance_condition: Equipment condition after maintenance
            
        Returns:
            Created maintenance record
        """
        try:
            if work_order_id not in self.active_work_orders:
                raise ValueError(f"Work order {work_order_id} not found")
            
            work_order = self.active_work_orders[work_order_id]
            
            # Create maintenance record
            maintenance_record = MaintenanceRecord(
                maintenance_id=work_order_id,
                equipment_id=work_order.equipment_id,
                maintenance_type=work_order.maintenance_type,
                work_order_number=work_order_id,
                description=work_order.description,
                scheduled_date=work_order.scheduled_start_date,
                actual_start_date=work_order.actual_start_date,
                actual_end_date=datetime.utcnow(),
                duration_hours=work_order.estimated_total_hours,
                technician_name=", ".join(work_order.assigned_technicians),
                supervisor_name=work_order.assigned_supervisor,
                contractor_name=work_order.contractor_name,
                work_performed=completion_notes,
                parts_replaced=parts_used,
                total_cost=actual_cost,
                post_maintenance_condition=post_maintenance_condition,
                status="completed",
                created_by=work_order.created_by
            )
            
            # Save to database
            db.add(maintenance_record)
            await db.commit()
            await db.refresh(maintenance_record)
            
            # Update work order
            work_order.status = WorkOrderStatus.COMPLETED
            work_order.actual_cost = actual_cost
            work_order.completion_percentage = 100.0
            work_order.actual_end_date = datetime.utcnow()
            work_order.updated_at = datetime.utcnow()
            
            # Update equipment next maintenance date
            await self._update_equipment_next_maintenance(db, work_order)
            
            logger.info(
                f"Completed work order {work_order_id}",
                equipment_id=work_order.equipment_id,
                actual_cost=actual_cost,
                duration_hours=work_order.estimated_total_hours
            )
            
            return maintenance_record
            
        except Exception as e:
            logger.error(f"Error completing work order: {str(e)}")
            raise
    
    async def get_maintenance_performance_metrics(
        self,
        db: AsyncSession,
        equipment_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> MaintenancePerformanceMetrics:
        """
        Calculate maintenance performance metrics for equipment.
        
        Args:
            db: Database session
            equipment_id: Equipment identifier
            start_date: Analysis period start
            end_date: Analysis period end
            
        Returns:
            Performance metrics
        """
        try:
            # Get maintenance records for the period
            query = select(MaintenanceRecord).where(
                and_(
                    MaintenanceRecord.equipment_id == equipment_id,
                    MaintenanceRecord.actual_start_date >= start_date,
                    MaintenanceRecord.actual_start_date <= end_date
                )
            )
            result = await db.execute(query)
            maintenance_records = result.scalars().all()
            
            if not maintenance_records:
                # Return default metrics if no records
                return MaintenancePerformanceMetrics(
                    equipment_id=equipment_id,
                    period_start=start_date,
                    period_end=end_date,
                    total_maintenance_hours=0.0,
                    planned_maintenance_hours=0.0,
                    unplanned_maintenance_hours=0.0,
                    mtbf_hours=0.0,
                    mttr_hours=0.0,
                    availability_percentage=100.0,
                    total_maintenance_cost=0.0,
                    cost_per_maintenance_hour=0.0,
                    parts_cost_percentage=0.0,
                    labor_cost_percentage=0.0,
                    schedule_compliance_percentage=100.0,
                    first_time_fix_rate=100.0,
                    preventive_maintenance_percentage=100.0,
                    repeat_failure_rate=0.0,
                    maintenance_effectiveness=100.0,
                    condition_improvement_score=0.0
                )
            
            # Calculate metrics
            total_hours = sum(r.duration_hours or 0 for r in maintenance_records)
            planned_hours = sum(
                r.duration_hours or 0 for r in maintenance_records
                if r.maintenance_type in [MaintenanceType.PREVENTIVE, MaintenanceType.PREDICTIVE]
            )
            unplanned_hours = total_hours - planned_hours
            
            total_cost = sum(r.total_cost or 0 for r in maintenance_records)
            parts_cost = sum(r.parts_cost or 0 for r in maintenance_records)
            
            # Calculate MTBF and MTTR
            failure_records = [
                r for r in maintenance_records
                if r.maintenance_type in [MaintenanceType.CORRECTIVE, MaintenanceType.EMERGENCY]
            ]
            
            if len(failure_records) > 1:
                time_between_failures = []
                for i in range(1, len(failure_records)):
                    if failure_records[i-1].actual_start_date and failure_records[i].actual_start_date:
                        delta = failure_records[i].actual_start_date - failure_records[i-1].actual_start_date
                        time_between_failures.append(delta.total_seconds() / 3600)
                
                mtbf_hours = sum(time_between_failures) / len(time_between_failures) if time_between_failures else 0
            else:
                mtbf_hours = (end_date - start_date).total_seconds() / 3600
            
            mttr_hours = sum(r.duration_hours or 0 for r in failure_records) / len(failure_records) if failure_records else 0
            
            # Calculate availability
            total_period_hours = (end_date - start_date).total_seconds() / 3600
            downtime_hours = sum(r.duration_hours or 0 for r in failure_records)
            availability_percentage = ((total_period_hours - downtime_hours) / total_period_hours) * 100
            
            # Calculate other metrics
            schedule_compliance = len([
                r for r in maintenance_records
                if r.scheduled_date and r.actual_start_date and
                abs((r.actual_start_date - r.scheduled_date).total_seconds()) <= 86400  # Within 24 hours
            ]) / len(maintenance_records) * 100 if maintenance_records else 100
            
            preventive_percentage = (planned_hours / total_hours) * 100 if total_hours > 0 else 100
            
            return MaintenancePerformanceMetrics(
                equipment_id=equipment_id,
                period_start=start_date,
                period_end=end_date,
                total_maintenance_hours=total_hours,
                planned_maintenance_hours=planned_hours,
                unplanned_maintenance_hours=unplanned_hours,
                mtbf_hours=mtbf_hours,
                mttr_hours=mttr_hours,
                availability_percentage=availability_percentage,
                total_maintenance_cost=total_cost,
                cost_per_maintenance_hour=total_cost / total_hours if total_hours > 0 else 0,
                parts_cost_percentage=(parts_cost / total_cost) * 100 if total_cost > 0 else 0,
                labor_cost_percentage=((total_cost - parts_cost) / total_cost) * 100 if total_cost > 0 else 0,
                schedule_compliance_percentage=schedule_compliance,
                first_time_fix_rate=85.0,  # Would need additional tracking
                preventive_maintenance_percentage=preventive_percentage,
                repeat_failure_rate=10.0,  # Would need additional analysis
                maintenance_effectiveness=90.0,  # Would need condition assessment data
                condition_improvement_score=0.0  # Would need before/after condition scores
            )
            
        except Exception as e:
            logger.error(f"Error calculating performance metrics: {str(e)}")
            raise
    
    def get_work_order(self, work_order_id: str) -> Optional[WorkOrder]:
        """Get work order by ID."""
        return self.active_work_orders.get(work_order_id)
    
    def get_active_work_orders(
        self,
        equipment_id: Optional[str] = None,
        status: Optional[WorkOrderStatus] = None,
        priority: Optional[WorkOrderPriority] = None
    ) -> List[WorkOrder]:
        """Get active work orders with optional filters."""
        work_orders = list(self.active_work_orders.values())
        
        if equipment_id:
            work_orders = [wo for wo in work_orders if wo.equipment_id == equipment_id]
        
        if status:
            work_orders = [wo for wo in work_orders if wo.status == status]
        
        if priority:
            work_orders = [wo for wo in work_orders if wo.priority == priority]
        
        return work_orders
    
    # Private helper methods
    
    def _determine_priority(self, recommendation: MaintenanceRecommendation) -> WorkOrderPriority:
        """Determine work order priority from recommendation."""
        if recommendation.risk_if_deferred > 0.8:
            return WorkOrderPriority.EMERGENCY
        elif recommendation.risk_if_deferred > 0.6:
            return WorkOrderPriority.HIGH
        elif recommendation.risk_if_deferred > 0.4:
            return WorkOrderPriority.MEDIUM
        elif recommendation.maintenance_type == MaintenanceType.PREVENTIVE:
            return WorkOrderPriority.PLANNED
        else:
            return WorkOrderPriority.LOW
    
    async def _generate_maintenance_tasks(
        self,
        db: AsyncSession,
        equipment: ProductionEquipment,
        maintenance_type: MaintenanceType
    ) -> List[WorkOrderTask]:
        """Generate maintenance tasks based on equipment and maintenance type."""
        tasks = []
        base_id = f"WO-{datetime.utcnow().strftime('%Y%m%d')}"
        
        if maintenance_type == MaintenanceType.PREVENTIVE:
            if equipment.equipment_type == EquipmentType.TRANSFORMER:
                tasks = [
                    WorkOrderTask(
                        task_id=f"{base_id}-T001",
                        description="Visual inspection of transformer tank and bushings",
                        estimated_duration_hours=1.0,
                        required_skills=["inspection", "electrical"],
                        required_resources=[{"type": "technician", "count": 1}],
                        safety_requirements=["ppe_required"]
                    ),
                    WorkOrderTask(
                        task_id=f"{base_id}-T002",
                        description="Oil level and temperature monitoring check",
                        estimated_duration_hours=0.5,
                        required_skills=["inspection"],
                        required_resources=[{"type": "thermometer", "count": 1}],
                        safety_requirements=["ppe_required"]
                    ),
                    WorkOrderTask(
                        task_id=f"{base_id}-T003",
                        description="Insulation resistance testing",
                        estimated_duration_hours=2.0,
                        required_skills=["testing", "electrical"],
                        required_resources=[{"type": "megger", "count": 1}],
                        safety_requirements=["lockout_tagout", "ppe_required"]
                    )
                ]
            elif equipment.equipment_type == EquipmentType.GENERATOR:
                tasks = [
                    WorkOrderTask(
                        task_id=f"{base_id}-T001",
                        description="Engine oil and filter change",
                        estimated_duration_hours=2.0,
                        required_skills=["mechanical", "maintenance"],
                        required_resources=[{"type": "oil", "count": 1}, {"type": "filter", "count": 1}],
                        safety_requirements=["ppe_required"]
                    ),
                    WorkOrderTask(
                        task_id=f"{base_id}-T002",
                        description="Cooling system inspection and cleaning",
                        estimated_duration_hours=1.5,
                        required_skills=["mechanical"],
                        required_resources=[{"type": "cleaning_supplies", "count": 1}],
                        safety_requirements=["ppe_required"]
                    )
                ]
        
        return tasks
    
    def _get_safety_requirements(self, equipment: ProductionEquipment) -> List[str]:
        """Get safety requirements based on equipment type."""
        base_requirements = ["ppe_required", "safety_briefing"]
        
        if equipment.voltage_level.value in ["high_voltage", "extra_high_voltage"]:
            base_requirements.extend(["lockout_tagout", "electrical_safety_permit"])
        
        if equipment.equipment_type == EquipmentType.GENERATOR:
            base_requirements.append("confined_space_entry")
        
        return base_requirements
    
    def _get_required_permits(self, equipment: ProductionEquipment) -> List[str]:
        """Get required permits based on equipment type."""
        permits = ["work_permit"]
        
        if equipment.voltage_level.value in ["high_voltage", "extra_high_voltage"]:
            permits.append("electrical_work_permit")
        
        return permits
    
    def _get_isolation_requirements(self, equipment: ProductionEquipment) -> List[str]:
        """Get isolation requirements based on equipment type."""
        requirements = []
        
        if equipment.equipment_type in [EquipmentType.TRANSFORMER, EquipmentType.GENERATOR]:
            requirements.extend(["electrical_isolation", "mechanical_isolation"])
        
        if equipment.equipment_type == EquipmentType.TRANSMISSION_LINE:
            requirements.extend(["line_isolation", "earthing"])
        
        return requirements
    
    async def _calculate_priority_score(self, db: AsyncSession, work_order: WorkOrder) -> float:
        """Calculate priority score for work order."""
        score = 0.0
        
        # Base priority score
        priority_scores = {
            WorkOrderPriority.EMERGENCY: 100.0,
            WorkOrderPriority.HIGH: 80.0,
            WorkOrderPriority.MEDIUM: 60.0,
            WorkOrderPriority.LOW: 40.0,
            WorkOrderPriority.PLANNED: 20.0
        }
        score += priority_scores.get(work_order.priority, 50.0)
        
        # Equipment criticality
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, work_order.equipment_id)
        if equipment:
            criticality_score = (6 - equipment.criticality_level) * 10  # Higher criticality = higher score
            score += criticality_score
        
        # Overdue penalty
        if work_order.scheduled_start_date and work_order.scheduled_start_date < datetime.utcnow():
            days_overdue = (datetime.utcnow() - work_order.scheduled_start_date).days
            score += days_overdue * 5  # 5 points per day overdue
        
        return score
    
    def _score_to_priority(self, score: float) -> WorkOrderPriority:
        """Convert priority score to priority level."""
        if score >= 90:
            return WorkOrderPriority.EMERGENCY
        elif score >= 70:
            return WorkOrderPriority.HIGH
        elif score >= 50:
            return WorkOrderPriority.MEDIUM
        elif score >= 30:
            return WorkOrderPriority.LOW
        else:
            return WorkOrderPriority.PLANNED
    
    async def _update_equipment_next_maintenance(self, db: AsyncSession, work_order: WorkOrder):
        """Update equipment next maintenance date after completion."""
        try:
            equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, work_order.equipment_id)
            
            if equipment and equipment.maintenance_interval_days:
                next_maintenance = datetime.utcnow() + timedelta(days=equipment.maintenance_interval_days)
                equipment.next_maintenance_due = next_maintenance
                equipment.last_maintenance_date = datetime.utcnow()
                
                await db.commit()
                
        except Exception as e:
            logger.error(f"Error updating next maintenance date: {str(e)}")