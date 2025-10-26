"""FastAPI dependencies for EDG-IA system."""

from typing import Optional
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.mongo import get_database
from app.db.postgres import get_db
from app.models.user import User, Permission, UserRole
from app.services.auth_service import auth_service

security = HTTPBearer()

def get_collection(collection_name: str):
    """Get MongoDB collection."""
    db = get_database()
    return db[collection_name]

async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Get current authenticated user."""
    token = credentials.credentials
    user = await auth_service.get_current_user(db, token)
    
    # Log data access for audit
    from app.shared.security.audit import audit_logger, AuditEventType, AuditSeverity
    await audit_logger.log_data_access(
        user_id=user.id,
        resource=str(request.url),
        action="api_access",
        session_id=getattr(request.state, 'session_id', None),
        ip_address=request.client.host if request.client else None
    )
    
    return user

async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current active user."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user"
        )
    return current_user

def require_permission(permission: Permission):
    """Dependency to require specific permission."""
    async def permission_checker(
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        if not current_user.has_permission(permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission required: {permission.value}"
            )
        return current_user
    return permission_checker

def require_role(*roles: UserRole):
    """Dependency to require specific role(s)."""
    async def role_checker(
        current_user: User = Depends(get_current_active_user)
    ) -> User:
        if current_user.role not in [role.value for role in roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role required: {', '.join([role.value for role in roles])}"
            )
        return current_user
    return role_checker

# Common permission dependencies
require_manage_users = require_permission(Permission.MANAGE_USERS)
require_manage_system = require_permission(Permission.MANAGE_SYSTEM)
require_view_network = require_permission(Permission.VIEW_NETWORK)
require_manage_network = require_permission(Permission.MANAGE_NETWORK)
require_control_equipment = require_permission(Permission.CONTROL_EQUIPMENT)
require_view_customer_data = require_permission(Permission.VIEW_CUSTOMER_DATA)
require_modify_customer_data = require_permission(Permission.MODIFY_CUSTOMER_DATA)
require_view_consumption_data = require_permission(Permission.VIEW_CONSUMPTION_DATA)
require_export_data = require_permission(Permission.EXPORT_DATA)
require_view_alerts = require_permission(Permission.VIEW_ALERTS)
require_manage_alerts = require_permission(Permission.MANAGE_ALERTS)
require_investigate_fraud = require_permission(Permission.INVESTIGATE_FRAUD)
require_view_maintenance = require_permission(Permission.VIEW_MAINTENANCE)
require_schedule_maintenance = require_permission(Permission.SCHEDULE_MAINTENANCE)
require_execute_maintenance = require_permission(Permission.EXECUTE_MAINTENANCE)
require_view_analytics = require_permission(Permission.VIEW_ANALYTICS)
require_create_reports = require_permission(Permission.CREATE_REPORTS)

# Common role dependencies
require_admin = require_role(UserRole.SUPER_ADMIN, UserRole.SYSTEM_ADMIN)
require_operator = require_role(UserRole.SUPER_ADMIN, UserRole.SYSTEM_ADMIN, UserRole.NETWORK_OPERATOR)
require_technician = require_role(UserRole.SUPER_ADMIN, UserRole.SYSTEM_ADMIN, UserRole.MAINTENANCE_TECHNICIAN)