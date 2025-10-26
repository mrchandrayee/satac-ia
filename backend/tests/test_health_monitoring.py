"""
Test script for equipment health monitoring system.
Validates the implementation of IoT data ingestion, health monitoring, and status tracking.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Any

from ..app.models.production_equipment import (
    EquipmentCreate, EquipmentType, VoltageLevel, EquipmentMeasurementCreate
)
from ..app.crud.production_equipment import ProductionEquipmentCRUD
from ..app.services.predictive_maintenance.equipment_health_monitor import EquipmentHealthMonitor
from ..app.services.predictive_maintenance.equipment_status_tracker import EquipmentStatusTracker
from ..app.services.predictive_maintenance.iot_data_ingestion import IoTDataIngestionService


async def create_test_equipment(db) -> str:
    """Create test equipment for monitoring."""
    equipment_data = EquipmentCreate(
        equipment_id="TEST_TRANSFORMER_001",
        equipment_type=EquipmentType.TRANSFORMER,
        equipment_name="Test Distribution Transformer",
        manufacturer="ABB",
        model="ONAN-33kV",
        serial_number="TEST001",
        installation_date=datetime(2020, 1, 1),
        substation_name="Test Substation",
        rated_voltage=33.0,
        rated_power=25.0,
        voltage_level=VoltageLevel.MEDIUM_VOLTAGE,
        criticality_level=2,
        maintenance_interval_days=365
    )
    
    try:
        equipment = await ProductionEquipmentCRUD.create_equipment(db, equipment_data)
        print(f"Created test equipment: {equipment.equipment_id}")
        return equipment.equipment_id
    except ValueError as e:
        if "already exists" in str(e):
            print(f"Test equipment already exists: {equipment_data.equipment_id}")
            return equipment_data.equipment_id
        raise


async def test_health_monitoring(db, equipment_id: str):
    """Test equipment health monitoring functionality."""
    print("\n=== Testing Equipment Health Monitoring ===")
    
    health_monitor = EquipmentHealthMonitor()
    status_tracker = EquipmentStatusTracker()
    
    # Test normal operating conditions
    print("Testing normal operating conditions...")
    normal_measurement = EquipmentMeasurementCreate(
        equipment_id=equipment_id,
        timestamp=datetime.utcnow(),
        voltage_l1=33000.0,
        voltage_l2=33000.0,
        voltage_l3=33000.0,
        current_l1=500.0,
        current_l2=500.0,
        current_l3=500.0,
        active_power=25.0,
        reactive_power=8.0,
        frequency=50.0,
        winding_temp_1=75.0,
        oil_temp_top=65.0,
        ambient_temperature=25.0,
        power_factor=0.95,
        measurement_source="test"
    )
    
    health_metrics = await health_monitor.process_sensor_data(db, normal_measurement)
    status_changes = await status_tracker.update_equipment_status(db, equipment_id, health_metrics)
    
    print(f"Health Score: {health_metrics.overall_health_score:.2f}")
    print(f"Health Status: {health_metrics.health_status.value}")
    print(f"Anomalies: {len(health_metrics.anomalies)}")
    print(f"Status Changes: {len(status_changes)}")
    
    # Test high temperature condition
    print("\nTesting high temperature condition...")
    high_temp_measurement = EquipmentMeasurementCreate(
        equipment_id=equipment_id,
        timestamp=datetime.utcnow(),
        voltage_l1=33000.0,
        voltage_l2=33000.0,
        voltage_l3=33000.0,
        current_l1=500.0,
        current_l2=500.0,
        current_l3=500.0,
        active_power=25.0,
        reactive_power=8.0,
        frequency=50.0,
        winding_temp_1=125.0,  # High temperature
        oil_temp_top=100.0,    # High oil temperature
        ambient_temperature=35.0,
        power_factor=0.95,
        measurement_source="test"
    )
    
    health_metrics = await health_monitor.process_sensor_data(db, high_temp_measurement)
    status_changes = await status_tracker.update_equipment_status(db, equipment_id, health_metrics)
    
    print(f"Health Score: {health_metrics.overall_health_score:.2f}")
    print(f"Health Status: {health_metrics.health_status.value}")
    print(f"Anomalies: {len(health_metrics.anomalies)}")
    print(f"Status Changes: {len(status_changes)}")
    
    if health_metrics.anomalies:
        print("Detected Anomalies:")
        for anomaly in health_metrics.anomalies:
            print(f"  - {anomaly['description']} (Severity: {anomaly['severity']:.2f})")
    
    if health_metrics.recommendations:
        print("Recommendations:")
        for rec in health_metrics.recommendations:
            print(f"  - {rec}")
    
    # Test voltage deviation
    print("\nTesting voltage deviation...")
    voltage_dev_measurement = EquipmentMeasurementCreate(
        equipment_id=equipment_id,
        timestamp=datetime.utcnow(),
        voltage_l1=30000.0,  # Low voltage
        voltage_l2=33000.0,
        voltage_l3=36000.0,  # High voltage
        current_l1=500.0,
        current_l2=500.0,
        current_l3=500.0,
        active_power=25.0,
        reactive_power=8.0,
        frequency=50.0,
        winding_temp_1=75.0,
        oil_temp_top=65.0,
        ambient_temperature=25.0,
        power_factor=0.95,
        measurement_source="test"
    )
    
    health_metrics = await health_monitor.process_sensor_data(db, voltage_dev_measurement)
    status_changes = await status_tracker.update_equipment_status(db, equipment_id, health_metrics)
    
    print(f"Health Score: {health_metrics.overall_health_score:.2f}")
    print(f"Health Status: {health_metrics.health_status.value}")
    print(f"Anomalies: {len(health_metrics.anomalies)}")
    
    if health_metrics.anomalies:
        print("Detected Anomalies:")
        for anomaly in health_metrics.anomalies:
            print(f"  - {anomaly['description']} (Severity: {anomaly['severity']:.2f})")


async def test_status_tracking(db, equipment_id: str):
    """Test equipment status tracking functionality."""
    print("\n=== Testing Equipment Status Tracking ===")
    
    status_tracker = EquipmentStatusTracker()
    
    # Get current status
    current_status = status_tracker.get_current_status(equipment_id)
    if current_status:
        print(f"Current Status:")
        print(f"  Equipment ID: {current_status.equipment_id}")
        print(f"  Health Score: {current_status.health_score:.2f}")
        print(f"  Health Status: {current_status.health_status.value}")
        print(f"  Operational Status: {current_status.operational_status.value}")
        print(f"  Active Anomalies: {len(current_status.active_anomalies)}")
        print(f"  Availability: {current_status.availability_percent:.1f}%")
    
    # Get status history
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=1)
    
    history = await status_tracker.get_equipment_status_history(
        equipment_id, start_time, end_time
    )
    
    print(f"\nStatus History (last hour): {len(history)} changes")
    for event in history[:5]:  # Show first 5 events
        print(f"  {event.timestamp.strftime('%H:%M:%S')} - {event.change_type.value}: {event.description}")
    
    # Get equipment summary
    summary = status_tracker.get_equipment_summary([equipment_id])
    print(f"\nEquipment Summary:")
    print(f"  Total Equipment: {summary['total_equipment']}")
    print(f"  Health Distribution: {summary['health_distribution']}")
    print(f"  Recent Changes: {len(summary['recent_changes'])}")


async def test_iot_simulation(db, equipment_id: str):
    """Test IoT data simulation."""
    print("\n=== Testing IoT Data Simulation ===")
    
    health_monitor = EquipmentHealthMonitor()
    iot_service = IoTDataIngestionService(health_monitor)
    
    print("Starting 2-minute sensor data simulation...")
    await iot_service.simulate_sensor_data(db, equipment_id, duration_minutes=2)
    print("Simulation completed")


def print_test_results(results: Dict[str, Any]):
    """Print formatted test results."""
    print("\n" + "="*50)
    print("EQUIPMENT HEALTH MONITORING TEST RESULTS")
    print("="*50)
    
    for test_name, result in results.items():
        print(f"\n{test_name}:")
        if isinstance(result, dict):
            for key, value in result.items():
                print(f"  {key}: {value}")
        else:
            print(f"  {result}")


async def run_comprehensive_test(db):
    """Run comprehensive test of the health monitoring system."""
    print("Starting comprehensive equipment health monitoring test...")
    
    results = {}
    
    try:
        # Create test equipment
        equipment_id = await create_test_equipment(db)
        results["Equipment Creation"] = "SUCCESS"
        
        # Test health monitoring
        await test_health_monitoring(db, equipment_id)
        results["Health Monitoring"] = "SUCCESS"
        
        # Test status tracking
        await test_status_tracking(db, equipment_id)
        results["Status Tracking"] = "SUCCESS"
        
        # Test IoT simulation
        await test_iot_simulation(db, equipment_id)
        results["IoT Simulation"] = "SUCCESS"
        
        print_test_results(results)
        
    except Exception as e:
        print(f"Test failed with error: {str(e)}")
        results["Overall"] = f"FAILED: {str(e)}"
        print_test_results(results)
        raise


if __name__ == "__main__":
    # This would need to be run with proper database session
    print("Equipment Health Monitoring Test Script")
    print("Note: This script requires a database session to run.")
    print("Use this as a reference for testing the implementation.")