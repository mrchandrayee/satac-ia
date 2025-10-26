"""
SMS notification service for customer alerts and notifications.
Integrates with SMS gateway providers for reliable message delivery.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.models.alert import NotificationStatus, NotificationChannel
from app.services.notifications.base import BaseNotificationService, NotificationResult


logger = logging.getLogger(__name__)


class SMSProvider(str, Enum):
    """Supported SMS gateway providers."""
    TWILIO = "twilio"
    ORANGE_SMS = "orange_sms"
    MTN_SMS = "mtn_sms"
    CELLCOM_SMS = "cellcom_sms"


@dataclass
class SMSConfig:
    """SMS service configuration."""
    provider: SMSProvider
    api_url: str
    api_key: str
    sender_id: str
    max_message_length: int = 160
    retry_attempts: int = 3
    retry_delay: int = 30  # seconds


class SMSMessage(BaseModel):
    """SMS message model."""
    recipient: str = Field(..., description="Phone number in international format")
    message: str = Field(..., max_length=160, description="SMS message content")
    sender_id: Optional[str] = Field(None, description="Sender ID")
    reference_id: Optional[str] = Field(None, description="Internal reference ID")
    scheduled_at: Optional[datetime] = Field(None, description="Scheduled delivery time")
    priority: int = Field(1, ge=1, le=5, description="Message priority (1=highest)")


class SMSResponse(BaseModel):
    """SMS gateway response model."""
    success: bool
    message_id: Optional[str] = None
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    cost: Optional[float] = None
    parts: int = 1


class SMSService(BaseNotificationService):
    """SMS notification service implementation."""
    
    def __init__(self, config: SMSConfig):
        """Initialize SMS service with configuration."""
        self.config = config
        self.client = httpx.AsyncClient(timeout=30.0)
        self.channel = NotificationChannel.SMS
        
        # Provider-specific configurations
        self.provider_configs = {
            SMSProvider.TWILIO: {
                "auth_header": "Authorization",
                "auth_format": "Bearer {api_key}",
                "endpoint": "/messages",
                "method": "POST"
            },
            SMSProvider.ORANGE_SMS: {
                "auth_header": "X-API-Key",
                "auth_format": "{api_key}",
                "endpoint": "/sms/send",
                "method": "POST"
            },
            SMSProvider.MTN_SMS: {
                "auth_header": "Authorization",
                "auth_format": "Bearer {api_key}",
                "endpoint": "/v1/sms",
                "method": "POST"
            },
            SMSProvider.CELLCOM_SMS: {
                "auth_header": "X-Auth-Token",
                "auth_format": "{api_key}",
                "endpoint": "/api/sms/send",
                "method": "POST"
            }
        }
    
    async def send_notification(
        self,
        recipient: str,
        message: str,
        subject: Optional[str] = None,
        template_vars: Optional[Dict[str, Any]] = None,
        priority: int = 1,
        reference_id: Optional[str] = None
    ) -> NotificationResult:
        """
        Send SMS notification to recipient.
        
        Args:
            recipient: Phone number in international format (+224XXXXXXXXX)
            message: SMS message content
            subject: Not used for SMS (ignored)
            template_vars: Variables for message templating
            priority: Message priority (1=highest, 5=lowest)
            reference_id: Internal reference for tracking
            
        Returns:
            NotificationResult with delivery status and details
        """
        try:
            # Validate phone number format
            if not self._validate_phone_number(recipient):
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="INVALID_PHONE",
                    error_message=f"Invalid phone number format: {recipient}"
                )
            
            # Apply template variables if provided
            if template_vars:
                message = self._apply_template_variables(message, template_vars)
            
            # Truncate message if too long
            if len(message) > self.config.max_message_length:
                message = message[:self.config.max_message_length - 3] + "..."
                logger.warning(f"SMS message truncated for {recipient}")
            
            # Create SMS message
            sms_message = SMSMessage(
                recipient=recipient,
                message=message,
                sender_id=self.config.sender_id,
                reference_id=reference_id,
                priority=priority
            )
            
            # Send SMS through provider
            response = await self._send_sms(sms_message)
            
            if response.success:
                logger.info(f"SMS sent successfully to {recipient}, ID: {response.message_id}")
                return NotificationResult(
                    success=True,
                    status=NotificationStatus.SENT,
                    external_id=response.message_id,
                    provider_response=response.dict()
                )
            else:
                logger.error(f"SMS failed to {recipient}: {response.error_message}")
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code=response.error_code,
                    error_message=response.error_message,
                    provider_response=response.dict()
                )
                
        except Exception as e:
            logger.exception(f"SMS service error for {recipient}")
            return NotificationResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="SMS_SERVICE_ERROR",
                error_message=str(e)
            )
    
    async def _send_sms(self, sms_message: SMSMessage) -> SMSResponse:
        """Send SMS through configured provider."""
        provider_config = self.provider_configs[self.config.provider]
        
        # Prepare request
        url = f"{self.config.api_url}{provider_config['endpoint']}"
        headers = {
            "Content-Type": "application/json",
            provider_config["auth_header"]: provider_config["auth_format"].format(
                api_key=self.config.api_key
            )
        }
        
        # Provider-specific payload formatting
        payload = self._format_provider_payload(sms_message)
        
        # Send request with retries
        for attempt in range(self.config.retry_attempts):
            try:
                response = await self.client.post(url, json=payload, headers=headers)
                
                if response.status_code == 200:
                    return self._parse_provider_response(response.json())
                elif response.status_code == 429:  # Rate limited
                    if attempt < self.config.retry_attempts - 1:
                        await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                        continue
                else:
                    return SMSResponse(
                        success=False,
                        status="failed",
                        error_code=f"HTTP_{response.status_code}",
                        error_message=response.text
                    )
                    
            except httpx.TimeoutException:
                if attempt < self.config.retry_attempts - 1:
                    await asyncio.sleep(self.config.retry_delay)
                    continue
                return SMSResponse(
                    success=False,
                    status="failed",
                    error_code="TIMEOUT",
                    error_message="Request timeout"
                )
            except Exception as e:
                if attempt < self.config.retry_attempts - 1:
                    await asyncio.sleep(self.config.retry_delay)
                    continue
                return SMSResponse(
                    success=False,
                    status="failed",
                    error_code="REQUEST_ERROR",
                    error_message=str(e)
                )
        
        return SMSResponse(
            success=False,
            status="failed",
            error_code="MAX_RETRIES_EXCEEDED",
            error_message="Maximum retry attempts exceeded"
        )
    
    def _format_provider_payload(self, sms_message: SMSMessage) -> Dict[str, Any]:
        """Format SMS payload for specific provider."""
        if self.config.provider == SMSProvider.TWILIO:
            return {
                "To": sms_message.recipient,
                "From": sms_message.sender_id,
                "Body": sms_message.message
            }
        elif self.config.provider == SMSProvider.ORANGE_SMS:
            return {
                "recipient": sms_message.recipient,
                "sender": sms_message.sender_id,
                "message": sms_message.message,
                "reference": sms_message.reference_id
            }
        elif self.config.provider == SMSProvider.MTN_SMS:
            return {
                "to": sms_message.recipient,
                "from": sms_message.sender_id,
                "text": sms_message.message,
                "reference_id": sms_message.reference_id
            }
        elif self.config.provider == SMSProvider.CELLCOM_SMS:
            return {
                "destination": sms_message.recipient,
                "source": sms_message.sender_id,
                "content": sms_message.message,
                "ref_id": sms_message.reference_id
            }
        else:
            # Generic format
            return {
                "to": sms_message.recipient,
                "from": sms_message.sender_id,
                "message": sms_message.message
            }
    
    def _parse_provider_response(self, response_data: Dict[str, Any]) -> SMSResponse:
        """Parse provider-specific response."""
        if self.config.provider == SMSProvider.TWILIO:
            return SMSResponse(
                success=response_data.get("status") in ["queued", "sent"],
                message_id=response_data.get("sid"),
                status=response_data.get("status", "unknown"),
                error_code=response_data.get("error_code"),
                error_message=response_data.get("error_message")
            )
        elif self.config.provider == SMSProvider.ORANGE_SMS:
            return SMSResponse(
                success=response_data.get("success", False),
                message_id=response_data.get("message_id"),
                status=response_data.get("status", "unknown"),
                error_code=response_data.get("error_code"),
                error_message=response_data.get("error_message")
            )
        else:
            # Generic parsing
            return SMSResponse(
                success=response_data.get("success", False),
                message_id=response_data.get("id") or response_data.get("message_id"),
                status=response_data.get("status", "unknown"),
                error_code=response_data.get("error_code"),
                error_message=response_data.get("error_message") or response_data.get("message")
            )
    
    def _validate_phone_number(self, phone: str) -> bool:
        """Validate Guinea phone number format."""
        # Guinea phone numbers: +224XXXXXXXXX (9 digits after country code)
        if not phone.startswith("+224"):
            return False
        
        # Remove country code and check remaining digits
        number = phone[4:]
        if len(number) != 9 or not number.isdigit():
            return False
        
        # Check if starts with valid Guinea mobile prefixes
        valid_prefixes = ["6", "7"]  # Guinea mobile prefixes
        return number[0] in valid_prefixes
    
    def _apply_template_variables(self, message: str, variables: Dict[str, Any]) -> str:
        """Apply template variables to message content."""
        try:
            return message.format(**variables)
        except KeyError as e:
            logger.warning(f"Missing template variable: {e}")
            return message
        except Exception as e:
            logger.error(f"Template formatting error: {e}")
            return message
    
    async def get_delivery_status(self, external_id: str) -> Optional[NotificationStatus]:
        """Get delivery status from SMS provider."""
        try:
            provider_config = self.provider_configs[self.config.provider]
            url = f"{self.config.api_url}/status/{external_id}"
            headers = {
                provider_config["auth_header"]: provider_config["auth_format"].format(
                    api_key=self.config.api_key
                )
            }
            
            response = await self.client.get(url, headers=headers)
            if response.status_code == 200:
                data = response.json()
                status = data.get("status", "unknown").lower()
                
                status_mapping = {
                    "delivered": NotificationStatus.DELIVERED,
                    "sent": NotificationStatus.SENT,
                    "failed": NotificationStatus.FAILED,
                    "pending": NotificationStatus.PENDING
                }
                
                return status_mapping.get(status, NotificationStatus.PENDING)
                
        except Exception as e:
            logger.error(f"Error getting SMS delivery status: {e}")
        
        return None
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Factory function for creating SMS service
def create_sms_service() -> SMSService:
    """Create SMS service with configuration from settings."""
    config = SMSConfig(
        provider=SMSProvider(getattr(settings, "SMS_PROVIDER", "orange_sms")),
        api_url=getattr(settings, "SMS_API_URL", "https://api.orange.gn"),
        api_key=getattr(settings, "SMS_API_KEY", ""),
        sender_id=getattr(settings, "SMS_SENDER_ID", "EDG"),
        max_message_length=getattr(settings, "SMS_MAX_LENGTH", 160),
        retry_attempts=getattr(settings, "SMS_RETRY_ATTEMPTS", 3),
        retry_delay=getattr(settings, "SMS_RETRY_DELAY", 30)
    )
    
    return SMSService(config)