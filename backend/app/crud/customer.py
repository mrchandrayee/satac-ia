"""
CRUD operations for customer profile and segmentation models.
Provides database operations for customer management and behavioral analysis.
"""

from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete, func, and_, or_, desc
from sqlalchemy.orm import selectinload, joinedload

from ..models.customer import (
    Customer, CustomerMeter, CustomerPreferences, CustomerConsumptionProfile, CustomerSegmentation,
    CustomerCreate, CustomerMeterAssignment, CustomerPreferencesUpdate, CustomerSegmentationData,
    BehaviorSegment, CustomerType, ConnectionType
)
from ..models.meter import Meter, MeterConsumption
from ..core.logging import get_logger

logger = get_logger("satac.crud.customer")


class CustomerCRUD:
    """CRUD operations for customer management."""
    
    @staticmethod
    async def create_customer(db: AsyncSession, customer_data: CustomerCreate) -> Customer:
        """Create a new customer profile."""
        
        # Check if customer already exists
        existing = await CustomerCRUD.get_customer_by_id(db, customer_data.customer_id)
        if existing:
            raise ValueError(f"Customer with ID {customer_data.customer_id} already exists")
        
        # Check if account number already exists
        existing_account = await CustomerCRUD.get_customer_by_account(db, customer_data.account_number)
        if existing_account:
            raise ValueError(f"Customer with account number {customer_data.account_number} already exists")
        
        customer = Customer(
            customer_id=customer_data.customer_id,
            account_number=customer_data.account_number,
            first_name=customer_data.first_name,
            last_name=customer_data.last_name,
            phone_number=customer_data.phone_number,
            email=customer_data.email,
            national_id=customer_data.national_id,
            address_line1=customer_data.address_line1,
            address_line2=customer_data.address_line2,
            city=customer_data.city,
            region=customer_data.region,
            postal_code=customer_data.postal_code,
            latitude=customer_data.latitude,
            longitude=customer_data.longitude,
            customer_type=customer_data.customer_type,
            connection_type=customer_data.connection_type,
            tariff_category=customer_data.tariff_category,
            billing_cycle=customer_data.billing_cycle,
            payment_method=customer_data.payment_method,
            credit_limit=customer_data.credit_limit
        )
        
        db.add(customer)
        await db.commit()
        await db.refresh(customer)
        
        # Create default preferences
        await CustomerPreferencesCRUD.create_default_preferences(db, customer_data.customer_id)
        
        logger.info(f"Created new customer profile", customer_id=customer_data.customer_id)
        return customer
    
    @staticmethod
    async def get_customer_by_id(db: AsyncSession, customer_id: str) -> Optional[Customer]:
        """Get customer by ID with related data."""
        result = await db.execute(
            select(Customer)
            .options(
                selectinload(Customer.preferences),
                selectinload(Customer.consumption_profile),
                selectinload(Customer.segmentation),
                selectinload(Customer.meters)
            )
            .where(Customer.customer_id == customer_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_customer_by_account(db: AsyncSession, account_number: str) -> Optional[Customer]:
        """Get customer by account number."""
        result = await db.execute(select(Customer).where(Customer.account_number == account_number))
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_customers_by_region(
        db: AsyncSession, 
        region: str, 
        customer_type: Optional[CustomerType] = None,
        is_active: bool = True
    ) -> List[Customer]:
        """Get customers by region and optionally by type."""
        query = select(Customer).where(
            and_(
                Customer.region == region,
                Customer.is_active == is_active
            )
        )
        
        if customer_type:
            query = query.where(Customer.customer_type == customer_type)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update_customer(
        db: AsyncSession, 
        customer_id: str, 
        update_data: Dict[str, Any]
    ) -> Optional[Customer]:
        """Update customer information."""
        customer = await CustomerCRUD.get_customer_by_id(db, customer_id)
        if not customer:
            return None
        
        for field, value in update_data.items():
            if hasattr(customer, field):
                setattr(customer, field, value)
        
        customer.last_updated = datetime.utcnow()
        await db.commit()
        await db.refresh(customer)
        
        logger.info(f"Updated customer profile", customer_id=customer_id)
        return customer
    
    @staticmethod
    async def deactivate_customer(db: AsyncSession, customer_id: str) -> Optional[Customer]:
        """Deactivate a customer account."""
        customer = await CustomerCRUD.get_customer_by_id(db, customer_id)
        if not customer:
            return None
        
        customer.is_active = False
        customer.last_updated = datetime.utcnow()
        
        # Also deactivate associated meters
        await db.execute(
            update(CustomerMeter)
            .where(CustomerMeter.customer_id == customer_id)
            .values(is_active=False, updated_at=datetime.utcnow())
        )
        
        await db.commit()
        await db.refresh(customer)
        
        logger.info(f"Deactivated customer account", customer_id=customer_id)
        return customer
    
    @staticmethod
    async def search_customers(
        db: AsyncSession,
        search_term: str,
        limit: int = 50
    ) -> List[Customer]:
        """Search customers by name, phone, email, or account number."""
        search_pattern = f"%{search_term}%"
        
        query = select(Customer).where(
            or_(
                Customer.first_name.ilike(search_pattern),
                Customer.last_name.ilike(search_pattern),
                Customer.phone_number.ilike(search_pattern),
                Customer.email.ilike(search_pattern),
                Customer.account_number.ilike(search_pattern)
            )
        ).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()


class CustomerMeterCRUD:
    """CRUD operations for customer-meter relationships."""
    
    @staticmethod
    async def assign_meter_to_customer(
        db: AsyncSession, 
        assignment_data: CustomerMeterAssignment
    ) -> CustomerMeter:
        """Assign a meter to a customer."""
        
        # Verify customer exists
        customer = await CustomerCRUD.get_customer_by_id(db, assignment_data.customer_id)
        if not customer:
            raise ValueError(f"Customer {assignment_data.customer_id} not found")
        
        # Verify meter exists and is not already assigned
        from ..crud.meter import MeterCRUD
        meter = await MeterCRUD.get_meter_by_id(db, assignment_data.meter_id)
        if not meter:
            raise ValueError(f"Meter {assignment_data.meter_id} not found")
        
        # Check if meter is already assigned to another active customer
        existing_assignment = await CustomerMeterCRUD.get_active_assignment_by_meter(
            db, assignment_data.meter_id
        )
        if existing_assignment:
            raise ValueError(f"Meter {assignment_data.meter_id} is already assigned to customer {existing_assignment.customer_id}")
        
        # If this is a primary meter, ensure no other primary meter exists for this customer
        if assignment_data.is_primary:
            await db.execute(
                update(CustomerMeter)
                .where(
                    and_(
                        CustomerMeter.customer_id == assignment_data.customer_id,
                        CustomerMeter.is_active == True
                    )
                )
                .values(is_primary=False)
            )
        
        assignment = CustomerMeter(
            customer_id=assignment_data.customer_id,
            meter_id=assignment_data.meter_id,
            installation_date=assignment_data.installation_date,
            is_primary=assignment_data.is_primary,
            installation_location=assignment_data.installation_location,
            installer_name=assignment_data.installer_name,
            installation_notes=assignment_data.installation_notes
        )
        
        db.add(assignment)
        await db.commit()
        await db.refresh(assignment)
        
        logger.info(
            f"Assigned meter to customer",
            customer_id=assignment_data.customer_id,
            meter_id=assignment_data.meter_id,
            is_primary=assignment_data.is_primary
        )
        
        return assignment
    
    @staticmethod
    async def get_customer_meters(db: AsyncSession, customer_id: str) -> List[CustomerMeter]:
        """Get all meters assigned to a customer."""
        result = await db.execute(
            select(CustomerMeter)
            .options(joinedload(CustomerMeter.meter))
            .where(
                and_(
                    CustomerMeter.customer_id == customer_id,
                    CustomerMeter.is_active == True
                )
            )
            .order_by(CustomerMeter.is_primary.desc(), CustomerMeter.installation_date)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_active_assignment_by_meter(db: AsyncSession, meter_id: str) -> Optional[CustomerMeter]:
        """Get active customer assignment for a meter."""
        result = await db.execute(
            select(CustomerMeter).where(
                and_(
                    CustomerMeter.meter_id == meter_id,
                    CustomerMeter.is_active == True
                )
            )
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def remove_meter_assignment(
        db: AsyncSession, 
        customer_id: str, 
        meter_id: str
    ) -> Optional[CustomerMeter]:
        """Remove meter assignment from customer."""
        assignment = await db.execute(
            select(CustomerMeter).where(
                and_(
                    CustomerMeter.customer_id == customer_id,
                    CustomerMeter.meter_id == meter_id,
                    CustomerMeter.is_active == True
                )
            )
        )
        assignment = assignment.scalar_one_or_none()
        
        if not assignment:
            return None
        
        assignment.is_active = False
        assignment.removal_date = datetime.utcnow()
        assignment.updated_at = datetime.utcnow()
        
        await db.commit()
        await db.refresh(assignment)
        
        logger.info(
            f"Removed meter assignment",
            customer_id=customer_id,
            meter_id=meter_id
        )
        
        return assignment


class CustomerPreferencesCRUD:
    """CRUD operations for customer preferences."""
    
    @staticmethod
    async def create_default_preferences(db: AsyncSession, customer_id: str) -> CustomerPreferences:
        """Create default preferences for a new customer."""
        preferences = CustomerPreferences(customer_id=customer_id)
        
        db.add(preferences)
        await db.commit()
        await db.refresh(preferences)
        
        logger.info(f"Created default preferences", customer_id=customer_id)
        return preferences
    
    @staticmethod
    async def get_customer_preferences(db: AsyncSession, customer_id: str) -> Optional[CustomerPreferences]:
        """Get customer preferences."""
        result = await db.execute(
            select(CustomerPreferences).where(CustomerPreferences.customer_id == customer_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def update_preferences(
        db: AsyncSession,
        customer_id: str,
        preferences_data: CustomerPreferencesUpdate
    ) -> Optional[CustomerPreferences]:
        """Update customer preferences."""
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        if not preferences:
            # Create preferences if they don't exist
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
        
        # Update fields
        update_data = preferences_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            if hasattr(preferences, field):
                setattr(preferences, field, value)
        
        preferences.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(preferences)
        
        logger.info(f"Updated customer preferences", customer_id=customer_id)
        return preferences
    
    @staticmethod
    async def get_customers_with_notification_preferences(
        db: AsyncSession,
        notification_type: str,
        channel: str
    ) -> List[CustomerPreferences]:
        """Get customers who have enabled specific notification types and channels."""
        channel_field = f"{channel}_enabled"
        notification_field = f"{notification_type}_alerts"
        
        # Build query dynamically based on channel and notification type
        query = select(CustomerPreferences).join(Customer)
        
        if hasattr(CustomerPreferences, channel_field):
            query = query.where(getattr(CustomerPreferences, channel_field) == True)
        
        if hasattr(CustomerPreferences, notification_field):
            query = query.where(getattr(CustomerPreferences, notification_field) != "never")
        
        query = query.where(Customer.is_active == True)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_by_customer_id(db: AsyncSession, customer_id: str) -> Optional[CustomerPreferences]:
        """Get customer preferences by customer ID."""
        result = await db.execute(
            select(CustomerPreferences).where(CustomerPreferences.customer_id == customer_id)
        )
        return result.scalar_one_or_none()


class CustomerSegmentationCRUD:
    """CRUD operations for customer segmentation."""
    
    @staticmethod
    async def create_or_update_segmentation(
        db: AsyncSession,
        customer_id: str,
        segmentation_data: CustomerSegmentationData
    ) -> CustomerSegmentation:
        """Create or update customer segmentation."""
        
        # Check if segmentation already exists
        existing = await CustomerSegmentationCRUD.get_customer_segmentation(db, customer_id)
        
        if existing:
            # Update existing segmentation
            for field, value in segmentation_data.dict(exclude_unset=True).items():
                if hasattr(existing, field):
                    setattr(existing, field, value)
            
            existing.last_segmentation_date = datetime.utcnow()
            existing.updated_at = datetime.utcnow()
            
            await db.commit()
            await db.refresh(existing)
            
            logger.info(f"Updated customer segmentation", customer_id=customer_id)
            return existing
        
        else:
            # Create new segmentation
            segmentation = CustomerSegmentation(
                customer_id=customer_id,
                behavior_segment=segmentation_data.behavior_segment,
                segment_confidence=segmentation_data.segment_confidence,
                consumption_tier=segmentation_data.consumption_tier,
                consumption_percentile=segmentation_data.consumption_percentile,
                peak_usage_segment=segmentation_data.peak_usage_segment,
                weekend_behavior=segmentation_data.weekend_behavior,
                price_sensitivity=segmentation_data.price_sensitivity,
                payment_behavior=segmentation_data.payment_behavior,
                app_usage_level=segmentation_data.app_usage_level,
                alert_responsiveness=segmentation_data.alert_responsiveness,
                conservation_participation=segmentation_data.conservation_participation,
                household_size_estimate=segmentation_data.household_size_estimate,
                appliance_ownership_score=segmentation_data.appliance_ownership_score,
                segmentation_algorithm=segmentation_data.segmentation_algorithm,
                custom_segments=segmentation_data.custom_segments,
                last_segmentation_date=datetime.utcnow()
            )
            
            db.add(segmentation)
            await db.commit()
            await db.refresh(segmentation)
            
            logger.info(f"Created customer segmentation", customer_id=customer_id)
            return segmentation
    
    @staticmethod
    async def get_customer_segmentation(db: AsyncSession, customer_id: str) -> Optional[CustomerSegmentation]:
        """Get customer segmentation."""
        result = await db.execute(
            select(CustomerSegmentation).where(CustomerSegmentation.customer_id == customer_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_customers_by_segment(
        db: AsyncSession,
        behavior_segment: BehaviorSegment,
        min_confidence: float = 0.7
    ) -> List[CustomerSegmentation]:
        """Get customers in a specific behavior segment."""
        result = await db.execute(
            select(CustomerSegmentation)
            .options(joinedload(CustomerSegmentation.customer))
            .where(
                and_(
                    CustomerSegmentation.behavior_segment == behavior_segment,
                    CustomerSegmentation.segment_confidence >= min_confidence
                )
            )
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_segment_distribution(db: AsyncSession) -> Dict[str, int]:
        """Get distribution of customers across behavior segments."""
        result = await db.execute(
            select(
                CustomerSegmentation.behavior_segment,
                func.count(CustomerSegmentation.customer_id).label('count')
            )
            .group_by(CustomerSegmentation.behavior_segment)
        )
        
        distribution = {}
        for row in result:
            distribution[row.behavior_segment.value] = row.count
        
        return distribution
    
    @staticmethod
    async def get_customers_for_resegmentation(
        db: AsyncSession,
        days_threshold: int = 30
    ) -> List[CustomerSegmentation]:
        """Get customers that need resegmentation based on age of last analysis."""
        threshold_date = datetime.utcnow() - timedelta(days=days_threshold)
        
        result = await db.execute(
            select(CustomerSegmentation)
            .options(joinedload(CustomerSegmentation.customer))
            .where(
                or_(
                    CustomerSegmentation.last_segmentation_date.is_(None),
                    CustomerSegmentation.last_segmentation_date < threshold_date
                )
            )
        )
        return result.scalars().all()


class CustomerConsumptionProfileCRUD:
    """CRUD operations for customer consumption profiles."""
    
    @staticmethod
    async def create_or_update_profile(
        db: AsyncSession,
        customer_id: str,
        profile_data: Dict[str, Any]
    ) -> CustomerConsumptionProfile:
        """Create or update customer consumption profile."""
        
        # Check if profile already exists
        existing = await CustomerConsumptionProfileCRUD.get_customer_profile(db, customer_id)
        
        if existing:
            # Update existing profile
            for field, value in profile_data.items():
                if hasattr(existing, field):
                    setattr(existing, field, value)
            
            existing.last_analysis_date = datetime.utcnow()
            existing.updated_at = datetime.utcnow()
            
            await db.commit()
            await db.refresh(existing)
            
            logger.info(f"Updated consumption profile", customer_id=customer_id)
            return existing
        
        else:
            # Create new profile
            profile = CustomerConsumptionProfile(
                customer_id=customer_id,
                last_analysis_date=datetime.utcnow(),
                **profile_data
            )
            
            db.add(profile)
            await db.commit()
            await db.refresh(profile)
            
            logger.info(f"Created consumption profile", customer_id=customer_id)
            return profile
    
    @staticmethod
    async def get_customer_profile(db: AsyncSession, customer_id: str) -> Optional[CustomerConsumptionProfile]:
        """Get customer consumption profile."""
        result = await db.execute(
            select(CustomerConsumptionProfile).where(CustomerConsumptionProfile.customer_id == customer_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_profiles_for_analysis(
        db: AsyncSession,
        days_threshold: int = 7
    ) -> List[CustomerConsumptionProfile]:
        """Get profiles that need analysis update."""
        threshold_date = datetime.utcnow() - timedelta(days=days_threshold)
        
        result = await db.execute(
            select(CustomerConsumptionProfile)
            .options(joinedload(CustomerConsumptionProfile.customer))
            .where(
                or_(
                    CustomerConsumptionProfile.last_analysis_date.is_(None),
                    CustomerConsumptionProfile.last_analysis_date < threshold_date
                )
            )
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_high_consumers(
        db: AsyncSession,
        percentile_threshold: float = 90.0
    ) -> List[CustomerConsumptionProfile]:
        """Get customers in the top consumption percentile."""
        
        # Calculate the consumption threshold for the given percentile
        percentile_query = select(
            func.percentile_cont(percentile_threshold / 100.0)
            .within_group(CustomerConsumptionProfile.avg_monthly_consumption)
        ).where(CustomerConsumptionProfile.avg_monthly_consumption.is_not(None))
        
        threshold_result = await db.execute(percentile_query)
        threshold = threshold_result.scalar()
        
        if threshold is None:
            return []
        
        # Get customers above the threshold
        result = await db.execute(
            select(CustomerConsumptionProfile)
            .options(joinedload(CustomerConsumptionProfile.customer))
            .where(CustomerConsumptionProfile.avg_monthly_consumption >= threshold)
            .order_by(desc(CustomerConsumptionProfile.avg_monthly_consumption))
        )
        
        return result.scalars().all()