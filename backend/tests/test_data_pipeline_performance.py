"""
Performance tests for the meter data pipeline.
Tests system performance under various load conditions.
"""

import pytest
import asyncio
import time
import statistics
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.db.postgres import get_db
from app.models.meter import MeterConsumption, Meter
from app.services.data_processor import RealTimeDataProcessor
from app.services.timeseries_optimizer import TimeSeriesOptimizer


class TestDataPipelinePerformance:
    """Performance tests for the data pipeline."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def db_session(self):
        """Create database session for testing."""
        db = next(get_db())
        yield db
        db.close()
    
    @pytest.fixture
    def test_meters(self, db_session: Session):
        """Create multiple test meters."""
        meters = []
        for i in range(10):
            meter = Meter(
                meter_id=f"PERF_METER_{i:03d}",
                serial_number=f"SN{i:09d}",
                manufacturer="TestCorp",
                model="TM-100",
                firmware_version="1.0.0",
                installation_date=datetime.utcnow(),
                status="active",
                zone=f"Zone{i % 3}",
                communication_type="GPRS"
            )
            db_session.add(meter)
            meters.append(meter)
        
        db_session.commit()
        return meters
    
    def create_sample_meter_data(self, meter_id: str, timestamp: datetime = None) -> dict:
        """Create sample meter data for performance testing."""
        if timestamp is None:
            timestamp = datetime.utcnow()
        
        return {
            "meter_id": meter_id,
            "encrypted_data": "dGVzdF9lbmNyeXB0ZWRfZGF0YQ==",  # Base64 encoded test data
            "signature": "dGVzdF9zaWduYXR1cmU=",  # Base64 encoded test signature
            "timestamp": timestamp.isoformat(),
            "nonce": f"nonce_{int(timestamp.timestamp())}"
        }
    
    @pytest.mark.performance
    def test_api_throughput(self, client, test_meters):
        """Test API throughput under concurrent load."""
        num_requests = 1000
        num_threads = 10
        
        def submit_data(meter_index):
            """Submit data for a specific meter."""
            meter = test_meters[meter_index % len(test_meters)]
            data = self.create_sample_meter_data(meter.meter_id)
            
            # Mock authentication
            auth_token = f"{meter.meter_id}{'0' * 32}"
            headers = {"Authorization": f"Bearer {auth_token}"}
            
            start_time = time.time()
            response = client.post(
                "/api/v1/meter-data/submit",
                json=data,
                headers=headers
            )
            end_time = time.time()
            
            return {
                'status_code': response.status_code,
                'response_time': end_time - start_time,
                'meter_id': meter.meter_id
            }
        
        # Execute concurrent requests
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [
                executor.submit(submit_data, i) 
                for i in range(num_requests)
            ]
            results = [future.result() for future in futures]
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Analyze results
        successful_requests = sum(1 for r in results if r['status_code'] == 200)
        response_times = [r['response_time'] for r in results if r['status_code'] == 200]
        
        # Performance assertions
        throughput = successful_requests / total_time
        avg_response_time = statistics.mean(response_times) if response_times else 0
        p95_response_time = statistics.quantiles(response_times, n=20)[18] if len(response_times) > 20 else 0
        
        print(f"Performance Results:")
        print(f"  Total requests: {num_requests}")
        print(f"  Successful requests: {successful_requests}")
        print(f"  Success rate: {successful_requests/num_requests:.2%}")
        print(f"  Throughput: {throughput:.2f} requests/second")
        print(f"  Average response time: {avg_response_time*1000:.2f}ms")
        print(f"  95th percentile response time: {p95_response_time*1000:.2f}ms")
        
        # Performance requirements
        assert successful_requests >= num_requests * 0.95  # 95% success rate
        assert throughput >= 50  # At least 50 requests per second
        assert avg_response_time < 0.5  # Average response time under 500ms
        assert p95_response_time < 1.0  # 95th percentile under 1 second
    
    @pytest.mark.performance
    def test_batch_processing_performance(self, client, test_meters):
        """Test batch processing performance."""
        batch_sizes = [10, 50, 100, 500]
        
        for batch_size in batch_sizes:
            meter = test_meters[0]
            
            # Create batch data
            batch_data = {
                "batch_id": f"PERF_BATCH_{batch_size}",
                "batch_timestamp": datetime.utcnow().isoformat(),
                "meter_data": []
            }
            
            for i in range(batch_size):
                timestamp = datetime.utcnow() - timedelta(minutes=i)
                data = self.create_sample_meter_data(meter.meter_id, timestamp)
                batch_data["meter_data"].append(data)
            
            # Submit batch
            auth_token = f"{meter.meter_id}{'0' * 32}"
            headers = {"Authorization": f"Bearer {auth_token}"}
            
            start_time = time.time()
            response = client.post(
                "/api/v1/meter-data/submit-batch",
                json=batch_data,
                headers=headers
            )
            end_time = time.time()
            
            processing_time = end_time - start_time
            throughput = batch_size / processing_time if processing_time > 0 else 0
            
            print(f"Batch size {batch_size}: {processing_time:.3f}s, {throughput:.1f} records/second")
            
            # Performance assertions
            assert response.status_code == 200
            assert processing_time < batch_size * 0.01  # Less than 10ms per record
            assert throughput >= 100  # At least 100 records per second
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_database_write_performance(self, db_session, test_meters):
        """Test database write performance."""
        num_records = 10000
        batch_size = 1000
        
        meter = test_meters[0]
        base_time = datetime.utcnow() - timedelta(hours=1)
        
        start_time = time.time()
        
        # Insert records in batches
        for batch_start in range(0, num_records, batch_size):
            batch_records = []
            
            for i in range(batch_start, min(batch_start + batch_size, num_records)):
                record = MeterConsumption(
                    meter_id=meter.meter_id,
                    timestamp=base_time + timedelta(seconds=i*15),
                    active_energy_import=1000.0 + i * 0.1,
                    active_power=5.0 + (i % 100) * 0.01,
                    voltage_l1=230.0 + (i % 50) * 0.1,
                    current_l1=20.0 + (i % 30) * 0.1,
                    data_quality_score=0.95
                )
                batch_records.append(record)
            
            db_session.add_all(batch_records)
            db_session.commit()
        
        end_time = time.time()
        total_time = end_time - start_time
        write_throughput = num_records / total_time
        
        print(f"Database write performance:")
        print(f"  Records written: {num_records}")
        print(f"  Total time: {total_time:.2f}s")
        print(f"  Write throughput: {write_throughput:.1f} records/second")
        
        # Performance assertions
        assert write_throughput >= 1000  # At least 1000 records per second
        assert total_time < 30  # Complete within 30 seconds
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_data_processing_performance(self, test_meters, db_session):
        """Test real-time data processing performance."""
        processor = RealTimeDataProcessor()
        await processor.initialize()
        
        num_messages = 1000
        meter = test_meters[0]
        
        # Create test messages
        messages = []
        for i in range(num_messages):
            message = {
                "data": {
                    "meter_id": meter.meter_id,
                    "timestamp": (datetime.utcnow() - timedelta(minutes=i)).isoformat(),
                    "readings": {
                        "active_energy_import": 1000.0 + i * 0.1,
                        "active_power": 5.0 + (i % 100) * 0.01,
                        "voltage_l1": 230.0 + (i % 50) * 0.1
                    },
                    "status": {
                        "tamper_detected": False,
                        "signal_strength": -70.0 - (i % 20),
                        "battery_level": 90.0 - (i % 50) * 0.1
                    }
                }
            }
            messages.append(message)
        
        # Process messages
        start_time = time.time()
        
        for message in messages:
            await processor._process_realtime_message(message)
        
        end_time = time.time()
        processing_time = end_time - start_time
        processing_throughput = num_messages / processing_time
        
        print(f"Data processing performance:")
        print(f"  Messages processed: {num_messages}")
        print(f"  Processing time: {processing_time:.2f}s")
        print(f"  Processing throughput: {processing_throughput:.1f} messages/second")
        
        # Performance assertions
        assert processing_throughput >= 500  # At least 500 messages per second
        assert processing_time < 10  # Complete within 10 seconds
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_time_series_optimization_performance(self, db_session, test_meters):
        """Test time-series optimization performance."""
        # Create large dataset for optimization testing
        num_records = 50000
        meter = test_meters[0]
        base_time = datetime.utcnow() - timedelta(days=30)
        
        # Insert test data
        print("Creating test dataset...")
        batch_size = 5000
        for batch_start in range(0, num_records, batch_size):
            batch_records = []
            
            for i in range(batch_start, min(batch_start + batch_size, num_records)):
                record = MeterConsumption(
                    meter_id=meter.meter_id,
                    timestamp=base_time + timedelta(minutes=i*15),
                    active_energy_import=1000.0 + i * 0.1,
                    active_power=5.0 + (i % 100) * 0.01,
                    voltage_l1=230.0 + (i % 50) * 0.1,
                    current_l1=20.0 + (i % 30) * 0.1,
                    data_quality_score=0.95
                )
                batch_records.append(record)
            
            db_session.add_all(batch_records)
            db_session.commit()
        
        print(f"Created {num_records} test records")
        
        # Test optimization performance
        optimizer = TimeSeriesOptimizer()
        
        start_time = time.time()
        await optimizer._create_hourly_aggregations()
        end_time = time.time()
        
        aggregation_time = end_time - start_time
        
        print(f"Time-series optimization performance:")
        print(f"  Records processed: {num_records}")
        print(f"  Aggregation time: {aggregation_time:.2f}s")
        print(f"  Processing rate: {num_records/aggregation_time:.1f} records/second")
        
        # Performance assertions
        assert aggregation_time < 60  # Complete within 1 minute
        assert num_records/aggregation_time >= 1000  # At least 1000 records per second
    
    @pytest.mark.performance
    def test_memory_usage_under_load(self, client, test_meters):
        """Test memory usage under sustained load."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Submit sustained load
        num_requests = 5000
        meter = test_meters[0]
        
        for i in range(num_requests):
            data = self.create_sample_meter_data(meter.meter_id)
            auth_token = f"{meter.meter_id}{'0' * 32}"
            headers = {"Authorization": f"Bearer {auth_token}"}
            
            response = client.post(
                "/api/v1/meter-data/submit",
                json=data,
                headers=headers
            )
            
            # Check memory every 1000 requests
            if i % 1000 == 0:
                current_memory = process.memory_info().rss / 1024 / 1024  # MB
                memory_increase = current_memory - initial_memory
                
                print(f"Request {i}: Memory usage {current_memory:.1f}MB (+{memory_increase:.1f}MB)")
                
                # Memory should not increase excessively
                assert memory_increase < 500  # Less than 500MB increase
        
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        total_memory_increase = final_memory - initial_memory
        
        print(f"Final memory usage: {final_memory:.1f}MB (+{total_memory_increase:.1f}MB)")
        
        # Final memory check
        assert total_memory_increase < 1000  # Less than 1GB total increase
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_concurrent_meter_processing(self, test_meters, db_session):
        """Test processing data from multiple meters concurrently."""
        processor = RealTimeDataProcessor()
        await processor.initialize()
        
        num_meters = len(test_meters)
        messages_per_meter = 100
        
        # Create messages for all meters
        all_messages = []
        for meter in test_meters:
            for i in range(messages_per_meter):
                message = {
                    "data": {
                        "meter_id": meter.meter_id,
                        "timestamp": (datetime.utcnow() - timedelta(minutes=i)).isoformat(),
                        "readings": {
                            "active_energy_import": 1000.0 + i * 0.1,
                            "active_power": 5.0 + (i % 100) * 0.01,
                            "voltage_l1": 230.0 + (i % 50) * 0.1
                        },
                        "status": {
                            "tamper_detected": False,
                            "signal_strength": -70.0 - (i % 20),
                            "battery_level": 90.0 - (i % 50) * 0.1
                        }
                    }
                }
                all_messages.append(message)
        
        # Process all messages concurrently
        start_time = time.time()
        
        tasks = [
            processor._process_realtime_message(message) 
            for message in all_messages
        ]
        await asyncio.gather(*tasks)
        
        end_time = time.time()
        processing_time = end_time - start_time
        total_messages = num_meters * messages_per_meter
        throughput = total_messages / processing_time
        
        print(f"Concurrent processing performance:")
        print(f"  Meters: {num_meters}")
        print(f"  Messages per meter: {messages_per_meter}")
        print(f"  Total messages: {total_messages}")
        print(f"  Processing time: {processing_time:.2f}s")
        print(f"  Throughput: {throughput:.1f} messages/second")
        
        # Performance assertions
        assert throughput >= 200  # At least 200 messages per second
        assert processing_time < 30  # Complete within 30 seconds
    
    @pytest.mark.performance
    def test_api_response_time_consistency(self, client, test_meters):
        """Test API response time consistency."""
        num_requests = 100
        meter = test_meters[0]
        response_times = []
        
        auth_token = f"{meter.meter_id}{'0' * 32}"
        headers = {"Authorization": f"Bearer {auth_token}"}
        
        for i in range(num_requests):
            data = self.create_sample_meter_data(meter.meter_id)
            
            start_time = time.time()
            response = client.post(
                "/api/v1/meter-data/submit",
                json=data,
                headers=headers
            )
            end_time = time.time()
            
            if response.status_code == 200:
                response_times.append(end_time - start_time)
        
        # Calculate statistics
        avg_time = statistics.mean(response_times)
        median_time = statistics.median(response_times)
        std_dev = statistics.stdev(response_times)
        min_time = min(response_times)
        max_time = max(response_times)
        
        print(f"Response time consistency:")
        print(f"  Average: {avg_time*1000:.2f}ms")
        print(f"  Median: {median_time*1000:.2f}ms")
        print(f"  Std Dev: {std_dev*1000:.2f}ms")
        print(f"  Min: {min_time*1000:.2f}ms")
        print(f"  Max: {max_time*1000:.2f}ms")
        
        # Consistency assertions
        assert avg_time < 0.2  # Average under 200ms
        assert std_dev < 0.1   # Standard deviation under 100ms
        assert max_time < 1.0  # No request over 1 second