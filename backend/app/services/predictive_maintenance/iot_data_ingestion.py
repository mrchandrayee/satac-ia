"""
IoT sensor data ingestion service for equipment monitoring.
Handles real-time data collection from various sensor types and protocols.
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import aiohttp
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.production_equipment import EquipmentMeasurementCreate
from ...core.logging import get_logger
from .equipment_health_monitor import EquipmentHealthMonitor

logger = get_logger("edg.predictive_maintenance.iot_ingestion")


class SensorType(str, Enum):
    """Types of IoT sensors."""
    TEMPERATURE = "temperature"
    VIBRATION = "vibration"
    CURRENT = "current"
    VOLTAGE = "voltage"
    PRESSURE = "pressure"
    GAS_ANALYZER = "gas_analyzer"
    POWER_QUALITY = "power_quality"
    WEATHER = "weather"


class DataProtocol(str, Enum):
    """Data transmission protocols."""
    MQTT = "mqtt"
    HTTP_REST = "http_rest"
    MODBUS_TCP = "modbus_tcp"
    SNMP = "snmp"
    OPC_UA = "opc_ua"


@dataclass
class SensorConfig:
    """IoT sensor configuration."""
    sensor_id: str
    equipment_id: str
    sensor_type: SensorType
    protocol: DataProtocol
    endpoint: str
    polling_interval: int  # seconds
    data_mapping: Dict[str, str]  # Maps sensor fields to measurement fields
    authentication: Optional[Dict[str, str]] = None
    enabled: bool = True


@dataclass
class SensorReading:
    """Raw sensor reading data."""
    sensor_id: str
    equipment_id: str
    timestamp: datetime
    raw_data: Dict[str, Any]
    data_quality: float = 1.0


class IoTDataIngestionService:
    """
    IoT data ingestion service for equipment monitoring.
    Collects data from various sensor types and protocols.
    """
    
    def __init__(self, health_monitor: EquipmentHealthMonitor):
        self.health_monitor = health_monitor
        self.sensor_configs: Dict[str, SensorConfig] = {}
        self.active_collectors: Dict[str, asyncio.Task] = {}
        self.data_processors: List[Callable] = []
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def initialize(self):
        """Initialize the ingestion service."""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        logger.info("IoT data ingestion service initialized")
    
    async def shutdown(self):
        """Shutdown the ingestion service."""
        # Stop all active collectors
        for task in self.active_collectors.values():
            task.cancel()
        
        # Wait for tasks to complete
        if self.active_collectors:
            await asyncio.gather(*self.active_collectors.values(), return_exceptions=True)
        
        # Close HTTP session
        if self.session:
            await self.session.close()
        
        logger.info("IoT data ingestion service shutdown")
    
    def register_sensor(self, config: SensorConfig):
        """Register a new IoT sensor for data collection."""
        self.sensor_configs[config.sensor_id] = config
        
        if config.enabled:
            self._start_sensor_collector(config)
        
        logger.info(
            f"Registered IoT sensor",
            sensor_id=config.sensor_id,
            equipment_id=config.equipment_id,
            sensor_type=config.sensor_type.value,
            protocol=config.protocol.value
        )
    
    def unregister_sensor(self, sensor_id: str):
        """Unregister an IoT sensor."""
        if sensor_id in self.sensor_configs:
            del self.sensor_configs[sensor_id]
        
        if sensor_id in self.active_collectors:
            self.active_collectors[sensor_id].cancel()
            del self.active_collectors[sensor_id]
        
        logger.info(f"Unregistered IoT sensor", sensor_id=sensor_id)
    
    def _start_sensor_collector(self, config: SensorConfig):
        """Start data collection task for a sensor."""
        if config.sensor_id in self.active_collectors:
            self.active_collectors[config.sensor_id].cancel()
        
        task = asyncio.create_task(self._collect_sensor_data(config))
        self.active_collectors[config.sensor_id] = task
        
        logger.info(
            f"Started data collector for sensor",
            sensor_id=config.sensor_id,
            polling_interval=config.polling_interval
        )
    
    async def _collect_sensor_data(self, config: SensorConfig):
        """Continuously collect data from a sensor."""
        while True:
            try:
                # Collect data based on protocol
                if config.protocol == DataProtocol.HTTP_REST:
                    reading = await self._collect_http_data(config)
                elif config.protocol == DataProtocol.MQTT:
                    reading = await self._collect_mqtt_data(config)
                elif config.protocol == DataProtocol.MODBUS_TCP:
                    reading = await self._collect_modbus_data(config)
                else:
                    logger.warning(
                        f"Unsupported protocol for sensor",
                        sensor_id=config.sensor_id,
                        protocol=config.protocol.value
                    )
                    await asyncio.sleep(config.polling_interval)
                    continue
                
                if reading:
                    await self._process_sensor_reading(reading, config)
                
                await asyncio.sleep(config.polling_interval)
                
            except asyncio.CancelledError:
                logger.info(f"Data collection cancelled for sensor", sensor_id=config.sensor_id)
                break
            except Exception as e:
                logger.error(
                    f"Error collecting data from sensor",
                    sensor_id=config.sensor_id,
                    error=str(e)
                )
                await asyncio.sleep(config.polling_interval)
    
    async def _collect_http_data(self, config: SensorConfig) -> Optional[SensorReading]:
        """Collect data via HTTP REST API."""
        try:
            headers = {}
            if config.authentication:
                if config.authentication.get("type") == "bearer":
                    headers["Authorization"] = f"Bearer {config.authentication['token']}"
                elif config.authentication.get("type") == "api_key":
                    headers[config.authentication["header"]] = config.authentication["key"]
            
            async with self.session.get(config.endpoint, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    return SensorReading(
                        sensor_id=config.sensor_id,
                        equipment_id=config.equipment_id,
                        timestamp=datetime.utcnow(),
                        raw_data=data,
                        data_quality=1.0
                    )
                else:
                    logger.warning(
                        f"HTTP request failed for sensor",
                        sensor_id=config.sensor_id,
                        status=response.status
                    )
                    return None
        
        except Exception as e:
            logger.error(
                f"HTTP data collection error",
                sensor_id=config.sensor_id,
                error=str(e)
            )
            return None
    
    async def _collect_mqtt_data(self, config: SensorConfig) -> Optional[SensorReading]:
        """Collect data via MQTT (placeholder implementation)."""
        # This would require an MQTT client implementation
        # For now, return None to indicate not implemented
        logger.warning(f"MQTT collection not implemented for sensor", sensor_id=config.sensor_id)
        return None
    
    async def _collect_modbus_data(self, config: SensorConfig) -> Optional[SensorReading]:
        """Collect data via Modbus TCP (placeholder implementation)."""
        # This would require a Modbus client implementation
        # For now, return None to indicate not implemented
        logger.warning(f"Modbus collection not implemented for sensor", sensor_id=config.sensor_id)
        return None
    
    async def _process_sensor_reading(self, reading: SensorReading, config: SensorConfig):
        """Process a sensor reading and convert to equipment measurement."""
        try:
            # Map raw sensor data to measurement fields
            measurement_data = self._map_sensor_data(reading, config)
            
            if measurement_data:
                # Apply data quality checks
                measurement_data = self._apply_data_quality_checks(measurement_data, reading)
                
                # Process through health monitor (this would need a database session)
                # For now, just log the data
                logger.info(
                    f"Processed sensor reading",
                    sensor_id=reading.sensor_id,
                    equipment_id=reading.equipment_id,
                    data_quality=reading.data_quality
                )
        
        except Exception as e:
            logger.error(
                f"Error processing sensor reading",
                sensor_id=reading.sensor_id,
                error=str(e)
            )
    
    def _map_sensor_data(
        self,
        reading: SensorReading,
        config: SensorConfig
    ) -> Optional[EquipmentMeasurementCreate]:
        """Map raw sensor data to equipment measurement format."""
        try:
            mapped_data = {
                "equipment_id": reading.equipment_id,
                "timestamp": reading.timestamp,
                "measurement_source": f"IoT_{config.sensor_type.value}"
            }
            
            # Apply data mapping configuration
            for sensor_field, measurement_field in config.data_mapping.items():
                if sensor_field in reading.raw_data:
                    value = reading.raw_data[sensor_field]
                    
                    # Convert to float if possible
                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        continue
                    
                    mapped_data[measurement_field] = value
            
            return EquipmentMeasurementCreate(**mapped_data)
        
        except Exception as e:
            logger.error(
                f"Error mapping sensor data",
                sensor_id=reading.sensor_id,
                error=str(e)
            )
            return None
    
    def _apply_data_quality_checks(
        self,
        measurement: EquipmentMeasurementCreate,
        reading: SensorReading
    ) -> EquipmentMeasurementCreate:
        """Apply data quality checks and corrections."""
        quality_score = 1.0
        
        # Check for reasonable value ranges
        if measurement.voltage_l1 and (measurement.voltage_l1 < 0 or measurement.voltage_l1 > 1000000):
            quality_score *= 0.5
        
        if measurement.current_l1 and (measurement.current_l1 < 0 or measurement.current_l1 > 100000):
            quality_score *= 0.5
        
        if measurement.oil_temp_top and (measurement.oil_temp_top < -50 or measurement.oil_temp_top > 200):
            quality_score *= 0.5
        
        if measurement.frequency and (measurement.frequency < 45 or measurement.frequency > 65):
            quality_score *= 0.5
        
        # Update data quality score
        measurement.data_quality_score = quality_score * reading.data_quality
        
        return measurement
    
    async def simulate_sensor_data(
        self,
        db: AsyncSession,
        equipment_id: str,
        duration_minutes: int = 60
    ):
        """
        Simulate sensor data for testing purposes.
        Generates realistic equipment measurement data.
        """
        import random
        import math
        
        logger.info(
            f"Starting sensor data simulation",
            equipment_id=equipment_id,
            duration_minutes=duration_minutes
        )
        
        start_time = datetime.utcnow()
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        # Base values for simulation
        base_voltage = 33000  # 33kV
        base_current = 500    # 500A
        base_temp = 65        # 65°C
        base_frequency = 50   # 50Hz
        
        measurement_count = 0
        
        while datetime.utcnow() < end_time:
            try:
                # Generate realistic variations
                time_factor = (datetime.utcnow() - start_time).total_seconds() / 3600
                
                # Voltage with small variations
                voltage_l1 = base_voltage * (1.0 + 0.02 * math.sin(time_factor * 2 * math.pi) + random.gauss(0, 0.01))
                voltage_l2 = base_voltage * (1.0 + 0.02 * math.sin(time_factor * 2 * math.pi + 2.09) + random.gauss(0, 0.01))
                voltage_l3 = base_voltage * (1.0 + 0.02 * math.sin(time_factor * 2 * math.pi + 4.19) + random.gauss(0, 0.01))
                
                # Current with load variations
                load_factor = 0.7 + 0.3 * math.sin(time_factor * math.pi / 12)  # Daily load cycle
                current_l1 = base_current * load_factor * (1.0 + random.gauss(0, 0.05))
                current_l2 = base_current * load_factor * (1.0 + random.gauss(0, 0.05))
                current_l3 = base_current * load_factor * (1.0 + random.gauss(0, 0.05))
                
                # Temperature with thermal time constant
                ambient_temp = 25 + 10 * math.sin(time_factor * 2 * math.pi / 24)  # Daily cycle
                oil_temp = base_temp + (ambient_temp - 25) * 0.3 + load_factor * 15 + random.gauss(0, 2)
                winding_temp = oil_temp + 20 + load_factor * 10 + random.gauss(0, 3)
                
                # Power calculations
                power_factor = 0.85 + random.gauss(0, 0.05)
                active_power = (voltage_l1 * current_l1 + voltage_l2 * current_l2 + voltage_l3 * current_l3) * power_factor / 1000000  # MW
                reactive_power = active_power * math.tan(math.acos(power_factor))  # MVAR
                
                # Frequency with small variations
                frequency = base_frequency + random.gauss(0, 0.1)
                
                # Vibration (for generators)
                vibration_x = 2.0 + random.gauss(0, 0.5)
                vibration_y = 2.0 + random.gauss(0, 0.5)
                vibration_z = 1.5 + random.gauss(0, 0.3)
                
                # Gas analysis (for transformers)
                hydrogen_ppm = 50 + random.gauss(0, 10)
                methane_ppm = 20 + random.gauss(0, 5)
                
                # Create measurement
                measurement = EquipmentMeasurementCreate(
                    equipment_id=equipment_id,
                    timestamp=datetime.utcnow(),
                    voltage_l1=voltage_l1,
                    voltage_l2=voltage_l2,
                    voltage_l3=voltage_l3,
                    current_l1=current_l1,
                    current_l2=current_l2,
                    current_l3=current_l3,
                    active_power=active_power,
                    reactive_power=reactive_power,
                    frequency=frequency,
                    winding_temp_1=winding_temp,
                    oil_temp_top=oil_temp,
                    ambient_temperature=ambient_temp,
                    vibration_x=vibration_x,
                    vibration_y=vibration_y,
                    vibration_z=vibration_z,
                    hydrogen_ppm=hydrogen_ppm,
                    methane_ppm=methane_ppm,
                    measurement_source="simulation"
                )
                
                # Process through health monitor
                health_metrics = await self.health_monitor.process_sensor_data(db, measurement)
                measurement_count += 1
                
                if measurement_count % 10 == 0:
                    logger.info(
                        f"Simulation progress",
                        equipment_id=equipment_id,
                        measurements_generated=measurement_count,
                        health_score=health_metrics.overall_health_score,
                        anomalies=len(health_metrics.anomalies)
                    )
                
                # Wait for next measurement (simulate 1-minute intervals)
                await asyncio.sleep(1)  # 1 second for faster simulation
                
            except Exception as e:
                logger.error(
                    f"Error in sensor simulation",
                    equipment_id=equipment_id,
                    error=str(e)
                )
                await asyncio.sleep(1)
        
        logger.info(
            f"Sensor simulation completed",
            equipment_id=equipment_id,
            total_measurements=measurement_count
        )
    
    def get_sensor_status(self) -> Dict[str, Any]:
        """Get status of all registered sensors."""
        status = {
            "total_sensors": len(self.sensor_configs),
            "active_collectors": len(self.active_collectors),
            "sensors": []
        }
        
        for sensor_id, config in self.sensor_configs.items():
            sensor_status = {
                "sensor_id": sensor_id,
                "equipment_id": config.equipment_id,
                "sensor_type": config.sensor_type.value,
                "protocol": config.protocol.value,
                "enabled": config.enabled,
                "collecting": sensor_id in self.active_collectors
            }
            status["sensors"].append(sensor_status)
        
        return status
    
    async def test_sensor_connection(self, sensor_id: str) -> Dict[str, Any]:
        """Test connection to a specific sensor."""
        if sensor_id not in self.sensor_configs:
            return {"success": False, "error": "Sensor not found"}
        
        config = self.sensor_configs[sensor_id]
        
        try:
            if config.protocol == DataProtocol.HTTP_REST:
                reading = await self._collect_http_data(config)
                if reading:
                    return {
                        "success": True,
                        "sensor_id": sensor_id,
                        "data_received": True,
                        "timestamp": reading.timestamp.isoformat(),
                        "data_quality": reading.data_quality
                    }
                else:
                    return {"success": False, "error": "No data received"}
            else:
                return {"success": False, "error": f"Protocol {config.protocol.value} not supported for testing"}
        
        except Exception as e:
            return {"success": False, "error": str(e)}


# Predefined sensor configurations for common equipment types
def get_transformer_sensor_configs(equipment_id: str, base_url: str) -> List[SensorConfig]:
    """Get standard sensor configurations for transformer monitoring."""
    return [
        SensorConfig(
            sensor_id=f"{equipment_id}_power_quality",
            equipment_id=equipment_id,
            sensor_type=SensorType.POWER_QUALITY,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/power",
            polling_interval=60,
            data_mapping={
                "voltage_a": "voltage_l1",
                "voltage_b": "voltage_l2", 
                "voltage_c": "voltage_l3",
                "current_a": "current_l1",
                "current_b": "current_l2",
                "current_c": "current_l3",
                "active_power": "active_power",
                "reactive_power": "reactive_power",
                "frequency": "frequency"
            }
        ),
        SensorConfig(
            sensor_id=f"{equipment_id}_temperature",
            equipment_id=equipment_id,
            sensor_type=SensorType.TEMPERATURE,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/temperature",
            polling_interval=300,
            data_mapping={
                "oil_temp_top": "oil_temp_top",
                "oil_temp_bottom": "oil_temp_bottom",
                "winding_temp_1": "winding_temp_1",
                "winding_temp_2": "winding_temp_2",
                "ambient_temp": "ambient_temperature"
            }
        ),
        SensorConfig(
            sensor_id=f"{equipment_id}_gas_analyzer",
            equipment_id=equipment_id,
            sensor_type=SensorType.GAS_ANALYZER,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/gas",
            polling_interval=3600,  # Hourly
            data_mapping={
                "hydrogen": "hydrogen_ppm",
                "methane": "methane_ppm",
                "ethane": "ethane_ppm",
                "ethylene": "ethylene_ppm",
                "acetylene": "acetylene_ppm",
                "co": "carbon_monoxide_ppm",
                "co2": "carbon_dioxide_ppm"
            }
        )
    ]


def get_generator_sensor_configs(equipment_id: str, base_url: str) -> List[SensorConfig]:
    """Get standard sensor configurations for generator monitoring."""
    return [
        SensorConfig(
            sensor_id=f"{equipment_id}_power_quality",
            equipment_id=equipment_id,
            sensor_type=SensorType.POWER_QUALITY,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/power",
            polling_interval=60,
            data_mapping={
                "voltage_a": "voltage_l1",
                "voltage_b": "voltage_l2",
                "voltage_c": "voltage_l3",
                "current_a": "current_l1",
                "current_b": "current_l2",
                "current_c": "current_l3",
                "active_power": "active_power",
                "reactive_power": "reactive_power",
                "frequency": "frequency"
            }
        ),
        SensorConfig(
            sensor_id=f"{equipment_id}_vibration",
            equipment_id=equipment_id,
            sensor_type=SensorType.VIBRATION,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/vibration",
            polling_interval=300,
            data_mapping={
                "vibration_x": "vibration_x",
                "vibration_y": "vibration_y",
                "vibration_z": "vibration_z"
            }
        ),
        SensorConfig(
            sensor_id=f"{equipment_id}_temperature",
            equipment_id=equipment_id,
            sensor_type=SensorType.TEMPERATURE,
            protocol=DataProtocol.HTTP_REST,
            endpoint=f"{base_url}/api/sensors/{equipment_id}/temperature",
            polling_interval=300,
            data_mapping={
                "bearing_temp_1": "bearing_temp_1",
                "bearing_temp_2": "bearing_temp_2",
                "winding_temp": "winding_temp_1",
                "ambient_temp": "ambient_temperature"
            }
        )
    ]