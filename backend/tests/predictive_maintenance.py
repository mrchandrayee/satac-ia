"""
Demo script for predictive maintenance system.
Shows how to use the equipment health monitoring capabilities.
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, Any

from ...models.production_equipment import EquipmentMeasurementCreate
from .equipment_health_monitor import EquipmentHealthMonitor, HealthStatus
from .equipment_status_tracker import EquipmentStatusTracker
from .iot_data_ingestion import IoTDataIngestionService, SensorConfig, SensorType, DataProtocol


def demo_health_monitoring():
    """Demonstrate equipment health monitoring capabilities."""
    print("="*60)
    print("PREDICTIVE MAINTENANCE SYSTEM DEMO")
    print("="*60)
    
    # Initialize services
    health_monitor = EquipmentHealthMonitor()
    status_tracker = EquipmentStatusTracker()
    iot_service = IoTDataIngestionService(health_monitor)
    
    print("\n1. EQUIPMENT HEALTH MONITORING")
    print("-" * 40)
    
    # Show anomaly thresholds
    print("Anomaly Detection Thresholds:")
    thresholds = health_monitor.anomaly_thresholds
    for equipment_type, params in thresholds.items():
        print(f"\n{equipment_type.value.upper()}:")
        for param, limits in params.items():
            print(f"  {param}: Warning={limits['warning']}, Critical={limits['critical']} {limits['unit']}")
    
    print("\n2. HEALTH SCORING WEIGHTS")
    print("-" * 40)
    
    weights = health_monitor.health_weights
    for equipment_type, components in weights.items():
        print(f"\n{equipment_type.value.upper()}:")
        for component, weight in components.items():
            print(f"  {component}: {weight:.1%}")
    
    print("\n3. SENSOR CONFIGURATION EXAMPLES")
    print("-" * 40)
    
    # Show transformer sensor config
    transformer_configs = [
        {
            "sensor_id": "TRANS_001_power",
            "equipment_id": "TRANS_001",
            "sensor_type": "power_quality",
            "protocol": "http_rest",
            "endpoint": "http://sensor-gateway/api/sensors/TRANS_001/power",
            "polling_interval": 60,
            "data_mapping": {
                "voltage_a": "voltage_l1",
                "voltage_b": "voltage_l2",
                "voltage_c": "voltage_l3",
                "current_a": "current_l1",
                "current_b": "current_l2",
                "current_c": "current_l3"
            }
        },
        {
            "sensor_id": "TRANS_001_temp",
            "equipment_id": "TRANS_001",
            "sensor_type": "temperature",
            "protocol": "http_rest",
            "endpoint": "http://sensor-gateway/api/sensors/TRANS_001/temperature",
            "polling_interval": 300,
            "data_mapping": {
                "oil_temp_top": "oil_temp_top",
                "winding_temp_1": "winding_temp_1",
                "ambient_temp": "ambient_temperature"
            }
        }
    ]
    
    print("Transformer Sensor Configurations:")
    for config in transformer_configs:
        print(f"\nSensor: {config['sensor_id']}")
        print(f"  Type: {config['sensor_type']}")
        print(f"  Protocol: {config['protocol']}")
        print(f"  Polling: {config['polling_interval']}s")
        print(f"  Mappings: {len(config['data_mapping'])} parameters")
    
    print("\n4. SAMPLE MEASUREMENT DATA")
    print("-" * 40)
    
    # Show sample measurement
    sample_measurement = {
        "equipment_id": "TRANS_001",
        "timestamp": datetime.utcnow().isoformat(),
        "voltage_l1": 33000.0,
        "voltage_l2": 33000.0,
        "voltage_l3": 33000.0,
        "current_l1": 500.0,
        "current_l2": 500.0,
        "current_l3": 500.0,
        "active_power": 25.0,
        "reactive_power": 8.0,
        "frequency": 50.0,
        "winding_temp_1": 75.0,
        "oil_temp_top": 65.0,
        "ambient_temperature": 25.0,
        "power_factor": 0.95,
        "measurement_source": "demo"
    }
    
    print("Normal Operating Conditions:")
    print(json.dumps(sample_measurement, indent=2, default=str))
    
    print("\n5. ANOMALY DETECTION EXAMPLES")
    print("-" * 40)
    
    # Show anomaly examples
    anomaly_examples = [
        {
            "condition": "High Temperature",
            "parameters": {"winding_temp_1": 125.0, "oil_temp_top": 100.0},
            "expected_anomalies": ["temperature_high"],
            "severity": "High"
        },
        {
            "condition": "Voltage Deviation", 
            "parameters": {"voltage_l1": 30000.0, "voltage_l3": 36000.0},
            "expected_anomalies": ["voltage_deviation"],
            "severity": "Medium"
        },
        {
            "condition": "Current Imbalance",
            "parameters": {"current_l1": 400.0, "current_l2": 500.0, "current_l3": 600.0},
            "expected_anomalies": ["current_imbalance"],
            "severity": "Medium"
        },
        {
            "condition": "Poor Oil Quality",
            "parameters": {"hydrogen_ppm": 350.0, "acetylene_ppm": 60.0},
            "expected_anomalies": ["oil_quality_poor"],
            "severity": "High"
        }
    ]
    
    for example in anomaly_examples:
        print(f"\n{example['condition']}:")
        print(f"  Parameters: {example['parameters']}")
        print(f"  Expected Anomalies: {example['expected_anomalies']}")
        print(f"  Severity: {example['severity']}")
    
    print("\n6. HEALTH STATUS CLASSIFICATION")
    print("-" * 40)
    
    health_ranges = [
        {"status": "EXCELLENT", "score_range": "9.0 - 10.0", "description": "Optimal condition"},
        {"status": "GOOD", "score_range": "7.0 - 8.9", "description": "Normal operation"},
        {"status": "FAIR", "score_range": "5.0 - 6.9", "description": "Minor issues"},
        {"status": "POOR", "score_range": "3.0 - 4.9", "description": "Attention needed"},
        {"status": "CRITICAL", "score_range": "1.0 - 2.9", "description": "Immediate action required"}
    ]
    
    for health_range in health_ranges:
        print(f"{health_range['status']:>10}: {health_range['score_range']:>10} - {health_range['description']}")
    
    print("\n7. API ENDPOINTS")
    print("-" * 40)
    
    api_endpoints = [
        {
            "method": "POST",
            "endpoint": "/api/v1/predictive-maintenance/sensor-data",
            "description": "Submit IoT sensor data for processing"
        },
        {
            "method": "GET", 
            "endpoint": "/api/v1/predictive-maintenance/equipment/{id}/health",
            "description": "Get current health metrics for equipment"
        },
        {
            "method": "GET",
            "endpoint": "/api/v1/predictive-maintenance/equipment/{id}/status",
            "description": "Get current status snapshot for equipment"
        },
        {
            "method": "GET",
            "endpoint": "/api/v1/predictive-maintenance/health-summary",
            "description": "Get health summary for all equipment"
        },
        {
            "method": "POST",
            "endpoint": "/api/v1/predictive-maintenance/sensors/register",
            "description": "Register new IoT sensor for data collection"
        },
        {
            "method": "GET",
            "endpoint": "/api/v1/predictive-maintenance/dashboard/overview",
            "description": "Get dashboard overview data"
        }
    ]
    
    for endpoint in api_endpoints:
        print(f"{endpoint['method']:>4} {endpoint['endpoint']}")
        print(f"     {endpoint['description']}")
        print()
    
    print("\n8. INTEGRATION EXAMPLE")
    print("-" * 40)
    
    integration_example = """
# Example: Submit sensor data via API
import requests

sensor_data = {
    "equipment_id": "TRANS_001",
    "timestamp": "2024-10-26T10:30:00Z",
    "voltage_l1": 33000.0,
    "current_l1": 500.0,
    "winding_temp_1": 85.0,
    "oil_temp_top": 70.0,
    "frequency": 50.0,
    "power_factor": 0.95
}

response = requests.post(
    "http://localhost:8000/api/v1/predictive-maintenance/sensor-data",
    json=sensor_data
)

health_metrics = response.json()
print(f"Health Score: {health_metrics['overall_health_score']}")
print(f"Status: {health_metrics['health_status']}")
print(f"Anomalies: {len(health_metrics['anomalies'])}")
"""
    
    print(integration_example)
    
    print("\n" + "="*60)
    print("DEMO COMPLETED")
    print("="*60)
    print("\nKey Features Demonstrated:")
    print("✓ Real-time equipment health monitoring")
    print("✓ Anomaly detection with configurable thresholds")
    print("✓ Multi-component health scoring")
    print("✓ IoT sensor data ingestion")
    print("✓ Equipment status tracking and history")
    print("✓ RESTful API for integration")
    print("✓ Maintenance recommendations")
    
    print("\nNext Steps:")
    print("1. Start the FastAPI server: uvicorn app.main:app --reload")
    print("2. Access API docs: http://localhost:8000/docs")
    print("3. Submit test sensor data using the API endpoints")
    print("4. Monitor equipment health through the dashboard")


if __name__ == "__main__":
    demo_health_monitoring()