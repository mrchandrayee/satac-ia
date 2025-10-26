import pika
import asyncio
from pika.adapters.asyncio_connection import AsyncioConnection
from typing import Callable, Any
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger("satac.database.rabbitmq")

# Global connection and channel
connection = None
channel = None


def connect_to_rabbitmq():
    """Create RabbitMQ connection."""
    global connection, channel
    try:
        parameters = pika.URLParameters(settings.rabbitmq_url)
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()
        
        # Declare exchanges and queues for SATAC-IA
        declare_queues()
        
        logger.info("Connected to RabbitMQ successfully")
    except Exception as e:
        logger.error("Failed to connect to RabbitMQ", error=str(e))
        raise


def declare_queues():
    """Declare necessary queues for SATAC-IA system."""
    if not channel:
        return
    
    # Meter data processing queue
    channel.queue_declare(queue='meter_data_processing', durable=True)
    
    # Fraud detection queue
    channel.queue_declare(queue='fraud_detection', durable=True)
    
    # Notification queue
    channel.queue_declare(queue='notifications', durable=True)
    
    # Maintenance alerts queue
    channel.queue_declare(queue='maintenance_alerts', durable=True)
    
    # Analytics processing queue
    channel.queue_declare(queue='analytics_processing', durable=True)


def close_rabbitmq_connection():
    """Close RabbitMQ connection."""
    global connection
    if connection and not connection.is_closed:
        connection.close()
        logger.info("Disconnected from RabbitMQ")


def publish_message(queue_name: str, message: dict):
    """Publish message to queue."""
    if not channel:
        logger.error("RabbitMQ channel not available")
        return False
    
    try:
        channel.basic_publish(
            exchange='',
            routing_key=queue_name,
            body=str(message),
            properties=pika.BasicProperties(delivery_mode=2)  # Make message persistent
        )
        logger.info(f"Message published to {queue_name}")
        return True
    except Exception as e:
        logger.error(f"Failed to publish message to {queue_name}", error=str(e))
        return False


def consume_messages(queue_name: str, callback: Callable[[Any, Any, Any, bytes], None]):
    """Consume messages from queue."""
    if not channel:
        logger.error("RabbitMQ channel not available")
        return
    
    try:
        channel.basic_consume(
            queue=queue_name,
            on_message_callback=callback,
            auto_ack=True
        )
        logger.info(f"Started consuming from {queue_name}")
        channel.start_consuming()
    except Exception as e:
        logger.error(f"Failed to consume from {queue_name}", error=str(e))

        
async def get_rabbitmq_connection():
    """Create async RabbitMQ connection."""
    try:
        parameters = pika.URLParameters(settings.rabbitmq_url)
        connection = await AsyncioConnection(parameters)
        logger.info("Connected to RabbitMQ asynchronously")
        return connection
    except Exception as e:
        logger.error("Failed to connect to RabbitMQ", error=str(e))
        raise