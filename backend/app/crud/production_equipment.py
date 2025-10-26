"""
CRUD operations for production equipment models.
Provides database operations for transformers, generators, and transmission lines.
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func, and_, or_, desc
from sqlalchemy.orm import selectinload, joinedload

from ..models.production_equipment import (
    ProductionEquipment, Transformer, Generator, TransmissionLine,
    EquipmentMeasurement, MaintenanceRecord, ConditionAssessment,
    EquipmentCreate, TransformerCreate, GeneratorCreate, TransmissionLineCreate,
    EquipmentMeasurementCreate, MaintenanceRecordCreate, ConditionAssessmentCreate,
    EquipmentType, EquipmentStatus, VoltageLevel, MaintenanceType
)
from ..core.logging import get_logger

logger = get_logger("edg.crud.production_equipment")


class ProductionEquipmentCRUD:
    """CRUD operations for production equipment management."""
    
    @staticmethod
    async def create_equipment(db: AsyncSession, equipment_data: EquipmentCreate) -> ProductionEquipment:
        """Create a new production equipment record."""
        
        # Check if equipment already exists
        existing = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_data.equipment_id)
        if existing:
            raise ValueError(f"Equipment with ID {equipment_data.equipment_id} already exists")
        
        # Check if serial number already exists
        existing_serial = await ProductionEquipmentCRUD.get_equipment_by_serial(db, equipment_data.serial_number)
        if existing_serial:
            raise ValueError(f"Equipment with serial number {equipment_data.serial_number} already exists")
        
        equipment = ProductionEquipment(
            equipment_id=equipment_data.equipment_id,
            equipment_type=equipment_data.equipment_type,
            equipment_name=equipment_data.equipment_name,
            manufacturer=equipment_data.manufacturer,
            model=equipment_data.model,
            serial_number=equipment_data.serial_number,
            installation_date=equipment_data.installation_date,
            commissioning_date=equipment_data.commissioning_date,
            warranty_expiry=equipment_data.warranty_expiry,
            expected_life_years=equipment_data.expected_life_years,
            substation_name=equipment_data.substation_name,
            bay_number=equipment_data.bay_number,
            latitude=equipment_data.latitude,
            longitude=equipment_data.longitude,
            elevation=equipment_data.elevation,
            rated_voltage=equipment_data.rated_voltage,
            rated_power=equipment_data.rated_power,
            rated_current=equipment_data.rated_current,
            voltage_level=equipment_data.voltage_level,
            criticality_level=equipment_data.criticality_level,
            maintenance_interval_days=equipment_data.maintenance_interval_days,
            technical_specifications=equipment_data.technical_specifications,
            maintenance_procedures=equipment_data.maintenance_procedures,
            spare_parts_list=equipment_data.spare_parts_list
        )
        
        # Set next maintenance due date if interval is provided
        if equipment_data.maintenance_interval_days:
            equipment.next_maintenance_due = equipment_data.installation_date + timedelta(
                days=equipment_data.maintenance_interval_days
            )
        
        db.add(equipment)
        await db.commit()
        await db.refresh(equipment)
        
        logger.info(
            f"Created new production equipment",
            equipment_id=equipment_data.equipment_id,
            equipment_type=equipment_data.equipment_type.value,
            substation=equipment_data.substation_name
        )
        
        return equipment
    
    @staticmethod
    async def get_equipment_by_id(db: AsyncSession, equipment_id: str) -> Optional[ProductionEquipment]:
        """Get equipment by ID with related data."""
        result = await db.execute(
            select(ProductionEquipment)
            .options(
                selectinload(ProductionEquipment.measurements),
                selectinload(ProductionEquipment.maintenance_records),
                selectinload(ProductionEquipment.condition_assessments)
            )
            .where(ProductionEquipment.equipment_id == equipment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_equipment_by_serial(db: AsyncSession, serial_number: str) -> Optional[ProductionEquipment]:
        """Get equipment by serial number."""
        result = await db.execute(
            select(ProductionEquipment).where(ProductionEquipment.serial_number == serial_number)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_equipment_by_substation(
        db: AsyncSession,
        substation_name: str,
        equipment_type: Optional[EquipmentType] = None,
        status: Optional[EquipmentStatus] = None
    ) -> List[ProductionEquipment]:
        """Get equipment by substation and optionally by type and status."""
        query = select(ProductionEquipment).where(ProductionEquipment.substation_name == substation_name)
        
        if equipment_type:
            query = query.where(ProductionEquipment.equipment_type == equipment_type)
        if status:
            query = query.where(ProductionEquipment.status == status)
        
        query = query.order_by(ProductionEquipment.criticality_level, ProductionEquipment.equipment_name)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_critical_equipment(
        db: AsyncSession,
        criticality_threshold: int = 2,
        voltage_level: Optional[VoltageLevel] = None
    ) -> List[ProductionEquipment]:
        """Get critical equipment (criticality level 1-2)."""
        query = select(ProductionEquipment).where(
            ProductionEquipment.criticality_level <= criticality_threshold
        )
        
        if voltage_level:
            query = query.where(ProductionEquipment.voltage_level == voltage_level)
        
        query = query.order_by(
            ProductionEquipment.criticality_level,
            ProductionEquipment.rated_power.desc()
        )
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_equipment_due_for_maintenance(
        db: AsyncSession,
        days_ahead: int = 30
    ) -> List[ProductionEquipment]:
        """Get equipment due for maintenance within specified days."""
        cutoff_date = datetime.utcnow() + timedelta(days=days_ahead)
        
        query = select(ProductionEquipment).where(
            and_(
                ProductionEquipment.next_maintenance_due <= cutoff_date,
                ProductionEquipment.status.in_([EquipmentStatus.OPERATIONAL, EquipmentStatus.STANDBY])
            )
        ).order_by(ProductionEquipment.next_maintenance_due)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_equipment_status(
        db: AsyncSession,
        equipment_id: str,
        status: EquipmentStatus,
        updated_by: str
    ) -> Optional[ProductionEquipment]:
        """Update equipment status."""
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, equipment_id)
        if not equipment:
            return None
        
        old_status = equipment.status
        equipment.status = status
        equipment.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(equipment)
        
        logger.info(
            f"Updated equipment status",
            equipment_id=equipment_id,
            old_status=old_status.value,
            new_status=status.value,
            updated_by=updated_by
        )
        
        return equipment
    
    @staticmethod
    async def search_equipment(
        db: AsyncSession,
        search_term: str,
        equipment_type: Optional[EquipmentType] = None,
        limit: int = 50
    ) -> List[ProductionEquipment]:
        """Search equipment by name, serial number, or substation."""
        search_pattern = f"%{search_term}%"
        
        query = select(ProductionEquipment).where(
            or_(
                ProductionEquipment.equipment_name.ilike(search_pattern),
                ProductionEquipment.serial_number.ilike(search_pattern),
                ProductionEquipment.substation_name.ilike(search_pattern),
                ProductionEquipment.manufacturer.ilike(search_pattern),
                ProductionEquipment.model.ilike(search_pattern)
            )
        )
        
        if equipment_type:
            query = query.where(ProductionEquipment.equipment_type == equipment_type)
        
        query = query.limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()


class TransformerCRUD:
    """CRUD operations for transformer-specific data."""
    
    @staticmethod
    async def create_transformer(db: AsyncSession, transformer_data: TransformerCreate) -> Transformer:
        """Create transformer-specific data."""
        
        # Verify equipment exists
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, transformer_data.equipment_id)
        if not equipment:
            raise ValueError(f"Equipment {transformer_data.equipment_id} not found")
        
        if equipment.equipment_type != EquipmentType.TRANSFORMER:
            raise ValueError(f"Equipment {transformer_data.equipment_id} is not a transformer")
        
        transformer = Transformer(
            equipment_id=transformer_data.equipment_id,
            transformer_type=transformer_data.transformer_type,
            primary_voltage=transformer_data.primary_voltage,
            secondary_voltage=transformer_data.secondary_voltage,
            tertiary_voltage=transformer_data.tertiary_voltage,
            rated_mva=transformer_data.rated_mva,
            impedance_percent=transformer_data.impedance_percent,
            cooling_type=transformer_data.cooling_type,
            insulation_type=transformer_data.insulation_type,
            tank_type=transformer_data.tank_type,
            has_oltc=transformer_data.has_oltc,
            oltc_type=transformer_data.oltc_type,
            tap_positions=transformer_data.tap_positions,
            current_tap_position=transformer_data.current_tap_position,
            oil_volume=transformer_data.oil_volume,
            oil_type=transformer_data.oil_type
        )
        
        db.add(transformer)
        await db.commit()
        await db.refresh(transformer)
        
        logger.info(
            f"Created transformer data",
            equipment_id=transformer_data.equipment_id,
            transformer_type=transformer_data.transformer_type.value,
            rated_mva=transformer_data.rated_mva
        )
        
        return transformer
    
    @staticmethod
    async def get_transformer_by_equipment_id(db: AsyncSession, equipment_id: str) -> Optional[Transformer]:
        """Get transformer data by equipment ID."""
        result = await db.execute(
            select(Transformer)
            .options(joinedload(Transformer.equipment))
            .where(Transformer.equipment_id == equipment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_transformers_by_voltage_level(
        db: AsyncSession,
        voltage_level: VoltageLevel,
        min_mva: Optional[float] = None
    ) -> List[Transformer]:
        """Get transformers by voltage level and minimum MVA rating."""
        query = select(Transformer).join(ProductionEquipment).where(
            ProductionEquipment.voltage_level == voltage_level
        )
        
        if min_mva:
            query = query.where(Transformer.rated_mva >= min_mva)
        
        query = query.order_by(desc(Transformer.rated_mva))
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_transformers_due_for_oil_test(db: AsyncSession, days_ahead: int = 30) -> List[Transformer]:
        """Get transformers due for oil testing."""
        cutoff_date = datetime.utcnow() + timedelta(days=days_ahead)
        
        query = select(Transformer).join(ProductionEquipment).where(
            and_(
                Transformer.next_oil_test_due <= cutoff_date,
                ProductionEquipment.status == EquipmentStatus.OPERATIONAL
            )
        ).order_by(Transformer.next_oil_test_due)
        
        result = await db.execute(query)
        return result.scalars().all()


class GeneratorCRUD:
    """CRUD operations for generator-specific data."""
    
    @staticmethod
    async def create_generator(db: AsyncSession, generator_data: GeneratorCreate) -> Generator:
        """Create generator-specific data."""
        
        # Verify equipment exists
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, generator_data.equipment_id)
        if not equipment:
            raise ValueError(f"Equipment {generator_data.equipment_id} not found")
        
        if equipment.equipment_type != EquipmentType.GENERATOR:
            raise ValueError(f"Equipment {generator_data.equipment_id} is not a generator")
        
        generator = Generator(
            equipment_id=generator_data.equipment_id,
            generator_type=generator_data.generator_type,
            rated_mw=generator_data.rated_mw,
            rated_mvar=generator_data.rated_mvar,
            power_factor=generator_data.power_factor,
            efficiency=generator_data.efficiency,
            rated_speed=generator_data.rated_speed,
            number_of_poles=generator_data.number_of_poles,
            rotor_type=generator_data.rotor_type,
            fuel_type=generator_data.fuel_type,
            fuel_consumption_rate=generator_data.fuel_consumption_rate,
            fuel_tank_capacity=generator_data.fuel_tank_capacity,
            min_load_mw=generator_data.min_load_mw,
            max_load_mw=generator_data.max_load_mw,
            startup_time_minutes=generator_data.startup_time_minutes
        )
        
        db.add(generator)
        await db.commit()
        await db.refresh(generator)
        
        logger.info(
            f"Created generator data",
            equipment_id=generator_data.equipment_id,
            generator_type=generator_data.generator_type.value,
            rated_mw=generator_data.rated_mw
        )
        
        return generator
    
    @staticmethod
    async def get_generator_by_equipment_id(db: AsyncSession, equipment_id: str) -> Optional[Generator]:
        """Get generator data by equipment ID."""
        result = await db.execute(
            select(Generator)
            .options(joinedload(Generator.equipment))
            .where(Generator.equipment_id == equipment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_generators_by_fuel_type(
        db: AsyncSession,
        fuel_type: str,
        min_mw: Optional[float] = None
    ) -> List[Generator]:
        """Get generators by fuel type and minimum MW rating."""
        query = select(Generator).join(ProductionEquipment).where(
            Generator.fuel_type == fuel_type
        )
        
        if min_mw:
            query = query.where(Generator.rated_mw >= min_mw)
        
        query = query.order_by(desc(Generator.rated_mw))
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_available_generation_capacity(
        db: AsyncSession,
        substation_name: Optional[str] = None
    ) -> Dict[str, float]:
        """Get available generation capacity by fuel type."""
        query = select(
            Generator.fuel_type,
            func.sum(Generator.rated_mw).label('total_mw'),
            func.count(Generator.equipment_id).label('unit_count')
        ).join(ProductionEquipment).where(
            ProductionEquipment.status.in_([EquipmentStatus.OPERATIONAL, EquipmentStatus.STANDBY])
        )
        
        if substation_name:
            query = query.where(ProductionEquipment.substation_name == substation_name)
        
        query = query.group_by(Generator.fuel_type)
        
        result = await db.execute(query)
        
        capacity_summary = {}
        for row in result:
            capacity_summary[row.fuel_type] = {
                'total_mw': float(row.total_mw),
                'unit_count': row.unit_count
            }
        
        return capacity_summary


class TransmissionLineCRUD:
    """CRUD operations for transmission line data."""
    
    @staticmethod
    async def create_transmission_line(
        db: AsyncSession,
        line_data: TransmissionLineCreate
    ) -> TransmissionLine:
        """Create transmission line data."""
        
        # Verify equipment exists
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, line_data.equipment_id)
        if not equipment:
            raise ValueError(f"Equipment {line_data.equipment_id} not found")
        
        if equipment.equipment_type != EquipmentType.TRANSMISSION_LINE:
            raise ValueError(f"Equipment {line_data.equipment_id} is not a transmission line")
        
        transmission_line = TransmissionLine(
            equipment_id=line_data.equipment_id,
            line_name=line_data.line_name,
            circuit_configuration=line_data.circuit_configuration,
            number_of_circuits=line_data.number_of_circuits,
            conductor_type=line_data.conductor_type,
            conductor_size=line_data.conductor_size,
            line_length_km=line_data.line_length_km,
            tower_type=line_data.tower_type,
            number_of_towers=line_data.number_of_towers,
            from_substation=line_data.from_substation,
            to_substation=line_data.to_substation,
            from_bay=line_data.from_bay,
            to_bay=line_data.to_bay,
            thermal_rating_summer=line_data.thermal_rating_summer,
            thermal_rating_winter=line_data.thermal_rating_winter,
            emergency_rating=line_data.emergency_rating
        )
        
        db.add(transmission_line)
        await db.commit()
        await db.refresh(transmission_line)
        
        logger.info(
            f"Created transmission line data",
            equipment_id=line_data.equipment_id,
            line_name=line_data.line_name,
            length_km=line_data.line_length_km
        )
        
        return transmission_line
    
    @staticmethod
    async def get_transmission_line_by_equipment_id(
        db: AsyncSession,
        equipment_id: str
    ) -> Optional[TransmissionLine]:
        """Get transmission line data by equipment ID."""
        result = await db.execute(
            select(TransmissionLine)
            .options(joinedload(TransmissionLine.equipment))
            .where(TransmissionLine.equipment_id == equipment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_lines_by_substation(
        db: AsyncSession,
        substation_name: str,
        voltage_level: Optional[VoltageLevel] = None
    ) -> List[TransmissionLine]:
        """Get transmission lines connected to a substation."""
        query = select(TransmissionLine).join(ProductionEquipment).where(
            or_(
                TransmissionLine.from_substation == substation_name,
                TransmissionLine.to_substation == substation_name
            )
        )
        
        if voltage_level:
            query = query.where(ProductionEquipment.voltage_level == voltage_level)
        
        query = query.order_by(desc(ProductionEquipment.rated_voltage))
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_transmission_corridor_analysis(
        db: AsyncSession,
        from_substation: str,
        to_substation: str
    ) -> List[TransmissionLine]:
        """Get all transmission lines in a corridor between two substations."""
        query = select(TransmissionLine).join(ProductionEquipment).where(
            or_(
                and_(
                    TransmissionLine.from_substation == from_substation,
                    TransmissionLine.to_substation == to_substation
                ),
                and_(
                    TransmissionLine.from_substation == to_substation,
                    TransmissionLine.to_substation == from_substation
                )
            )
        ).order_by(desc(ProductionEquipment.rated_voltage))
        
        result = await db.execute(query)
        return result.scalars().all()


class EquipmentMeasurementCRUD:
    """CRUD operations for equipment measurements."""
    
    @staticmethod
    async def create_measurement(
        db: AsyncSession,
        measurement_data: EquipmentMeasurementCreate
    ) -> EquipmentMeasurement:
        """Create equipment measurement record."""
        
        # Verify equipment exists
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, measurement_data.equipment_id)
        if not equipment:
            raise ValueError(f"Equipment {measurement_data.equipment_id} not found")
        
        measurement = EquipmentMeasurement(
            equipment_id=measurement_data.equipment_id,
            timestamp=measurement_data.timestamp,
            voltage_l1=measurement_data.voltage_l1,
            voltage_l2=measurement_data.voltage_l2,
            voltage_l3=measurement_data.voltage_l3,
            current_l1=measurement_data.current_l1,
            current_l2=measurement_data.current_l2,
            current_l3=measurement_data.current_l3,
            active_power=measurement_data.active_power,
            reactive_power=measurement_data.reactive_power,
            frequency=measurement_data.frequency,
            winding_temp_1=measurement_data.winding_temp_1,
            winding_temp_2=measurement_data.winding_temp_2,
            oil_temp_top=measurement_data.oil_temp_top,
            ambient_temperature=measurement_data.ambient_temperature,
            vibration_x=measurement_data.vibration_x,
            vibration_y=measurement_data.vibration_y,
            vibration_z=measurement_data.vibration_z,
            additional_measurements=measurement_data.additional_measurements,
            measurement_source=measurement_data.measurement_source
        )
        
        db.add(measurement)
        await db.commit()
        await db.refresh(measurement)
        
        return measurement
    
    @staticmethod
    async def get_latest_measurements(
        db: AsyncSession,
        equipment_id: str,
        limit: int = 10
    ) -> List[EquipmentMeasurement]:
        """Get latest measurements for equipment."""
        query = select(EquipmentMeasurement).where(
            EquipmentMeasurement.equipment_id == equipment_id
        ).order_by(desc(EquipmentMeasurement.timestamp)).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_measurements_in_range(
        db: AsyncSession,
        equipment_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[EquipmentMeasurement]:
        """Get measurements within time range."""
        query = select(EquipmentMeasurement).where(
            and_(
                EquipmentMeasurement.equipment_id == equipment_id,
                EquipmentMeasurement.timestamp >= start_time,
                EquipmentMeasurement.timestamp <= end_time
            )
        ).order_by(EquipmentMeasurement.timestamp)
        
        result = await db.execute(query)
        return result.scalars().all()


class MaintenanceRecordCRUD:
    """CRUD operations for maintenance records."""
    
    @staticmethod
    async def create_maintenance_record(
        db: AsyncSession,
        maintenance_data: MaintenanceRecordCreate
    ) -> MaintenanceRecord:
        """Create maintenance record."""
        
        # Generate maintenance ID
        maintenance_id = f"MNT-{datetime.utcnow().strftime('%Y%m%d')}-{maintenance_data.equipment_id[-6:]}"
        
        maintenance = MaintenanceRecord(
            maintenance_id=maintenance_id,
            equipment_id=maintenance_data.equipment_id,
            maintenance_type=maintenance_data.maintenance_type,
            work_order_number=maintenance_data.work_order_number,
            description=maintenance_data.description,
            scheduled_date=maintenance_data.scheduled_date,
            actual_start_date=maintenance_data.actual_start_date,
            actual_end_date=maintenance_data.actual_end_date,
            technician_name=maintenance_data.technician_name,
            supervisor_name=maintenance_data.supervisor_name,
            contractor_name=maintenance_data.contractor_name,
            work_performed=maintenance_data.work_performed,
            parts_replaced=maintenance_data.parts_replaced,
            parts_cost=maintenance_data.parts_cost,
            labor_cost=maintenance_data.labor_cost,
            total_cost=maintenance_data.total_cost,
            recommendations=maintenance_data.recommendations
        )
        
        # Calculate duration if both start and end dates are provided
        if maintenance_data.actual_start_date and maintenance_data.actual_end_date:
            duration = maintenance_data.actual_end_date - maintenance_data.actual_start_date
            maintenance.duration_hours = duration.total_seconds() / 3600
        
        db.add(maintenance)
        await db.commit()
        await db.refresh(maintenance)
        
        # Update equipment's last maintenance date
        equipment = await ProductionEquipmentCRUD.get_equipment_by_id(db, maintenance_data.equipment_id)
        if equipment and maintenance_data.actual_end_date:
            equipment.last_maintenance_date = maintenance_data.actual_end_date
            if equipment.maintenance_interval_days:
                equipment.next_maintenance_due = maintenance_data.actual_end_date + timedelta(
                    days=equipment.maintenance_interval_days
                )
            await db.commit()
        
        logger.info(
            f"Created maintenance record",
            maintenance_id=maintenance_id,
            equipment_id=maintenance_data.equipment_id,
            maintenance_type=maintenance_data.maintenance_type.value
        )
        
        return maintenance
    
    @staticmethod
    async def get_maintenance_history(
        db: AsyncSession,
        equipment_id: str,
        maintenance_type: Optional[MaintenanceType] = None,
        limit: int = 50
    ) -> List[MaintenanceRecord]:
        """Get maintenance history for equipment."""
        query = select(MaintenanceRecord).where(
            MaintenanceRecord.equipment_id == equipment_id
        )
        
        if maintenance_type:
            query = query.where(MaintenanceRecord.maintenance_type == maintenance_type)
        
        query = query.order_by(desc(MaintenanceRecord.actual_start_date)).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_latest_maintenance(
        db: AsyncSession,
        equipment_id: str
    ) -> Optional[MaintenanceRecord]:
        """Get latest maintenance record for equipment."""
        query = select(MaintenanceRecord).where(
            MaintenanceRecord.equipment_id == equipment_id
        ).order_by(desc(MaintenanceRecord.actual_end_date)).limit(1)
        
        result = await db.execute(query)
        return result.scalar_one_or_none()


class ConditionAssessmentCRUD:
    """CRUD operations for condition assessments."""
    
    @staticmethod
    async def create_condition_assessment(
        db: AsyncSession,
        assessment_data: ConditionAssessmentCreate
    ) -> ConditionAssessment:
        """Create condition assessment."""
        
        # Generate assessment ID
        assessment_id = f"ASS-{datetime.utcnow().strftime('%Y%m%d')}-{assessment_data.equipment_id[-6:]}"
        
        assessment = ConditionAssessment(
            assessment_id=assessment_id,
            equipment_id=assessment_data.equipment_id,
            assessment_date=assessment_data.assessment_date,
            assessment_type=assessment_data.assessment_type,
            assessor_name=assessment_data.assessor_name,
            overall_condition_score=assessment_data.overall_condition_score,
            health_index=assessment_data.health_index,
            remaining_life_years=assessment_data.remaining_life_years,
            electrical_condition=assessment_data.electrical_condition,
            mechanical_condition=assessment_data.mechanical_condition,
            structural_condition=assessment_data.structural_condition,
            insulation_condition=assessment_data.insulation_condition,
            failure_probability=assessment_data.failure_probability,
            consequence_of_failure=assessment_data.consequence_of_failure,
            key_findings=assessment_data.key_findings,
            immediate_actions=assessment_data.immediate_actions,
            recommended_actions=assessment_data.recommended_actions
        )
        
        # Calculate risk score
        if assessment_data.failure_probability and assessment_data.consequence_of_failure:
            assessment.risk_score = assessment_data.failure_probability * assessment_data.consequence_of_failure
        
        db.add(assessment)
        await db.commit()
        await db.refresh(assessment)
        
        logger.info(
            f"Created condition assessment",
            assessment_id=assessment_id,
            equipment_id=assessment_data.equipment_id,
            condition_score=assessment_data.overall_condition_score
        )
        
        return assessment
    
    @staticmethod
    async def get_latest_assessment(
        db: AsyncSession,
        equipment_id: str
    ) -> Optional[ConditionAssessment]:
        """Get latest condition assessment for equipment."""
        query = select(ConditionAssessment).where(
            ConditionAssessment.equipment_id == equipment_id
        ).order_by(desc(ConditionAssessment.assessment_date)).limit(1)
        
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_equipment_by_condition_score(
        db: AsyncSession,
        max_condition_score: float = 5.0,
        equipment_type: Optional[EquipmentType] = None
    ) -> List[ConditionAssessment]:
        """Get equipment with condition scores below threshold."""
        query = select(ConditionAssessment).join(ProductionEquipment).where(
            ConditionAssessment.overall_condition_score <= max_condition_score
        )
        
        if equipment_type:
            query = query.where(ProductionEquipment.equipment_type == equipment_type)
        
        # Get latest assessment for each equipment
        subquery = select(
            ConditionAssessment.equipment_id,
            func.max(ConditionAssessment.assessment_date).label('latest_date')
        ).group_by(ConditionAssessment.equipment_id).subquery()
        
        query = query.join(
            subquery,
            and_(
                ConditionAssessment.equipment_id == subquery.c.equipment_id,
                ConditionAssessment.assessment_date == subquery.c.latest_date
            )
        ).order_by(ConditionAssessment.overall_condition_score)
        
        result = await db.execute(query)
        return result.scalars().all()