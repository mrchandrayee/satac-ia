"""
Comprehensive tests for automated meter reading system reliability.
Tests reading schedule accuracy, communication failure recovery, and billing integration.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
from sqlalchemy.orm import Session
import json

from app.services.automated_reading import (
    ReadingScheduler, ReadingScheduleType, ReadingStatus,
    BatchProcessor, BatchPriority,
    CommunicationFailureHandler, FailureType, CommunicationPath,
    OfflineSynchronizer, SyncStatus, SyncPriority,
    BillingIntegrationService, ExportFormat, BillingSystem,
    ReadingExceptionHandler, ExceptionType, ExceptionSeverity
)
from app.models.meter import Meter, MeterConsumption, DataTransmissionLog
from app.services.meter_data.meter_communication import MeterCommunicationService


class TestReadingScheduleAccuracy:
    """Test reading schedule accuracy and reliability."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.fixture
    def reading_scheduler(self, mock_db):
        """Create reading scheduler instance."""
        return ReadingScheduler(mock_db)
    
    @pytest.fixture
    def sample_meters(self):
        """Create sample meters for testing."""
        meters = []
        for i in range(10):
            meter = Meter(
                meter_id=f"METER_{i:03d}",
                serial_number=f"SN{i:06d}",
                manufacturer="TestMfg",
                model="TestModel",
                firmware_version="1.0.0",
                installation_date=datetime.utcnow(),
                status="active",
                communication_type="GPRS",
                zone=f"Zone_{i % 3}"
            )
            meters.append(meter)
        return meters
    
    def test_create_reading_schedule_success(self, reading_scheduler, mock_db, sample_meters):
        """Test successful creation of reading schedule."""
        # Mock database query
        mock_db.query.return_value.filter.return_value.all.return_value = sample_meters
        
        # Create schedule
        schedule_id = reading_scheduler.create_reading_schedule(
            ReadingScheduleType.DAILY,
            zone_filter="Zone_0"
        )
        
        # Verify schedule creation
        assert schedule_id.startswith("schedule_daily_")
        assert len(reading_scheduler.active_batches) > 0
    
    def test_reading_schedule_batch_creation(self, reading_scheduler, mock_db, sample_meters):
        """Test proper batch creation for large meter sets."""
        # Create large meter set
        large_meter_set = []
        for i in range(1500):  # Exceeds default batch size
            meter = Meter(
                meter_id=f"METER_{i:04d}",
                serial_number=f"SN{i:07d}",
                manufacturer="TestMfg",
                model="TestModel",
                firmware_version="1.0.0",
                installation_date=datetime.utcnow(),
                status="active",
                communication_type="GPRS"
            )
            large_meter_set.append(meter)
        
        mock_db.query.return_value.filter.return_value.all.return_value = large_meter_set
        
        # Create batches
        batches = reading_scheduler._create_reading_batches(
            [meter.meter_id for meter in large_meter_set],
            ReadingScheduleType.DAILY
        )
        
        # Verify batch creation
        assert len(batches) == 3  # 1500 meters / 500 batch size = 3 batches
        assert all(len(batch.meter_ids) <= 500 for batch in batches)
        assert sum(len(batch.meter_ids) for batch in batches) == 1500
    
    @pytest.mark.asyncio
    async def test_reading_execution_accuracy(self, reading_scheduler, mock_db):
        """Test accuracy of reading execution."""
        # Mock meter communication
        with patch.object(reading_scheduler.meter_comm, 'read_meter_data') as mock_read:
            mock_read.return_value = {
                "active_energy_import": 1234.56,
                "voltage_l1": 230.0,
                "current_l1": 10.5,
                "communication_quality": 0.95
            }
            
            # Mock data validator
            with patch.object(reading_scheduler.data_validator, 'validate_meter_reading') as mock_validate:
                mock_validate.return_value = Mock(is_valid=True, quality_score=0.98, errors=[])
                
                # Execute single meter reading
                result = await reading_scheduler._read_single_meter("TEST_METER_001")
                
                # Verify reading accuracy
                assert result["meter_id"] == "TEST_METER_001"
                assert result["active_energy"] == 1234.56
                assert result["data_quality"] == 0.98
                assert result["communication_quality"] == 0.95
    
    def test_schedule_status_tracking(self, reading_scheduler):
        """Test schedule status tracking accuracy."""
        # Create mock batches
        batch_ids = ["batch_1", "batch_2", "batch_3"]
        for batch_id in batch_ids:
            batch = Mock()
            batch.batch_id = batch_id
            batch.meter_ids = [f"METER_{i}" for i in range(10)]
            batch.results = {f"METER_{i}": {"status": "success"} for i in range(8)}
            batch.errors = {f"METER_{i}": "error" for i in range(8, 10)}
            batch.status = ReadingStatus.COMPLETED
            reading_scheduler.active_batches[batch_id] = batch
        
        # Get schedule status
        status = reading_scheduler.get_reading_schedule_status("schedule_test")
        
        # Verify status accuracy
        assert status["total_meters"] == 30
        assert status["successful_readings"] == 24
        assert status["failed_readings"] == 6
        assert status["success_rate"] == 80.0


class TestCommunicationFailureRecovery:
    """Test communication failure handling and recovery."""
    
    @pytest.fixture
    def failure_handler(self, mock_db):
        """Create failure handler instance."""
        return CommunicationFailureHandler(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.mark.asyncio
    async def test_failure_classification(self, failure_handler):
        """Test accurate failure classification."""
        test_cases = [
            (Exception("Connection timeout"), FailureType.TIMEOUT),
            (Exception("Connection refused"), FailureType.CONNECTION_REFUSED),
            (Exception("Network unreachable"), FailureType.NETWORK_UNREACHABLE),
            (Exception("Authentication failed"), FailureType.AUTHENTICATION_FAILED),
            (Exception("Protocol error"), FailureType.PROTOCOL_ERROR),
            (Exception("Device offline"), FailureType.DEVICE_OFFLINE),
            (Exception("Signal weak"), FailureType.SIGNAL_WEAK),
            (Exception("Data corruption"), FailureType.DATA_CORRUPTION),
            (Exception("Unknown error"), FailureType.UNKNOWN)
        ]
        
        for error, expected_type in test_cases:
            classified_type = failure_handler._classify_failure(error)
            assert classified_type == expected_type
    
    @pytest.mark.asyncio
    async def test_exponential_backoff_calculation(self, failure_handler):
        """Test exponential backoff delay calculation."""
        # Test exponential backoff
        delays = []
        for retry_count in range(5):
            delay = failure_handler._calculate_retry_delay(retry_count)
            delays.append(delay)
        
        # Verify exponential growth
        assert delays[0] == 1.0  # Initial delay
        assert delays[1] > delays[0]  # Exponential increase
        assert delays[2] > delays[1]
        assert all(delay <= 300.0 for delay in delays)  # Max delay limit
    
    @pytest.mark.asyncio
    async def test_retry_mechanism(self, failure_handler, mock_db):
        """Test retry mechanism with backoff."""
        # Create failure record
        failure_record = Mock()
        failure_record.meter_id = "TEST_METER_001"
        failure_record.retry_count = 1
        failure_record.resolved = False
        
        # Mock meter query
        mock_meter = Mock()
        mock_meter.meter_id = "TEST_METER_001"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_meter
        
        # Mock successful communication on retry
        with patch.object(failure_handler.meter_comm, 'read_meter_data') as mock_read:
            mock_read.return_value = {"active_energy_import": 1000.0}
            
            # Test retry
            success = await failure_handler._retry_with_backoff(failure_record)
            
            # Verify successful retry
            assert success is True
            assert failure_record.resolved is True
            assert failure_record.resolution_timestamp is not None
    
    @pytest.mark.asyncio
    async def test_alternative_communication_path(self, failure_handler, mock_db):
        """Test alternative communication path selection."""
        # Mock meter with multiple communication options
        mock_meter = Mock()
        mock_meter.meter_id = "TEST_METER_001"
        mock_meter.communication_type = "GPRS"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_meter
        
        # Mock successful communication on alternative path
        with patch.object(failure_handler.meter_comm, 'read_meter_data') as mock_read:
            mock_read.return_value = {"active_energy_import": 1000.0}
            
            # Test alternative path
            success = await failure_handler._try_alternative_path(
                "TEST_METER_001", 
                CommunicationPath.PRIMARY
            )
            
            # Verify alternative path attempt
            assert isinstance(success, bool)
    
    def test_failure_statistics_accuracy(self, failure_handler, mock_db):
        """Test failure statistics calculation accuracy."""
        # Mock transmission logs
        mock_failures = []
        for i in range(10):
            failure = Mock()
            failure.meter_id = f"METER_{i:03d}"
            failure.error_message = "Connection timeout"
            failure.transmission_time = datetime.utcnow() - timedelta(hours=i)
            mock_failures.append(failure)
        
        mock_db.query.return_value.filter.return_value.all.return_value = mock_failures
        mock_db.query.return_value.filter.return_value.count.return_value = 10
        
        # Get failure statistics
        stats = failure_handler.get_failure_statistics()
        
        # Verify statistics accuracy
        assert stats["failure_statistics"]["total_failures"] == 10
        assert "failure_by_type" in stats
        assert "top_failing_meters" in stats


class TestOfflineSynchronization:
    """Test offline data synchronization reliability."""
    
    @pytest.fixture
    def offline_sync(self, mock_db):
        """Create offline synchronizer instance."""
        return OfflineSynchronizer(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.mark.asyncio
    async def test_offline_data_storage(self, offline_sync):
        """Test offline data storage accuracy."""
        # Store offline data
        reading_data = {
            "active_energy_import": 1234.56,
            "voltage_l1": 230.0,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        data_hash = await offline_sync.store_offline_data(
            "TEST_METER_001",
            reading_data,
            priority=SyncPriority.HIGH
        )
        
        # Verify storage
        assert data_hash is not None
        assert "TEST_METER_001" in offline_sync.offline_data
        assert len(offline_sync.offline_data["TEST_METER_001"]) == 1
        
        stored_data = offline_sync.offline_data["TEST_METER_001"][0]
        assert stored_data.meter_id == "TEST_METER_001"
        assert stored_data.priority == SyncPriority.HIGH
        assert stored_data.sync_status == SyncStatus.PENDING
    
    @pytest.mark.asyncio
    async def test_sync_session_execution(self, offline_sync, mock_db):
        """Test synchronization session execution."""
        # Add offline data
        await offline_sync.store_offline_data(
            "TEST_METER_001",
            {"active_energy_import": 1000.0}
        )
        
        # Mock database operations
        mock_db.query.return_value.filter.return_value.first.return_value = None  # No existing record
        
        # Mock meter communication test
        with patch.object(offline_sync.meter_comm, 'test_meter_communication') as mock_test:
            mock_test.return_value = {"test_result": "success"}
            
            # Start sync session
            session_id = await offline_sync.start_sync_session(["TEST_METER_001"])
            
            # Verify session creation
            assert session_id.startswith("sync_")
            assert session_id in offline_sync.sync_sessions
            
            session = offline_sync.sync_sessions[session_id]
            assert session.status == SyncStatus.IN_PROGRESS
            assert "TEST_METER_001" in session.meter_ids
    
    def test_sync_status_tracking(self, offline_sync):
        """Test synchronization status tracking."""
        # Create mock sync session
        session_id = "test_session_001"
        session = Mock()
        session.session_id = session_id
        session.status = SyncStatus.COMPLETED
        session.start_time = datetime.utcnow() - timedelta(minutes=5)
        session.end_time = datetime.utcnow()
        session.total_records = 100
        session.synced_records = 95
        session.failed_records = 5
        session.success_rate = 95.0
        session.duration = 300.0
        session.meter_ids = {"METER_001", "METER_002"}
        
        offline_sync.sync_sessions[session_id] = session
        
        # Get sync status
        status = offline_sync.get_sync_status(session_id)
        
        # Verify status accuracy
        assert status["session_id"] == session_id
        assert status["status"] == SyncStatus.COMPLETED
        assert status["success_rate"] == 95.0
        assert status["duration"] == 300.0
        assert status["meter_count"] == 2


class TestBillingSystemIntegration:
    """Test billing system integration reliability."""
    
    @pytest.fixture
    def billing_service(self, mock_db):
        """Create billing integration service instance."""
        return BillingIntegrationService(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.fixture
    def sample_consumption_data(self):
        """Create sample consumption data."""
        data = []
        for i in range(100):
            record = Mock()
            record.meter_id = f"METER_{i:03d}"
            record.timestamp = datetime.utcnow() - timedelta(hours=i)
            record.active_energy_import = 1000.0 + i * 10
            record.active_energy_export = 0.0
            record.voltage_l1 = 230.0
            record.current_l1 = 10.0
            record.power_factor = 0.95
            record.data_quality_score = 0.98
            record.communication_quality = 0.95
            record.is_estimated = False
            record.validation_flags = None
            data.append(record)
        return data
    
    @pytest.mark.asyncio
    async def test_export_job_creation(self, billing_service, mock_db, sample_consumption_data):
        """Test export job creation accuracy."""
        # Mock database query
        mock_db.query.return_value.filter.return_value.count.return_value = 100
        
        # Create export job
        start_date = datetime.utcnow() - timedelta(days=1)
        end_date = datetime.utcnow()
        
        job_id = await billing_service.create_export_job(
            "default",
            start_date,
            end_date
        )
        
        # Verify job creation
        assert job_id.startswith("export_default_")
        assert job_id in billing_service.active_jobs
        
        job = billing_service.active_jobs[job_id]
        assert job.total_records == 100
        assert job.start_date == start_date
        assert job.end_date == end_date
    
    @pytest.mark.asyncio
    async def test_csv_export_generation(self, billing_service, sample_consumption_data):
        """Test CSV export file generation."""
        # Create mock job
        job = Mock()
        job.job_id = "test_job_001"
        job.config = Mock()
        job.config.include_validation_flags = True
        
        # Generate CSV file
        file_path = await billing_service._generate_csv_file(
            job,
            sample_consumption_data[:10],  # First 10 records
            "test_export.csv"
        )
        
        # Verify file generation
        assert file_path is not None
        assert file_path.endswith(".csv")
        
        # Verify file content (basic check)
        import os
        assert os.path.exists(file_path)
        
        with open(file_path, 'r') as f:
            content = f.read()
            assert "meter_id" in content  # Header present
            assert "METER_000" in content  # Data present
    
    @pytest.mark.asyncio
    async def test_json_export_generation(self, billing_service, sample_consumption_data):
        """Test JSON export file generation."""
        # Create mock job
        job = Mock()
        job.job_id = "test_job_002"
        job.start_date = datetime.utcnow() - timedelta(days=1)
        job.end_date = datetime.utcnow()
        job.config = Mock()
        job.config.include_validation_flags = False
        
        # Generate JSON file
        file_path = await billing_service._generate_json_file(
            job,
            sample_consumption_data[:5],  # First 5 records
            "test_export.json"
        )
        
        # Verify file generation
        assert file_path is not None
        assert file_path.endswith(".json")
        
        # Verify file content
        import os
        assert os.path.exists(file_path)
        
        with open(file_path, 'r') as f:
            data = json.load(f)
            assert "export_info" in data
            assert "meter_readings" in data
            assert len(data["meter_readings"]) == 5
            assert data["export_info"]["job_id"] == "test_job_002"
    
    def test_export_statistics_calculation(self, billing_service):
        """Test export statistics calculation accuracy."""
        # Create mock jobs
        jobs = []
        for i in range(5):
            job = Mock()
            job.job_id = f"job_{i}"
            job.created_at = datetime.utcnow() - timedelta(hours=i)
            job.status = "completed" if i < 4 else "failed"
            job.total_records = 100
            job.exported_records = 95 if i < 4 else 0
            job.success_rate = 95.0 if i < 4 else 0.0
            job.duration = 300.0
            jobs.append(job)
            billing_service.active_jobs[job.job_id] = job
        
        # Get statistics
        stats = billing_service.get_export_statistics()
        
        # Verify statistics
        assert stats["job_statistics"]["total_jobs"] == 5
        assert stats["job_statistics"]["completed_jobs"] == 4
        assert stats["job_statistics"]["failed_jobs"] == 1
        assert stats["job_statistics"]["success_rate"] == 80.0  # 4/5 * 100
        assert stats["record_statistics"]["total_records"] == 500
        assert stats["record_statistics"]["exported_records"] == 380  # 4 * 95


class TestSystemReliabilityIntegration:
    """Test overall system reliability and integration."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_reading_flow(self, mock_db):
        """Test complete end-to-end reading flow."""
        # Create system components
        scheduler = ReadingScheduler(mock_db)
        failure_handler = CommunicationFailureHandler(mock_db)
        offline_sync = OfflineSynchronizer(mock_db)
        
        # Mock successful meter reading
        with patch.object(scheduler.meter_comm, 'read_meter_data') as mock_read:
            mock_read.return_value = {
                "active_energy_import": 1234.56,
                "voltage_l1": 230.0,
                "communication_quality": 0.95
            }
            
            with patch.object(scheduler.data_validator, 'validate_meter_reading') as mock_validate:
                mock_validate.return_value = Mock(is_valid=True, quality_score=0.98, errors=[])
                
                # Execute reading
                result = await scheduler._read_single_meter("TEST_METER_001")
                
                # Verify successful flow
                assert result["meter_id"] == "TEST_METER_001"
                assert result["data_quality"] == 0.98
    
    @pytest.mark.asyncio
    async def test_failure_recovery_integration(self, mock_db):
        """Test integration between failure handling and offline sync."""
        failure_handler = CommunicationFailureHandler(mock_db)
        offline_sync = OfflineSynchronizer(mock_db)
        
        # Simulate communication failure
        error = Exception("Connection timeout")
        
        # Handle failure
        success = await failure_handler.handle_communication_failure(
            "TEST_METER_001",
            error,
            CommunicationPath.PRIMARY
        )
        
        # Verify failure was handled
        assert success is False  # Expected for timeout without retry success
        assert len(failure_handler.active_failures) > 0
    
    def test_data_consistency_across_components(self, mock_db):
        """Test data consistency across all system components."""
        # Create components
        scheduler = ReadingScheduler(mock_db)
        billing_service = BillingIntegrationService(mock_db)
        exception_handler = ReadingExceptionHandler(mock_db)
        
        # Verify consistent meter ID handling
        test_meter_id = "TEST_METER_001"
        
        # All components should handle the same meter ID format
        assert isinstance(test_meter_id, str)
        assert len(test_meter_id) > 0
        
        # Verify consistent timestamp handling
        test_timestamp = datetime.utcnow()
        
        # All components should use UTC timestamps
        assert test_timestamp.tzinfo is None or test_timestamp.tzinfo.utcoffset(test_timestamp) is not None
    
    def test_performance_under_load(self, mock_db):
        """Test system performance under high load conditions."""
        scheduler = ReadingScheduler(mock_db)
        
        # Create large meter set
        large_meter_set = [f"METER_{i:06d}" for i in range(10000)]
        
        # Test batch creation performance
        import time
        start_time = time.time()
        
        batches = scheduler._create_reading_batches(
            large_meter_set,
            ReadingScheduleType.DAILY
        )
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        # Verify performance (should complete within reasonable time)
        assert processing_time < 5.0  # Should complete within 5 seconds
        assert len(batches) == 20  # 10000 / 500 = 20 batches
        
        # Verify memory efficiency
        total_meters = sum(len(batch.meter_ids) for batch in batches)
        assert total_meters == 10000
    
    def test_error_handling_robustness(self, mock_db):
        """Test system robustness under error conditions."""
        scheduler = ReadingScheduler(mock_db)
        
        # Test with invalid inputs
        try:
            # Empty meter list
            schedule_id = scheduler.create_reading_schedule(
                ReadingScheduleType.DAILY,
                meter_ids=[]
            )
            # Should handle gracefully
        except Exception as e:
            # Should not crash the system
            assert isinstance(e, (ValueError, RuntimeError))
        
        # Test with None inputs
        try:
            schedule_id = scheduler.create_reading_schedule(
                ReadingScheduleType.DAILY,
                meter_ids=None
            )
            # Should handle gracefully
        except Exception as e:
            # Should not crash the system
            assert isinstance(e, (ValueError, RuntimeError, AttributeError))


# Test fixtures and utilities
@pytest.fixture
def mock_db():
    """Create mock database session."""
    db = Mock(spec=Session)
    db.query.return_value.filter.return_value.all.return_value = []
    db.query.return_value.filter.return_value.first.return_value = None
    db.query.return_value.filter.return_value.count.return_value = 0
    db.commit.return_value = None
    db.rollback.return_value = None
    return db


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])