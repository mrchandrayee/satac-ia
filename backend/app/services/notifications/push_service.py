"""
Push notification service for mobile app notifications.
Supports Firebase Cloud Messaging (FCM) and Apple Push Notification Service (APNS).
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum

import httpx
from pydantic import BaseModel, Field

from app.core.config import settings
from app.models.alert import NotificationStatus, NotificationChannel
from app.services.notifications.base import BaseNotificationService, NotificationResult


logger = logging.getLogger(__name__)


class PushProvider(str, Enum):
    """Supported push notification providers."""
    FCM = "fcm"  # Firebase Cloud Messaging
    APNS = "apns"  # Apple Push Notification Service


class PushPlatform(str, Enum):
    """Mobile platforms."""
    ANDROID = "android"
    IOS = "ios"
    WEB = "web"


@dataclass
class PushConfig:
    """Push notification service configuration."""
    provider: PushProvider
    fcm_server_key: Optional[str] = None
    fcm_project_id: Optional[str] = None
    apns_key_id: Optional[str] = None
    apns_team_id: Optional[str] = None
    apns_bundle_id: Optional[str] = None
    apns_key_file: Optional[str] = None
    apns_sandbox: bool = True
    max_recipients: int = 1000
    retry_attempts: int = 3
    retry_delay: int = 30  # seconds


class PushNotification(BaseModel):
    """Push notification model."""
    device_tokens: List[str] = Field(..., description="Device registration tokens")
    title: str = Field(..., description="Notification title")
    body: str = Field(..., description="Notification body")
    platform: PushPlatform = Field(PushPlatform.ANDROID, description="Target platform")
    data: Optional[Dict[str, Any]] = Field(None, description="Custom data payload")
    image_url: Optional[str] = Field(None, description="Notification image URL")
    click_action: Optional[str] = Field(None, description="Action when notification clicked")
    sound: Optional[str] = Field("default", description="Notification sound")
    badge: Optional[int] = Field(None, description="Badge count (iOS)")
    priority: str = Field("high", description="Notification priority")
    time_to_live: Optional[int] = Field(3600, description="TTL in seconds")
    collapse_key: Optional[str] = Field(None, description="Collapse key for grouping")
    reference_id: Optional[str] = Field(None, description="Internal reference ID")


class PushResponse(BaseModel):
    """Push notification response model."""
    success: bool
    message_id: Optional[str] = None
    multicast_id: Optional[str] = None
    success_count: int = 0
    failure_count: int = 0
    canonical_ids: int = 0
    results: Optional[List[Dict[str, Any]]] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    invalid_tokens: Optional[List[str]] = None


class PushService(BaseNotificationService):
    """Push notification service implementation."""
    
    SUPPORTED_FEATURES = [
        "rich_notifications",
        "custom_data",
        "image_notifications",
        "action_buttons",
        "delivery_tracking",
        "token_management"
    ]
    
    def __init__(self, config: PushConfig):
        """Initialize push service with configuration."""
        self.config = config
        self.client = httpx.AsyncClient(timeout=30.0)
        self.channel = NotificationChannel.PUSH
        
        # Provider endpoints
        self.endpoints = {
            PushProvider.FCM: "https://fcm.googleapis.com/fcm/send",
            PushProvider.APNS: "https://api.push.apple.com/3/device"  # + device_token
        }
    
    async def send_notification(
        self,
        recipient: str,
        message: str,
        subject: Optional[str] = None,
        template_vars: Optional[Dict[str, Any]] = None,
        priority: int = 2,
        reference_id: Optional[str] = None
    ) -> NotificationResult:
        """
        Send push notification to device.
        
        Args:
            recipient: Device registration token
            message: Notification body text
            subject: Notification title
            template_vars: Variables for message templating
            priority: Notification priority (1=highest, 5=lowest)
            reference_id: Internal reference for tracking
            
        Returns:
            NotificationResult with delivery status and details
        """
        try:
            # Validate device token
            if not await self.validate_recipient(recipient):
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="INVALID_TOKEN",
                    error_message=f"Invalid device token: {recipient}"
                )
            
            # Apply template variables if provided
            if template_vars:
                message = self._apply_template_variables(message, template_vars)
                if subject:
                    subject = self._apply_template_variables(subject, template_vars)
            
            # Determine platform from token format
            platform = self._detect_platform(recipient)
            
            # Create push notification
            push_notification = PushNotification(
                device_tokens=[recipient],
                title=subject or "EDG Notification",
                body=message,
                platform=platform,
                priority="high" if priority <= 2 else "normal",
                reference_id=reference_id,
                data={
                    "reference_id": reference_id,
                    "timestamp": datetime.utcnow().isoformat(),
                    "priority": priority
                } if reference_id else None
            )
            
            # Send push notification
            response = await self._send_push(push_notification)
            
            if response.success and response.success_count > 0:
                logger.info(f"Push sent successfully to {recipient}, ID: {response.message_id}")
                return NotificationResult(
                    success=True,
                    status=NotificationStatus.SENT,
                    external_id=response.message_id or response.multicast_id,
                    provider_response=response.dict()
                )
            else:
                error_msg = response.error_message or "Push notification failed"
                logger.error(f"Push failed to {recipient}: {error_msg}")
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code=response.error_code or "PUSH_FAILED",
                    error_message=error_msg,
                    provider_response=response.dict()
                )
                
        except Exception as e:
            logger.exception(f"Push service error for {recipient}")
            return NotificationResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="PUSH_SERVICE_ERROR",
                error_message=str(e)
            )
    
    async def send_bulk_push(
        self,
        device_tokens: List[str],
        title: str,
        message: str,
        data: Optional[Dict[str, Any]] = None,
        platform: PushPlatform = PushPlatform.ANDROID,
        priority: int = 2
    ) -> NotificationResult:
        """Send push notification to multiple devices."""
        try:
            # Validate tokens
            valid_tokens = [token for token in device_tokens if await self.validate_recipient(token)]
            if not valid_tokens:
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="NO_VALID_TOKENS",
                    error_message="No valid device tokens provided"
                )
            
            # Split into batches to respect provider limits
            batch_size = min(self.config.max_recipients, 1000)
            total_success = 0
            total_failure = 0
            all_responses = []
            
            for i in range(0, len(valid_tokens), batch_size):
                batch_tokens = valid_tokens[i:i + batch_size]
                
                push_notification = PushNotification(
                    device_tokens=batch_tokens,
                    title=title,
                    body=message,
                    platform=platform,
                    data=data,
                    priority="high" if priority <= 2 else "normal"
                )
                
                response = await self._send_push(push_notification)
                all_responses.append(response)
                
                total_success += response.success_count
                total_failure += response.failure_count
                
                # Small delay between batches
                if i + batch_size < len(valid_tokens):
                    await asyncio.sleep(1)
            
            overall_success = total_success > 0
            return NotificationResult(
                success=overall_success,
                status=NotificationStatus.SENT if overall_success else NotificationStatus.FAILED,
                provider_response={
                    "total_success": total_success,
                    "total_failure": total_failure,
                    "batch_responses": [r.dict() for r in all_responses]
                }
            )
            
        except Exception as e:
            logger.exception("Bulk push notification error")
            return NotificationResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="BULK_PUSH_ERROR",
                error_message=str(e)
            )
    
    async def _send_push(self, push_notification: PushNotification) -> PushResponse:
        """Send push notification through configured provider."""
        if self.config.provider == PushProvider.FCM:
            return await self._send_fcm_push(push_notification)
        elif self.config.provider == PushProvider.APNS:
            return await self._send_apns_push(push_notification)
        else:
            return PushResponse(
                success=False,
                error_code="UNSUPPORTED_PROVIDER",
                error_message=f"Provider {self.config.provider} not supported"
            )
    
    async def _send_fcm_push(self, push_notification: PushNotification) -> PushResponse:
        """Send push notification via Firebase Cloud Messaging."""
        try:
            url = self.endpoints[PushProvider.FCM]
            headers = {
                "Authorization": f"key={self.config.fcm_server_key}",
                "Content-Type": "application/json"
            }
            
            # Prepare FCM payload
            payload = {
                "registration_ids": push_notification.device_tokens,
                "notification": {
                    "title": push_notification.title,
                    "body": push_notification.body,
                    "sound": push_notification.sound or "default"
                },
                "priority": push_notification.priority,
                "time_to_live": push_notification.time_to_live
            }
            
            # Add custom data
            if push_notification.data:
                payload["data"] = push_notification.data
            
            # Add image for rich notifications
            if push_notification.image_url:
                payload["notification"]["image"] = push_notification.image_url
            
            # Add click action
            if push_notification.click_action:
                payload["notification"]["click_action"] = push_notification.click_action
            
            # Add collapse key
            if push_notification.collapse_key:
                payload["collapse_key"] = push_notification.collapse_key
            
            # Platform-specific settings
            if push_notification.platform == PushPlatform.ANDROID:
                payload["android"] = {
                    "priority": push_notification.priority,
                    "notification": {
                        "sound": push_notification.sound,
                        "click_action": push_notification.click_action
                    }
                }
            elif push_notification.platform == PushPlatform.IOS:
                payload["apns"] = {
                    "headers": {
                        "apns-priority": "10" if push_notification.priority == "high" else "5"
                    },
                    "payload": {
                        "aps": {
                            "alert": {
                                "title": push_notification.title,
                                "body": push_notification.body
                            },
                            "sound": push_notification.sound,
                            "badge": push_notification.badge
                        }
                    }
                }
            
            # Send request with retries
            for attempt in range(self.config.retry_attempts):
                try:
                    response = await self.client.post(url, json=payload, headers=headers)
                    
                    if response.status_code == 200:
                        data = response.json()
                        return PushResponse(
                            success=data.get("success", 0) > 0,
                            multicast_id=data.get("multicast_id"),
                            success_count=data.get("success", 0),
                            failure_count=data.get("failure", 0),
                            canonical_ids=data.get("canonical_ids", 0),
                            results=data.get("results", []),
                            invalid_tokens=self._extract_invalid_tokens(data.get("results", []))
                        )
                    elif response.status_code == 429:  # Rate limited
                        if attempt < self.config.retry_attempts - 1:
                            await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                            continue
                    else:
                        return PushResponse(
                            success=False,
                            error_code=f"HTTP_{response.status_code}",
                            error_message=response.text
                        )
                        
                except httpx.TimeoutException:
                    if attempt < self.config.retry_attempts - 1:
                        await asyncio.sleep(self.config.retry_delay)
                        continue
                    return PushResponse(
                        success=False,
                        error_code="TIMEOUT",
                        error_message="Request timeout"
                    )
                except Exception as e:
                    if attempt < self.config.retry_attempts - 1:
                        await asyncio.sleep(self.config.retry_delay)
                        continue
                    return PushResponse(
                        success=False,
                        error_code="REQUEST_ERROR",
                        error_message=str(e)
                    )
            
            return PushResponse(
                success=False,
                error_code="MAX_RETRIES_EXCEEDED",
                error_message="Maximum retry attempts exceeded"
            )
            
        except Exception as e:
            logger.error(f"FCM push error: {e}")
            return PushResponse(
                success=False,
                error_code="FCM_ERROR",
                error_message=str(e)
            )
    
    async def _send_apns_push(self, push_notification: PushNotification) -> PushResponse:
        """Send push notification via Apple Push Notification Service."""
        # APNS implementation would require JWT token generation and HTTP/2
        # For now, return not implemented
        return PushResponse(
            success=False,
            error_code="NOT_IMPLEMENTED",
            error_message="APNS support not yet implemented"
        )
    
    def _extract_invalid_tokens(self, results: List[Dict[str, Any]]) -> List[str]:
        """Extract invalid device tokens from FCM response."""
        invalid_tokens = []
        for result in results:
            if "error" in result:
                error = result["error"]
                if error in ["NotRegistered", "InvalidRegistration"]:
                    # Would need to map back to original token
                    # This is a simplified implementation
                    pass
        return invalid_tokens
    
    def _detect_platform(self, device_token: str) -> PushPlatform:
        """Detect platform from device token format."""
        # FCM tokens are typically longer and contain specific patterns
        # iOS APNS tokens are 64 hex characters
        # This is a simplified detection
        if len(device_token) == 64 and all(c in '0123456789abcdefABCDEF' for c in device_token):
            return PushPlatform.IOS
        else:
            return PushPlatform.ANDROID
    
    async def validate_recipient(self, recipient: str) -> bool:
        """Validate device token format."""
        if not recipient or not recipient.strip():
            return False
        
        # Basic validation - tokens should be non-empty strings
        # More sophisticated validation could check token format patterns
        return len(recipient) > 10  # Minimum reasonable token length
    
    def _apply_template_variables(self, content: str, variables: Dict[str, Any]) -> str:
        """Apply template variables to content."""
        try:
            return content.format(**variables)
        except KeyError as e:
            logger.warning(f"Missing template variable: {e}")
            return content
        except Exception as e:
            logger.error(f"Template formatting error: {e}")
            return content
    
    async def get_delivery_status(self, external_id: str) -> Optional[NotificationStatus]:
        """Get delivery status from push provider."""
        # FCM doesn't provide direct status checking API
        # Status updates typically come via webhooks or client-side reporting
        return None
    
    async def register_device_token(
        self,
        user_id: str,
        device_token: str,
        platform: PushPlatform,
        app_version: Optional[str] = None
    ) -> bool:
        """Register device token for user."""
        # This would typically store the token in database
        # For now, just validate the token
        return await self.validate_recipient(device_token)
    
    async def unregister_device_token(self, device_token: str) -> bool:
        """Unregister device token."""
        # This would typically remove the token from database
        return True
    
    async def get_user_tokens(self, user_id: str) -> List[str]:
        """Get all device tokens for a user."""
        # This would typically query the database
        # For now, return empty list
        return []
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Factory function for creating push service
def create_push_service() -> PushService:
    """Create push service with configuration from settings."""
    config = PushConfig(
        provider=PushProvider(getattr(settings, "PUSH_PROVIDER", "fcm")),
        fcm_server_key=getattr(settings, "FCM_SERVER_KEY", ""),
        fcm_project_id=getattr(settings, "FCM_PROJECT_ID", ""),
        apns_key_id=getattr(settings, "APNS_KEY_ID", ""),
        apns_team_id=getattr(settings, "APNS_TEAM_ID", ""),
        apns_bundle_id=getattr(settings, "APNS_BUNDLE_ID", ""),
        apns_key_file=getattr(settings, "APNS_KEY_FILE", ""),
        apns_sandbox=getattr(settings, "APNS_SANDBOX", True),
        max_recipients=getattr(settings, "PUSH_MAX_RECIPIENTS", 1000),
        retry_attempts=getattr(settings, "PUSH_RETRY_ATTEMPTS", 3),
        retry_delay=getattr(settings, "PUSH_RETRY_DELAY", 30)
    )
    
    return PushService(config)