"""
Automated meter reading scheduler service.
Implements scheduled reading orchestration with batch processing and validation.
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from celery import Celery
from celery.schedules import crontab
import logging
from enum import Enum
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption, MeterStatus, DataTransmissionLog
from ...services.data_validator import DataValidator
from ...services.message_queue import MessageQueueService
from ..meter_data.meter_communication import MeterCommunicationService


logger = logging.getLogger(__name__)


class ReadingScheduleType(str, Enum):
    """Reading schedule types."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ON_DEMAND = "on_demand"


class ReadingStatus(str, Enum):
    """Reading operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class ReadingBatch:
    """Represents a batch of meter readings."""
    
    def __init__(self, batch_id: str, meter_ids: List[str], schedule_type: ReadingScheduleType):
        self.batch_id = batch_id
        self.meter_ids = meter_ids
        self.schedule_type = schedule_type
        self.created_at = datetime.utcnow()
        self.status = ReadingStatus.PENDING
        self.results: Dict[str, Any] = {}
        self.errors: Dict[str, str] = {}
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert batch to dictionary."""
        return {
            "batch_id": self.batch_id,
            "meter_ids": self.meter_ids,
            "schedule_type": self.schedule_type,
            "created_at": self.created_at.isoformat(),
            "status": self.status,
            "total_meters": len(self.meter_ids),
            "successful_readings": len(self.results),
            "failed_readings": len(self.errors)
        }


class ReadingScheduler:
    """
    Automated meter reading scheduler.
    Manages scheduled readings, batch processing, and validation.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.data_validator = DataValidator()
        self.message_queue = MessageQueueService()
        self.meter_comm = MeterCommunicationService()
        self.active_batches: Dict[str, ReadingBatch] = {}
        self.max_concurrent_readings = 100
        self.batch_size = 500
        
    def create_reading_schedule(
        self,
        schedule_type: ReadingScheduleType,
        meter_ids: Optional[List[str]] = None,
        zone_filter: Optional[str] = None,
        priority: int = 1
    ) -> str:
        """
        Create a new reading schedule.
        
        Args:
            schedule_type: Type of reading schedule
            meter_ids: Specific meter IDs to read (optional)
            zone_filter: Zone filter for meter selection (optional)
            priority: Schedule priority (1=high, 2=medium, 3=low)
            
        Returns:
            Schedule ID
        """
        try:
            # Generate schedule ID
            schedule_id = f"schedule_{schedule_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Get meters to read
            if meter_ids:
                meters = self.db.query(Meter).filter(
                    Meter.meter_id.in_(meter_ids),
                    Meter.status == "active"
                ).all()
            else:
                query = self.db.query(Meter).filter(Meter.status == "active")
                if zone_filter:
                    query = query.filter(Meter.zone == zone_filter)
                meters = query.all()
            
            if not meters:
                raise ValueError("No active meters found for reading schedule")
            
            meter_id_list = [meter.meter_id for meter in meters]
            
            # Create reading batches
            batches = self._create_reading_batches(meter_id_list, schedule_type)
            
            # Store schedule in message queue for processing
            schedule_data = {
                "schedule_id": schedule_id,
                "schedule_type": schedule_type,
                "batches": [batch.to_dict() for batch in batches],
                "priority": priority,
                "created_at": datetime.utcnow().isoformat()
            }
            
            self.message_queue.publish_message(
                queue_name="reading_schedules",
                message=schedule_data,
                priority=priority
            )
            
            logger.info(f"Created reading schedule {schedule_id} with {len(batches)} batches")
            return schedule_id
            
        except Exception as e:
            logger.error(f"Error creating reading schedule: {str(e)}")
            raise
    
    def _create_reading_batches(
        self,
        meter_ids: List[str],
        schedule_type: ReadingScheduleType
    ) -> List[ReadingBatch]:
        """Create reading batches from meter list."""
        batches = []
        
        # Split meters into batches
        for i in range(0, len(meter_ids), self.batch_size):
            batch_meter_ids = meter_ids[i:i + self.batch_size]
            batch_id = f"batch_{schedule_type}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{i//self.batch_size + 1}"
            
            batch = ReadingBatch(batch_id, batch_meter_ids, schedule_type)
            batches.append(batch)
            self.active_batches[batch_id] = batch
        
        return batches
    
    async def execute_reading_batch(self, batch: ReadingBatch) -> Dict[str, Any]:
        """
        Execute a reading batch with concurrent processing.
        
        Args:
            batch: Reading batch to execute
            
        Returns:
            Batch execution results
        """
        try:
            batch.status = ReadingStatus.IN_PROGRESS
            logger.info(f"Starting execution of batch {batch.batch_id} with {len(batch.meter_ids)} meters")
            
            # Create semaphore to limit concurrent readings
            semaphore = asyncio.Semaphore(self.max_concurrent_readings)
            
            # Execute readings concurrently
            tasks = []
            for meter_id in batch.meter_ids:
                task = self._read_meter_with_semaphore(semaphore, meter_id, batch)
                tasks.append(task)
            
            # Wait for all readings to complete
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # Update batch status
            if len(batch.errors) == 0:
                batch.status = ReadingStatus.COMPLETED
            elif len(batch.results) > 0:
                batch.status = ReadingStatus.PARTIAL
            else:
                batch.status = ReadingStatus.FAILED
            
            # Log batch completion
            success_rate = len(batch.results) / len(batch.meter_ids) * 100
            logger.info(
                f"Batch {batch.batch_id} completed with {success_rate:.1f}% success rate "
                f"({len(batch.results)}/{len(batch.meter_ids)} meters)"
            )
            
            return batch.to_dict()
            
        except Exception as e:
            batch.status = ReadingStatus.FAILED
            logger.error(f"Error executing batch {batch.batch_id}: {str(e)}")
            raise
    
    async def _read_meter_with_semaphore(
        self,
        semaphore: asyncio.Semaphore,
        meter_id: str,
        batch: ReadingBatch
    ):
        """Read meter with semaphore control."""
        async with semaphore:
            try:
                result = await self._read_single_meter(meter_id)
                batch.results[meter_id] = result
            except Exception as e:
                batch.errors[meter_id] = str(e)
                logger.warning(f"Failed to read meter {meter_id}: {str(e)}")
    
    async def _read_single_meter(self, meter_id: str) -> Dict[str, Any]:
        """
        Read data from a single meter.
        
        Args:
            meter_id: Meter identifier
            
        Returns:
            Reading result data
        """
        try:
            # Get meter information
            meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
            if not meter:
                raise ValueError(f"Meter {meter_id} not found")
            
            if meter.status != "active":
                raise ValueError(f"Meter {meter_id} is not active (status: {meter.status})")
            
            # Perform meter reading
            reading_data = await self.meter_comm.read_meter_data(meter)
            
            # Validate reading data
            validation_result = self.data_validator.validate_meter_reading(
                meter_id, reading_data
            )
            
            if not validation_result.is_valid:
                raise ValueError(f"Invalid reading data: {validation_result.errors}")
            
            # Store reading in database
            consumption_record = MeterConsumption(
                meter_id=meter_id,
                timestamp=datetime.utcnow(),
                active_energy_import=reading_data.get("active_energy_import", 0),
                active_energy_export=reading_data.get("active_energy_export", 0),
                reactive_energy_import=reading_data.get("reactive_energy_import", 0),
                reactive_energy_export=reading_data.get("reactive_energy_export", 0),
                active_power=reading_data.get("active_power"),
                reactive_power=reading_data.get("reactive_power"),
                apparent_power=reading_data.get("apparent_power"),
                power_factor=reading_data.get("power_factor"),
                frequency=reading_data.get("frequency"),
                voltage_l1=reading_data.get("voltage_l1"),
                voltage_l2=reading_data.get("voltage_l2"),
                voltage_l3=reading_data.get("voltage_l3"),
                current_l1=reading_data.get("current_l1"),
                current_l2=reading_data.get("current_l2"),
                current_l3=reading_data.get("current_l3"),
                data_quality_score=validation_result.quality_score,
                communication_quality=reading_data.get("communication_quality", 1.0)
            )
            
            self.db.add(consumption_record)
            self.db.commit()
            
            # Log successful transmission
            transmission_log = DataTransmissionLog(
                meter_id=meter_id,
                transmission_time=datetime.utcnow(),
                data_packet_size_bytes=len(json.dumps(reading_data)),
                transmission_protocol=meter.communication_protocol or "GPRS",
                signal_strength_dbm=reading_data.get("signal_strength"),
                success_flag=True,
                processing_time_ms=reading_data.get("processing_time", 0)
            )
            
            self.db.add(transmission_log)
            self.db.commit()
            
            return {
                "meter_id": meter_id,
                "timestamp": consumption_record.timestamp.isoformat(),
                "active_energy": reading_data.get("active_energy_import", 0),
                "data_quality": validation_result.quality_score,
                "communication_quality": reading_data.get("communication_quality", 1.0)
            }
            
        except Exception as e:
            # Log failed transmission
            transmission_log = DataTransmissionLog(
                meter_id=meter_id,
                transmission_time=datetime.utcnow(),
                success_flag=False,
                error_message=str(e)
            )
            
            self.db.add(transmission_log)
            self.db.commit()
            
            raise
    
    def get_reading_schedule_status(self, schedule_id: str) -> Dict[str, Any]:
        """
        Get status of a reading schedule.
        
        Args:
            schedule_id: Schedule identifier
            
        Returns:
            Schedule status information
        """
        try:
            # Get schedule from message queue or active batches
            schedule_batches = [
                batch for batch in self.active_batches.values()
                if batch.batch_id.startswith(schedule_id.replace("schedule_", "batch_"))
            ]
            
            if not schedule_batches:
                return {"error": f"Schedule {schedule_id} not found"}
            
            total_meters = sum(len(batch.meter_ids) for batch in schedule_batches)
            successful_readings = sum(len(batch.results) for batch in schedule_batches)
            failed_readings = sum(len(batch.errors) for batch in schedule_batches)
            
            # Determine overall status
            completed_batches = [b for b in schedule_batches if b.status == ReadingStatus.COMPLETED]
            failed_batches = [b for b in schedule_batches if b.status == ReadingStatus.FAILED]
            in_progress_batches = [b for b in schedule_batches if b.status == ReadingStatus.IN_PROGRESS]
            
            if len(completed_batches) == len(schedule_batches):
                overall_status = "completed"
            elif len(failed_batches) == len(schedule_batches):
                overall_status = "failed"
            elif len(in_progress_batches) > 0:
                overall_status = "in_progress"
            else:
                overall_status = "partial"
            
            return {
                "schedule_id": schedule_id,
                "status": overall_status,
                "total_batches": len(schedule_batches),
                "completed_batches": len(completed_batches),
                "failed_batches": len(failed_batches),
                "in_progress_batches": len(in_progress_batches),
                "total_meters": total_meters,
                "successful_readings": successful_readings,
                "failed_readings": failed_readings,
                "success_rate": (successful_readings / total_meters * 100) if total_meters > 0 else 0
            }
            
        except Exception as e:
            logger.error(f"Error getting schedule status: {str(e)}")
            return {"error": str(e)}
    
    def cancel_reading_schedule(self, schedule_id: str) -> bool:
        """
        Cancel a reading schedule.
        
        Args:
            schedule_id: Schedule identifier
            
        Returns:
            True if cancelled successfully
        """
        try:
            # Find and cancel active batches
            cancelled_batches = 0
            for batch_id, batch in list(self.active_batches.items()):
                if batch_id.startswith(schedule_id.replace("schedule_", "batch_")):
                    if batch.status in [ReadingStatus.PENDING, ReadingStatus.IN_PROGRESS]:
                        batch.status = ReadingStatus.FAILED
                        batch.errors["cancelled"] = "Schedule cancelled by user"
                        cancelled_batches += 1
            
            logger.info(f"Cancelled {cancelled_batches} batches for schedule {schedule_id}")
            return cancelled_batches > 0
            
        except Exception as e:
            logger.error(f"Error cancelling schedule: {str(e)}")
            return False
    
    def get_meter_reading_history(
        self,
        meter_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get reading history for a specific meter.
        
        Args:
            meter_id: Meter identifier
            start_date: Start date for history (optional)
            end_date: End date for history (optional)
            limit: Maximum number of records
            
        Returns:
            List of reading records
        """
        try:
            query = self.db.query(MeterConsumption).filter(
                MeterConsumption.meter_id == meter_id
            )
            
            if start_date:
                query = query.filter(MeterConsumption.timestamp >= start_date)
            if end_date:
                query = query.filter(MeterConsumption.timestamp <= end_date)
            
            readings = query.order_by(
                MeterConsumption.timestamp.desc()
            ).limit(limit).all()
            
            return [
                {
                    "timestamp": reading.timestamp.isoformat(),
                    "active_energy_import": reading.active_energy_import,
                    "active_power": reading.active_power,
                    "voltage_l1": reading.voltage_l1,
                    "current_l1": reading.current_l1,
                    "power_factor": reading.power_factor,
                    "data_quality_score": reading.data_quality_score,
                    "communication_quality": reading.communication_quality
                }
                for reading in readings
            ]
            
        except Exception as e:
            logger.error(f"Error getting meter reading history: {str(e)}")
            return []
    
    def get_reading_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get reading statistics for the specified period.
        
        Args:
            start_date: Start date for statistics (optional)
            end_date: End date for statistics (optional)
            
        Returns:
            Reading statistics
        """
        try:
            # Base query for transmission logs
            query = self.db.query(DataTransmissionLog)
            
            if start_date:
                query = query.filter(DataTransmissionLog.transmission_time >= start_date)
            if end_date:
                query = query.filter(DataTransmissionLog.transmission_time <= end_date)
            
            # Get transmission statistics
            total_transmissions = query.count()
            successful_transmissions = query.filter(
                DataTransmissionLog.success_flag == True
            ).count()
            
            # Get average processing time
            avg_processing_time = query.filter(
                DataTransmissionLog.processing_time_ms.isnot(None)
            ).with_entities(
                func.avg(DataTransmissionLog.processing_time_ms)
            ).scalar() or 0
            
            # Get communication quality statistics
            quality_query = self.db.query(MeterConsumption)
            if start_date:
                quality_query = quality_query.filter(MeterConsumption.timestamp >= start_date)
            if end_date:
                quality_query = quality_query.filter(MeterConsumption.timestamp <= end_date)
            
            avg_data_quality = quality_query.with_entities(
                func.avg(MeterConsumption.data_quality_score)
            ).scalar() or 0
            
            avg_comm_quality = quality_query.filter(
                MeterConsumption.communication_quality.isnot(None)
            ).with_entities(
                func.avg(MeterConsumption.communication_quality)
            ).scalar() or 0
            
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None
                },
                "transmission_statistics": {
                    "total_transmissions": total_transmissions,
                    "successful_transmissions": successful_transmissions,
                    "success_rate": (successful_transmissions / total_transmissions * 100) if total_transmissions > 0 else 0,
                    "average_processing_time_ms": round(avg_processing_time, 2)
                },
                "data_quality": {
                    "average_data_quality_score": round(avg_data_quality, 3),
                    "average_communication_quality": round(avg_comm_quality, 3)
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting reading statistics: {str(e)}")
            return {"error": str(e)}


# Celery task for scheduled readings
def create_scheduled_reading_task(
    schedule_type: str,
    zone_filter: Optional[str] = None,
    priority: int = 2
):
    """
    Celery task for creating scheduled readings.
    
    Args:
        schedule_type: Type of reading schedule
        zone_filter: Zone filter for meter selection
        priority: Task priority
    """
    try:
        db = next(get_db())
        scheduler = ReadingScheduler(db)
        
        schedule_id = scheduler.create_reading_schedule(
            ReadingScheduleType(schedule_type),
            zone_filter=zone_filter,
            priority=priority
        )
        
        logger.info(f"Created scheduled reading task: {schedule_id}")
        return schedule_id
        
    except Exception as e:
        logger.error(f"Error in scheduled reading task: {str(e)}")
        raise
    finally:
        db.close()