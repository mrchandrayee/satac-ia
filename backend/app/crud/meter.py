"""
CRUD operations for meter data models.
Provides database operations for meters, consumption data, and status information.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func, and_, or_
from sqlalchemy.orm import selectinload

from ..models.meter import (
    Meter, MeterConsumption, PowerQuality, MeterStatus,
    MeterRegistration, MeterConsumptionCreate, MeterInfo
)
from ..utils.meter_validation import validate_meter_reading, ValidationResult
from ..core.logging import get_logger

logger = get_logger("satac.crud.meter")


class MeterCRUD:
    """CRUD operations for meter management."""
    
    @staticmethod
    async def create_meter(db: AsyncSession, meter_data: MeterRegistration) -> Meter:
        """Create a new meter registration."""
        
        # Check if meter already exists
        existing = await MeterCRUD.get_meter_by_id(db, meter_data.meter_id)
        if existing:
            raise ValueError(f"Meter with ID {meter_data.meter_id} already exists")
        
        # Check if serial number already exists
        existing_serial = await MeterCRUD.get_meter_by_serial(db, meter_data.serial_number)
        if existing_serial:
            raise ValueError(f"Meter with serial number {meter_data.serial_number} already exists")
        
        meter = Meter(
            meter_id=meter_data.meter_id,
            serial_number=meter_data.serial_number,
            manufacturer=meter_data.manufacturer,
            model=meter_data.model,
            firmware_version=meter_data.firmware_version,
            installation_date=datetime.utcnow(),
            latitude=meter_data.latitude,
            longitude=meter_data.longitude,
            address=meter_data.address,
            zone=meter_data.zone,
            max_current=meter_data.max_current,
            voltage_rating=meter_data.voltage_rating,
            accuracy_class=meter_data.accuracy_class,
            communication_type=meter_data.communication_type,
            sim_card_number=meter_data.sim_card_number
        )
        
        db.add(meter)
        await db.commit()
        await db.refresh(meter)
        
        logger.info(f"Created new meter registration", meter_id=meter_data.meter_id)
        return meter
    
    @staticmethod
    async def get_meter_by_id(db: AsyncSession, meter_id: str) -> Optional[Meter]:
        """Get meter by ID."""
        result = await db.execute(select(Meter).where(Meter.meter_id == meter_id))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_meter_by_serial(db: AsyncSession, serial_number: str) -> Optional[Meter]:
        """Get meter by serial number."""
        result = await db.execute(select(Meter).where(Meter.serial_number == serial_number))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_meters_by_zone(db: AsyncSession, zone: str, status: Optional[str] = None) -> List[Meter]:
        """Get meters by zone and optionally by status."""
        query = select(Meter).where(Meter.zone == zone)
        if status:
            query = query.where(Meter.status == status)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_meter_status(db: AsyncSession, meter_id: str, status: str) -> Optional[Meter]:
        """Update meter status."""
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            return None
        
        meter.status = status
        meter.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(meter)
        
        logger.info(f"Updated meter status", meter_id=meter_id, status=status)
        return meter
    
    @staticmethod
    async def get_meters_for_maintenance(db: AsyncSession, days_threshold: int = 365) -> List[Meter]:
        """Get meters that need maintenance based on last maintenance date."""
        threshold_date = datetime.utcnow() - timedelta(days=days_threshold)
        
        query = select(Meter).where(
            or_(
                Meter.last_maintenance.is_(None),
                Meter.last_maintenance < threshold_date
            )
        ).where(Meter.status.in_(["active", "maintenance"]))
        
        result = await db.execute(query)
        return result.scalars().all()


class MeterConsumptionCRUD:
    """CRUD operations for meter consumption data."""
    
    @staticmethod
    async def create_consumption_record(
        db: AsyncSession, 
        consumption_data: MeterConsumptionCreate,
        validate_data: bool = True
    ) -> MeterConsumption:
        """Create a new consumption record with validation."""
        
        # Verify meter exists
        meter = await MeterCRUD.get_meter_by_id(db, consumption_data.meter_id)
        if not meter:
            raise ValueError(f"Meter {consumption_data.meter_id} not found")
        
        # Get previous reading for validation
        previous_reading = None
        if validate_data:
            previous_reading = await MeterConsumptionCRUD.get_latest_reading(
                db, consumption_data.meter_id
            )
        
        # Validate the data
        validated_data = consumption_data.readings.dict()
        validation_flags = None
        
        if validate_data:
            validation_result, validated_data, messages = validate_meter_reading(
                consumption_data.meter_id,
                consumption_data.timestamp,
                consumption_data.readings.dict(),
                previous_reading.dict() if previous_reading else None
            )
            
            if validation_result == ValidationResult.ERROR:
                raise ValueError(f"Validation failed: {'; '.join(messages)}")
            
            if validation_result in [ValidationResult.WARNING, ValidationResult.CRITICAL]:
                logger.warning(
                    f"Data quality issues detected",
                    meter_id=consumption_data.meter_id,
                    messages=messages
                )
        
        # Create consumption record
        consumption = MeterConsumption(
            meter_id=consumption_data.meter_id,
            timestamp=consumption_data.timestamp,
            active_energy_import=validated_data.get('active_energy_import'),
            active_energy_export=validated_data.get('active_energy_export'),
            reactive_energy_import=validated_data.get('reactive_energy_import'),
            reactive_energy_export=validated_data.get('reactive_energy_export'),
            active_power=validated_data.get('active_power'),
            reactive_power=validated_data.get('reactive_power'),
            apparent_power=validated_data.get('apparent_power'),
            power_factor=validated_data.get('power_factor'),
            frequency=validated_data.get('frequency'),
            voltage_l1=validated_data.get('voltage_l1'),
            voltage_l2=validated_data.get('voltage_l2'),
            voltage_l3=validated_data.get('voltage_l3'),
            current_l1=validated_data.get('current_l1'),
            current_l2=validated_data.get('current_l2'),
            current_l3=validated_data.get('current_l3'),
            data_quality_score=validated_data.get('data_quality_score', 1.0),
            is_estimated=validated_data.get('is_estimated', False),
            validation_flags=validated_data.get('validation_flags'),
            communication_quality=consumption_data.communication_quality
        )
        
        db.add(consumption)
        await db.commit()
        await db.refresh(consumption)
        
        logger.info(
            f"Created consumption record",
            meter_id=consumption_data.meter_id,
            timestamp=consumption_data.timestamp,
            quality_score=consumption.data_quality_score
        )
        
        return consumption
    
    @staticmethod
    async def get_latest_reading(db: AsyncSession, meter_id: str) -> Optional[MeterConsumption]:
        """Get the latest consumption reading for a meter."""
        query = select(MeterConsumption).where(
            MeterConsumption.meter_id == meter_id
        ).order_by(MeterConsumption.timestamp.desc()).limit(1)
        
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_consumption_history(
        db: AsyncSession,
        meter_id: str,
        start_date: datetime,
        end_date: datetime,
        limit: Optional[int] = None
    ) -> List[MeterConsumption]:
        """Get consumption history for a meter within date range."""
        query = select(MeterConsumption).where(
            and_(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= start_date,
                MeterConsumption.timestamp <= end_date
            )
        ).order_by(MeterConsumption.timestamp.desc())
        
        if limit:
            query = query.limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_daily_consumption(
        db: AsyncSession,
        meter_id: str,
        date: datetime
    ) -> Dict[str, Any]:
        """Get daily consumption summary for a meter."""
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        # Get first and last readings of the day
        first_reading_query = select(MeterConsumption).where(
            and_(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= start_of_day,
                MeterConsumption.timestamp < end_of_day
            )
        ).order_by(MeterConsumption.timestamp.asc()).limit(1)
        
        last_reading_query = select(MeterConsumption).where(
            and_(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= start_of_day,
                MeterConsumption.timestamp < end_of_day
            )
        ).order_by(MeterConsumption.timestamp.desc()).limit(1)
        
        first_result = await db.execute(first_reading_query)
        last_result = await db.execute(last_reading_query)
        
        first_reading = first_result.scalar_one_or_none()
        last_reading = last_result.scalar_one_or_none()
        
        if not first_reading or not last_reading:
            return {
                'date': date.date(),
                'consumption': 0.0,
                'reading_count': 0,
                'data_available': False
            }
        
        consumption = last_reading.active_energy_import - first_reading.active_energy_import
        
        # Get reading count and quality metrics
        stats_query = select(
            func.count(MeterConsumption.id).label('reading_count'),
            func.avg(MeterConsumption.data_quality_score).label('avg_quality'),
            func.min(MeterConsumption.data_quality_score).label('min_quality')
        ).where(
            and_(
                MeterConsumption.meter_id == meter_id,
                MeterConsumption.timestamp >= start_of_day,
                MeterConsumption.timestamp < end_of_day
            )
        )
        
        stats_result = await db.execute(stats_query)
        stats = stats_result.first()
        
        return {
            'date': date.date(),
            'consumption': max(0.0, consumption),  # Ensure non-negative
            'reading_count': stats.reading_count,
            'avg_quality_score': float(stats.avg_quality) if stats.avg_quality else 1.0,
            'min_quality_score': float(stats.min_quality) if stats.min_quality else 1.0,
            'data_available': True,
            'first_reading_time': first_reading.timestamp,
            'last_reading_time': last_reading.timestamp
        }
    
    @staticmethod
    async def get_low_quality_readings(
        db: AsyncSession,
        threshold: float = 0.8,
        hours_back: int = 24
    ) -> List[MeterConsumption]:
        """Get readings with low data quality scores."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)
        
        query = select(MeterConsumption).where(
            and_(
                MeterConsumption.data_quality_score < threshold,
                MeterConsumption.timestamp >= cutoff_time
            )
        ).order_by(MeterConsumption.timestamp.desc())
        
        result = await db.execute(query)
        return result.scalars().all()


class MeterStatusCRUD:
    """CRUD operations for meter status data."""
    
    @staticmethod
    async def create_status_record(
        db: AsyncSession,
        meter_id: str,
        timestamp: datetime,
        status_data: Dict[str, Any]
    ) -> MeterStatus:
        """Create a new meter status record."""
        
        # Verify meter exists
        meter = await MeterCRUD.get_meter_by_id(db, meter_id)
        if not meter:
            raise ValueError(f"Meter {meter_id} not found")
        
        status = MeterStatus(
            meter_id=meter_id,
            timestamp=timestamp,
            tamper_detected=status_data.get('tamper_detected', False),
            tamper_type=status_data.get('tamper_type'),
            tamper_details=status_data.get('tamper_details'),
            signal_strength=status_data.get('signal_strength'),
            communication_errors=status_data.get('communication_errors', 0),
            last_successful_communication=status_data.get('last_successful_communication'),
            battery_level=status_data.get('battery_level'),
            internal_temperature=status_data.get('internal_temperature'),
            memory_usage=status_data.get('memory_usage'),
            diagnostic_flags=status_data.get('diagnostic_flags'),
            error_codes=status_data.get('error_codes')
        )
        
        db.add(status)
        await db.commit()
        await db.refresh(status)
        
        # Update meter status if tamper detected
        if status_data.get('tamper_detected'):
            await MeterCRUD.update_meter_status(db, meter_id, "tampered")
            logger.warning(f"Tamper detected for meter", meter_id=meter_id)
        
        logger.info(f"Created status record", meter_id=meter_id, timestamp=timestamp)
        return status
    
    @staticmethod
    async def get_latest_status(db: AsyncSession, meter_id: str) -> Optional[MeterStatus]:
        """Get the latest status record for a meter."""
        query = select(MeterStatus).where(
            MeterStatus.meter_id == meter_id
        ).order_by(MeterStatus.timestamp.desc()).limit(1)
        
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_tampered_meters(db: AsyncSession, hours_back: int = 24) -> List[MeterStatus]:
        """Get meters with recent tamper detection."""
        cutoff_time = datetime.utcnow() - timedelta(hours=hours_back)
        
        query = select(MeterStatus).where(
            and_(
                MeterStatus.tamper_detected == True,
                MeterStatus.timestamp >= cutoff_time
            )
        ).order_by(MeterStatus.timestamp.desc())
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_meters_with_low_battery(
        db: AsyncSession,
        threshold: float = 20.0
    ) -> List[MeterStatus]:
        """Get meters with low battery levels."""
        # Get latest status for each meter with low battery
        subquery = select(
            MeterStatus.meter_id,
            func.max(MeterStatus.timestamp).label('latest_timestamp')
        ).group_by(MeterStatus.meter_id).subquery()
        
        query = select(MeterStatus).join(
            subquery,
            and_(
                MeterStatus.meter_id == subquery.c.meter_id,
                MeterStatus.timestamp == subquery.c.latest_timestamp
            )
        ).where(
            and_(
                MeterStatus.battery_level.is_not(None),
                MeterStatus.battery_level < threshold
            )
        )
        
        result = await db.execute(query)
        return result.scalars().all()