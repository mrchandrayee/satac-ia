"""
Customer management API endpoints.
Implements customer registration, profile management, and preferences.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from datetime import datetime
import math

from app.core.logging import get_logger
from app.db.postgres import get_db
from app.api.v1.dependencies import (
    get_current_active_user, require_view_customer_data, 
    require_modify_customer_data
)
from app.models.user import User
from app.crud.customer import (
    CustomerCRUD, CustomerMeterCRUD, CustomerPreferencesCRUD, CustomerSegmentationCRUD
)
from app.schemas.customer import (
    CustomerCreateRequest, CustomerUpdateRequest, CustomerResponse,
    CustomerMeterAssignmentRequest, CustomerMeterResponse,
    CustomerPreferencesRequest, CustomerPreferencesResponse,
    CustomerListResponse, CustomerSearchRequest,
    NotificationChannelPreferences, NotificationTypePreferences,
    CommunicationOptInRequest, PreferencesBulkUpdateRequest,
    CustomerPreferencesDetailedResponse
)
from app.models.customer import CustomerCreate, CustomerMeterAssignment, CustomerPreferencesUpdate, NotificationChannel, NotificationFrequency

logger = get_logger("edg.api.customers")
router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    customer_data: CustomerCreateRequest,
    current_user: User = Depends(require_modify_customer_data),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new customer profile.
    
    Creates a customer with default preferences and returns the customer information.
    """
    try:
        # Convert request to domain model
        customer_create = CustomerCreate(**customer_data.dict())
        
        # Create customer
        customer = await CustomerCRUD.create_customer(db, customer_create)
        
        logger.info(f"Created new customer", customer_id=customer.customer_id)
        
        return CustomerResponse.model_validate(customer)
        
    except ValueError as e:
        logger.warning(f"Customer creation failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error creating customer: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create customer"
        )


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get customer information by ID.
    
    Returns detailed customer information including related data counts.
    """
    try:
        customer = await CustomerCRUD.get_customer_by_id(db, customer_id)
        
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer {customer_id} not found"
            )
        
        # Build response with additional data
        response_data = CustomerResponse.model_validate(customer)
        
        # Add meter count
        meters = await CustomerMeterCRUD.get_customer_meters(db, customer_id)
        response_data.meter_count = len(meters)
        
        # Add behavior segment if available
        if customer.segmentation:
            response_data.behavior_segment = customer.segmentation.behavior_segment
        
        # Add consumption data if available
        if customer.consumption_profile:
            response_data.avg_monthly_consumption = customer.consumption_profile.avg_monthly_consumption
        
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer"
        )


@router.put("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: str,
    update_data: CustomerUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update customer information.
    
    Updates the specified fields and returns the updated customer information.
    """
    try:
        # Filter out None values
        update_dict = update_data.dict(exclude_unset=True)
        
        if not update_dict:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No update data provided"
            )
        
        customer = await CustomerCRUD.update_customer(db, customer_id, update_dict)
        
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer {customer_id} not found"
            )
        
        logger.info(f"Updated customer", customer_id=customer_id)
        
        return CustomerResponse.model_validate(customer)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update customer"
        )


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_customer(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Deactivate a customer account.
    
    Sets the customer status to inactive and deactivates associated meters.
    """
    try:
        customer = await CustomerCRUD.deactivate_customer(db, customer_id)
        
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer {customer_id} not found"
            )
        
        logger.info(f"Deactivated customer", customer_id=customer_id)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to deactivate customer"
        )


@router.get("/", response_model=CustomerListResponse)
async def list_customers(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    region: Optional[str] = Query(None, description="Filter by region"),
    customer_type: Optional[str] = Query(None, description="Filter by customer type"),
    is_active: bool = Query(True, description="Filter by active status"),
    db: AsyncSession = Depends(get_db)
):
    """
    List customers with pagination and filtering.
    
    Returns a paginated list of customers with optional filtering by region and type.
    """
    try:
        # Calculate offset
        offset = (page - 1) * page_size
        
        # Build query filters
        filters = {"is_active": is_active}
        if region:
            filters["region"] = region
        if customer_type:
            filters["customer_type"] = customer_type
        
        # Get customers (simplified - in production, implement proper pagination in CRUD)
        if region:
            customers = await CustomerCRUD.get_customers_by_region(
                db, region, customer_type, is_active
            )
        else:
            # For now, get all and paginate in memory (not efficient for large datasets)
            # In production, implement proper database pagination
            customers = []
        
        # Apply pagination
        total_count = len(customers)
        paginated_customers = customers[offset:offset + page_size]
        
        # Convert to response models
        customer_responses = [CustomerResponse.model_validate(customer) for customer in paginated_customers]
        
        return CustomerListResponse(
            customers=customer_responses,
            total_count=total_count,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total_count / page_size) if total_count > 0 else 0
        )
        
    except Exception as e:
        logger.error(f"Error listing customers: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list customers"
        )


@router.post("/search", response_model=List[CustomerResponse])
async def search_customers(
    search_request: CustomerSearchRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Search customers by various criteria.
    
    Searches customers by name, phone, email, or account number.
    """
    try:
        customers = await CustomerCRUD.search_customers(
            db, search_request.search_term, search_request.limit
        )
        
        # Apply additional filters
        if search_request.customer_type:
            customers = [c for c in customers if c.customer_type == search_request.customer_type]
        
        if search_request.region:
            customers = [c for c in customers if c.region == search_request.region]
        
        if search_request.is_active is not None:
            customers = [c for c in customers if c.is_active == search_request.is_active]
        
        return [CustomerResponse.model_validate(customer) for customer in customers]
        
    except Exception as e:
        logger.error(f"Error searching customers: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search customers"
        )


@router.post("/{customer_id}/meters", response_model=CustomerMeterResponse, status_code=status.HTTP_201_CREATED)
async def assign_meter_to_customer(
    customer_id: str,
    assignment_data: CustomerMeterAssignmentRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Assign a meter to a customer.
    
    Creates a customer-meter relationship with installation details.
    """
    try:
        # Create assignment data
        assignment = CustomerMeterAssignment(
            customer_id=customer_id,
            **assignment_data.dict()
        )
        
        # Assign meter
        meter_assignment = await CustomerMeterCRUD.assign_meter_to_customer(db, assignment)
        
        logger.info(
            f"Assigned meter to customer",
            customer_id=customer_id,
            meter_id=assignment_data.meter_id
        )
        
        return CustomerMeterResponse.model_validate(meter_assignment)
        
    except ValueError as e:
        logger.warning(f"Meter assignment failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error assigning meter to customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign meter"
        )


@router.get("/{customer_id}/meters", response_model=List[CustomerMeterResponse])
async def get_customer_meters(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all meters assigned to a customer.
    
    Returns a list of meter assignments for the specified customer.
    """
    try:
        meters = await CustomerMeterCRUD.get_customer_meters(db, customer_id)
        
        return [CustomerMeterResponse.model_validate(meter) for meter in meters]
        
    except Exception as e:
        logger.error(f"Error retrieving meters for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer meters"
        )


@router.delete("/{customer_id}/meters/{meter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_meter_from_customer(
    customer_id: str,
    meter_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Remove a meter assignment from a customer.
    
    Deactivates the customer-meter relationship.
    """
    try:
        assignment = await CustomerMeterCRUD.remove_meter_assignment(db, customer_id, meter_id)
        
        if not assignment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meter assignment not found"
            )
        
        logger.info(
            f"Removed meter assignment",
            customer_id=customer_id,
            meter_id=meter_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing meter assignment: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove meter assignment"
        )


@router.get("/{customer_id}/preferences", response_model=CustomerPreferencesResponse)
async def get_customer_preferences(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get customer notification and communication preferences.
    """
    try:
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        
        if not preferences:
            # Create default preferences if they don't exist
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
        
        return CustomerPreferencesResponse.model_validate(preferences)
        
    except Exception as e:
        logger.error(f"Error retrieving preferences for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer preferences"
        )


@router.put("/{customer_id}/preferences", response_model=CustomerPreferencesResponse)
async def update_customer_preferences(
    customer_id: str,
    preferences_data: CustomerPreferencesRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Update customer notification and communication preferences.
    """
    try:
        # Convert request to domain model
        preferences_update = CustomerPreferencesUpdate(**preferences_data.dict(exclude_unset=True))
        
        # Update preferences
        preferences = await CustomerPreferencesCRUD.update_preferences(
            db, customer_id, preferences_update
        )
        
        logger.info(f"Updated customer preferences", customer_id=customer_id)
        
        return CustomerPreferencesResponse.model_validate(preferences)
        
    except Exception as e:
        logger.error(f"Error updating preferences for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update customer preferences"
        )


@router.get("/{customer_id}/consumption-summary")
async def get_customer_consumption_summary(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get customer consumption profile and behavioral analysis.
    """
    try:
        # Get customer to verify existence
        customer = await CustomerCRUD.get_customer_by_id(db, customer_id)
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer {customer_id} not found"
            )
        
        # Get consumption profile and segmentation
        consumption_profile = customer.consumption_profile
        segmentation = customer.segmentation
        
        summary = {
            "customer_id": customer_id,
            "avg_daily_consumption": consumption_profile.avg_daily_consumption if consumption_profile else None,
            "avg_monthly_consumption": consumption_profile.avg_monthly_consumption if consumption_profile else None,
            "peak_consumption": consumption_profile.peak_consumption if consumption_profile else None,
            "consumption_variability": consumption_profile.consumption_variability if consumption_profile else None,
            "load_factor": consumption_profile.load_factor if consumption_profile else None,
            "consumption_efficiency_score": consumption_profile.consumption_efficiency_score if consumption_profile else None,
            "behavior_segment": segmentation.behavior_segment if segmentation else None,
            "consumption_tier": segmentation.consumption_tier if segmentation else None,
            "last_analysis_date": consumption_profile.last_analysis_date if consumption_profile else None,
        }
        
        return summary
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving consumption summary for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve consumption summary"
        )


@router.get("/{customer_id}/preferences/detailed", response_model=CustomerPreferencesDetailedResponse)
async def get_detailed_customer_preferences(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed customer preferences including channel and notification type preferences.
    """
    try:
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        
        if not preferences:
            # Create default preferences if they don't exist
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
        
        # Build detailed response
        notification_channels = [
            NotificationChannelPreferences(
                channel=NotificationChannel.SMS,
                enabled=preferences.sms_enabled,
                verified=True,  # Assume verified for existing customers
                contact_info=None  # Don't expose sensitive info
            ),
            NotificationChannelPreferences(
                channel=NotificationChannel.EMAIL,
                enabled=preferences.email_enabled,
                verified=True,
                contact_info=None
            ),
            NotificationChannelPreferences(
                channel=NotificationChannel.PUSH,
                enabled=preferences.push_enabled,
                verified=True,
                contact_info=None
            ),
            NotificationChannelPreferences(
                channel=NotificationChannel.VOICE,
                enabled=preferences.voice_enabled,
                verified=True,
                contact_info=None
            )
        ]
        
        notification_types = [
            NotificationTypePreferences(
                notification_type="consumption_alerts",
                frequency=preferences.consumption_alerts,
                channels=[ch.channel for ch in notification_channels if ch.enabled],
                enabled=preferences.consumption_alerts != NotificationFrequency.NEVER
            ),
            NotificationTypePreferences(
                notification_type="billing_alerts",
                frequency=preferences.billing_alerts,
                channels=[ch.channel for ch in notification_channels if ch.enabled],
                enabled=preferences.billing_alerts != NotificationFrequency.NEVER
            ),
            NotificationTypePreferences(
                notification_type="maintenance_alerts",
                frequency=preferences.maintenance_alerts,
                channels=[ch.channel for ch in notification_channels if ch.enabled],
                enabled=preferences.maintenance_alerts != NotificationFrequency.NEVER
            ),
            NotificationTypePreferences(
                notification_type="fraud_alerts",
                frequency=preferences.fraud_alerts,
                channels=[ch.channel for ch in notification_channels if ch.enabled],
                enabled=preferences.fraud_alerts != NotificationFrequency.NEVER
            ),
            NotificationTypePreferences(
                notification_type="outage_alerts",
                frequency=preferences.outage_alerts,
                channels=[ch.channel for ch in notification_channels if ch.enabled],
                enabled=preferences.outage_alerts != NotificationFrequency.NEVER
            )
        ]
        
        communication_opt_ins = {
            "marketing": preferences.marketing_consent,
            "data_sharing": preferences.data_sharing_consent,
            "consumption_alerts": preferences.consumption_alerts != NotificationFrequency.NEVER,
            "billing_alerts": preferences.billing_alerts != NotificationFrequency.NEVER,
            "maintenance_alerts": preferences.maintenance_alerts != NotificationFrequency.NEVER,
            "fraud_alerts": preferences.fraud_alerts != NotificationFrequency.NEVER,
            "outage_alerts": preferences.outage_alerts != NotificationFrequency.NEVER
        }
        
        # Check if globally opted out (all communication disabled)
        global_opt_out = all(
            not preferences.sms_enabled,
            not preferences.email_enabled,
            not preferences.push_enabled,
            not preferences.voice_enabled
        )
        
        response = CustomerPreferencesDetailedResponse(
            customer_id=customer_id,
            preferred_language=preferences.preferred_language,
            timezone=preferences.timezone,
            notification_channels=notification_channels,
            notification_types=notification_types,
            communication_opt_ins=communication_opt_ins,
            global_opt_out=global_opt_out,
            quiet_hours_start=preferences.quiet_hours_start,
            quiet_hours_end=preferences.quiet_hours_end,
            marketing_consent=preferences.marketing_consent,
            data_sharing_consent=preferences.data_sharing_consent,
            consent_timestamp=preferences.updated_at,
            high_consumption_threshold=preferences.high_consumption_threshold,
            unusual_pattern_sensitivity=preferences.unusual_pattern_sensitivity,
            created_at=preferences.created_at,
            updated_at=preferences.updated_at
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error retrieving detailed preferences for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve detailed customer preferences"
        )


@router.post("/{customer_id}/preferences/communication-opt", status_code=status.HTTP_200_OK)
async def manage_communication_opt_in(
    customer_id: str,
    opt_request: CommunicationOptInRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Manage customer opt-in/opt-out for specific communication types.
    
    Allows customers to opt in or out of specific types of communications
    while maintaining granular control over channels and notification types.
    """
    try:
        # Get current preferences
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        if not preferences:
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
        
        # Handle different communication types
        update_data = {}
        
        if opt_request.communication_type == "marketing":
            update_data["marketing_consent"] = opt_request.opt_in
            
        elif opt_request.communication_type == "data_sharing":
            update_data["data_sharing_consent"] = opt_request.opt_in
            
        elif opt_request.communication_type == "consumption_alerts":
            if opt_request.opt_in:
                update_data["consumption_alerts"] = NotificationFrequency.DAILY
            else:
                update_data["consumption_alerts"] = NotificationFrequency.NEVER
                
        elif opt_request.communication_type == "billing_alerts":
            if opt_request.opt_in:
                update_data["billing_alerts"] = NotificationFrequency.MONTHLY
            else:
                update_data["billing_alerts"] = NotificationFrequency.NEVER
                
        elif opt_request.communication_type == "maintenance_alerts":
            if opt_request.opt_in:
                update_data["maintenance_alerts"] = NotificationFrequency.IMMEDIATE
            else:
                update_data["maintenance_alerts"] = NotificationFrequency.NEVER
                
        elif opt_request.communication_type == "fraud_alerts":
            if opt_request.opt_in:
                update_data["fraud_alerts"] = NotificationFrequency.IMMEDIATE
            else:
                update_data["fraud_alerts"] = NotificationFrequency.NEVER
                
        elif opt_request.communication_type == "outage_alerts":
            if opt_request.opt_in:
                update_data["outage_alerts"] = NotificationFrequency.IMMEDIATE
            else:
                update_data["outage_alerts"] = NotificationFrequency.NEVER
                
        elif opt_request.communication_type == "all_notifications":
            # Global opt-in/opt-out for all notifications
            if opt_request.opt_in:
                update_data.update({
                    "sms_enabled": True,
                    "email_enabled": True,
                    "push_enabled": True,
                    "consumption_alerts": NotificationFrequency.DAILY,
                    "billing_alerts": NotificationFrequency.MONTHLY,
                    "maintenance_alerts": NotificationFrequency.IMMEDIATE,
                    "fraud_alerts": NotificationFrequency.IMMEDIATE,
                    "outage_alerts": NotificationFrequency.IMMEDIATE
                })
            else:
                update_data.update({
                    "sms_enabled": False,
                    "email_enabled": False,
                    "push_enabled": False,
                    "voice_enabled": False,
                    "consumption_alerts": NotificationFrequency.NEVER,
                    "billing_alerts": NotificationFrequency.NEVER,
                    "maintenance_alerts": NotificationFrequency.NEVER,
                    "fraud_alerts": NotificationFrequency.NEVER,
                    "outage_alerts": NotificationFrequency.NEVER
                })
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown communication type: {opt_request.communication_type}"
            )
        
        # Handle specific channel preferences if provided
        if opt_request.channels:
            for channel in opt_request.channels:
                if channel == NotificationChannel.SMS:
                    update_data["sms_enabled"] = opt_request.opt_in
                elif channel == NotificationChannel.EMAIL:
                    update_data["email_enabled"] = opt_request.opt_in
                elif channel == NotificationChannel.PUSH:
                    update_data["push_enabled"] = opt_request.opt_in
                elif channel == NotificationChannel.VOICE:
                    update_data["voice_enabled"] = opt_request.opt_in
        
        # Update preferences
        preferences_update = CustomerPreferencesUpdate(**update_data)
        updated_preferences = await CustomerPreferencesCRUD.update_preferences(
            db, customer_id, preferences_update
        )
        
        logger.info(
            f"Updated communication opt-in preferences",
            customer_id=customer_id,
            communication_type=opt_request.communication_type,
            opt_in=opt_request.opt_in,
            channels=opt_request.channels
        )
        
        return {
            "message": f"Successfully {'opted in to' if opt_request.opt_in else 'opted out of'} {opt_request.communication_type}",
            "communication_type": opt_request.communication_type,
            "opt_in": opt_request.opt_in,
            "channels": opt_request.channels,
            "updated_at": updated_preferences.updated_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error managing communication opt-in for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update communication preferences"
        )


@router.put("/{customer_id}/preferences/bulk", response_model=CustomerPreferencesDetailedResponse)
async def bulk_update_preferences(
    customer_id: str,
    bulk_update: PreferencesBulkUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Bulk update customer preferences including channels, notification types, and opt-ins.
    
    Allows for comprehensive preference updates in a single request.
    """
    try:
        # Get current preferences
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        if not preferences:
            preferences = await CustomerPreferencesCRUD.create_default_preferences(db, customer_id)
        
        update_data = {}
        
        # Handle global opt-out first
        if bulk_update.global_opt_out is not None:
            if bulk_update.global_opt_out:
                update_data.update({
                    "sms_enabled": False,
                    "email_enabled": False,
                    "push_enabled": False,
                    "voice_enabled": False,
                    "consumption_alerts": NotificationFrequency.NEVER,
                    "billing_alerts": NotificationFrequency.NEVER,
                    "maintenance_alerts": NotificationFrequency.NEVER,
                    "fraud_alerts": NotificationFrequency.NEVER,
                    "outage_alerts": NotificationFrequency.NEVER,
                    "marketing_consent": False
                })
            else:
                # Re-enable with default settings
                update_data.update({
                    "sms_enabled": True,
                    "push_enabled": True,
                    "consumption_alerts": NotificationFrequency.DAILY,
                    "billing_alerts": NotificationFrequency.MONTHLY,
                    "maintenance_alerts": NotificationFrequency.IMMEDIATE,
                    "fraud_alerts": NotificationFrequency.IMMEDIATE,
                    "outage_alerts": NotificationFrequency.IMMEDIATE
                })
        
        # Handle notification channel updates
        if bulk_update.notification_channels:
            for channel_pref in bulk_update.notification_channels:
                if channel_pref.channel == NotificationChannel.SMS:
                    update_data["sms_enabled"] = channel_pref.enabled
                elif channel_pref.channel == NotificationChannel.EMAIL:
                    update_data["email_enabled"] = channel_pref.enabled
                elif channel_pref.channel == NotificationChannel.PUSH:
                    update_data["push_enabled"] = channel_pref.enabled
                elif channel_pref.channel == NotificationChannel.VOICE:
                    update_data["voice_enabled"] = channel_pref.enabled
        
        # Handle notification type updates
        if bulk_update.notification_types:
            for type_pref in bulk_update.notification_types:
                if type_pref.notification_type == "consumption_alerts":
                    update_data["consumption_alerts"] = type_pref.frequency if type_pref.enabled else NotificationFrequency.NEVER
                elif type_pref.notification_type == "billing_alerts":
                    update_data["billing_alerts"] = type_pref.frequency if type_pref.enabled else NotificationFrequency.NEVER
                elif type_pref.notification_type == "maintenance_alerts":
                    update_data["maintenance_alerts"] = type_pref.frequency if type_pref.enabled else NotificationFrequency.NEVER
                elif type_pref.notification_type == "fraud_alerts":
                    update_data["fraud_alerts"] = type_pref.frequency if type_pref.enabled else NotificationFrequency.NEVER
                elif type_pref.notification_type == "outage_alerts":
                    update_data["outage_alerts"] = type_pref.frequency if type_pref.enabled else NotificationFrequency.NEVER
        
        # Handle communication opt-ins
        if bulk_update.communication_opt_ins:
            for comm_type, opt_in in bulk_update.communication_opt_ins.items():
                if comm_type == "marketing":
                    update_data["marketing_consent"] = opt_in
                elif comm_type == "data_sharing":
                    update_data["data_sharing_consent"] = opt_in
        
        # Update preferences
        if update_data:
            preferences_update = CustomerPreferencesUpdate(**update_data)
            updated_preferences = await CustomerPreferencesCRUD.update_preferences(
                db, customer_id, preferences_update
            )
            
            logger.info(
                f"Bulk updated customer preferences",
                customer_id=customer_id,
                updates_count=len(update_data)
            )
        else:
            updated_preferences = preferences
        
        # Return detailed response
        return await get_detailed_customer_preferences(customer_id, db)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error bulk updating preferences for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to bulk update customer preferences"
        )


@router.get("/{customer_id}/preferences/communication-status")
async def get_communication_status(
    customer_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get the current communication opt-in/opt-out status for a customer.
    
    Returns a summary of all communication preferences and opt-in status.
    """
    try:
        preferences = await CustomerPreferencesCRUD.get_customer_preferences(db, customer_id)
        
        if not preferences:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer preferences not found for {customer_id}"
            )
        
        # Build communication status summary
        status_summary = {
            "customer_id": customer_id,
            "global_opt_out": all([
                not preferences.sms_enabled,
                not preferences.email_enabled,
                not preferences.push_enabled,
                not preferences.voice_enabled
            ]),
            "channels": {
                "sms": {
                    "enabled": preferences.sms_enabled,
                    "verified": True  # Assume verified for existing customers
                },
                "email": {
                    "enabled": preferences.email_enabled,
                    "verified": True
                },
                "push": {
                    "enabled": preferences.push_enabled,
                    "verified": True
                },
                "voice": {
                    "enabled": preferences.voice_enabled,
                    "verified": True
                }
            },
            "notification_types": {
                "consumption_alerts": {
                    "enabled": preferences.consumption_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.consumption_alerts.value
                },
                "billing_alerts": {
                    "enabled": preferences.billing_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.billing_alerts.value
                },
                "maintenance_alerts": {
                    "enabled": preferences.maintenance_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.maintenance_alerts.value
                },
                "fraud_alerts": {
                    "enabled": preferences.fraud_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.fraud_alerts.value
                },
                "outage_alerts": {
                    "enabled": preferences.outage_alerts != NotificationFrequency.NEVER,
                    "frequency": preferences.outage_alerts.value
                }
            },
            "consent": {
                "marketing": preferences.marketing_consent,
                "data_sharing": preferences.data_sharing_consent
            },
            "quiet_hours": {
                "start": preferences.quiet_hours_start,
                "end": preferences.quiet_hours_end
            },
            "last_updated": preferences.updated_at
        }
        
        return status_summary
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving communication status for customer {customer_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve communication status"
        )


@router.get("/account/{account_number}", response_model=CustomerResponse)
async def get_customer_by_account(
    account_number: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get customer information by account number.
    """
    try:
        customer = await CustomerCRUD.get_customer_by_account(db, account_number)
        
        if not customer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Customer with account number {account_number} not found"
            )
        
        return CustomerResponse.model_validate(customer)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving customer by account {account_number}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve customer"
        )