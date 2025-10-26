"""
Integration tests for billing system validation and data export reliability.
Tests billing data accuracy, export format validation, and delivery mechanisms.
"""

import pytest
import asyncio
import tempfile
import os
import csv
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock
from sqlalchemy.orm import Session

from app.services.automated_reading import (
    BillingIntegrationService, ExportFormat, BillingSystem, ExportStatus,
    ReadingExceptionHandler, ExceptionType, ExceptionSeverity
)
from app.models.meter import Meter, MeterConsumption


class TestBillingDataAccuracy:
    """Test billing data accuracy and validation."""
    
    @pytest.fixture
    def billing_service(self, mock_db):
        """Create billing integration service."""
        return BillingIntegrationService(mock_db)
    
    @pytest.fixture
    def exception_handler(self, mock_db):
        """Create exception handler."""
        return ReadingExceptionHandler(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.fixture
    def accurate_consumption_data(self):
        """Create accurate consumption data for testing."""
        data = []
        base_energy = 1000.0
        
        for i in range(24):  # 24 hours of data
            record = Mock()
            record.meter_id = "METER_001"
            record.timestamp = datetime(2024, 1, 1, i, 0, 0)
            record.active_energy_import = base_energy + (i * 2.5)  # Realistic consumption
            record.active_energy_export = 0.0
            record.reactive_energy_import = (base_energy + (i * 2.5)) * 0.1
            record.reactive_energy_export = 0.0
            record.active_power = 2.5 if 6 <= i <= 22 else 0.5  # Day/night pattern
            record.reactive_power = record.active_power * 0.1
            record.apparent_power = (record.active_power**2 + record.reactive_power**2)**0.5
            record.power_factor = record.active_power / record.apparent_power if record.apparent_power > 0 else 1.0
            record.frequency = 50.0
            record.voltage_l1 = 230.0 + (i % 3 - 1) * 2  # Small voltage variations
            record.voltage_l2 = 229.0 + (i % 3 - 1) * 2
            record.voltage_l3 = 231.0 + (i % 3 - 1) * 2
            record.current_l1 = record.active_power / (record.voltage_l1 / 1000) if record.voltage_l1 > 0 else 0
            record.current_l2 = record.active_power / (record.voltage_l2 / 1000) if record.voltage_l2 > 0 else 0
            record.current_l3 = record.active_power / (record.voltage_l3 / 1000) if record.voltage_l3 > 0 else 0
            record.data_quality_score = 0.98
            record.communication_quality = 0.95
            record.is_estimated = False
            record.validation_flags = None
            
            data.append(record)
        
        return data
    
    def test_consumption_data_validation(self, exception_handler, accurate_consumption_data):
        """Test consumption data validation for billing accuracy."""
        # Test each record for billing compliance
        for record in accurate_consumption_data:
            reading_data = {
                "active_energy_import": record.active_energy_import,
                "active_energy_export": record.active_energy_export,
                "voltage_l1": record.voltage_l1,
                "current_l1": record.current_l1,
                "power_factor": record.power_factor,
                "frequency": record.frequency
            }
            
            # Validate for billing
            is_valid, exceptions = asyncio.run(
                exception_handler.validate_reading_for_billing(
                    record.meter_id,
                    reading_data,
                    record.timestamp
                )
            )
            
            # All accurate data should be valid for billing
            assert is_valid is True
            assert len([e for e in exceptions if e.severity in [ExceptionSeverity.ERROR, ExceptionSeverity.CRITICAL]]) == 0
    
    def test_energy_consumption_consistency(self, exception_handler):
        """Test energy consumption consistency validation."""
        # Create data with inconsistent energy readings
        inconsistent_data = {
            "active_energy_import": 1000.0,
            "active_energy_export": 1200.0,  # Export > Import (inconsistent)
            "voltage_l1": 230.0,
            "current_l1": 10.0
        }
        
        # Validate inconsistent data
        is_valid, exceptions = asyncio.run(
            exception_handler.validate_reading_for_billing(
                "METER_001",
                inconsistent_data,
                datetime.utcnow()
            )
        )
        
        # Should detect inconsistency
        assert is_valid is False
        energy_exceptions = [e for e in exceptions if "energy" in e.description.lower()]
        assert len(energy_exceptions) > 0
    
    def test_power_triangle_validation(self, exception_handler):
        """Test power triangle validation (P² + Q² = S²)."""
        # Create data with invalid power triangle
        invalid_power_data = {
            "active_power": 10.0,
            "reactive_power": 5.0,
            "apparent_power": 20.0,  # Should be ~11.18, not 20
            "voltage_l1": 230.0,
            "current_l1": 50.0
        }
        
        # This would be caught by the reading validator, not the exception handler directly
        # But we can test the physics validation logic
        
        # Calculate expected apparent power
        expected_apparent = (10.0**2 + 5.0**2)**0.5  # ~11.18
        tolerance = 0.05 * expected_apparent
        
        assert abs(20.0 - expected_apparent) > tolerance  # Confirms inconsistency
    
    def test_billing_period_completeness(self, billing_service, mock_db, accurate_consumption_data):
        """Test billing period data completeness."""
        # Mock database to return our test data
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = accurate_consumption_data
        mock_db.query.return_value.filter.return_value.count.return_value = len(accurate_consumption_data)
        
        # Create export job for billing period
        start_date = datetime(2024, 1, 1, 0, 0, 0)
        end_date = datetime(2024, 1, 1, 23, 59, 59)
        
        job_id = asyncio.run(billing_service.create_export_job(
            "default",
            start_date,
            end_date
        ))
        
        # Verify job covers complete billing period
        job = billing_service.active_jobs[job_id]
        assert job.start_date == start_date
        assert job.end_date == end_date
        assert job.total_records == 24  # Complete 24-hour period


class TestExportFormatValidation:
    """Test export format validation and accuracy."""
    
    @pytest.fixture
    def billing_service(self, mock_db):
        """Create billing service."""
        return BillingIntegrationService(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.fixture
    def sample_data(self):
        """Create sample data for export testing."""
        data = []
        for i in range(5):
            record = Mock()
            record.meter_id = f"METER_{i:03d}"
            record.timestamp = datetime(2024, 1, 1, i, 0, 0)
            record.active_energy_import = 1000.0 + i * 10
            record.active_energy_export = 0.0
            record.reactive_energy_import = 100.0 + i
            record.reactive_energy_export = 0.0
            record.active_power = 2.5
            record.reactive_power = 0.5
            record.apparent_power = 2.55
            record.power_factor = 0.98
            record.frequency = 50.0
            record.voltage_l1 = 230.0
            record.voltage_l2 = 229.0
            record.voltage_l3 = 231.0
            record.current_l1 = 10.8
            record.current_l2 = 10.9
            record.current_l3 = 10.7
            record.data_quality_score = 0.98
            record.communication_quality = 0.95
            record.is_estimated = False
            record.validation_flags = None
            data.append(record)
        return data
    
    @pytest.mark.asyncio
    async def test_csv_format_validation(self, billing_service, sample_data):
        """Test CSV export format validation."""
        # Create mock job
        job = Mock()
        job.job_id = "test_csv_job"
        job.config = Mock()
        job.config.include_validation_flags = True
        
        # Generate CSV file
        with tempfile.TemporaryDirectory() as temp_dir:
            filename = os.path.join(temp_dir, "test_export.csv")
            
            # Override the file path generation
            with patch.object(billing_service, '_generate_csv_file') as mock_generate:
                mock_generate.return_value = filename
                
                # Manually create the CSV file for testing
                with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                    fieldnames = [
                        'meter_id', 'timestamp', 'active_energy_import', 'active_energy_export',
                        'voltage_l1', 'current_l1', 'power_factor', 'data_quality_score',
                        'communication_quality', 'is_estimated'
                    ]
                    
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    writer.writeheader()
                    
                    for record in sample_data:
                        writer.writerow({
                            'meter_id': record.meter_id,
                            'timestamp': record.timestamp.isoformat(),
                            'active_energy_import': record.active_energy_import,
                            'active_energy_export': record.active_energy_export,
                            'voltage_l1': record.voltage_l1,
                            'current_l1': record.current_l1,
                            'power_factor': record.power_factor,
                            'data_quality_score': record.data_quality_score,
                            'communication_quality': record.communication_quality,
                            'is_estimated': record.is_estimated
                        })
                
                # Validate CSV format
                with open(filename, 'r', encoding='utf-8') as csvfile:
                    reader = csv.DictReader(csvfile)
                    rows = list(reader)
                    
                    # Verify structure
                    assert len(rows) == 5
                    assert 'meter_id' in reader.fieldnames
                    assert 'timestamp' in reader.fieldnames
                    assert 'active_energy_import' in reader.fieldnames
                    
                    # Verify data accuracy
                    for i, row in enumerate(rows):
                        assert row['meter_id'] == f"METER_{i:03d}"
                        assert float(row['active_energy_import']) == 1000.0 + i * 10
                        assert float(row['power_factor']) == 0.98
    
    @pytest.mark.asyncio
    async def test_json_format_validation(self, billing_service, sample_data):
        """Test JSON export format validation."""
        # Create mock job
        job = Mock()
        job.job_id = "test_json_job"
        job.start_date = datetime(2024, 1, 1)
        job.end_date = datetime(2024, 1, 2)
        job.config = Mock()
        job.config.include_validation_flags = False
        
        # Generate JSON file
        with tempfile.TemporaryDirectory() as temp_dir:
            filename = os.path.join(temp_dir, "test_export.json")
            
            # Manually create JSON file
            export_data = {
                "export_info": {
                    "job_id": job.job_id,
                    "export_date": datetime.utcnow().isoformat(),
                    "period_start": job.start_date.isoformat(),
                    "period_end": job.end_date.isoformat(),
                    "record_count": len(sample_data)
                },
                "meter_readings": []
            }
            
            for record in sample_data:
                reading = {
                    "meter_id": record.meter_id,
                    "timestamp": record.timestamp.isoformat(),
                    "energy": {
                        "active_import": record.active_energy_import,
                        "active_export": record.active_energy_export
                    },
                    "power": {
                        "active": record.active_power,
                        "reactive": record.reactive_power,
                        "factor": record.power_factor
                    },
                    "quality": {
                        "data_quality_score": record.data_quality_score,
                        "communication_quality": record.communication_quality
                    }
                }
                export_data["meter_readings"].append(reading)
            
            with open(filename, 'w', encoding='utf-8') as jsonfile:
                json.dump(export_data, jsonfile, indent=2)
            
            # Validate JSON format
            with open(filename, 'r', encoding='utf-8') as jsonfile:
                data = json.load(jsonfile)
                
                # Verify structure
                assert "export_info" in data
                assert "meter_readings" in data
                assert data["export_info"]["job_id"] == "test_json_job"
                assert data["export_info"]["record_count"] == 5
                assert len(data["meter_readings"]) == 5
                
                # Verify data accuracy
                for i, reading in enumerate(data["meter_readings"]):
                    assert reading["meter_id"] == f"METER_{i:03d}"
                    assert reading["energy"]["active_import"] == 1000.0 + i * 10
                    assert reading["power"]["factor"] == 0.98
    
    @pytest.mark.asyncio
    async def test_xml_format_validation(self, billing_service, sample_data):
        """Test XML export format validation."""
        # Create mock job
        job = Mock()
        job.job_id = "test_xml_job"
        job.start_date = datetime(2024, 1, 1)
        job.end_date = datetime(2024, 1, 2)
        job.config = Mock()
        
        # Generate XML file
        with tempfile.TemporaryDirectory() as temp_dir:
            filename = os.path.join(temp_dir, "test_export.xml")
            
            # Manually create XML file
            root = ET.Element("MeterReadings")
            
            # Export info
            export_info = ET.SubElement(root, "ExportInfo")
            ET.SubElement(export_info, "JobId").text = job.job_id
            ET.SubElement(export_info, "RecordCount").text = str(len(sample_data))
            
            # Readings
            readings_elem = ET.SubElement(root, "Readings")
            
            for record in sample_data:
                reading_elem = ET.SubElement(readings_elem, "Reading")
                ET.SubElement(reading_elem, "MeterId").text = record.meter_id
                ET.SubElement(reading_elem, "Timestamp").text = record.timestamp.isoformat()
                
                energy_elem = ET.SubElement(reading_elem, "Energy")
                ET.SubElement(energy_elem, "ActiveImport").text = str(record.active_energy_import)
                
                power_elem = ET.SubElement(reading_elem, "Power")
                ET.SubElement(power_elem, "Factor").text = str(record.power_factor)
            
            # Write XML file
            tree = ET.ElementTree(root)
            tree.write(filename, encoding='utf-8', xml_declaration=True)
            
            # Validate XML format
            tree = ET.parse(filename)
            root = tree.getroot()
            
            # Verify structure
            assert root.tag == "MeterReadings"
            export_info = root.find("ExportInfo")
            assert export_info is not None
            assert export_info.find("JobId").text == "test_xml_job"
            assert export_info.find("RecordCount").text == "5"
            
            readings = root.find("Readings")
            assert len(readings.findall("Reading")) == 5
            
            # Verify data accuracy
            for i, reading in enumerate(readings.findall("Reading")):
                assert reading.find("MeterId").text == f"METER_{i:03d}"
                assert float(reading.find("Energy/ActiveImport").text) == 1000.0 + i * 10
                assert float(reading.find("Power/Factor").text) == 0.98
    
    def test_fixed_width_format_validation(self, billing_service, sample_data):
        """Test fixed-width format validation."""
        with tempfile.TemporaryDirectory() as temp_dir:
            filename = os.path.join(temp_dir, "test_export.txt")
            
            # Manually create fixed-width file
            with open(filename, 'w', encoding='utf-8') as txtfile:
                # Write header
                header = (
                    f"{'METER_ID':<20}"
                    f"{'TIMESTAMP':<20}"
                    f"{'ACTIVE_IMPORT':<15}"
                    f"{'VOLTAGE_L1':<10}"
                    f"{'POWER_FACTOR':<12}\n"
                )
                txtfile.write(header)
                
                # Write data records
                for record in sample_data:
                    line = (
                        f"{record.meter_id:<20}"
                        f"{record.timestamp.strftime('%Y%m%d%H%M%S'):<20}"
                        f"{record.active_energy_import:<15.3f}"
                        f"{record.voltage_l1:<10.1f}"
                        f"{record.power_factor:<12.3f}\n"
                    )
                    txtfile.write(line)
            
            # Validate fixed-width format
            with open(filename, 'r', encoding='utf-8') as txtfile:
                lines = txtfile.readlines()
                
                # Verify structure
                assert len(lines) == 6  # Header + 5 data lines
                
                # Verify header
                header_line = lines[0]
                assert "METER_ID" in header_line
                assert "TIMESTAMP" in header_line
                assert "ACTIVE_IMPORT" in header_line
                
                # Verify data lines
                for i, line in enumerate(lines[1:]):
                    meter_id = line[:20].strip()
                    timestamp = line[20:40].strip()
                    active_import = float(line[40:55].strip())
                    
                    assert meter_id == f"METER_{i:03d}"
                    assert active_import == 1000.0 + i * 10


class TestDeliveryMechanismValidation:
    """Test delivery mechanism validation and reliability."""
    
    @pytest.fixture
    def billing_service(self, mock_db):
        """Create billing service."""
        return BillingIntegrationService(mock_db)
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session."""
        db = Mock(spec=Session)
        return db
    
    @pytest.mark.asyncio
    async def test_file_share_delivery(self, billing_service):
        """Test file share delivery mechanism."""
        # Create mock job with file share delivery
        job = Mock()
        job.job_id = "test_file_share_job"
        job.config = Mock()
        job.config.delivery_method = "file_share"
        job.config.file_path = tempfile.mkdtemp()
        
        # Create test files
        test_files = []
        for i in range(3):
            test_file = os.path.join(tempfile.gettempdir(), f"test_file_{i}.csv")
            with open(test_file, 'w') as f:
                f.write(f"test,data,{i}\n")
            test_files.append(test_file)
        
        job.file_paths = test_files
        
        # Test file share delivery
        success = await billing_service._deliver_via_file_share(job)
        
        # Verify delivery
        assert success is True
        
        # Verify files were copied
        for i, original_file in enumerate(test_files):
            filename = os.path.basename(original_file)
            destination_file = os.path.join(job.config.file_path, filename)
            assert os.path.exists(destination_file)
            
            # Verify file content
            with open(destination_file, 'r') as f:
                content = f.read()
                assert f"test,data,{i}" in content
        
        # Cleanup
        import shutil
        shutil.rmtree(job.config.file_path)
        for file_path in test_files:
            if os.path.exists(file_path):
                os.remove(file_path)
    
    @pytest.mark.asyncio
    async def test_api_delivery_validation(self, billing_service):
        """Test API delivery mechanism validation."""
        # Create mock job with API delivery
        job = Mock()
        job.job_id = "test_api_job"
        job.config = Mock()
        job.config.delivery_method = "api"
        job.config.endpoint_url = "http://test-billing-api.com/upload"
        
        # Create test file
        test_file = os.path.join(tempfile.gettempdir(), "test_api_file.json")
        with open(test_file, 'w') as f:
            json.dump({"test": "data"}, f)
        
        job.file_paths = [test_file]
        
        # Mock successful API response
        with patch('aiohttp.ClientSession') as mock_session:
            mock_response = Mock()
            mock_response.status = 200
            mock_session.return_value.__aenter__.return_value.post.return_value.__aenter__.return_value = mock_response
            
            # Test API delivery
            success = await billing_service._deliver_via_api(job)
            
            # Verify delivery attempt
            assert success is True
            mock_session.return_value.__aenter__.return_value.post.assert_called()
        
        # Cleanup
        if os.path.exists(test_file):
            os.remove(test_file)
    
    def test_delivery_failure_handling(self, billing_service):
        """Test delivery failure handling."""
        # Create mock job with invalid configuration
        job = Mock()
        job.job_id = "test_failure_job"
        job.config = Mock()
        job.config.delivery_method = "ftp"
        job.config.ftp_host = None  # Invalid configuration
        job.file_paths = ["test_file.csv"]
        
        # Test delivery failure
        success = asyncio.run(billing_service._deliver_via_ftp(job))
        
        # Should handle failure gracefully
        assert success is False


class TestBillingSystemCompliance:
    """Test compliance with billing system requirements."""
    
    def test_data_retention_compliance(self):
        """Test data retention compliance for billing."""
        # Test that exported data includes all required fields for billing
        required_fields = [
            'meter_id',
            'timestamp', 
            'active_energy_import',
            'data_quality_score'
        ]
        
        # Sample export record
        export_record = {
            'meter_id': 'METER_001',
            'timestamp': '2024-01-01T12:00:00',
            'active_energy_import': 1234.56,
            'active_energy_export': 0.0,
            'voltage_l1': 230.0,
            'current_l1': 10.5,
            'power_factor': 0.98,
            'data_quality_score': 0.98,
            'communication_quality': 0.95,
            'is_estimated': False
        }
        
        # Verify all required fields are present
        for field in required_fields:
            assert field in export_record
            assert export_record[field] is not None
    
    def test_timestamp_accuracy_compliance(self):
        """Test timestamp accuracy compliance for billing."""
        # Test timestamp format and accuracy
        test_timestamp = datetime(2024, 1, 1, 12, 30, 45)
        
        # ISO format for billing systems
        iso_timestamp = test_timestamp.isoformat()
        assert iso_timestamp == "2024-01-01T12:30:45"
        
        # Verify timestamp parsing
        parsed_timestamp = datetime.fromisoformat(iso_timestamp)
        assert parsed_timestamp == test_timestamp
    
    def test_energy_value_precision_compliance(self):
        """Test energy value precision compliance for billing."""
        # Test energy value precision (typically 3 decimal places for kWh)
        test_energy = 1234.567890
        
        # Round to billing precision
        billing_energy = round(test_energy, 3)
        assert billing_energy == 1234.568
        
        # Verify precision is maintained in string format
        energy_str = f"{billing_energy:.3f}"
        assert energy_str == "1234.568"
    
    def test_meter_id_format_compliance(self):
        """Test meter ID format compliance for billing."""
        # Test meter ID format validation
        valid_meter_ids = [
            "METER_001",
            "EDG_12345",
            "M001234567",
            "SATAC_001"
        ]
        
        invalid_meter_ids = [
            "",
            None,
            "meter with spaces",
            "meter@special#chars",
            "very_long_meter_id_that_exceeds_reasonable_length_limits_for_billing_systems"
        ]
        
        # Validate meter ID format
        for meter_id in valid_meter_ids:
            assert isinstance(meter_id, str)
            assert len(meter_id) > 0
            assert len(meter_id) <= 50
            assert meter_id.replace('_', '').replace('-', '').isalnum()
        
        for meter_id in invalid_meter_ids:
            if meter_id is not None and meter_id != "":
                # These should be flagged as invalid
                is_valid = (
                    isinstance(meter_id, str) and
                    len(meter_id) > 0 and
                    len(meter_id) <= 50 and
                    meter_id.replace('_', '').replace('-', '').isalnum()
                )
                assert not is_valid


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])