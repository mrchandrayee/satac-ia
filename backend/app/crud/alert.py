"""
CRUD operations for alert and notification models.
Provides database operations for alert management, fraud evidence, and notification tracking.
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func, and_, or_, desc
from sqlalchemy.orm import selectinload, joinedload
import uuid

from ..models.alert import (
    Alert, FraudEvidence, AlertNotification, NotificationTemplate, AlertRule,
    AlertCreate, FraudEvidenceCreate, NotificationCreate, AlertUpdate,
    AlertType, AlertSeverity, AlertStatus, FraudType, NotificationChannel, NotificationStatus
)
from ..core.logging import get_logger

logger = get_logger("satac.crud.alert")


class AlertCRUD:
    """CRUD operations for alert management."""
    
    @staticmethod
    async def create_alert(db: AsyncSession, alert_data: AlertCreate) -> Alert:
        """Create a new alert."""
        
        # Generate unique alert ID
        alert_id = f"ALT-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        
        # Check for duplicate alerts (same type, meter, within suppression window)
        if alert_data.meter_id:
            suppression_window = datetime.utcnow() - timedelta(minutes=60)  # 1 hour default
            existing_alert = await AlertCRUD.get_recent_similar_alert(
                db, alert_data.alert_type, alert_data.meter_id, suppression_window
            )
            
            if existing_alert:
                # Update occurrence count instead of creating new alert
                existing_alert.occurrence_count += 1
                existing_alert.last_occurrence = alert_data.detected_at
                existing_alert.updated_at = datetime.utcnow()
                
                await db.commit()
                await db.refresh(existing_alert)
                
                logger.info(
                    f"Updated existing alert occurrence count",
                    alert_id=existing_alert.alert_id,
                    occurrence_count=existing_alert.occurrence_count
                )
                return existing_alert
        
        alert = Alert(
            alert_id=alert_id,
            alert_type=alert_data.alert_type,
            severity=alert_data.severity,
            meter_id=alert_data.meter_id,
            customer_id=alert_data.customer_id,
            source_system=alert_data.source_system,
            title=alert_data.title,
            description=alert_data.description,
            details=alert_data.details,
            confidence_score=alert_data.confidence_score,
            model_version=alert_data.model_version,
            detection_algorithm=alert_data.detection_algorithm,
            evidence_data=alert_data.evidence_data,
            context_data=alert_data.context_data,
            latitude=alert_data.latitude,
            longitude=alert_data.longitude,
            location_description=alert_data.location_description,
            detected_at=alert_data.detected_at,
            first_occurrence=alert_data.first_occurrence or alert_data.detected_at,
            last_occurrence=alert_data.detected_at,
            priority_score=alert_data.priority_score or AlertCRUD._calculate_priority_score(alert_data)
        )
        
        db.add(alert)
        await db.commit()
        await db.refresh(alert)
        
        logger.info(
            f"Created new alert",
            alert_id=alert_id,
            alert_type=alert_data.alert_type.value,
            severity=alert_data.severity.value,
            meter_id=alert_data.meter_id
        )
        
        return alert
    
    @staticmethod
    def _calculate_priority_score(alert_data: AlertCreate) -> float:
        """Calculate priority score based on alert characteristics."""
        base_score = 0.5
        
        # Severity impact
        severity_weights = {
            AlertSeverity.CRITICAL: 0.4,
            AlertSeverity.HIGH: 0.3,
            AlertSeverity.MEDIUM: 0.2,
            AlertSeverity.LOW: 0.1,
            AlertSeverity.INFO: 0.0
        }
        base_score += severity_weights.get(alert_data.severity, 0.2)
        
        # Confidence score impact
        if alert_data.confidence_score:
            base_score += alert_data.confidence_score * 0.2
        
        # Alert type impact
        high_priority_types = [
            AlertType.FRAUD_DETECTION,
            AlertType.TAMPER_DETECTION,
            AlertType.EQUIPMENT_FAILURE,
            AlertType.OUTAGE_DETECTION
        ]
        if alert_data.alert_type in high_priority_types:
            base_score += 0.1
        
        return min(1.0, base_score)
    
    @staticmethod
    async def get_recent_similar_alert(
        db: AsyncSession,
        alert_type: AlertType,
        meter_id: str,
        since: datetime
    ) -> Optional[Alert]:
        """Get recent similar alert for suppression check."""
        result = await db.execute(
            select(Alert).where(
                and_(
                    Alert.alert_type == alert_type,
                    Alert.meter_id == meter_id,
                    Alert.detected_at >= since,
                    Alert.status.in_([AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED, AlertStatus.IN_PROGRESS])
                )
            ).order_by(desc(Alert.detected_at)).limit(1)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_alert_by_id(db: AsyncSession, alert_id: str) -> Optional[Alert]:
        """Get alert by ID with related data."""
        result = await db.execute(
            select(Alert)
            .options(
                selectinload(Alert.notifications),
                selectinload(Alert.fraud_evidence)
            )
            .where(Alert.alert_id == alert_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_alerts_by_status(
        db: AsyncSession,
        status: AlertStatus,
        limit: int = 100,
        offset: int = 0
    ) -> List[Alert]:
        """Get alerts by status."""
        result = await db.execute(
            select(Alert)
            .where(Alert.status == status)
            .order_by(desc(Alert.detected_at))
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_alerts_by_meter(
        db: AsyncSession,
        meter_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Alert]:
        """Get alerts for a specific meter."""
        query = select(Alert).where(Alert.meter_id == meter_id)
        
        if start_date:
            query = query.where(Alert.detected_at >= start_date)
        if end_date:
            query = query.where(Alert.detected_at <= end_date)
        
        query = query.order_by(desc(Alert.detected_at)).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_alerts_by_customer(
        db: AsyncSession,
        customer_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[Alert]:
        """Get alerts for a specific customer."""
        query = select(Alert).where(Alert.customer_id == customer_id)
        
        if start_date:
            query = query.where(Alert.detected_at >= start_date)
        if end_date:
            query = query.where(Alert.detected_at <= end_date)
        
        query = query.order_by(desc(Alert.detected_at)).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_alert(
        db: AsyncSession,
        alert_id: str,
        update_data: AlertUpdate,
        updated_by: str
    ) -> Optional[Alert]:
        """Update alert information."""
        alert = await AlertCRUD.get_alert_by_id(db, alert_id)
        if not alert:
            return None
        
        update_dict = update_data.dict(exclude_unset=True)
        
        for field, value in update_dict.items():
            if hasattr(alert, field):
                setattr(alert, field, value)
        
        # Set status-specific timestamps
        if update_data.status:
            if update_data.status == AlertStatus.ACKNOWLEDGED and not alert.acknowledged_at:
                alert.acknowledged_by = updated_by
                alert.acknowledged_at = datetime.utcnow()
            elif update_data.status == AlertStatus.RESOLVED and not alert.resolved_at:
                alert.resolved_by = updated_by
                alert.resolved_at = datetime.utcnow()
        
        if update_data.assigned_to and not alert.assigned_at:
            alert.assigned_at = datetime.utcnow()
        
        alert.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(alert)
        
        logger.info(
            f"Updated alert",
            alert_id=alert_id,
            updated_by=updated_by,
            status=alert.status.value if alert.status else None
        )
        
        return alert
    
    @staticmethod
    async def get_high_priority_alerts(
        db: AsyncSession,
        priority_threshold: float = 0.7,
        limit: int = 50
    ) -> List[Alert]:
        """Get high priority open alerts."""
        result = await db.execute(
            select(Alert)
            .where(
                and_(
                    Alert.status.in_([AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED]),
                    Alert.priority_score >= priority_threshold
                )
            )
            .order_by(desc(Alert.priority_score), desc(Alert.detected_at))
            .limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_alert_statistics(
        db: AsyncSession,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Get alert statistics for a date range."""
        
        # Total alerts by type
        type_stats = await db.execute(
            select(
                Alert.alert_type,
                func.count(Alert.alert_id).label('count')
            )
            .where(
                and_(
                    Alert.detected_at >= start_date,
                    Alert.detected_at <= end_date
                )
            )
            .group_by(Alert.alert_type)
        )
        
        # Alerts by severity
        severity_stats = await db.execute(
            select(
                Alert.severity,
                func.count(Alert.alert_id).label('count')
            )
            .where(
                and_(
                    Alert.detected_at >= start_date,
                    Alert.detected_at <= end_date
                )
            )
            .group_by(Alert.severity)
        )
        
        # Alerts by status
        status_stats = await db.execute(
            select(
                Alert.status,
                func.count(Alert.alert_id).label('count')
            )
            .where(
                and_(
                    Alert.detected_at >= start_date,
                    Alert.detected_at <= end_date
                )
            )
            .group_by(Alert.status)
        )
        
        # Average resolution time
        resolution_time = await db.execute(
            select(
                func.avg(
                    func.extract('epoch', Alert.resolved_at - Alert.detected_at) / 3600
                ).label('avg_resolution_hours')
            )
            .where(
                and_(
                    Alert.detected_at >= start_date,
                    Alert.detected_at <= end_date,
                    Alert.resolved_at.is_not(None)
                )
            )
        )
        
        return {
            'by_type': {row.alert_type.value: row.count for row in type_stats},
            'by_severity': {row.severity.value: row.count for row in severity_stats},
            'by_status': {row.status.value: row.count for row in status_stats},
            'avg_resolution_hours': resolution_time.scalar() or 0
        }


class FraudEvidenceCRUD:
    """CRUD operations for fraud evidence management."""
    
    @staticmethod
    async def create_fraud_evidence(
        db: AsyncSession,
        evidence_data: FraudEvidenceCreate
    ) -> FraudEvidence:
        """Create fraud evidence record."""
        
        evidence = FraudEvidence(
            alert_id=evidence_data.alert_id,
            meter_id=evidence_data.meter_id,
            fraud_type=evidence_data.fraud_type,
            fraud_confidence=evidence_data.fraud_confidence,
            evidence_type=evidence_data.evidence_type,
            evidence_description=evidence_data.evidence_description,
            evidence_data=evidence_data.evidence_data,
            baseline_data=evidence_data.baseline_data,
            anomaly_data=evidence_data.anomaly_data,
            statistical_analysis=evidence_data.statistical_analysis,
            pattern_type=evidence_data.pattern_type,
            pattern_duration=evidence_data.pattern_duration,
            pattern_frequency=evidence_data.pattern_frequency,
            estimated_loss_kwh=evidence_data.estimated_loss_kwh,
            estimated_loss_amount=evidence_data.estimated_loss_amount,
            impact_period_start=evidence_data.impact_period_start,
            impact_period_end=evidence_data.impact_period_end,
            detection_method=evidence_data.detection_method,
            model_version=evidence_data.model_version
        )
        
        db.add(evidence)
        await db.commit()
        await db.refresh(evidence)
        
        logger.info(
            f"Created fraud evidence",
            alert_id=evidence_data.alert_id,
            fraud_type=evidence_data.fraud_type.value,
            confidence=evidence_data.fraud_confidence
        )
        
        return evidence
    
    @staticmethod
    async def get_evidence_by_alert(db: AsyncSession, alert_id: str) -> List[FraudEvidence]:
        """Get all evidence for an alert."""
        result = await db.execute(
            select(FraudEvidence)
            .where(FraudEvidence.alert_id == alert_id)
            .order_by(desc(FraudEvidence.detection_timestamp))
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_evidence_by_meter(
        db: AsyncSession,
        meter_id: str,
        fraud_type: Optional[FraudType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[FraudEvidence]:
        """Get fraud evidence for a meter."""
        query = select(FraudEvidence).where(FraudEvidence.meter_id == meter_id)
        
        if fraud_type:
            query = query.where(FraudEvidence.fraud_type == fraud_type)
        if start_date:
            query = query.where(FraudEvidence.detection_timestamp >= start_date)
        if end_date:
            query = query.where(FraudEvidence.detection_timestamp <= end_date)
        
        query = query.order_by(desc(FraudEvidence.detection_timestamp))
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def verify_evidence(
        db: AsyncSession,
        evidence_id: int,
        verified_by: str,
        verification_notes: Optional[str] = None
    ) -> Optional[FraudEvidence]:
        """Mark evidence as verified."""
        result = await db.execute(
            select(FraudEvidence).where(FraudEvidence.id == evidence_id)
        )
        evidence = result.scalar_one_or_none()
        
        if not evidence:
            return None
        
        evidence.is_verified = True
        evidence.verified_by = verified_by
        evidence.verified_at = datetime.utcnow()
        evidence.verification_notes = verification_notes
        evidence.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(evidence)
        
        logger.info(
            f"Verified fraud evidence",
            evidence_id=evidence_id,
            verified_by=verified_by
        )
        
        return evidence
    
    @staticmethod
    async def get_fraud_statistics(
        db: AsyncSession,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Get fraud detection statistics."""
        
        # Fraud by type
        type_stats = await db.execute(
            select(
                FraudEvidence.fraud_type,
                func.count(FraudEvidence.id).label('count'),
                func.avg(FraudEvidence.fraud_confidence).label('avg_confidence'),
                func.sum(FraudEvidence.estimated_loss_kwh).label('total_loss_kwh'),
                func.sum(FraudEvidence.estimated_loss_amount).label('total_loss_amount')
            )
            .where(
                and_(
                    FraudEvidence.detection_timestamp >= start_date,
                    FraudEvidence.detection_timestamp <= end_date
                )
            )
            .group_by(FraudEvidence.fraud_type)
        )
        
        # Verification rate
        verification_stats = await db.execute(
            select(
                func.count(FraudEvidence.id).label('total'),
                func.count(FraudEvidence.id).filter(FraudEvidence.is_verified == True).label('verified')
            )
            .where(
                and_(
                    FraudEvidence.detection_timestamp >= start_date,
                    FraudEvidence.detection_timestamp <= end_date
                )
            )
        )
        
        verification_row = verification_stats.first()
        verification_rate = (verification_row.verified / verification_row.total * 100) if verification_row.total > 0 else 0
        
        return {
            'by_type': {
                row.fraud_type.value: {
                    'count': row.count,
                    'avg_confidence': float(row.avg_confidence) if row.avg_confidence else 0,
                    'total_loss_kwh': float(row.total_loss_kwh) if row.total_loss_kwh else 0,
                    'total_loss_amount': float(row.total_loss_amount) if row.total_loss_amount else 0
                }
                for row in type_stats
            },
            'verification_rate': verification_rate,
            'total_cases': verification_row.total,
            'verified_cases': verification_row.verified
        }


class AlertNotificationCRUD:
    """CRUD operations for alert notifications."""
    
    @staticmethod
    async def create_notification(
        db: AsyncSession,
        notification_data: NotificationCreate
    ) -> AlertNotification:
        """Create a new notification."""
        
        notification_id = f"NOT-{datetime.utcnow().strftime('%Y%m%d')}-{str(uuid.uuid4())[:8].upper()}"
        
        notification = AlertNotification(
            notification_id=notification_id,
            alert_id=notification_data.alert_id,
            recipient_type=notification_data.recipient_type,
            recipient_id=notification_data.recipient_id,
            recipient_contact=notification_data.recipient_contact,
            channel=notification_data.channel,
            subject=notification_data.subject,
            message_body=notification_data.message_body,
            message_template=notification_data.message_template,
            language=notification_data.language,
            scheduled_at=notification_data.scheduled_at,
            max_attempts=notification_data.max_attempts
        )
        
        db.add(notification)
        await db.commit()
        await db.refresh(notification)
        
        logger.info(
            f"Created notification",
            notification_id=notification_id,
            alert_id=notification_data.alert_id,
            channel=notification_data.channel.value,
            recipient=notification_data.recipient_contact
        )
        
        return notification
    
    @staticmethod
    async def get_pending_notifications(
        db: AsyncSession,
        channel: Optional[NotificationChannel] = None,
        limit: int = 100
    ) -> List[AlertNotification]:
        """Get pending notifications for delivery."""
        query = select(AlertNotification).where(
            and_(
                AlertNotification.status == NotificationStatus.PENDING,
                AlertNotification.scheduled_at <= datetime.utcnow(),
                AlertNotification.delivery_attempts < AlertNotification.max_attempts
            )
        )
        
        if channel:
            query = query.where(AlertNotification.channel == channel)
        
        query = query.order_by(AlertNotification.scheduled_at).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_notification_status(
        db: AsyncSession,
        notification_id: str,
        status: NotificationStatus,
        external_message_id: Optional[str] = None,
        external_response: Optional[Dict[str, Any]] = None,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> Optional[AlertNotification]:
        """Update notification delivery status."""
        result = await db.execute(
            select(AlertNotification).where(AlertNotification.notification_id == notification_id)
        )
        notification = result.scalar_one_or_none()
        
        if not notification:
            return None
        
        notification.status = status
        notification.updated_at = datetime.utcnow()
        
        if external_message_id:
            notification.external_message_id = external_message_id
        if external_response:
            notification.external_response = external_response
        if error_code:
            notification.error_code = error_code
        if error_message:
            notification.error_message = error_message
        
        # Set appropriate timestamps
        if status == NotificationStatus.SENT and not notification.sent_at:
            notification.sent_at = datetime.utcnow()
        elif status == NotificationStatus.DELIVERED and not notification.delivered_at:
            notification.delivered_at = datetime.utcnow()
        elif status == NotificationStatus.READ and not notification.read_at:
            notification.read_at = datetime.utcnow()
        elif status == NotificationStatus.FAILED and not notification.failed_at:
            notification.failed_at = datetime.utcnow()
            notification.delivery_attempts += 1
            
            # Schedule retry if attempts remaining
            if notification.delivery_attempts < notification.max_attempts:
                retry_delay = min(300 * (2 ** notification.delivery_attempts), 3600)  # Exponential backoff, max 1 hour
                notification.retry_after = datetime.utcnow() + timedelta(seconds=retry_delay)
                notification.status = NotificationStatus.PENDING
        
        await db.commit()
        await db.refresh(notification)
        
        logger.info(
            f"Updated notification status",
            notification_id=notification_id,
            status=status.value,
            attempts=notification.delivery_attempts
        )
        
        return notification
    
    @staticmethod
    async def get_notifications_by_alert(
        db: AsyncSession,
        alert_id: str
    ) -> List[AlertNotification]:
        """Get all notifications for an alert."""
        result = await db.execute(
            select(AlertNotification)
            .where(AlertNotification.alert_id == alert_id)
            .order_by(desc(AlertNotification.created_at))
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_failed_notifications(
        db: AsyncSession,
        hours_back: int = 24,
        limit: int = 100
    ) -> List[AlertNotification]:
        """Get failed notifications for investigation."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)
        
        result = await db.execute(
            select(AlertNotification)
            .where(
                and_(
                    AlertNotification.status == NotificationStatus.FAILED,
                    AlertNotification.failed_at >= cutoff_time,
                    AlertNotification.delivery_attempts >= AlertNotification.max_attempts
                )
            )
            .order_by(desc(AlertNotification.failed_at))
            .limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_notification_statistics(
        db: AsyncSession,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Get notification delivery statistics."""
        
        # Notifications by channel and status
        channel_stats = await db.execute(
            select(
                AlertNotification.channel,
                AlertNotification.status,
                func.count(AlertNotification.id).label('count')
            )
            .where(
                and_(
                    AlertNotification.created_at >= start_date,
                    AlertNotification.created_at <= end_date
                )
            )
            .group_by(AlertNotification.channel, AlertNotification.status)
        )
        
        # Delivery success rate
        success_rate = await db.execute(
            select(
                func.count(AlertNotification.id).label('total'),
                func.count(AlertNotification.id).filter(
                    AlertNotification.status.in_([NotificationStatus.DELIVERED, NotificationStatus.READ])
                ).label('successful')
            )
            .where(
                and_(
                    AlertNotification.created_at >= start_date,
                    AlertNotification.created_at <= end_date
                )
            )
        )
        
        success_row = success_rate.first()
        success_percentage = (success_row.successful / success_row.total * 100) if success_row.total > 0 else 0
        
        # Average delivery time
        avg_delivery_time = await db.execute(
            select(
                func.avg(
                    func.extract('epoch', AlertNotification.delivered_at - AlertNotification.sent_at)
                ).label('avg_delivery_seconds')
            )
            .where(
                and_(
                    AlertNotification.created_at >= start_date,
                    AlertNotification.created_at <= end_date,
                    AlertNotification.delivered_at.is_not(None),
                    AlertNotification.sent_at.is_not(None)
                )
            )
        )
        
        return {
            'by_channel_status': {
                f"{row.channel.value}_{row.status.value}": row.count
                for row in channel_stats
            },
            'success_rate': success_percentage,
            'total_notifications': success_row.total,
            'successful_deliveries': success_row.successful,
            'avg_delivery_time_seconds': avg_delivery_time.scalar() or 0
        }
    
    @staticmethod
    async def get_retry_due(
        db: AsyncSession,
        current_time: datetime
    ) -> List[AlertNotification]:
        """Get notifications that are due for retry."""
        result = await db.execute(
            select(AlertNotification)
            .where(
                and_(
                    AlertNotification.status == NotificationStatus.PENDING,
                    AlertNotification.retry_after.is_not(None),
                    AlertNotification.retry_after <= current_time,
                    AlertNotification.delivery_attempts < AlertNotification.max_attempts
                )
            )
            .order_by(AlertNotification.retry_after)
            .limit(100)  # Process in batches
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_by_notification_id(
        db: AsyncSession,
        notification_id: str
    ) -> Optional[AlertNotification]:
        """Get notification by notification ID."""
        result = await db.execute(
            select(AlertNotification)
            .where(AlertNotification.notification_id == notification_id)
        )
        return result.scalar_one_or_none()