"""
Batch processing service for automated meter readings.
Handles large-scale meter reading operations with optimization and monitoring.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Callable
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import time
from dataclasses import dataclass
from enum import Enum
import statistics

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption, DataTransmissionLog
from ...services.data_validator import DataValidator
from .reading_scheduler import ReadingBatch, ReadingStatus
from ..meter_data.meter_communication import MeterCommunicationService


logger = logging.getLogger(__name__)


class BatchPriority(str, Enum):
    """Batch processing priority levels."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    CRITICAL = "critical"


@dataclass
class BatchMetrics:
    """Metrics for batch processing performance."""
    batch_id: str
    start_time: datetime
    end_time: Optional[datetime]
    total_meters: int
    successful_readings: int
    failed_readings: int
    average_response_time: float
    peak_concurrent_readings: int
    data_quality_score: float
    communication_quality_score: float
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.total_meters == 0:
            return 0.0
        return (self.successful_readings / self.total_meters) * 100
    
    @property
    def processing_time(self) -> float:
        """Calculate total processing time in seconds."""
        if not self.end_time:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()


class BatchProcessor:
    """
    Advanced batch processor for meter readings.
    Optimizes processing based on network conditions and meter characteristics.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.data_validator = DataValidator()
        self.meter_comm = MeterCommunicationService()
        self.max_concurrent_readings = 50
        self.batch_timeout = 3600  # 1 hour
        self.retry_attempts = 3
        self.adaptive_concurrency = True
        self.performance_metrics: Dict[str, BatchMetrics] = {}
        
    async def process_batch_optimized(
        self,
        batch: ReadingBatch,
        priority: BatchPriority = BatchPriority.MEDIUM,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None
    ) -> BatchMetrics:
        """
        Process a reading batch with optimization and monitoring.
        
        Args:
            batch: Reading batch to process
            priority: Processing priority
            progress_callback: Optional callback for progress updates
            
        Returns:
            Batch processing metrics
        """
        try:
            start_time = datetime.utcnow()
            batch.status = ReadingStatus.IN_PROGRESS
            
            logger.info(f"Starting optimized processing of batch {batch.batch_id}")
            
            # Initialize metrics
            metrics = BatchMetrics(
                batch_id=batch.batch_id,
                start_time=start_time,
                end_time=None,
                total_meters=len(batch.meter_ids),
                successful_readings=0,
                failed_readings=0,
                average_response_time=0.0,
                peak_concurrent_readings=0,
                data_quality_score=0.0,
                communication_quality_score=0.0
            )
            
            # Optimize concurrency based on priority and network conditions
            optimal_concurrency = await self._calculate_optimal_concurrency(priority)
            
            # Group meters by communication type for optimized processing
            meter_groups = await self._group_meters_by_type(batch.meter_ids)
            
            # Process each group with type-specific optimization
            response_times = []
            quality_scores = []
            comm_quality_scores = []
            current_concurrent = 0
            
            for comm_type, meter_ids in meter_groups.items():
                logger.info(f"Processing {len(meter_ids)} {comm_type} meters")
                
                # Create semaphore for this communication type
                semaphore = asyncio.Semaphore(optimal_concurrency)
                
                # Process meters in this group
                tasks = []
                for meter_id in meter_ids:
                    task = self._process_meter_with_metrics(
                        semaphore, meter_id, batch, metrics, response_times,
                        quality_scores, comm_quality_scores
                    )
                    tasks.append(task)
                
                # Execute tasks and track concurrency
                for completed_task in asyncio.as_completed(tasks):
                    current_concurrent += 1
                    metrics.peak_concurrent_readings = max(
                        metrics.peak_concurrent_readings, current_concurrent
                    )
                    
                    try:
                        await completed_task
                    except Exception as e:
                        logger.warning(f"Task failed: {str(e)}")
                    finally:
                        current_concurrent -= 1
                    
                    # Send progress update
                    if progress_callback:
                        progress = {
                            "batch_id": batch.batch_id,
                            "processed": len(batch.results) + len(batch.errors),
                            "total": len(batch.meter_ids),
                            "success_rate": metrics.success_rate,
                            "current_concurrent": current_concurrent
                        }
                        progress_callback(progress)
            
            # Calculate final metrics
            end_time = datetime.utcnow()
            metrics.end_time = end_time
            metrics.successful_readings = len(batch.results)
            metrics.failed_readings = len(batch.errors)
            
            if response_times:
                metrics.average_response_time = statistics.mean(response_times)
            if quality_scores:
                metrics.data_quality_score = statistics.mean(quality_scores)
            if comm_quality_scores:
                metrics.communication_quality_score = statistics.mean(comm_quality_scores)
            
            # Update batch status
            if metrics.failed_readings == 0:
                batch.status = ReadingStatus.COMPLETED
            elif metrics.successful_readings > 0:
                batch.status = ReadingStatus.PARTIAL
            else:
                batch.status = ReadingStatus.FAILED
            
            # Store metrics
            self.performance_metrics[batch.batch_id] = metrics
            
            logger.info(
                f"Batch {batch.batch_id} completed: {metrics.success_rate:.1f}% success rate, "
                f"{metrics.processing_time:.1f}s processing time"
            )
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error processing batch {batch.batch_id}: {str(e)}")
            batch.status = ReadingStatus.FAILED
            raise
    
    async def _calculate_optimal_concurrency(self, priority: BatchPriority) -> int:
        """Calculate optimal concurrency based on priority and system conditions."""
        try:
            base_concurrency = {
                BatchPriority.CRITICAL: 100,
                BatchPriority.HIGH: 75,
                BatchPriority.MEDIUM: 50,
                BatchPriority.LOW: 25
            }.get(priority, 50)
            
            if not self.adaptive_concurrency:
                return min(base_concurrency, self.max_concurrent_readings)
            
            # Check recent performance metrics to adjust concurrency
            recent_metrics = [
                m for m in self.performance_metrics.values()
                if m.start_time > datetime.utcnow() - timedelta(hours=1)
            ]
            
            if recent_metrics:
                avg_success_rate = statistics.mean([m.success_rate for m in recent_metrics])
                avg_response_time = statistics.mean([m.average_response_time for m in recent_metrics])
                
                # Reduce concurrency if success rate is low or response time is high
                if avg_success_rate < 80:
                    base_concurrency = int(base_concurrency * 0.7)
                elif avg_response_time > 2000:  # 2 seconds
                    base_concurrency = int(base_concurrency * 0.8)
                elif avg_success_rate > 95 and avg_response_time < 1000:
                    base_concurrency = int(base_concurrency * 1.2)
            
            return min(base_concurrency, self.max_concurrent_readings)
            
        except Exception as e:
            logger.warning(f"Error calculating optimal concurrency: {str(e)}")
            return 50
    
    async def _group_meters_by_type(self, meter_ids: List[str]) -> Dict[str, List[str]]:
        """Group meters by communication type for optimized processing."""
        try:
            meters = self.db.query(Meter).filter(
                Meter.meter_id.in_(meter_ids)
            ).all()
            
            groups = {}
            for meter in meters:
                comm_type = meter.communication_type.lower()
                if comm_type not in groups:
                    groups[comm_type] = []
                groups[comm_type].append(meter.meter_id)
            
            return groups
            
        except Exception as e:
            logger.error(f"Error grouping meters by type: {str(e)}")
            # Return all meters in single group as fallback
            return {"unknown": meter_ids}
    
    async def _process_meter_with_metrics(
        self,
        semaphore: asyncio.Semaphore,
        meter_id: str,
        batch: ReadingBatch,
        metrics: BatchMetrics,
        response_times: List[float],
        quality_scores: List[float],
        comm_quality_scores: List[float]
    ):
        """Process a single meter with metrics collection."""
        async with semaphore:
            start_time = time.time()
            
            try:
                # Get meter information
                meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
                if not meter:
                    raise ValueError(f"Meter {meter_id} not found")
                
                # Read meter data
                reading_data = await self.meter_comm.read_meter_data(meter)
                
                # Validate data
                validation_result = self.data_validator.validate_meter_reading(
                    meter_id, reading_data
                )
                
                if not validation_result.is_valid:
                    raise ValueError(f"Invalid reading data: {validation_result.errors}")
                
                # Store reading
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
                
                # Record success
                end_time = time.time()
                response_time = (end_time - start_time) * 1000  # milliseconds
                
                batch.results[meter_id] = {
                    "timestamp": consumption_record.timestamp.isoformat(),
                    "active_energy": reading_data.get("active_energy_import", 0),
                    "response_time": response_time,
                    "data_quality": validation_result.quality_score
                }
                
                # Collect metrics
                response_times.append(response_time)
                quality_scores.append(validation_result.quality_score)
                if reading_data.get("communication_quality"):
                    comm_quality_scores.append(reading_data["communication_quality"])
                
                # Log successful transmission
                transmission_log = DataTransmissionLog(
                    meter_id=meter_id,
                    transmission_time=datetime.utcnow(),
                    data_packet_size_bytes=len(json.dumps(reading_data)),
                    transmission_protocol=meter.communication_protocol or meter.communication_type,
                    signal_strength_dbm=reading_data.get("signal_strength"),
                    success_flag=True,
                    processing_time_ms=int(response_time)
                )
                
                self.db.add(transmission_log)
                self.db.commit()
                
            except Exception as e:
                # Record failure
                end_time = time.time()
                response_time = (end_time - start_time) * 1000
                
                batch.errors[meter_id] = str(e)
                
                # Log failed transmission
                transmission_log = DataTransmissionLog(
                    meter_id=meter_id,
                    transmission_time=datetime.utcnow(),
                    success_flag=False,
                    error_message=str(e),
                    processing_time_ms=int(response_time)
                )
                
                self.db.add(transmission_log)
                self.db.commit()
                
                logger.warning(f"Failed to read meter {meter_id}: {str(e)}")
    
    def get_batch_metrics(self, batch_id: str) -> Optional[BatchMetrics]:
        """Get metrics for a specific batch."""
        return self.performance_metrics.get(batch_id)
    
    def get_performance_summary(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get performance summary for batch processing.
        
        Args:
            start_date: Start date for summary (optional)
            end_date: End date for summary (optional)
            
        Returns:
            Performance summary statistics
        """
        try:
            # Filter metrics by date range
            filtered_metrics = []
            for metrics in self.performance_metrics.values():
                if start_date and metrics.start_time < start_date:
                    continue
                if end_date and metrics.start_time > end_date:
                    continue
                filtered_metrics.append(metrics)
            
            if not filtered_metrics:
                return {"message": "No metrics available for the specified period"}
            
            # Calculate summary statistics
            total_batches = len(filtered_metrics)
            total_meters = sum(m.total_meters for m in filtered_metrics)
            total_successful = sum(m.successful_readings for m in filtered_metrics)
            total_failed = sum(m.failed_readings for m in filtered_metrics)
            
            success_rates = [m.success_rate for m in filtered_metrics]
            response_times = [m.average_response_time for m in filtered_metrics if m.average_response_time > 0]
            processing_times = [m.processing_time for m in filtered_metrics if m.processing_time > 0]
            
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None
                },
                "batch_statistics": {
                    "total_batches": total_batches,
                    "total_meters_processed": total_meters,
                    "total_successful_readings": total_successful,
                    "total_failed_readings": total_failed,
                    "overall_success_rate": (total_successful / total_meters * 100) if total_meters > 0 else 0
                },
                "performance_metrics": {
                    "average_success_rate": statistics.mean(success_rates) if success_rates else 0,
                    "min_success_rate": min(success_rates) if success_rates else 0,
                    "max_success_rate": max(success_rates) if success_rates else 0,
                    "average_response_time_ms": statistics.mean(response_times) if response_times else 0,
                    "average_processing_time_s": statistics.mean(processing_times) if processing_times else 0
                },
                "quality_metrics": {
                    "average_data_quality": statistics.mean([
                        m.data_quality_score for m in filtered_metrics 
                        if m.data_quality_score > 0
                    ]) if any(m.data_quality_score > 0 for m in filtered_metrics) else 0,
                    "average_communication_quality": statistics.mean([
                        m.communication_quality_score for m in filtered_metrics 
                        if m.communication_quality_score > 0
                    ]) if any(m.communication_quality_score > 0 for m in filtered_metrics) else 0
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating performance summary: {str(e)}")
            return {"error": str(e)}
    
    async def retry_failed_readings(
        self,
        batch: ReadingBatch,
        max_retries: int = 3
    ) -> Dict[str, Any]:
        """
        Retry failed readings from a batch.
        
        Args:
            batch: Original batch with failed readings
            max_retries: Maximum number of retry attempts
            
        Returns:
            Retry results
        """
        try:
            if not batch.errors:
                return {"message": "No failed readings to retry"}
            
            failed_meter_ids = list(batch.errors.keys())
            retry_results = {"successful": {}, "still_failed": {}}
            
            logger.info(f"Retrying {len(failed_meter_ids)} failed readings from batch {batch.batch_id}")
            
            # Create retry batch
            retry_batch = ReadingBatch(
                f"{batch.batch_id}_retry",
                failed_meter_ids,
                batch.schedule_type
            )
            
            # Process retry batch with lower concurrency
            semaphore = asyncio.Semaphore(min(10, len(failed_meter_ids)))
            
            tasks = []
            for meter_id in failed_meter_ids:
                task = self._retry_single_meter(semaphore, meter_id, retry_batch, max_retries)
                tasks.append(task)
            
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # Update original batch with retry results
            for meter_id, result in retry_batch.results.items():
                if meter_id in batch.errors:
                    del batch.errors[meter_id]
                    batch.results[meter_id] = result
                    retry_results["successful"][meter_id] = result
            
            # Keep track of still failed readings
            for meter_id, error in retry_batch.errors.items():
                retry_results["still_failed"][meter_id] = error
            
            return {
                "retry_batch_id": retry_batch.batch_id,
                "original_failures": len(failed_meter_ids),
                "successful_retries": len(retry_results["successful"]),
                "still_failed": len(retry_results["still_failed"]),
                "results": retry_results
            }
            
        except Exception as e:
            logger.error(f"Error retrying failed readings: {str(e)}")
            return {"error": str(e)}
    
    async def _retry_single_meter(
        self,
        semaphore: asyncio.Semaphore,
        meter_id: str,
        retry_batch: ReadingBatch,
        max_retries: int
    ):
        """Retry reading from a single meter with exponential backoff."""
        async with semaphore:
            for attempt in range(max_retries):
                try:
                    # Exponential backoff delay
                    if attempt > 0:
                        delay = min(2 ** attempt, 30)  # Max 30 seconds
                        await asyncio.sleep(delay)
                    
                    # Get meter and attempt reading
                    meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
                    if not meter:
                        raise ValueError(f"Meter {meter_id} not found")
                    
                    reading_data = await self.meter_comm.read_meter_data(meter)
                    
                    # Validate and store
                    validation_result = self.data_validator.validate_meter_reading(
                        meter_id, reading_data
                    )
                    
                    if validation_result.is_valid:
                        # Store successful retry
                        consumption_record = MeterConsumption(
                            meter_id=meter_id,
                            timestamp=datetime.utcnow(),
                            active_energy_import=reading_data.get("active_energy_import", 0),
                            data_quality_score=validation_result.quality_score
                        )
                        
                        self.db.add(consumption_record)
                        self.db.commit()
                        
                        retry_batch.results[meter_id] = {
                            "timestamp": consumption_record.timestamp.isoformat(),
                            "attempt": attempt + 1,
                            "data_quality": validation_result.quality_score
                        }
                        
                        logger.info(f"Successfully retried meter {meter_id} on attempt {attempt + 1}")
                        return
                    
                except Exception as e:
                    if attempt == max_retries - 1:
                        retry_batch.errors[meter_id] = f"Failed after {max_retries} attempts: {str(e)}"
                        logger.warning(f"Meter {meter_id} failed all {max_retries} retry attempts")
                    else:
                        logger.debug(f"Retry attempt {attempt + 1} failed for meter {meter_id}: {str(e)}")