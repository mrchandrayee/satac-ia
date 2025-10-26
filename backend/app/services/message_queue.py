"""
Message queue service for real-time data processing.
Implements RabbitMQ integration for meter data processing pipeline.
"""

import asyncio
import json
from typing import Dict, Any, Optional
from datetime import datetime
import pika
from pika.exchange_type import ExchangeType

from app.core.config import settings
from app.core.logging import get_logger
from app.db.rabbitmq import connect_to_rabbitmq

logger = get_logger("edg.services.message_queue")

logger = get_logger("edg.services.message_queue")


class MessageQueueService:
    """
    Handles message queue operations for meter data processing.
    Publishes meter data to various processing queues.
    """
    
    def __init__(self):
        self.channel = None
        self.exchanges = {
            'meter_data': 'meter.data.exchange',
            'alerts': 'alerts.exchange',
            'analytics': 'analytics.exchange'
        }
        self.queues = {
            'real_time_processing': 'meter.data.realtime',
            'batch_processing': 'meter.data.batch',
            'fraud_detection': 'fraud.detection',
            'analytics_preparation': 'analytics.preparation',
            'alert_generation': 'alerts.generation'
        }
    
    async def initialize(self):
        """Initialize message queue connection and declare exchanges/queues."""
        try:
            # Import channel dynamically to get the current value
            from app.db.rabbitmq import channel as rabbit_channel
            
            self.channel = rabbit_channel
            
            if not self.channel:
                # If channel is not available, connect synchronously
                connect_to_rabbitmq()
                from app.db.rabbitmq import channel as rabbit_channel
                self.channel = rabbit_channel
            
            # Declare exchanges and queues in thread pool
            await asyncio.to_thread(self._declare_exchanges_and_queues)
            
            logger.info("Message queue service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize message queue service: {str(e)}")
            raise
    
    def _declare_exchanges_and_queues(self):
        """Declare exchanges and queues synchronously."""
        # Declare exchanges
        for exchange_name in self.exchanges.values():
            self.channel.exchange_declare(
                exchange=exchange_name,
                exchange_type='topic',
                durable=True
            )
        
        # Declare queues
        for queue_name in self.queues.values():
            self.channel.queue_declare(queue=queue_name, durable=True)
        
        # Bind queues to exchanges
        self._setup_queue_bindings()
    
    def _setup_queue_bindings(self):
        """Set up queue bindings to exchanges with routing keys."""
        bindings = [
            # Real-time processing
            {
                'queue': self.queues['real_time_processing'],
                'exchange': self.exchanges['meter_data'],
                'routing_key': 'meter.data.realtime'
            },
            # Batch processing
            {
                'queue': self.queues['batch_processing'],
                'exchange': self.exchanges['meter_data'],
                'routing_key': 'meter.data.batch'
            },
            # Fraud detection
            {
                'queue': self.queues['fraud_detection'],
                'exchange': self.exchanges['meter_data'],
                'routing_key': 'meter.data.fraud'
            },
            # Analytics preparation
            {
                'queue': self.queues['analytics_preparation'],
                'exchange': self.exchanges['analytics'],
                'routing_key': 'analytics.preparation'
            },
            # Alert generation
            {
                'queue': self.queues['alert_generation'],
                'exchange': self.exchanges['alerts'],
                'routing_key': 'alerts.generate'
            }
        ]
        
        for binding in bindings:
            self.channel.queue_bind(
                exchange=binding['exchange'],
                queue=binding['queue'],
                routing_key=binding['routing_key']
            )
    
    def _publish_message_sync(self, exchange: str, routing_key: str, body: str, properties: pika.BasicProperties):
        """Synchronous message publishing."""
        self.channel.basic_publish(
            exchange=exchange,
            routing_key=routing_key,
            body=body,
            properties=properties
        )
    
    async def publish_meter_data(self, data: Dict[str, Any], routing_key: str = 'meter.data.realtime'):
        """
        Publish meter data to the processing pipeline.
        
        Args:
            data: Meter data dictionary
            routing_key: Routing key for message routing
        """
        try:
            if not self.channel:
                await self.initialize()
            
            # Prepare message
            message = {
                'timestamp': datetime.utcnow().isoformat(),
                'data': data,
                'source': 'meter_data_api'
            }
            
            # Publish message in thread pool
            await asyncio.to_thread(
                self._publish_message_sync,
                self.exchanges['meter_data'],
                routing_key,
                json.dumps(message),
                pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                    content_type='application/json',
                    timestamp=int(datetime.utcnow().timestamp())
                )
            )
            
            logger.debug(f"Published meter data message with routing key: {routing_key}")
            
        except Exception as e:
            logger.error(f"Failed to publish meter data: {str(e)}")
            raise
    
    async def publish_batch_completion(self, batch_info: Dict[str, Any]):
        """
        Publish batch processing completion event.
        
        Args:
            batch_info: Batch processing information
        """
        try:
            await self.publish_meter_data(batch_info, 'meter.data.batch.completed')
            logger.info(f"Published batch completion for batch {batch_info.get('batch_id')}")
            
        except Exception as e:
            logger.error(f"Failed to publish batch completion: {str(e)}")
            raise
    
    async def publish_fraud_alert(self, alert_data: Dict[str, Any]):
        """
        Publish fraud detection alert.
        
        Args:
            alert_data: Fraud alert information
        """
        try:
            if not self.channel:
                await self.initialize()
            
            message = {
                'timestamp': datetime.utcnow().isoformat(),
                'alert_type': 'fraud_detection',
                'data': alert_data,
                'priority': 'high'
            }
            
            await asyncio.to_thread(
                self._publish_message_sync,
                self.exchanges['alerts'],
                'alerts.fraud',
                json.dumps(message),
                pika.BasicProperties(
                    delivery_mode=2,
                    content_type='application/json',
                    priority=9  # High priority for fraud alerts
                )
            )
            
            logger.warning(f"Published fraud alert for meter {alert_data.get('meter_id')}")
            
        except Exception as e:
            logger.error(f"Failed to publish fraud alert: {str(e)}")
            raise
    
    async def publish_analytics_data(self, analytics_data: Dict[str, Any]):
        """
        Publish data for analytics processing.
        
        Args:
            analytics_data: Data for analytics processing
        """
        try:
            if not self.channel:
                await self.initialize()
            
            message = {
                'timestamp': datetime.utcnow().isoformat(),
                'data': analytics_data,
                'processing_type': 'analytics'
            }
            
            await asyncio.to_thread(
                self._publish_message_sync,
                self.exchanges['analytics'],
                'analytics.preparation',
                json.dumps(message),
                pika.BasicProperties(
                    delivery_mode=2,
                    content_type='application/json'
                )
            )
            
            logger.debug("Published analytics data for processing")
            
        except Exception as e:
            logger.error(f"Failed to publish analytics data: {str(e)}")
            raise
    
    def close(self):
        """Close message queue connection."""
        try:
            if self.channel and not self.channel.is_closed:
                self.channel.close()
            if self.connection and not self.connection.is_closed:
                self.connection.close()
            logger.info("Message queue connection closed")
        except Exception as e:
            logger.error(f"Error closing message queue connection: {str(e)}")


# Global message queue service instance
_message_queue_service = MessageQueueService()


async def publish_meter_data(data: Dict[str, Any], routing_key: str = 'meter.data.realtime'):
    """
    Convenience function to publish meter data.
    
    Args:
        data: Meter data dictionary
        routing_key: Routing key for message routing
    """
    await _message_queue_service.publish_meter_data(data, routing_key)


async def publish_batch_completion(batch_info: Dict[str, Any]):
    """
    Convenience function to publish batch completion.
    
    Args:
        batch_info: Batch processing information
    """
    await _message_queue_service.publish_batch_completion(batch_info)


async def publish_fraud_alert(alert_data: Dict[str, Any]):
    """
    Convenience function to publish fraud alert.
    
    Args:
        alert_data: Fraud alert information
    """
    await _message_queue_service.publish_fraud_alert(alert_data)


async def publish_analytics_data(analytics_data: Dict[str, Any]):
    """
    Convenience function to publish analytics data.
    
    Args:
        analytics_data: Data for analytics processing
    """
    await _message_queue_service.publish_analytics_data(analytics_data)


async def initialize_message_queue():
    """Initialize the global message queue service."""
    await _message_queue_service.initialize()


def close_message_queue():
    """Close the global message queue service."""
    _message_queue_service.close()