"""
Real-time data processing pipeline for meter data.
Implements message queue consumers and data processing workflows.
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pika
from pika.adapters.asyncio_connection import AsyncioConnection
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db
from app.db.redis import get_redis
from app.models.meter import MeterConsumption, MeterStatus, Meter, SensorData, DataTransmissionLog
from app.services.message_queue import MessageQueueService
from app.services.data_validator import DataValidator

logger = get_logger("edg.services.data_processor")


class RealTimeDataProcessor:
    """
    Processes meter data in real-time from message queues.
    Implements data validation, quality checks, and time-series optimization.
    """
    
    def __init__(self):
        self.message_queue = MessageQueueService()
        self.data_validator = DataValidator()
        self.redis_client = None
        self.processing_stats = {
            'processed_count': 0,
            'error_count': 0,
            'last_processed': None
        }
    
    async def initialize(self):
        """Initialize the data processor."""
        try:
            await self.message_queue.initialize()
            self.redis_client = await get_redis()
            logger.info("Real-time data processor initialized")
        except Exception as e:
            logger.error(f"Failed to initialize data processor: {str(e)}")
            raise
    
    async def start_processing(self):
        """Start the real-time data processing pipeline."""
        try:
            # Start message queue consumers
            await asyncio.gather(
                self._consume_realtime_data(),
                self._consume_batch_data(),
                self._consume_fraud_detection_data(),
                self._process_data_quality_monitoring()
            )
        except Exception as e:
            logger.error(f"Error in data processing pipeline: {str(e)}")
            raise
    
    async def _consume_realtime_data(self):
        """Consume real-time meter data messages."""
        try:
            connection = self.message_queue.connection
            channel = connection.channel()
            
            def callback(ch, method, properties, body):
                try:
                    message = json.loads(body)
                    asyncio.create_task(self._process_realtime_message(message))
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as e:
                    logger.error(f"Error processing real-time message: {str(e)}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
            channel.basic_consume(
                queue=self.message_queue.queues['real_time_processing'],
                on_message_callback=callback
            )
            
            logger.info("Started consuming real-time data messages")
            channel.start_consuming()
            
        except Exception as e:
            logger.error(f"Error in real-time data consumer: {str(e)}")
            raise
    
    async def _process_realtime_message(self, message: Dict[str, Any]):
        """Process individual real-time meter data message."""
        try:
            data = message.get('data', {})
            meter_id = data.get('meter_id')
            
            if not meter_id:
                logger.warning("Received message without meter_id")
                return
            
            # Update processing statistics
            await self._update_processing_stats(meter_id)
            
            # Perform real-time data quality checks
            quality_result = await self._perform_quality_checks(data)
            
            # Store processed data in time-series optimized format
            await self._store_optimized_data(data, quality_result)
            
            # Trigger real-time alerts if needed
            await self._check_realtime_alerts(data, quality_result)
            
            # Update Redis cache for fast access
            await self._update_realtime_cache(data)
            
            self.processing_stats['processed_count'] += 1
            self.processing_stats['last_processed'] = datetime.utcnow()
            
            logger.debug(f"Processed real-time data for meter {meter_id}")
            
        except Exception as e:
            logger.error(f"Error processing real-time message: {str(e)}")
            self.processing_stats['error_count'] += 1
    
    async def _consume_batch_data(self):
        """Consume batch processing messages."""
        try:
            connection = self.message_queue.connection
            channel = connection.channel()
            
            def callback(ch, method, properties, body):
                try:
                    message = json.loads(body)
                    asyncio.create_task(self._process_batch_message(message))
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as e:
                    logger.error(f"Error processing batch message: {str(e)}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
            channel.basic_consume(
                queue=self.message_queue.queues['batch_processing'],
                on_message_callback=callback
            )
            
            logger.info("Started consuming batch data messages")
            
        except Exception as e:
            logger.error(f"Error in batch data consumer: {str(e)}")
            raise
    
    async def _process_batch_message(self, message: Dict[str, Any]):
        """Process batch completion messages."""
        try:
            batch_id = message.get('data', {}).get('batch_id')
            processed_count = message.get('data', {}).get('processed_count', 0)
            failed_count = message.get('data', {}).get('failed_count', 0)
            
            # Update batch processing statistics
            await self._update_batch_stats(batch_id, processed_count, failed_count)
            
            # Trigger batch completion analytics
            await self._trigger_batch_analytics(message.get('data', {}))
            
            logger.info(f"Processed batch completion for {batch_id}: {processed_count} success, {failed_count} failed")
            
        except Exception as e:
            logger.error(f"Error processing batch message: {str(e)}")
    
    async def _consume_fraud_detection_data(self):
        """Consume fraud detection messages."""
        try:
            connection = self.message_queue.connection
            channel = connection.channel()
            
            def callback(ch, method, properties, body):
                try:
                    message = json.loads(body)
                    asyncio.create_task(self._process_fraud_detection_message(message))
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as e:
                    logger.error(f"Error processing fraud detection message: {str(e)}")
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            
            channel.basic_consume(
                queue=self.message_queue.queues['fraud_detection'],
                on_message_callback=callback
            )
            
            logger.info("Started consuming fraud detection messages")
            
        except Exception as e:
            logger.error(f"Error in fraud detection consumer: {str(e)}")
            raise
    
    async def _process_fraud_detection_message(self, message: Dict[str, Any]):
        """Process fraud detection messages."""
        try:
            data = message.get('data', {})
            meter_id = data.get('meter_id')
            
            # Perform advanced fraud detection analysis
            fraud_indicators = await self._analyze_fraud_indicators(data)
            
            if fraud_indicators['risk_score'] > 0.7:
                # High fraud risk - generate alert
                await self.message_queue.publish_fraud_alert({
                    'meter_id': meter_id,
                    'risk_score': fraud_indicators['risk_score'],
                    'indicators': fraud_indicators['indicators'],
                    'timestamp': datetime.utcnow().isoformat(),
                    'severity': 'high' if fraud_indicators['risk_score'] > 0.9 else 'medium'
                })
            
            logger.debug(f"Processed fraud detection for meter {meter_id}, risk score: {fraud_indicators['risk_score']}")
            
        except Exception as e:
            logger.error(f"Error processing fraud detection message: {str(e)}")
    
    async def _perform_quality_checks(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Perform comprehensive data quality checks."""
        try:
            meter_id = data.get('meter_id')
            readings = data.get('readings', {})
            timestamp_str = data.get('timestamp')
            
            if timestamp_str:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            else:
                timestamp = datetime.utcnow()
            
            # Use data validator for quality checks
            from app.models.meter import MeterReadingData
            reading_data = MeterReadingData(**readings)
            
            validation_result = await self.data_validator.validate_meter_reading(
                meter_id, reading_data, timestamp
            )
            
            return {
                'quality_score': validation_result.quality_score,
                'is_valid': validation_result.is_valid,
                'flags': validation_result.flags,
                'errors': validation_result.errors,
                'warnings': validation_result.warnings
            }
            
        except Exception as e:
            logger.error(f"Error in quality checks: {str(e)}")
            return {
                'quality_score': 0.0,
                'is_valid': False,
                'flags': {'processing_error': True},
                'errors': [str(e)],
                'warnings': []
            }
    
    async def _store_optimized_data(self, data: Dict[str, Any], quality_result: Dict[str, Any]):
        """Store data in time-series optimized format."""
        try:
            db = next(get_db())
            
            meter_id = data.get('meter_id')
            readings = data.get('readings', {})
            timestamp_str = data.get('timestamp')
            
            if timestamp_str:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            else:
                timestamp = datetime.utcnow()
            
            # Check if data already exists (prevent duplicates)
            existing = db.query(MeterConsumption).filter(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp == timestamp
            ).first()
            
            if existing:
                logger.warning(f"Duplicate data detected for meter {meter_id} at {timestamp}")
                return
            
            # Log data transmission
            transmission_log = DataTransmissionLog(
                meter_id=meter_id,
                transmission_time=timestamp,
                transmission_protocol='message_queue',
                success_flag=True,
                processing_time_ms=int((datetime.utcnow() - timestamp).total_seconds() * 1000)
            )
            db.add(transmission_log)
            
            # Store enhanced sensor data
            sensor_readings = [
                ('active_energy_import', readings.get('active_energy_import'), 'kWh'),
                ('active_power', readings.get('active_power'), 'kW'),
                ('voltage_l1', readings.get('voltage_l1'), 'V'),
                ('current_l1', readings.get('current_l1'), 'A'),
                ('frequency', readings.get('frequency'), 'Hz'),
                ('power_factor', readings.get('power_factor'), 'ratio')
            ]
            
            for param_name, param_value, unit in sensor_readings:
                if param_value is not None:
                    sensor_record = SensorData(
                        time=timestamp,
                        meter_id=meter_id,
                        parameter_name=param_name,
                        parameter_value=param_value,
                        data_quality=1 if quality_result.get('is_valid', True) else 0,
                        unit=unit,
                        anomaly_score=1.0 - quality_result.get('quality_score', 1.0)
                    )
                    db.add(sensor_record)
            
            # Create optimized consumption record
            consumption_record = MeterConsumption(
                meter_id=meter_id,
                timestamp=timestamp,
                active_energy_import=readings.get('active_energy_import', 0),
                active_energy_export=readings.get('active_energy_export', 0),
                reactive_energy_import=readings.get('reactive_energy_import', 0),
                reactive_energy_export=readings.get('reactive_energy_export', 0),
                active_power=readings.get('active_power'),
                reactive_power=readings.get('reactive_power'),
                apparent_power=readings.get('apparent_power'),
                power_factor=readings.get('power_factor'),
                frequency=readings.get('frequency'),
                voltage_l1=readings.get('voltage_l1'),
                voltage_l2=readings.get('voltage_l2'),
                voltage_l3=readings.get('voltage_l3'),
                current_l1=readings.get('current_l1'),
                current_l2=readings.get('current_l2'),
                current_l3=readings.get('current_l3'),
                data_quality_score=quality_result['quality_score'],
                is_estimated=not quality_result['is_valid'],
                validation_flags=quality_result['flags']
            )
            
            db.add(consumption_record)
            db.commit()
            
            # Store status data if available
            status_data = data.get('status', {})
            if status_data:
                status_record = MeterStatus(
                    meter_id=meter_id,
                    timestamp=timestamp,
                    tamper_detected=status_data.get('tamper_detected', False),
                    tamper_type=status_data.get('tamper_type'),
                    signal_strength=status_data.get('signal_strength'),
                    communication_errors=status_data.get('communication_errors', 0),
                    battery_level=status_data.get('battery_level'),
                    internal_temperature=status_data.get('internal_temperature'),
                    memory_usage=status_data.get('memory_usage'),
                    diagnostic_flags=status_data.get('diagnostic_flags'),
                    error_codes=status_data.get('error_codes')
                )
                db.add(status_record)
                db.commit()
            
            db.close()
            
        except Exception as e:
            logger.error(f"Error storing optimized data: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _check_realtime_alerts(self, data: Dict[str, Any], quality_result: Dict[str, Any]):
        """Check for real-time alert conditions."""
        try:
            meter_id = data.get('meter_id')
            readings = data.get('readings', {})
            
            alerts = []
            
            # Check for tamper detection
            status_data = data.get('status', {})
            if status_data.get('tamper_detected'):
                alerts.append({
                    'type': 'tamper_detected',
                    'severity': 'high',
                    'message': f"Tamper detected on meter {meter_id}",
                    'data': status_data
                })
            
            # Check for power quality issues
            voltage_l1 = readings.get('voltage_l1')
            if voltage_l1 and (voltage_l1 < 200 or voltage_l1 > 250):
                alerts.append({
                    'type': 'voltage_anomaly',
                    'severity': 'medium',
                    'message': f"Voltage anomaly on meter {meter_id}: {voltage_l1}V",
                    'data': {'voltage': voltage_l1}
                })
            
            # Check for communication issues
            if status_data.get('signal_strength', 0) < -90:
                alerts.append({
                    'type': 'poor_signal',
                    'severity': 'low',
                    'message': f"Poor signal strength on meter {meter_id}",
                    'data': {'signal_strength': status_data.get('signal_strength')}
                })
            
            # Check data quality
            if quality_result['quality_score'] < 0.5:
                alerts.append({
                    'type': 'data_quality',
                    'severity': 'medium',
                    'message': f"Poor data quality from meter {meter_id}",
                    'data': quality_result
                })
            
            # Publish alerts
            for alert in alerts:
                await self.message_queue.publish_fraud_alert({
                    'meter_id': meter_id,
                    'alert_type': alert['type'],
                    'severity': alert['severity'],
                    'message': alert['message'],
                    'data': alert['data'],
                    'timestamp': datetime.utcnow().isoformat()
                })
            
        except Exception as e:
            logger.error(f"Error checking real-time alerts: {str(e)}")
    
    async def _update_realtime_cache(self, data: Dict[str, Any]):
        """Update Redis cache with latest meter data."""
        try:
            if not self.redis_client:
                return
            
            meter_id = data.get('meter_id')
            cache_key = f"meter:latest:{meter_id}"
            
            # Store latest reading in Redis with 1-hour expiration
            await self.redis_client.setex(
                cache_key,
                3600,  # 1 hour
                json.dumps({
                    'timestamp': data.get('timestamp'),
                    'readings': data.get('readings', {}),
                    'status': data.get('status', {}),
                    'cached_at': datetime.utcnow().isoformat()
                })
            )
            
        except Exception as e:
            logger.error(f"Error updating real-time cache: {str(e)}")
    
    async def _update_processing_stats(self, meter_id: str):
        """Update processing statistics."""
        try:
            if not self.redis_client:
                return
            
            stats_key = f"processing:stats:{meter_id}"
            current_time = datetime.utcnow()
            
            # Update meter-specific stats
            await self.redis_client.hincrby(stats_key, "total_processed", 1)
            await self.redis_client.hset(stats_key, "last_processed", current_time.isoformat())
            await self.redis_client.expire(stats_key, 86400)  # 24 hours
            
            # Update global stats
            global_stats_key = "processing:stats:global"
            await self.redis_client.hincrby(global_stats_key, "total_processed", 1)
            await self.redis_client.hset(global_stats_key, "last_processed", current_time.isoformat())
            
        except Exception as e:
            logger.error(f"Error updating processing stats: {str(e)}")
    
    async def _update_batch_stats(self, batch_id: str, processed_count: int, failed_count: int):
        """Update batch processing statistics."""
        try:
            if not self.redis_client:
                return
            
            batch_stats_key = f"batch:stats:{batch_id}"
            
            await self.redis_client.hset(batch_stats_key, mapping={
                "processed_count": processed_count,
                "failed_count": failed_count,
                "completion_time": datetime.utcnow().isoformat()
            })
            await self.redis_client.expire(batch_stats_key, 604800)  # 7 days
            
        except Exception as e:
            logger.error(f"Error updating batch stats: {str(e)}")
    
    async def _analyze_fraud_indicators(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze data for fraud indicators."""
        try:
            indicators = []
            risk_score = 0.0
            
            readings = data.get('readings', {})
            status_data = data.get('status', {})
            
            # Check for tamper detection
            if status_data.get('tamper_detected'):
                indicators.append('tamper_detected')
                risk_score += 0.8
            
            # Check for unusual consumption patterns
            active_power = readings.get('active_power', 0)
            if active_power > 50:  # Very high power consumption
                indicators.append('high_consumption')
                risk_score += 0.3
            elif active_power == 0:  # No consumption (possible bypass)
                indicators.append('zero_consumption')
                risk_score += 0.4
            
            # Check for voltage anomalies
            voltage_l1 = readings.get('voltage_l1', 0)
            if voltage_l1 < 180 or voltage_l1 > 280:
                indicators.append('voltage_anomaly')
                risk_score += 0.2
            
            # Check for communication anomalies
            if status_data.get('communication_errors', 0) > 10:
                indicators.append('communication_issues')
                risk_score += 0.1
            
            return {
                'risk_score': min(1.0, risk_score),
                'indicators': indicators
            }
            
        except Exception as e:
            logger.error(f"Error analyzing fraud indicators: {str(e)}")
            return {'risk_score': 0.0, 'indicators': []}
    
    async def _trigger_batch_analytics(self, batch_data: Dict[str, Any]):
        """Trigger analytics processing for completed batch."""
        try:
            await self.message_queue.publish_analytics_data({
                'type': 'batch_completion',
                'batch_id': batch_data.get('batch_id'),
                'processed_count': batch_data.get('processed_count'),
                'failed_count': batch_data.get('failed_count'),
                'completion_time': datetime.utcnow().isoformat()
            })
            
        except Exception as e:
            logger.error(f"Error triggering batch analytics: {str(e)}")
    
    async def _process_data_quality_monitoring(self):
        """Monitor overall data quality and system health."""
        try:
            while True:
                await asyncio.sleep(300)  # Run every 5 minutes
                
                # Check processing statistics
                if self.redis_client:
                    global_stats = await self.redis_client.hgetall("processing:stats:global")
                    
                    if global_stats:
                        total_processed = int(global_stats.get(b'total_processed', 0))
                        last_processed_str = global_stats.get(b'last_processed')
                        
                        if last_processed_str:
                            last_processed = datetime.fromisoformat(last_processed_str.decode())
                            time_since_last = datetime.utcnow() - last_processed
                            
                            if time_since_last > timedelta(minutes=10):
                                logger.warning("No data processed in the last 10 minutes")
                        
                        logger.info(f"Processing stats: {total_processed} total processed")
                
        except Exception as e:
            logger.error(f"Error in data quality monitoring: {str(e)}")


# Global data processor instance
_data_processor = RealTimeDataProcessor()


async def start_data_processing():
    """Start the real-time data processing pipeline."""
    await _data_processor.initialize()
    await _data_processor.start_processing()


async def get_processing_stats() -> Dict[str, Any]:
    """Get current processing statistics."""
    return _data_processor.processing_stats