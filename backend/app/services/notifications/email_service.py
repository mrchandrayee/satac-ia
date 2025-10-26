"""
Email notification service for customer alerts and notifications.
Supports HTML templates, attachments, and multiple email providers.
"""

import asyncio
import logging
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, EmailStr

from app.core.config import settings
from app.models.alert import NotificationStatus, NotificationChannel
from app.services.notifications.base import BaseNotificationService, NotificationResult


logger = logging.getLogger(__name__)


class EmailProvider(str, Enum):
    """Supported email providers."""
    SMTP = "smtp"
    SENDGRID = "sendgrid"
    MAILGUN = "mailgun"
    SES = "ses"  # Amazon SES
    POSTMARK = "postmark"


@dataclass
class EmailConfig:
    """Email service configuration."""
    provider: EmailProvider
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_use_tls: bool = True
    api_url: Optional[str] = None
    api_key: Optional[str] = None
    sender_email: str = "noreply@edg.gn"
    sender_name: str = "Électricité de Guinée"
    max_recipients: int = 100
    retry_attempts: int = 3
    retry_delay: int = 60  # seconds


class EmailAttachment(BaseModel):
    """Email attachment model."""
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


class EmailMessage(BaseModel):
    """Email message model."""
    recipients: List[EmailStr] = Field(..., description="Recipient email addresses")
    subject: str = Field(..., description="Email subject")
    body_text: Optional[str] = Field(None, description="Plain text body")
    body_html: Optional[str] = Field(None, description="HTML body")
    sender_email: Optional[EmailStr] = Field(None, description="Sender email")
    sender_name: Optional[str] = Field(None, description="Sender name")
    reply_to: Optional[EmailStr] = Field(None, description="Reply-to address")
    cc: Optional[List[EmailStr]] = Field(None, description="CC recipients")
    bcc: Optional[List[EmailStr]] = Field(None, description="BCC recipients")
    attachments: Optional[List[EmailAttachment]] = Field(None, description="Email attachments")
    headers: Optional[Dict[str, str]] = Field(None, description="Custom headers")
    reference_id: Optional[str] = Field(None, description="Internal reference ID")
    priority: int = Field(3, ge=1, le=5, description="Email priority (1=highest)")


class EmailResponse(BaseModel):
    """Email provider response model."""
    success: bool
    message_id: Optional[str] = None
    status: str
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    rejected_recipients: Optional[List[str]] = None


class EmailService(BaseNotificationService):
    """Email notification service implementation."""
    
    SUPPORTED_FEATURES = [
        "html_content",
        "attachments",
        "cc_bcc",
        "custom_headers",
        "delivery_tracking"
    ]
    
    def __init__(self, config: EmailConfig):
        """Initialize email service with configuration."""
        self.config = config
        self.client = httpx.AsyncClient(timeout=60.0)
        self.channel = NotificationChannel.EMAIL
        
        # Provider-specific configurations
        self.provider_configs = {
            EmailProvider.SENDGRID: {
                "api_url": "https://api.sendgrid.com/v3/mail/send",
                "auth_header": "Authorization",
                "auth_format": "Bearer {api_key}"
            },
            EmailProvider.MAILGUN: {
                "api_url": "https://api.mailgun.net/v3/{domain}/messages",
                "auth_header": "Authorization",
                "auth_format": "Basic {api_key}"
            },
            EmailProvider.POSTMARK: {
                "api_url": "https://api.postmarkapp.com/email",
                "auth_header": "X-Postmark-Server-Token",
                "auth_format": "{api_key}"
            }
        }
    
    async def send_notification(
        self,
        recipient: str,
        message: str,
        subject: Optional[str] = None,
        template_vars: Optional[Dict[str, Any]] = None,
        priority: int = 3,
        reference_id: Optional[str] = None
    ) -> NotificationResult:
        """
        Send email notification to recipient.
        
        Args:
            recipient: Email address
            message: Email body content (can be HTML)
            subject: Email subject line
            template_vars: Variables for message templating
            priority: Email priority (1=highest, 5=lowest)
            reference_id: Internal reference for tracking
            
        Returns:
            NotificationResult with delivery status and details
        """
        try:
            # Validate email address
            if not await self.validate_recipient(recipient):
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code="INVALID_EMAIL",
                    error_message=f"Invalid email address: {recipient}"
                )
            
            # Apply template variables if provided
            if template_vars:
                message = self._apply_template_variables(message, template_vars)
                if subject:
                    subject = self._apply_template_variables(subject, template_vars)
            
            # Create email message
            email_message = EmailMessage(
                recipients=[recipient],
                subject=subject or "Notification from EDG",
                body_html=message if self._is_html(message) else None,
                body_text=message if not self._is_html(message) else None,
                sender_email=self.config.sender_email,
                sender_name=self.config.sender_name,
                reference_id=reference_id,
                priority=priority
            )
            
            # Send email through provider
            response = await self._send_email(email_message)
            
            if response.success:
                logger.info(f"Email sent successfully to {recipient}, ID: {response.message_id}")
                return NotificationResult(
                    success=True,
                    status=NotificationStatus.SENT,
                    external_id=response.message_id,
                    provider_response=response.dict()
                )
            else:
                logger.error(f"Email failed to {recipient}: {response.error_message}")
                return NotificationResult(
                    success=False,
                    status=NotificationStatus.FAILED,
                    error_code=response.error_code,
                    error_message=response.error_message,
                    provider_response=response.dict()
                )
                
        except Exception as e:
            logger.exception(f"Email service error for {recipient}")
            return NotificationResult(
                success=False,
                status=NotificationStatus.FAILED,
                error_code="EMAIL_SERVICE_ERROR",
                error_message=str(e)
            )
    
    async def send_bulk_email(
        self,
        recipients: List[str],
        message: str,
        subject: str,
        template_vars: Optional[Dict[str, Any]] = None,
        priority: int = 3
    ) -> List[NotificationResult]:
        """Send email to multiple recipients."""
        results = []
        
        # Split into batches to respect provider limits
        batch_size = min(self.config.max_recipients, 100)
        for i in range(0, len(recipients), batch_size):
            batch = recipients[i:i + batch_size]
            
            # Send batch
            batch_results = await asyncio.gather(
                *[
                    self.send_notification(
                        recipient=recipient,
                        message=message,
                        subject=subject,
                        template_vars=template_vars,
                        priority=priority
                    )
                    for recipient in batch
                ],
                return_exceptions=True
            )
            
            # Process results
            for result in batch_results:
                if isinstance(result, Exception):
                    results.append(NotificationResult(
                        success=False,
                        status=NotificationStatus.FAILED,
                        error_code="BATCH_ERROR",
                        error_message=str(result)
                    ))
                else:
                    results.append(result)
            
            # Small delay between batches to avoid rate limiting
            if i + batch_size < len(recipients):
                await asyncio.sleep(1)
        
        return results
    
    async def _send_email(self, email_message: EmailMessage) -> EmailResponse:
        """Send email through configured provider."""
        if self.config.provider == EmailProvider.SMTP:
            return await self._send_smtp_email(email_message)
        else:
            return await self._send_api_email(email_message)
    
    async def _send_smtp_email(self, email_message: EmailMessage) -> EmailResponse:
        """Send email via SMTP."""
        try:
            # Create MIME message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = email_message.subject
            msg['From'] = f"{email_message.sender_name} <{email_message.sender_email}>"
            msg['To'] = ', '.join(email_message.recipients)
            
            if email_message.reply_to:
                msg['Reply-To'] = email_message.reply_to
            
            # Add custom headers
            if email_message.headers:
                for key, value in email_message.headers.items():
                    msg[key] = value
            
            # Add text content
            if email_message.body_text:
                text_part = MIMEText(email_message.body_text, 'plain', 'utf-8')
                msg.attach(text_part)
            
            # Add HTML content
            if email_message.body_html:
                html_part = MIMEText(email_message.body_html, 'html', 'utf-8')
                msg.attach(html_part)
            
            # Add attachments
            if email_message.attachments:
                for attachment in email_message.attachments:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.content)
                    encoders.encode_base64(part)
                    part.add_header(
                        'Content-Disposition',
                        f'attachment; filename= {attachment.filename}'
                    )
                    msg.attach(part)
            
            # Send via SMTP
            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port) as server:
                if self.config.smtp_use_tls:
                    server.starttls()
                
                if self.config.smtp_username and self.config.smtp_password:
                    server.login(self.config.smtp_username, self.config.smtp_password)
                
                server.send_message(msg)
            
            return EmailResponse(
                success=True,
                message_id=f"smtp_{datetime.utcnow().timestamp()}",
                status="sent"
            )
            
        except Exception as e:
            logger.error(f"SMTP email error: {e}")
            return EmailResponse(
                success=False,
                status="failed",
                error_code="SMTP_ERROR",
                error_message=str(e)
            )
    
    async def _send_api_email(self, email_message: EmailMessage) -> EmailResponse:
        """Send email via API provider."""
        provider_config = self.provider_configs.get(self.config.provider)
        if not provider_config:
            return EmailResponse(
                success=False,
                status="failed",
                error_code="UNSUPPORTED_PROVIDER",
                error_message=f"Provider {self.config.provider} not supported"
            )
        
        # Prepare request
        url = provider_config["api_url"]
        if self.config.provider == EmailProvider.MAILGUN:
            # Mailgun needs domain in URL
            domain = getattr(self.config, 'mailgun_domain', 'mg.edg.gn')
            url = url.format(domain=domain)
        
        headers = {
            "Content-Type": "application/json",
            provider_config["auth_header"]: provider_config["auth_format"].format(
                api_key=self.config.api_key
            )
        }
        
        # Provider-specific payload formatting
        payload = self._format_provider_payload(email_message)
        
        # Send request with retries
        for attempt in range(self.config.retry_attempts):
            try:
                response = await self.client.post(url, json=payload, headers=headers)
                
                if response.status_code in [200, 202]:
                    return self._parse_provider_response(response.json())
                elif response.status_code == 429:  # Rate limited
                    if attempt < self.config.retry_attempts - 1:
                        await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                        continue
                else:
                    return EmailResponse(
                        success=False,
                        status="failed",
                        error_code=f"HTTP_{response.status_code}",
                        error_message=response.text
                    )
                    
            except httpx.TimeoutException:
                if attempt < self.config.retry_attempts - 1:
                    await asyncio.sleep(self.config.retry_delay)
                    continue
                return EmailResponse(
                    success=False,
                    status="failed",
                    error_code="TIMEOUT",
                    error_message="Request timeout"
                )
            except Exception as e:
                if attempt < self.config.retry_attempts - 1:
                    await asyncio.sleep(self.config.retry_delay)
                    continue
                return EmailResponse(
                    success=False,
                    status="failed",
                    error_code="REQUEST_ERROR",
                    error_message=str(e)
                )
        
        return EmailResponse(
            success=False,
            status="failed",
            error_code="MAX_RETRIES_EXCEEDED",
            error_message="Maximum retry attempts exceeded"
        )
    
    def _format_provider_payload(self, email_message: EmailMessage) -> Dict[str, Any]:
        """Format email payload for specific provider."""
        if self.config.provider == EmailProvider.SENDGRID:
            return {
                "personalizations": [{
                    "to": [{"email": email} for email in email_message.recipients],
                    "subject": email_message.subject
                }],
                "from": {
                    "email": email_message.sender_email,
                    "name": email_message.sender_name
                },
                "content": [
                    {
                        "type": "text/plain" if email_message.body_text else "text/html",
                        "value": email_message.body_text or email_message.body_html
                    }
                ]
            }
        elif self.config.provider == EmailProvider.MAILGUN:
            payload = {
                "from": f"{email_message.sender_name} <{email_message.sender_email}>",
                "to": email_message.recipients,
                "subject": email_message.subject
            }
            if email_message.body_text:
                payload["text"] = email_message.body_text
            if email_message.body_html:
                payload["html"] = email_message.body_html
            return payload
        elif self.config.provider == EmailProvider.POSTMARK:
            return {
                "From": f"{email_message.sender_name} <{email_message.sender_email}>",
                "To": ", ".join(email_message.recipients),
                "Subject": email_message.subject,
                "TextBody": email_message.body_text,
                "HtmlBody": email_message.body_html
            }
        else:
            # Generic format
            return {
                "from": email_message.sender_email,
                "to": email_message.recipients,
                "subject": email_message.subject,
                "body": email_message.body_html or email_message.body_text
            }
    
    def _parse_provider_response(self, response_data: Dict[str, Any]) -> EmailResponse:
        """Parse provider-specific response."""
        if self.config.provider == EmailProvider.SENDGRID:
            return EmailResponse(
                success=True,  # SendGrid returns 202 for success
                message_id=response_data.get("message_id"),
                status="sent"
            )
        elif self.config.provider == EmailProvider.MAILGUN:
            return EmailResponse(
                success=True,
                message_id=response_data.get("id"),
                status="sent"
            )
        elif self.config.provider == EmailProvider.POSTMARK:
            return EmailResponse(
                success=response_data.get("ErrorCode") == 0,
                message_id=response_data.get("MessageID"),
                status="sent" if response_data.get("ErrorCode") == 0 else "failed",
                error_code=str(response_data.get("ErrorCode")) if response_data.get("ErrorCode") != 0 else None,
                error_message=response_data.get("Message") if response_data.get("ErrorCode") != 0 else None
            )
        else:
            # Generic parsing
            return EmailResponse(
                success=response_data.get("success", True),
                message_id=response_data.get("id") or response_data.get("message_id"),
                status=response_data.get("status", "sent"),
                error_code=response_data.get("error_code"),
                error_message=response_data.get("error_message")
            )
    
    async def validate_recipient(self, recipient: str) -> bool:
        """Validate email address format."""
        try:
            # Basic email validation
            if "@" not in recipient or "." not in recipient.split("@")[1]:
                return False
            
            # More thorough validation could be added here
            return True
        except Exception:
            return False
    
    def _is_html(self, content: str) -> bool:
        """Check if content contains HTML tags."""
        html_tags = ["<html>", "<body>", "<div>", "<p>", "<br>", "<span>", "<a>", "<img>"]
        content_lower = content.lower()
        return any(tag in content_lower for tag in html_tags)
    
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
        """Get delivery status from email provider."""
        # Implementation depends on provider's webhook/API capabilities
        # For now, return None (status tracking via webhooks is preferred)
        return None
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


# Factory function for creating email service
def create_email_service() -> EmailService:
    """Create email service with configuration from settings."""
    config = EmailConfig(
        provider=EmailProvider(getattr(settings, "EMAIL_PROVIDER", "smtp")),
        smtp_host=getattr(settings, "SMTP_HOST", "localhost"),
        smtp_port=getattr(settings, "SMTP_PORT", 587),
        smtp_username=getattr(settings, "SMTP_USERNAME", ""),
        smtp_password=getattr(settings, "SMTP_PASSWORD", ""),
        smtp_use_tls=getattr(settings, "SMTP_USE_TLS", True),
        api_url=getattr(settings, "EMAIL_API_URL", ""),
        api_key=getattr(settings, "EMAIL_API_KEY", ""),
        sender_email=getattr(settings, "EMAIL_SENDER", "noreply@edg.gn"),
        sender_name=getattr(settings, "EMAIL_SENDER_NAME", "Électricité de Guinée"),
        max_recipients=getattr(settings, "EMAIL_MAX_RECIPIENTS", 100),
        retry_attempts=getattr(settings, "EMAIL_RETRY_ATTEMPTS", 3),
        retry_delay=getattr(settings, "EMAIL_RETRY_DELAY", 60)
    )
    
    return EmailService(config)