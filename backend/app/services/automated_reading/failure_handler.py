"""
Communication failure handling service for automated meter reading.
Implements retry mechanisms, alternative communication paths, and offline synchronization.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
import json
import random
import math

from ...db.postgres import get_db
from ...models.meter import Meter, DataTransmissionLog, MeterStatus
from ...services.message_queue import MessageQueueService
from ..meter_data.meter_communication import MeterCommunicationService, CommunicationProtocol


logger = logging.getLogger(__name__)


class FailureType(str, Enum):
    """Types of communication failures."""
    TIMEOUT = "timeout"
    CONNECTION_REFUSED = "connection_refused"
    NETWORK_UNREACHABLE = "network_unreachable"
    AUTHENTICATION_FAILED = "authentication_failed"
    PROTOCOL_ERROR = "protocol_error"
    DEVICE_OFFLINE = "device_offline"
    SIGNAL_WEAK = "signal_weak"
    DATA_CORRUPTION = "data_corruption"
    UNKNOWN = "unknown"


class RetryStrategy(str, Enum):
    """Retry strategy types."""
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    FIXED_INTERVAL = "fixed_interval"
    ADAPTIVE = "adaptive"


class CommunicationPath(str, Enum):
    """Available communication paths."""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    FALLBACK = "fallback"
    EMERGENCY = "emergency"


@dataclass
class FailureRecord:
    """Record of a communication failure."""
    meter_id: str
    timestamp: datetime
    failure_type: FailureType
    error_message: str
    communication_path: CommunicationPath
    retry_count: int = 0
    last_retry: Optional[datetime] = None
    resolved: bool = False
    resolution_timestamp: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert failure record to dictionary."""
        return {
            "meter_id": self.meter_id,
            "timestamp": self.timestamp.isoformat(),
            "failure_type": self.failure_type,
            "error_message": self.error_message,
            "communication_path": self.communication_path,
            "retry_count": self.retry_count,
            "last_retry": self.last_retry.isoformat() if self.last_retry else None,
            "resolved": self.resolved,
            "resolution_timestamp": self.resolution_timestamp.isoformat() if self.resolution_timestamp else None
        }


@dataclass
class RetryConfig:
    """Configuration for retry mechanisms."""
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    max_retries: int = 5
    initial_delay: float = 1.0  # seconds
    max_delay: float = 300.0    # 5 minutes
    backoff_multiplier: float = 2.0
    jitter: bool = True
    timeout_multiplier: float = 1.5


@dataclass
class OfflineData:
    """Data stored during offline periods."""
    meter_id: str
    data: Dict[str, Any]
    timestamp: datetime
    attempts: int = 0
    last_attempt: Optional[datetime] = None
    priority: int = 1  # 1=high, 2=medium, 3=low
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert offline data to dictionary."""
        return {
            "meter_id": self.meter_id,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "attempts": self.attempts,
            "last_attempt": self.last_attempt.isoformat() if self.last_attempt else None,
            "priority": self.priority
        }


class CommunicationFailureHandler:
    """
    Advanced communication failure handler with multiple recovery strategies.
    Implements exponential backoff, alternative paths, and offline synchronization.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.meter_comm = MeterCommunicationService()
        self.message_queue = MessageQueueService()
        
        # Failure tracking
        self.active_failures: Dict[str, FailureRecord] = {}
        self.offline_data: Dict[str, List[OfflineData]] = {}
        
        # Configuration
        self.retry_config = RetryConfig()
        self.max_offline_storage_hours = 72
        self.max_offline_records_per_meter = 1000
        self.health_check_interval = 300  # 5 minutes
        
        # Communication path priorities
        self.communication_paths = {
            CommunicationPath.PRIMARY: ["gprs", "lte"],
            CommunicationPath.SECONDARY: ["lorawan", "wifi"],
            CommunicationPath.FALLBACK: ["http", "mqtt"],
            CommunicationPath.EMERGENCY: ["sms", "satellite"]
        }
        
        # Start background tasks
        asyncio.create_task(self._health_check_loop())
        asyncio.create_task(self._offline_sync_loop())
    
    async def handle_communication_failure(
        self,
        meter_id: str,
        error: Exception,
        communication_path: CommunicationPath = CommunicationPath.PRIMARY
    ) -> bool:
        """
        Handle a communication failure with automatic retry and path switching.
        
        Args:
            meter_id: Meter identifier
            error: Exception that occurred
            communication_path: Current communication path
            
        Returns:
            True if failure was handled successfully
        """
        try:
            # Classify the failure
            failure_type = self._classify_failure(error)
            
            # Create or update failure record
            failure_key = f"{meter_id}_{communication_path}"
            if failure_key in self.active_failures:
                failure_record = self.active_failures[failure_key]
                failure_record.retry_count += 1
                failure_record.last_retry = datetime.utcnow()
            else:
                failure_record = FailureRecord(
                    meter_id=meter_id,
                    timestamp=datetime.utcnow(),
                    failure_type=failure_type,
                    error_message=str(error),
                    communication_path=communication_path
                )
                self.active_failures[failure_key] = failure_record
            
            logger.warning(
                f"Communication failure for meter {meter_id} on {communication_path}: "
                f"{failure_type} (attempt {failure_record.retry_count})"
            )
            
            # Log failure to database
            await self._log_failure(failure_record)
            
            # Determine recovery strategy
            if failure_record.retry_count <= self.retry_config.max_retries:
                # Try retry with backoff
                success = await self._retry_with_backoff(failure_record)
                if success:
                    return True
            
            # Try alternative communication path
            if communication_path != CommunicationPath.EMERGENCY:
                success = await self._try_alternative_path(meter_id, communication_path)
                if success:
                    return True
            
            # Store data for offline synchronization
            await self._store_for_offline_sync(meter_id, failure_record)
            
            return False
            
        except Exception as e:
            logger.error(f"Error handling communication failure: {str(e)}")
            return False
    
    def _classify_failure(self, error: Exception) -> FailureType:
        """Classify the type of communication failure."""
        error_str = str(error).lower()
        
        if "timeout" in error_str:
            return FailureType.TIMEOUT
        elif "connection refused" in error_str or "refused" in error_str:
            return FailureType.CONNECTION_REFUSED
        elif "network unreachable" in error_str or "unreachable" in error_str:
            return FailureType.NETWORK_UNREACHABLE
        elif "authentication" in error_str or "unauthorized" in error_str:
            return FailureType.AUTHENTICATION_FAILED
        elif "protocol" in error_str or "invalid response" in error_str:
            return FailureType.PROTOCOL_ERROR
        elif "offline" in error_str or "device not found" in error_str:
            return FailureType.DEVICE_OFFLINE
        elif "signal" in error_str or "weak" in error_str:
            return FailureType.SIGNAL_WEAK
        elif "corruption" in error_str or "checksum" in error_str:
            return FailureType.DATA_CORRUPTION
        else:
            return FailureType.UNKNOWN
    
    async def _retry_with_backoff(self, failure_record: FailureRecord) -> bool:
        """Retry communication with exponential backoff."""
        try:
            # Calculate delay based on retry strategy
            delay = self._calculate_retry_delay(failure_record.retry_count)
            
            logger.info(
                f"Retrying meter {failure_record.meter_id} in {delay:.1f} seconds "
                f"(attempt {failure_record.retry_count + 1})"
            )
            
            # Wait for calculated delay
            await asyncio.sleep(delay)
            
            # Get meter information
            meter = self.db.query(Meter).filter(Meter.meter_id == failure_record.meter_id).first()
            if not meter:
                logger.error(f"Meter {failure_record.meter_id} not found")
                return False
            
            # Attempt communication
            reading_data = await self.meter_comm.read_meter_data(meter)
            
            # Success - mark failure as resolved
            failure_record.resolved = True
            failure_record.resolution_timestamp = datetime.utcnow()
            
            logger.info(f"Successfully recovered communication with meter {failure_record.meter_id}")
            
            # Log successful recovery
            transmission_log = DataTransmissionLog(
                meter_id=failure_record.meter_id,
                transmission_time=datetime.utcnow(),
                success_flag=True,
                processing_time_ms=int(delay * 1000),
                error_message=f"Recovered after {failure_record.retry_count} retries"
            )
            
            self.db.add(transmission_log)
            self.db.commit()
            
            return True
            
        except Exception as e:
            logger.debug(f"Retry failed for meter {failure_record.meter_id}: {str(e)}")
            return False
    
    def _calculate_retry_delay(self, retry_count: int) -> float:
        """Calculate delay for retry based on configured strategy."""
        if self.retry_config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.retry_config.initial_delay * (
                self.retry_config.backoff_multiplier ** retry_count
            )
        elif self.retry_config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = self.retry_config.initial_delay * retry_count
        elif self.retry_config.strategy == RetryStrategy.FIXED_INTERVAL:
            delay = self.retry_config.initial_delay
        else:  # ADAPTIVE
            # Adaptive strategy based on failure type and recent success rate
            base_delay = self.retry_config.initial_delay * (1.5 ** retry_count)
            delay = base_delay
        
        # Apply jitter to avoid thundering herd
        if self.retry_config.jitter:
            jitter_factor = random.uniform(0.8, 1.2)
            delay *= jitter_factor
        
        # Ensure delay is within bounds
        delay = max(self.retry_config.initial_delay, min(delay, self.retry_config.max_delay))
        
        return delay
    
    async def _try_alternative_path(
        self,
        meter_id: str,
        failed_path: CommunicationPath
    ) -> bool:
        """Try alternative communication paths."""
        try:
            # Get meter information
            meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
            if not meter:
                return False
            
            # Determine next communication path to try
            path_order = [
                CommunicationPath.PRIMARY,
                CommunicationPath.SECONDARY,
                CommunicationPath.FALLBACK,
                CommunicationPath.EMERGENCY
            ]
            
            current_index = path_order.index(failed_path)
            
            # Try each subsequent path
            for i in range(current_index + 1, len(path_order)):
                next_path = path_order[i]
                
                logger.info(f"Trying alternative path {next_path} for meter {meter_id}")
                
                # Check if meter supports this communication type
                supported_types = self.communication_paths.get(next_path, [])
                if not any(comm_type in meter.communication_type.lower() for comm_type in supported_types):
                    continue
                
                try:
                    # Temporarily switch communication type
                    original_comm_type = meter.communication_type
                    
                    for comm_type in supported_types:
                        if comm_type in meter.communication_type.lower():
                            continue
                        
                        # Try this communication type
                        meter.communication_type = comm_type.upper()
                        
                        try:
                            reading_data = await self.meter_comm.read_meter_data(meter)
                            
                            # Success with alternative path
                            logger.info(f"Successfully switched meter {meter_id} to {comm_type}")
                            
                            # Update meter configuration
                            self.db.commit()
                            
                            return True
                            
                        except Exception as e:
                            logger.debug(f"Alternative path {comm_type} failed: {str(e)}")
                            continue
                    
                    # Restore original communication type
                    meter.communication_type = original_comm_type
                    
                except Exception as e:
                    logger.warning(f"Error trying alternative path {next_path}: {str(e)}")
                    continue
            
            return False
            
        except Exception as e:
            logger.error(f"Error trying alternative communication paths: {str(e)}")
            return False
    
    async def _store_for_offline_sync(self, meter_id: str, failure_record: FailureRecord):
        """Store meter data for offline synchronization."""
        try:
            # Create offline data record
            offline_data = OfflineData(
                meter_id=meter_id,
                data={
                    "failure_type": failure_record.failure_type,
                    "error_message": failure_record.error_message,
                    "retry_count": failure_record.retry_count,
                    "communication_path": failure_record.communication_path
                },
                timestamp=datetime.utcnow(),
                priority=self._calculate_priority(failure_record.failure_type)
            )
            
            # Add to offline storage
            if meter_id not in self.offline_data:
                self.offline_data[meter_id] = []
            
            self.offline_data[meter_id].append(offline_data)
            
            # Limit offline storage per meter
            if len(self.offline_data[meter_id]) > self.max_offline_records_per_meter:
                # Remove oldest records
                self.offline_data[meter_id] = sorted(
                    self.offline_data[meter_id],
                    key=lambda x: (x.priority, x.timestamp)
                )[:self.max_offline_records_per_meter]
            
            # Store in message queue for persistence
            queue_message = {
                "type": "offline_data",
                "meter_id": meter_id,
                "data": offline_data.to_dict(),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            self.message_queue.publish_message(
                queue_name="offline_sync",
                message=queue_message,
                priority=offline_data.priority
            )
            
            logger.debug(f"Stored offline data for meter {meter_id}")
            
        except Exception as e:
            logger.error(f"Error storing offline data: {str(e)}")
    
    def _calculate_priority(self, failure_type: FailureType) -> int:
        """Calculate priority for offline data based on failure type."""
        priority_map = {
            FailureType.CRITICAL: 1,
            FailureType.DEVICE_OFFLINE: 1,
            FailureType.NETWORK_UNREACHABLE: 2,
            FailureType.TIMEOUT: 2,
            FailureType.CONNECTION_REFUSED: 2,
            FailureType.SIGNAL_WEAK: 3,
            FailureType.PROTOCOL_ERROR: 3,
            FailureType.DATA_CORRUPTION: 3,
            FailureType.AUTHENTICATION_FAILED: 3,
            FailureType.UNKNOWN: 3
        }
        
        return priority_map.get(failure_type, 3)
    
    async def _log_failure(self, failure_record: FailureRecord):
        """Log failure to database."""
        try:
            transmission_log = DataTransmissionLog(
                meter_id=failure_record.meter_id,
                transmission_time=failure_record.timestamp,
                success_flag=False,
                error_message=failure_record.error_message,
                processing_time_ms=0
            )
            
            self.db.add(transmission_log)
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Error logging failure: {str(e)}")
    
    async def _health_check_loop(self):
        """Background loop for health checking failed meters."""
        while True:
            try:
                await asyncio.sleep(self.health_check_interval)
                
                # Check meters with active failures
                for failure_key, failure_record in list(self.active_failures.items()):
                    if failure_record.resolved:
                        continue
                    
                    # Skip if recently retried
                    if (failure_record.last_retry and 
                        datetime.utcnow() - failure_record.last_retry < timedelta(minutes=5)):
                        continue
                    
                    # Perform health check
                    try:
                        meter = self.db.query(Meter).filter(
                            Meter.meter_id == failure_record.meter_id
                        ).first()
                        
                        if meter:
                            test_result = await self.meter_comm.test_meter_communication(meter)
                            
                            if test_result.get("test_result") == "success":
                                # Mark as resolved
                                failure_record.resolved = True
                                failure_record.resolution_timestamp = datetime.utcnow()
                                
                                logger.info(f"Health check resolved failure for meter {failure_record.meter_id}")
                    
                    except Exception as e:
                        logger.debug(f"Health check failed for meter {failure_record.meter_id}: {str(e)}")
                
                # Clean up resolved failures older than 1 hour
                cutoff_time = datetime.utcnow() - timedelta(hours=1)
                self.active_failures = {
                    k: v for k, v in self.active_failures.items()
                    if not (v.resolved and v.resolution_timestamp and v.resolution_timestamp < cutoff_time)
                }
                
            except Exception as e:
                logger.error(f"Error in health check loop: {str(e)}")
    
    async def _offline_sync_loop(self):
        """Background loop for synchronizing offline data."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                
                # Process offline data for each meter
                for meter_id, data_list in list(self.offline_data.items()):
                    if not data_list:
                        continue
                    
                    # Try to sync oldest high-priority data first
                    data_list.sort(key=lambda x: (x.priority, x.timestamp))
                    
                    for offline_data in data_list[:5]:  # Process up to 5 records per cycle
                        try:
                            # Check if meter is now reachable
                            meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
                            if not meter:
                                continue
                            
                            # Test communication
                            test_result = await self.meter_comm.test_meter_communication(meter)
                            
                            if test_result.get("test_result") == "success":
                                # Meter is reachable, try to get current data
                                reading_data = await self.meter_comm.read_meter_data(meter)
                                
                                # Successfully synced
                                data_list.remove(offline_data)
                                
                                logger.info(f"Successfully synced offline data for meter {meter_id}")
                                
                                # Update offline data attempts
                                offline_data.attempts += 1
                                offline_data.last_attempt = datetime.utcnow()
                                
                                break  # Move to next meter
                            
                        except Exception as e:
                            offline_data.attempts += 1
                            offline_data.last_attempt = datetime.utcnow()
                            
                            # Remove data that's too old or has too many attempts
                            if (offline_data.attempts > 10 or 
                                datetime.utcnow() - offline_data.timestamp > timedelta(hours=self.max_offline_storage_hours)):
                                data_list.remove(offline_data)
                                logger.debug(f"Removed stale offline data for meter {meter_id}")
                
                # Clean up empty meter entries
                self.offline_data = {k: v for k, v in self.offline_data.items() if v}
                
            except Exception as e:
                logger.error(f"Error in offline sync loop: {str(e)}")
    
    def get_failure_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get failure statistics for the specified period.
        
        Args:
            start_date: Start date for statistics (optional)
            end_date: End date for statistics (optional)
            
        Returns:
            Failure statistics
        """
        try:
            # Query transmission logs for failure statistics
            query = self.db.query(DataTransmissionLog).filter(
                DataTransmissionLog.success_flag == False
            )
            
            if start_date:
                query = query.filter(DataTransmissionLog.transmission_time >= start_date)
            if end_date:
                query = query.filter(DataTransmissionLog.transmission_time <= end_date)
            
            failures = query.all()
            
            # Analyze failure patterns
            failure_by_type = {}
            failure_by_meter = {}
            
            for failure in failures:
                # Classify failure type from error message
                failure_type = self._classify_failure(Exception(failure.error_message or "unknown"))
                
                failure_by_type[failure_type] = failure_by_type.get(failure_type, 0) + 1
                failure_by_meter[failure.meter_id] = failure_by_meter.get(failure.meter_id, 0) + 1
            
            # Calculate statistics
            total_failures = len(failures)
            unique_meters_affected = len(failure_by_meter)
            
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None
                },
                "failure_statistics": {
                    "total_failures": total_failures,
                    "unique_meters_affected": unique_meters_affected,
                    "active_failures": len([f for f in self.active_failures.values() if not f.resolved]),
                    "resolved_failures": len([f for f in self.active_failures.values() if f.resolved])
                },
                "failure_by_type": failure_by_type,
                "top_failing_meters": dict(sorted(failure_by_meter.items(), key=lambda x: x[1], reverse=True)[:10]),
                "offline_data": {
                    "meters_with_offline_data": len(self.offline_data),
                    "total_offline_records": sum(len(data_list) for data_list in self.offline_data.values())
                }
            }
            
        except Exception as e:
            logger.error(f"Error generating failure statistics: {str(e)}")
            return {"error": str(e)}
    
    async def force_retry_meter(self, meter_id: str) -> Dict[str, Any]:
        """
        Force retry communication with a specific meter.
        
        Args:
            meter_id: Meter identifier
            
        Returns:
            Retry result
        """
        try:
            # Find active failure for this meter
            failure_record = None
            for failure_key, record in self.active_failures.items():
                if record.meter_id == meter_id and not record.resolved:
                    failure_record = record
                    break
            
            if not failure_record:
                # Create a new failure record for forced retry
                failure_record = FailureRecord(
                    meter_id=meter_id,
                    timestamp=datetime.utcnow(),
                    failure_type=FailureType.UNKNOWN,
                    error_message="Forced retry",
                    communication_path=CommunicationPath.PRIMARY
                )
            
            # Attempt retry
            success = await self._retry_with_backoff(failure_record)
            
            if success:
                return {
                    "meter_id": meter_id,
                    "result": "success",
                    "message": "Communication restored",
                    "timestamp": datetime.utcnow().isoformat()
                }
            else:
                return {
                    "meter_id": meter_id,
                    "result": "failed",
                    "message": "Retry attempt failed",
                    "retry_count": failure_record.retry_count,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error forcing retry for meter {meter_id}: {str(e)}")
            return {
                "meter_id": meter_id,
                "result": "error",
                "message": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }