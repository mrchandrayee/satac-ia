"""
Audit logging system for SATAC-IA security compliance.
Tracks all system access, data modifications, and security events.
"""

import json
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import UUID, JSONB
import uuid
import structlog

logger = structlog.get_logger(__name__)

Base = declarative_base()


class AuditEventType(str, Enum):
    """Types of audit events."""
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    USER_LOGIN_FAILED = "user_login_failed"
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    DATA_DELETION = "data_deletion"
    SYSTEM_ACCESS = "system_access"
    CONFIGURATION_CHANGE = "configuration_change"
    SECURITY_VIOLATION = "security_violation"
    KEY_ROTATION = "key_rotation"
    ENCRYPTION_EVENT = "encryption_event"
    API_ACCESS = "api_access"
    METER_DATA_RECEIVED = "meter_data_received"
    ALERT_GENERATED = "alert_generated"
    FRAUD_DETECTED = "fraud_detected"
    SYSTEM_ERROR = "system_error"


class AuditSeverity(str, Enum):
    """Severity levels for audit events."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuditEvent(BaseModel):
    """Audit event model."""
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    resource: Optional[str] = None  # What was accessed/modified
    action: str  # What action was performed
    details: Dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    error_message: Optional[str] = None
    source_system: str = "satac-ia"
    correlation_id: Optional[str] = None


class AuditLog(Base):
    """Database model for audit logs."""
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id = Column(String(36), unique=True, nullable=False, index=True)
    event_type = Column(String(50), nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    user_id = Column(String(100), index=True)
    session_id = Column(String(100), index=True)
    ip_address = Column(String(45))  # IPv6 compatible
    user_agent = Column(Text)
    resource = Column(String(200), index=True)
    action = Column(String(100), nullable=False, index=True)
    details = Column(JSONB)
    success = Column(Boolean, nullable=False, default=True, index=True)
    error_message = Column(Text)
    source_system = Column(String(50), nullable=False, default="satac-ia")
    correlation_id = Column(String(36), index=True)


class AuditLogger:
    """Centralized audit logging service."""
    
    def __init__(self, db_session=None):
        self.db_session = db_session
        self.buffer: List[AuditEvent] = []
        self.buffer_size = 100
        
    async def log_event(
        self,
        event_type: AuditEventType,
        action: str,
        severity: AuditSeverity = AuditSeverity.LOW,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        success: bool = True,
        error_message: Optional[str] = None,
        correlation_id: Optional[str] = None
    ) -> AuditEvent:
        """Log an audit event."""
        
        event = AuditEvent(
            event_type=event_type,
            severity=severity,
            action=action,
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            resource=resource,
            details=details or {},
            success=success,
            error_message=error_message,
            correlation_id=correlation_id
        )
        
        # Log to structured logger
        logger.info(
            "Audit event",
            event_id=event.event_id,
            event_type=event.event_type.value,
            severity=event.severity.value,
            action=action,
            user_id=user_id,
            resource=resource,
            success=success,
            correlation_id=correlation_id
        )
        
        # Store in database if session available
        if self.db_session:
            await self._store_event(event)
        else:
            # Buffer for batch processing
            self.buffer.append(event)
            if len(self.buffer) >= self.buffer_size:
                await self._flush_buffer()
                
        return event
        
    async def _store_event(self, event: AuditEvent):
        """Store audit event in database."""
        try:
            audit_log = AuditLog(
                event_id=event.event_id,
                event_type=event.event_type.value,
                severity=event.severity.value,
                timestamp=event.timestamp,
                user_id=event.user_id,
                session_id=event.session_id,
                ip_address=event.ip_address,
                user_agent=event.user_agent,
                resource=event.resource,
                action=event.action,
                details=event.details,
                success=event.success,
                error_message=event.error_message,
                source_system=event.source_system,
                correlation_id=event.correlation_id
            )
            
            self.db_session.add(audit_log)
            await self.db_session.commit()
            
        except Exception as e:
            logger.error("Failed to store audit event", error=str(e), event_id=event.event_id)
            # Don't raise - audit logging should not break main functionality
            
    async def _flush_buffer(self):
        """Flush buffered events to storage."""
        if not self.buffer:
            return
            
        try:
            # In production, this could write to a file, send to a log aggregator,
            # or batch insert to database
            for event in self.buffer:
                logger.info("Buffered audit event", **event.model_dump())
                
            self.buffer.clear()
            
        except Exception as e:
            logger.error("Failed to flush audit buffer", error=str(e))
            
    async def log_user_login(
        self,
        user_id: str,
        session_id: str,
        ip_address: str,
        user_agent: str,
        success: bool = True,
        error_message: Optional[str] = None
    ):
        """Log user login attempt."""
        event_type = AuditEventType.USER_LOGIN if success else AuditEventType.USER_LOGIN_FAILED
        severity = AuditSeverity.LOW if success else AuditSeverity.MEDIUM
        
        await self.log_event(
            event_type=event_type,
            action="user_authentication",
            severity=severity,
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            error_message=error_message,
            details={"login_method": "password"}
        )
        
    async def log_data_access(
        self,
        user_id: str,
        resource: str,
        action: str,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log data access event."""
        await self.log_event(
            event_type=AuditEventType.DATA_ACCESS,
            action=action,
            severity=AuditSeverity.LOW,
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            resource=resource,
            details=details
        )
        
    async def log_data_modification(
        self,
        user_id: str,
        resource: str,
        action: str,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log data modification event."""
        await self.log_event(
            event_type=AuditEventType.DATA_MODIFICATION,
            action=action,
            severity=AuditSeverity.MEDIUM,
            user_id=user_id,
            session_id=session_id,
            ip_address=ip_address,
            resource=resource,
            details=details
        )
        
    async def log_security_violation(
        self,
        action: str,
        ip_address: str,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ):
        """Log security violation."""
        await self.log_event(
            event_type=AuditEventType.SECURITY_VIOLATION,
            action=action,
            severity=AuditSeverity.HIGH,
            user_id=user_id,
            ip_address=ip_address,
            success=False,
            error_message=error_message,
            details=details
        )
        
    async def log_meter_data_received(
        self,
        meter_id: str,
        data_size: int,
        encrypted: bool = True,
        ip_address: Optional[str] = None
    ):
        """Log meter data reception."""
        await self.log_event(
            event_type=AuditEventType.METER_DATA_RECEIVED,
            action="meter_data_ingestion",
            severity=AuditSeverity.LOW,
            resource=f"meter:{meter_id}",
            ip_address=ip_address,
            details={
                "meter_id": meter_id,
                "data_size_bytes": data_size,
                "encrypted": encrypted
            }
        )
        
    async def log_fraud_detection(
        self,
        meter_id: str,
        fraud_type: str,
        confidence_score: float,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log fraud detection event."""
        await self.log_event(
            event_type=AuditEventType.FRAUD_DETECTED,
            action="fraud_detection",
            severity=AuditSeverity.HIGH,
            resource=f"meter:{meter_id}",
            details={
                "meter_id": meter_id,
                "fraud_type": fraud_type,
                "confidence_score": confidence_score,
                **(details or {})
            }
        )
        
    async def log_key_rotation(
        self,
        key_id: str,
        user_id: Optional[str] = None,
        automatic: bool = True
    ):
        """Log encryption key rotation."""
        await self.log_event(
            event_type=AuditEventType.KEY_ROTATION,
            action="key_rotation",
            severity=AuditSeverity.MEDIUM,
            user_id=user_id,
            resource=f"key:{key_id}",
            details={
                "key_id": key_id,
                "automatic": automatic
            }
        )
        
    async def get_audit_events(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        event_type: Optional[AuditEventType] = None,
        user_id: Optional[str] = None,
        severity: Optional[AuditSeverity] = None,
        limit: int = 1000
    ) -> List[AuditLog]:
        """Retrieve audit events with filtering."""
        if not self.db_session:
            return []
            
        query = self.db_session.query(AuditLog)
        
        if start_date:
            query = query.filter(AuditLog.timestamp >= start_date)
        if end_date:
            query = query.filter(AuditLog.timestamp <= end_date)
        if event_type:
            query = query.filter(AuditLog.event_type == event_type.value)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        if severity:
            query = query.filter(AuditLog.severity == severity.value)
            
        return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()


# Global audit logger instance
audit_logger = AuditLogger()


def get_audit_logger() -> AuditLogger:
    """Get the global audit logger instance."""
    return audit_logger