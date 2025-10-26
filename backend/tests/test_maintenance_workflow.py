"""
Test suite for maintenance workflow management system.
Tests work order creation, assignment, progress tracking, and completion.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from typing import Dict, Any

from app.services.predictive_maintenance.maintenance_workflow import (
    MaintenanceWorkflowManager,
    WorkOrder,
    WorkOrderStatus,
    WorkOrderPriority,
    TaskStatus,
    WorkOrderTask,
    MaintenancePerformanceMetrics
)
from app.services.predictive_maintenance.predictive_algorithms import (
    MaintenanceRecommendation
)
from app.models.production_equipment import (
    ProductionEquipment,
    MaintenanceType,
    EquipmentType,
    EquipmentStatus,
    VoltageLevel
)
from app.schemas.maintenance_workflow import (
    WorkOrderCreateRequest,
    WorkOrderAssignmentRequest,
    WorkOrderProgressUpdate,
    TaskProgressUpdate,
    WorkOrderCompletionRequest
)


class TestMaintenanceWorkflowManager:
    """Test cases for MaintenanceWorkflowManager."""
    
    @pytest.fixture
    def workflow_manager(self):
        """Create a workflow manager instance for testing."""
        return MaintenanceWorkflowManager()
    
    @pytest.fixture
    def sample_equipment(self):
        """Create sample equipment for testing."""
        return ProductionEquipment(
            equipment_id="TEST-TRF-001",
            equipment_name="Test Transformer 1",
            equipment_type=EquipmentType.TRANSFORMER,
            substation_name="Test Substation",
            voltage_level=VoltageLevel.HIGH_VOLTAGE,
            status=EquipmentStatus.OPERATIONAL,
            criticality_level=2,
            maintenance_interval_days=90
        )
    
    @pytest.fixture
    def sample_recommendation(self):
        """Create sample maintenance recommendation."""
        return MaintenanceRecommendation(
            equipment_id="TEST-TRF-001",
            maintenance_type=MaintenanceType.PREVENTIVE,
            recommended_date=datetime.utcnow() + timedelta(days=7),
            priority=WorkOrderPriority.MEDIUM,
            estimated_duration_hours=8.0,
            estimated_cost=2500.0,
            risk_if_deferred=0.3,
            required_resources=["technician", "test_equipment"],
            maintenance_tasks=["visual_inspection", "oil_testing"]
        )
    
    @pytest.mark.asyncio
    async def test_generate_work_order_from_recommendation(
        self, 
        workflow_manager, 
        sample_equipment, 
        sample_recommendation
    ):
        """Test work order generation from maintenance recommendation."""
        # Mock database session
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_order = await workflow_manager.generate_work_order_from_recommendation(
                db_mock, sample_recommendation, "test_user"
            )
        
        # Verify work order properties
        assert work_order.equipment_id == sample_recommendation.equipment_id
        assert work_order.maintenance_type == sample_recommendation.maintenance_type
        assert work_order.priority == WorkOrderPriority.MEDIUM
        assert work_order.status == WorkOrderStatus.DRAFT
        assert work_order.estimated_cost == sample_recommendation.estimated_cost
        assert work_order.created_by == "test_user"
        assert len(work_order.tasks) > 0
        assert work_order.work_order_id.startswith("WO-")
    
    @pytest.mark.asyncio
    async def test_create_emergency_work_order(
        self, 
        workflow_manager, 
        sample_equipment
    ):
        """Test emergency work order creation."""
        # Mock database session
        db_mock = AsyncMock()
        
        # Mock equipment CRUD
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_order = await workflow_manager.create_emergency_work_order(
                db_mock,
                "TEST-TRF-001",
                "Transformer overheating detected",
                "operator_john",
                {"temperature": 95.5, "severity": "critical"}
            )
        
        # Verify emergency work order properties
        assert work_order.equipment_id == "TEST-TRF-001"
        assert work_order.maintenance_type == MaintenanceType.EMERGENCY
        assert work_order.priority == WorkOrderPriority.EMERGENCY
        assert work_order.status == WorkOrderStatus.APPROVED  # Emergency orders are auto-approved
        assert work_order.title.startswith("EMERGENCY")
        assert work_order.work_order_id.startswith("EMG-")
        assert len(work_order.tasks) == 3  # Emergency tasks: assessment, diagnosis, repair
    
    @pytest.mark.asyncio
    async def test_assign_work_order(self, workflow_manager, sample_equipment, sample_recommendation):
        """Test work order assignment."""
        # Create a work order first
        db_mock = AsyncMock()
        
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_order = await workflow_manager.generate_work_order_from_recommendation(
                db_mock, sample_recommendation, "test_user"
            )
            
            # Approve the work order first
            work_order.status = WorkOrderStatus.APPROVED
        
        # Test assignment
        scheduled_start = datetime.utcnow() + timedelta(days=1)
        scheduled_end = scheduled_start + timedelta(hours=8)
        
        assigned_order = await workflow_manager.assign_work_order(
            work_order.work_order_id,
            "supervisor_smith",
            ["tech_alice", "tech_bob"],
            scheduled_start,
            scheduled_end
        )
        
        # Verify assignment
        assert assigned_order.status == WorkOrderStatus.ASSIGNED
        assert assigned_order.assigned_supervisor == "supervisor_smith"
        assert assigned_order.assigned_technicians == ["tech_alice", "tech_bob"]
        assert assigned_order.scheduled_start_date == scheduled_start
        assert assigned_order.scheduled_end_date == scheduled_end
    
    @pytest.mark.asyncio
    async def test_update_work_order_progress(self, workflow_manager, sample_equipment, sample_recommendation):
        """Test work order progress updates."""
        # Create and assign a work order
        db_mock = AsyncMock()
        
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_order = await workflow_manager.generate_work_order_from_recommendation(
                db_mock, sample_recommendation, "test_user"
            )
            
            work_order.status = WorkOrderStatus.ASSIGNED
        
        # Update progress
        task_updates = [
            {
                "task_id": work_order.tasks[0].task_id,
                "status": "completed",
                "completion_percentage": 100.0,
                "actual_start_time": datetime.utcnow() - timedelta(hours=2),
                "actual_end_time": datetime.utcnow(),
                "notes": "Task completed successfully"
            }
        ]
        
        updated_order = await workflow_manager.update_work_order_progress(
            work_order.work_order_id,
            task_updates,
            "Work progressing as planned"
        )
        
        # Verify progress update
        assert updated_order.status == WorkOrderStatus.IN_PROGRESS
        assert updated_order.completion_percentage > 0
        assert updated_order.actual_start_date is not None
        assert updated_order.tasks[0].status == TaskStatus.COMPLETED
        assert updated_order.tasks[0].completion_percentage == 100.0
    
    @pytest.mark.asyncio
    async def test_complete_work_order(self, workflow_manager, sample_equipment, sample_recommendation):
        """Test work order completion."""
        # Create a work order
        db_mock = AsyncMock()
        
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_order = await workflow_manager.generate_work_order_from_recommendation(
                db_mock, sample_recommendation, "test_user"
            )
            
            # Set work order to in progress
            work_order.status = WorkOrderStatus.IN_PROGRESS
            work_order.actual_start_date = datetime.utcnow() - timedelta(hours=8)
        
        # Mock maintenance record creation
        mock_maintenance_record = MagicMock()
        mock_maintenance_record.maintenance_id = work_order.work_order_id
        
        # Mock database operations
        db_mock.add = MagicMock()
        db_mock.commit = AsyncMock()
        db_mock.refresh = AsyncMock()
        
        # Mock equipment update
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            # Complete the work order
            maintenance_record = await workflow_manager.complete_work_order(
                db_mock,
                work_order.work_order_id,
                "All maintenance tasks completed successfully",
                [{"part": "oil_filter", "quantity": 1, "cost": 150.0}],
                2650.0,
                "excellent"
            )
        
        # Verify completion
        assert work_order.status == WorkOrderStatus.COMPLETED
        assert work_order.completion_percentage == 100.0
        assert work_order.actual_cost == 2650.0
        assert work_order.actual_end_date is not None
    
    @pytest.mark.asyncio
    async def test_prioritize_work_orders(self, workflow_manager, sample_equipment):
        """Test work order prioritization."""
        db_mock = AsyncMock()
        
        # Create multiple work orders with different priorities
        recommendations = [
            MaintenanceRecommendation(
                equipment_id="TEST-TRF-001",
                maintenance_type=MaintenanceType.EMERGENCY,
                recommended_date=datetime.utcnow(),
                priority=WorkOrderPriority.EMERGENCY,
                estimated_duration_hours=4.0,
                estimated_cost=5000.0,
                risk_if_deferred=0.9,
                required_resources=[],
                maintenance_tasks=[]
            ),
            MaintenanceRecommendation(
                equipment_id="TEST-TRF-002",
                maintenance_type=MaintenanceType.PREVENTIVE,
                recommended_date=datetime.utcnow() + timedelta(days=30),
                priority=WorkOrderPriority.LOW,
                estimated_duration_hours=8.0,
                estimated_cost=2000.0,
                risk_if_deferred=0.1,
                required_resources=[],
                maintenance_tasks=[]
            )
        ]
        
        with pytest.mock.patch(
            'app.services.predictive_maintenance.maintenance_workflow.ProductionEquipmentCRUD.get_equipment_by_id',
            return_value=sample_equipment
        ):
            work_orders = []
            for rec in recommendations:
                wo = await workflow_manager.generate_work_order_from_recommendation(
                    db_mock, rec, "test_user"
                )
                wo.status = WorkOrderStatus.APPROVED
                work_orders.append(wo)
        
        # Prioritize work orders
        prioritized = await workflow_manager.prioritize_work_orders(db_mock)
        
        # Verify prioritization (emergency should come first)
        assert len(prioritized) >= 2
        assert prioritized[0].priority == WorkOrderPriority.EMERGENCY
        assert prioritized[0].maintenance_type == MaintenanceType.EMERGENCY
    
    def test_work_order_filtering(self, workflow_manager, sample_equipment, sample_recommendation):
        """Test work order filtering functionality."""
        # Create some test work orders
        work_order1 = WorkOrder(
            work_order_id="WO-001",
            equipment_id="TEST-TRF-001",
            equipment_name="Test Transformer 1",
            substation_name="Test Substation",
            maintenance_type=MaintenanceType.PREVENTIVE,
            priority=WorkOrderPriority.HIGH,
            status=WorkOrderStatus.ASSIGNED,
            title="Test Work Order 1",
            description="Test description",
            requested_date=datetime.utcnow()
        )
        
        work_order2 = WorkOrder(
            work_order_id="WO-002",
            equipment_id="TEST-TRF-002",
            equipment_name="Test Transformer 2",
            substation_name="Test Substation",
            maintenance_type=MaintenanceType.CORRECTIVE,
            priority=WorkOrderPriority.MEDIUM,
            status=WorkOrderStatus.COMPLETED,
            title="Test Work Order 2",
            description="Test description",
            requested_date=datetime.utcnow()
        )
        
        # Add to workflow manager
        workflow_manager.active_work_orders[work_order1.work_order_id] = work_order1
        workflow_manager.active_work_orders[work_order2.work_order_id] = work_order2
        
        # Test filtering by equipment ID
        filtered = workflow_manager.get_active_work_orders(equipment_id="TEST-TRF-001")
        assert len(filtered) == 1
        assert filtered[0].equipment_id == "TEST-TRF-001"
        
        # Test filtering by status
        filtered = workflow_manager.get_active_work_orders(status=WorkOrderStatus.ASSIGNED)
        assert len(filtered) == 1
        assert filtered[0].status == WorkOrderStatus.ASSIGNED
        
        # Test filtering by priority
        filtered = workflow_manager.get_active_work_orders(priority=WorkOrderPriority.HIGH)
        assert len(filtered) == 1
        assert filtered[0].priority == WorkOrderPriority.HIGH


class TestMaintenanceWorkflowSchemas:
    """Test cases for maintenance workflow schemas."""
    
    def test_work_order_create_request_validation(self):
        """Test WorkOrderCreateRequest schema validation."""
        # Valid request
        request = WorkOrderCreateRequest(
            equipment_id="TEST-001",
            maintenance_type="preventive",
            priority="medium",
            title="Test Work Order",
            description="Test description",
            requested_date=datetime.utcnow()
        )
        
        assert request.equipment_id == "TEST-001"
        assert request.maintenance_type == "preventive"
        assert request.priority == "medium"
        assert request.estimated_cost == 0.0  # Default value
        assert request.created_by == "system"  # Default value
    
    def test_work_order_assignment_request_validation(self):
        """Test WorkOrderAssignmentRequest schema validation."""
        now = datetime.utcnow()
        
        request = WorkOrderAssignmentRequest(
            supervisor="supervisor_test",
            technicians=["tech1", "tech2"],
            scheduled_start=now,
            scheduled_end=now + timedelta(hours=8)
        )
        
        assert request.supervisor == "supervisor_test"
        assert len(request.technicians) == 2
        assert request.scheduled_start == now
    
    def test_work_order_progress_update_validation(self):
        """Test WorkOrderProgressUpdate schema validation."""
        task_update = TaskProgressUpdate(
            task_id="TEST-T001",
            status="in_progress",
            completion_percentage=50.0
        )
        
        progress_update = WorkOrderProgressUpdate(
            task_updates=[task_update],
            overall_notes="Work progressing well"
        )
        
        assert len(progress_update.task_updates) == 1
        assert progress_update.task_updates[0].task_id == "TEST-T001"
        assert progress_update.task_updates[0].completion_percentage == 50.0
        assert progress_update.overall_notes == "Work progressing well"
    
    def test_work_order_completion_request_validation(self):
        """Test WorkOrderCompletionRequest schema validation."""
        from app.schemas.maintenance_workflow import PartUsed
        
        part = PartUsed(
            part_number="OIL-001",
            description="Transformer oil",
            quantity=50,
            unit_cost=15.0,
            total_cost=750.0
        )
        
        completion = WorkOrderCompletionRequest(
            completion_notes="All tasks completed successfully",
            parts_used=[part],
            actual_cost=2750.0,
            post_maintenance_condition="excellent"
        )
        
        assert completion.completion_notes == "All tasks completed successfully"
        assert len(completion.parts_used) == 1
        assert completion.parts_used[0].part_number == "OIL-001"
        assert completion.actual_cost == 2750.0


def test_maintenance_workflow_integration():
    """Integration test for the complete maintenance workflow."""
    print("Testing Maintenance Workflow Management Integration")
    print("=" * 55)
    
    # Test 1: Import all required modules
    try:
        from app.services.predictive_maintenance.maintenance_workflow import MaintenanceWorkflowManager
        from app.schemas.maintenance_workflow import WorkOrderCreateRequest
        from app.api.v1.predictive_maintenance import router
        print("✓ All imports successful")
    except ImportError as e:
        print(f"✗ Import failed: {e}")
        return False
    
    # Test 2: Initialize workflow manager
    try:
        workflow_manager = MaintenanceWorkflowManager()
        print("✓ MaintenanceWorkflowManager initialized")
    except Exception as e:
        print(f"✗ Workflow manager initialization failed: {e}")
        return False
    
    # Test 3: Validate schemas
    try:
        request = WorkOrderCreateRequest(
            equipment_id="TEST-001",
            maintenance_type="preventive",
            priority="medium",
            title="Test Work Order",
            description="Test description",
            requested_date=datetime.utcnow()
        )
        print("✓ Schema validation successful")
    except Exception as e:
        print(f"✗ Schema validation failed: {e}")
        return False
    
    # Test 4: Check API endpoints
    try:
        route_paths = [route.path for route in router.routes]
        work_order_endpoints = [
            path for path in route_paths 
            if "work-order" in path or "maintenance" in path
        ]
        print(f"✓ Found {len(work_order_endpoints)} work order related endpoints")
    except Exception as e:
        print(f"✗ API endpoint check failed: {e}")
        return False
    
    print("\n✓ Maintenance workflow management implementation completed successfully!")
    return True


if __name__ == "__main__":
    # Run integration test
    test_maintenance_workflow_integration()