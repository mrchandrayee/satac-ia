"""
Offline data synchronization service for automated meter reading.
Handles data synchronization when connectivity is restored.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
import json
import hashlib
from concurrent.futures import ThreadPoolExecutor

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption, DataTransmissionLog
from ...services.data_validator import DataValidator
from ...services.message_queue import MessageQueueService
from ..meter_data.meter_communication import MeterCommunicationService


logger = logging.getLogger(__name__)


class SyncStatus(str, Enum):
    """Synchronization status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class SyncPriority(str, Enum):
    """Synchronization priority levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class OfflineMeterData:
    """Represents offline meter data to be synchronized."""
    meter_id: str
    data_hash: str
    timestamp: datetime
    reading_data: Dict[str, Any]
    priority: SyncPriority
    attempts: int = 0
    last_attempt: Optional[datetime] = None
    sync_status: SyncStatus = SyncStatus.PENDING
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "meter_id": self.meter_id,
            "data_hash": self.data_hash,
            "timestamp": self.timestamp.isoformat(),
            "reading_data": self.reading_data,
            "priority": self.priority,
            "attempts": self.attempts,
            "last_attempt": self.last_attempt.isoformat() if self.last_attempt else None,
            "sync_status": self.sync_status,
            "error_message": self.error_message
        }


@dataclass
class SyncSession:
    """Represents a synchronization session."""
    session_id: str
    meter_ids: Set[str]
    start_time: datetime
    end_time: Optional[datetime] = None
    total_records: int = 0
    synced_records: int = 0
    failed_records: int = 0
    status: SyncStatus = SyncStatus.PENDING
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage."""
        if self.total_records == 0:
            return 0.0
        return (self.synced_records / self.total_records) * 100
    
    @property
    def duration(self) -> float:
        """Calculate session duration in seconds."""
        if not self.end_time:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()


class OfflineSynchronizer:
    """
    Advanced offline data synchronization service.
    Handles intelligent synchronization when connectivity is restored.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.data_validator = DataValidator()
        self.meter_comm = MeterCommunicationService()
        self.message_queue = MessageQueueService()
        
        # Offline data storage
        self.offline_data: Dict[str, List[OfflineMeterData]] = {}
        self.sync_sessions: Dict[str, SyncSession] = {}
        
        # Configuration
        self.max_offline_days = 7
        self.max_sync_concurrency = 20
        self.sync_batch_size = 100
        self.max_retry_attempts = 5
        self.sync_interval = 300  # 5 minutes
        
        # Start background synchronization
        asyncio.create_task(self._sync_loop())
    
    async def store_offline_data(
        self,
        meter_id: str,
        reading_data: Dict[str, Any],
        timestamp: Optional[datetime] = None,
        priority: SyncPriority = SyncPriority.MEDIUM
    ) -> str:
        """
        Store meter data for offline synchronization.
        
        Args:
            meter_id: Meter identifier
            reading_data: Meter reading data
            timestamp: Data timestamp (optional)
            priority: Synchronization priority
            
        Returns:
            Data hash for tracking
        """
        try:
            if not timestamp:
                timestamp = datetime.utcnow()
            
            # Generate data hash for deduplication
            data_str = json.dumps(reading_data, sort_keys=True)
            data_hash = hashlib.md5(f"{meter_id}_{timestamp.isoformat()}_{data_str}".encode()).hexdigest()
            
            # Create offline data record
            offline_data = OfflineMeterData(
                meter_id=meter_id,
                data_hash=data_hash,
                timestamp=timestamp,
                reading_data=reading_data,
                priority=priority
            )
            
            # Store in memory
            if meter_id not in self.offline_data:
                self.offline_data[meter_id] = []
            
            # Check for duplicates
            existing_hashes = {data.data_hash for data in self.offline_data[meter_id]}
            if data_hash not in existing_hashes:
                self.offline_data[meter_id].append(offline_data)
                
                # Limit storage per meter
                self._cleanup_old_data(meter_id)
                
                logger.debug(f"Stored offline data for meter {meter_id}: {data_hash}")
            
            # Persist to message queue
            queue_message = {
                "type": "offline_data",
                "data": offline_data.to_dict()
            }
            
            self.message_queue.publish_message(
                queue_name="offline_sync_storage",
                message=queue_message,
                priority=self._priority_to_int(priority)
            )
            
            return data_hash
            
        except Exception as e:
            logger.error(f"Error storing offline data: {str(e)}")
            raise
    
    async def start_sync_session(
        self,
        meter_ids: Optional[List[str]] = None,
        priority_filter: Optional[SyncPriority] = None
    ) -> str:
        """
        Start a synchronization session.
        
        Args:
            meter_ids: Specific meters to sync (optional)
            priority_filter: Only sync data with this priority or higher (optional)
            
        Returns:
            Session ID
        """
        try:
            # Generate session ID
            session_id = f"sync_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Determine meters to sync
            if meter_ids:
                target_meters = set(meter_ids)
            else:
                target_meters = set(self.offline_data.keys())
            
            # Filter by priority if specified
            if priority_filter:
                priority_threshold = self._priority_to_int(priority_filter)
                filtered_meters = set()
                
                for meter_id in target_meters:
                    if meter_id in self.offline_data:
                        for data in self.offline_data[meter_id]:
                            if self._priority_to_int(data.priority) <= priority_threshold:
                                filtered_meters.add(meter_id)
                                break
                
                target_meters = filtered_meters
            
            # Count total records to sync
            total_records = sum(
                len([d for d in self.offline_data.get(meter_id, []) 
                     if d.sync_status == SyncStatus.PENDING])
                for meter_id in target_meters
            )
            
            # Create sync session
            session = SyncSession(
                session_id=session_id,
                meter_ids=target_meters,
                start_time=datetime.utcnow(),
                total_records=total_records,
                status=SyncStatus.IN_PROGRESS
            )
            
            self.sync_sessions[session_id] = session
            
            logger.info(
                f"Started sync session {session_id} for {len(target_meters)} meters "
                f"with {total_records} records"
            )
            
            # Start synchronization in background
            asyncio.create_task(self._execute_sync_session(session))
            
            return session_id
            
        except Exception as e:
            logger.error(f"Error starting sync session: {str(e)}")
            raise
    
    async def _execute_sync_session(self, session: SyncSession):
        """Execute a synchronization session."""
        try:
            logger.info(f"Executing sync session {session.session_id}")
            
            # Create semaphore for concurrency control
            semaphore = asyncio.Semaphore(self.max_sync_concurrency)
            
            # Process meters in batches
            meter_list = list(session.meter_ids)
            
            for i in range(0, len(meter_list), self.sync_batch_size):
                batch_meters = meter_list[i:i + self.sync_batch_size]
                
                # Create tasks for this batch
                tasks = []
                for meter_id in batch_meters:
                    if meter_id in self.offline_data:
                        task = self._sync_meter_data(semaphore, meter_id, session)
                        tasks.append(task)
                
                # Execute batch
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                
                logger.debug(f"Completed batch {i//self.sync_batch_size + 1} of sync session {session.session_id}")
            
            # Finalize session
            session.end_time = datetime.utcnow()
            
            if session.failed_records == 0:
                session.status = SyncStatus.COMPLETED
            elif session.synced_records > 0:
                session.status = SyncStatus.PARTIAL
            else:
                session.status = SyncStatus.FAILED
            
            logger.info(
                f"Sync session {session.session_id} completed: "
                f"{session.success_rate:.1f}% success rate, "
                f"{session.duration:.1f}s duration"
            )
            
        except Exception as e:
            session.status = SyncStatus.FAILED
            session.end_time = datetime.utcnow()
            logger.error(f"Error executing sync session {session.session_id}: {str(e)}")
    
    async def _sync_meter_data(
        self,
        semaphore: asyncio.Semaphore,
        meter_id: str,
        session: SyncSession
    ):
        """Synchronize offline data for a specific meter."""
        async with semaphore:
            try:
                if meter_id not in self.offline_data:
                    return
                
                # Get pending data for this meter
                pending_data = [
                    data for data in self.offline_data[meter_id]
                    if data.sync_status == SyncStatus.PENDING
                ]
                
                if not pending_data:
                    return
                
                # Sort by priority and timestamp
                pending_data.sort(key=lambda x: (self._priority_to_int(x.priority), x.timestamp))
                
                # Get meter information
                meter = self.db.query(Meter).filter(Meter.meter_id == meter_id).first()
                if not meter:
                    logger.warning(f"Meter {meter_id} not found in database")
                    return
                
                # Test connectivity first
                try:
                    test_result = await self.meter_comm.test_meter_communication(meter)
                    if test_result.get("test_result") != "success":
                        logger.debug(f"Meter {meter_id} still not reachable")
                        return
                except Exception as e:
                    logger.debug(f"Connectivity test failed for meter {meter_id}: {str(e)}")
                    return
                
                # Sync each data record
                for data in pending_data:
                    try:
                        data.sync_status = SyncStatus.IN_PROGRESS
                        data.attempts += 1
                        data.last_attempt = datetime.utcnow()
                        
                        # Validate data before syncing
                        validation_result = self.data_validator.validate_meter_reading(
                            meter_id, data.reading_data
                        )
                        
                        if not validation_result.is_valid:
                            data.sync_status = SyncStatus.FAILED
                            data.error_message = f"Validation failed: {validation_result.errors}"
                            session.failed_records += 1
                            continue
                        
                        # Check if data already exists (avoid duplicates)
                        existing_record = self.db.query(MeterConsumption).filter(
                            and_(
                                MeterConsumption.meter_id == meter_id,
                                MeterConsumption.timestamp == data.timestamp
                            )
                        ).first()
                        
                        if existing_record:
                            data.sync_status = SyncStatus.COMPLETED
                            session.synced_records += 1
                            logger.debug(f"Data already exists for meter {meter_id} at {data.timestamp}")
                            continue
                        
                        # Create consumption record
                        consumption_record = MeterConsumption(
                            meter_id=meter_id,
                            timestamp=data.timestamp,
                            active_energy_import=data.reading_data.get("active_energy_import", 0),
                            active_energy_export=data.reading_data.get("active_energy_export", 0),
                            reactive_energy_import=data.reading_data.get("reactive_energy_import", 0),
                            reactive_energy_export=data.reading_data.get("reactive_energy_export", 0),
                            active_power=data.reading_data.get("active_power"),
                            reactive_power=data.reading_data.get("reactive_power"),
                            apparent_power=data.reading_data.get("apparent_power"),
                            power_factor=data.reading_data.get("power_factor"),
                            frequency=data.reading_data.get("frequency"),
                            voltage_l1=data.reading_data.get("voltage_l1"),
                            voltage_l2=data.reading_data.get("voltage_l2"),
                            voltage_l3=data.reading_data.get("voltage_l3"),
                            current_l1=data.reading_data.get("current_l1"),
                            current_l2=data.reading_data.get("current_l2"),
                            current_l3=data.reading_data.get("current_l3"),
                            data_quality_score=validation_result.quality_score,
                            communication_quality=data.reading_data.get("communication_quality", 1.0),
                            is_estimated=True  # Mark as estimated since it's offline data
                        )
                        
                        self.db.add(consumption_record)
                        self.db.commit()
                        
                        # Log successful sync
                        transmission_log = DataTransmissionLog(
                            meter_id=meter_id,
                            transmission_time=datetime.utcnow(),
                            success_flag=True,
                            processing_time_ms=0,
                            error_message=f"Offline sync - original timestamp: {data.timestamp}"
                        )
                        
                        self.db.add(transmission_log)
                        self.db.commit()
                        
                        # Mark as completed
                        data.sync_status = SyncStatus.COMPLETED
                        session.synced_records += 1
                        
                        logger.debug(f"Successfully synced offline data for meter {meter_id}")
                        
                    except Exception as e:
                        data.sync_status = SyncStatus.FAILED
                        data.error_message = str(e)
                        session.failed_records += 1
                        
                        logger.warning(f"Failed to sync data for meter {meter_id}: {str(e)}")
                        
                        # Stop trying if too many attempts
                        if data.attempts >= self.max_retry_attempts:
                            logger.warning(f"Giving up on data {data.data_hash} after {data.attempts} attempts")
                
            except Exception as e:
                logger.error(f"Error syncing meter {meter_id}: {str(e)}")
    
    async def _sync_loop(self):
        """Background loop for automatic synchronization."""
        while True:
            try:
                await asyncio.sleep(self.sync_interval)
                
                # Check if there's offline data to sync
                total_pending = sum(
                    len([d for d in data_list if d.sync_status == SyncStatus.PENDING])
                    for data_list in self.offline_data.values()
                )
                
                if total_pending > 0:
                    logger.info(f"Starting automatic sync for {total_pending} pending records")
                    
                    # Start sync session for high priority data
                    await self.start_sync_session(priority_filter=SyncPriority.HIGH)
                
                # Clean up old completed data
                self._cleanup_completed_data()
                
            except Exception as e:
                logger.error(f"Error in sync loop: {str(e)}")
    
    def _cleanup_old_data(self, meter_id: str):
        """Clean up old offline data for a meter."""
        if meter_id not in self.offline_data:
            return
        
        # Remove data older than max_offline_days
        cutoff_date = datetime.utcnow() - timedelta(days=self.max_offline_days)
        
        self.offline_data[meter_id] = [
            data for data in self.offline_data[meter_id]
            if data.timestamp > cutoff_date
        ]
        
        # Limit number of records per meter (keep most recent)
        max_records = 1000
        if len(self.offline_data[meter_id]) > max_records:
            self.offline_data[meter_id] = sorted(
                self.offline_data[meter_id],
                key=lambda x: x.timestamp,
                reverse=True
            )[:max_records]
    
    def _cleanup_completed_data(self):
        """Clean up completed synchronization data."""
        cutoff_time = datetime.utcnow() - timedelta(hours=24)
        
        for meter_id in list(self.offline_data.keys()):
            # Remove completed data older than 24 hours
            self.offline_data[meter_id] = [
                data for data in self.offline_data[meter_id]
                if not (data.sync_status == SyncStatus.COMPLETED and 
                       data.last_attempt and data.last_attempt < cutoff_time)
            ]
            
            # Remove empty meter entries
            if not self.offline_data[meter_id]:
                del self.offline_data[meter_id]
        
        # Clean up old sync sessions
        self.sync_sessions = {
            k: v for k, v in self.sync_sessions.items()
            if not (v.end_time and v.end_time < cutoff_time)
        }
    
    def _priority_to_int(self, priority: SyncPriority) -> int:
        """Convert priority to integer for comparison."""
        priority_map = {
            SyncPriority.CRITICAL: 1,
            SyncPriority.HIGH: 2,
            SyncPriority.MEDIUM: 3,
            SyncPriority.LOW: 4
        }
        return priority_map.get(priority, 3)
    
    def get_sync_status(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get synchronization status.
        
        Args:
            session_id: Specific session ID (optional)
            
        Returns:
            Synchronization status information
        """
        try:
            if session_id:
                # Get specific session status
                if session_id not in self.sync_sessions:
                    return {"error": f"Session {session_id} not found"}
                
                session = self.sync_sessions[session_id]
                return {
                    "session_id": session_id,
                    "status": session.status,
                    "start_time": session.start_time.isoformat(),
                    "end_time": session.end_time.isoformat() if session.end_time else None,
                    "total_records": session.total_records,
                    "synced_records": session.synced_records,
                    "failed_records": session.failed_records,
                    "success_rate": session.success_rate,
                    "duration": session.duration,
                    "meter_count": len(session.meter_ids)
                }
            else:
                # Get overall sync status
                total_pending = sum(
                    len([d for d in data_list if d.sync_status == SyncStatus.PENDING])
                    for data_list in self.offline_data.values()
                )
                
                total_completed = sum(
                    len([d for d in data_list if d.sync_status == SyncStatus.COMPLETED])
                    for data_list in self.offline_data.values()
                )
                
                total_failed = sum(
                    len([d for d in data_list if d.sync_status == SyncStatus.FAILED])
                    for data_list in self.offline_data.values()
                )
                
                active_sessions = len([s for s in self.sync_sessions.values() 
                                     if s.status == SyncStatus.IN_PROGRESS])
                
                return {
                    "overall_status": {
                        "meters_with_offline_data": len(self.offline_data),
                        "total_pending_records": total_pending,
                        "total_completed_records": total_completed,
                        "total_failed_records": total_failed,
                        "active_sync_sessions": active_sessions
                    },
                    "recent_sessions": [
                        {
                            "session_id": sid,
                            "status": session.status,
                            "success_rate": session.success_rate,
                            "duration": session.duration
                        }
                        for sid, session in list(self.sync_sessions.items())[-5:]
                    ]
                }
                
        except Exception as e:
            logger.error(f"Error getting sync status: {str(e)}")
            return {"error": str(e)}
    
    async def cancel_sync_session(self, session_id: str) -> bool:
        """
        Cancel a synchronization session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if cancelled successfully
        """
        try:
            if session_id not in self.sync_sessions:
                return False
            
            session = self.sync_sessions[session_id]
            
            if session.status == SyncStatus.IN_PROGRESS:
                session.status = SyncStatus.FAILED
                session.end_time = datetime.utcnow()
                
                logger.info(f"Cancelled sync session {session_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error cancelling sync session: {str(e)}")
            return False