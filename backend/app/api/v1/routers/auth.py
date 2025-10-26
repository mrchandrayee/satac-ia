"""Authentication and authorization API endpoints."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.postgres import get_db
from app.models.user import (
    User, LoginRequest, LoginResponse, UserCreate, UserUpdate, 
    UserResponse, MFASetupResponse, SessionInfo
)
from app.services.auth_service import auth_service, security
from app.api.v1.dependencies import (
    get_current_user, get_current_active_user, require_manage_users
)
from app.shared.security.audit import audit_logger, AuditEventType, AuditSeverity

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/login", response_model=LoginResponse)
async def login(
    request: Request,
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    """Login user with username/password and optional MFA."""
    ip_address = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    device_fingerprint = request.headers.get("x-device-fingerprint")
    
    return await auth_service.login(
        db=db,
        login_data=login_data,
        ip_address=ip_address,
        user_agent=user_agent,
        device_fingerprint=device_fingerprint
    )

@router.post("/logout")
async def logout(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Logout current user."""
    # Extract session ID from token
    payload = auth_service.verify_token(credentials.credentials)
    session_id = payload.get("session_id")
    
    if session_id:
        await auth_service.logout(db, session_id, current_user.id)
    
    return {"message": "Successfully logged out"}

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user information."""
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        mfa_enabled=current_user.mfa_enabled,
        created_at=current_user.created_at,
        last_login=current_user.last_login,
        permissions=current_user.get_permissions()
    )

@router.post("/setup-mfa", response_model=MFASetupResponse)
async def setup_mfa(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Setup MFA for current user."""
    if current_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled"
        )
    
    mfa_setup = auth_service.setup_mfa(current_user)
    
    # Store MFA secret and backup codes (in production, encrypt these)
    current_user.mfa_secret = mfa_setup.secret
    current_user.backup_codes = ",".join(mfa_setup.backup_codes)
    await db.commit()
    
    await audit_logger.log_event(
        event_type=AuditEventType.SYSTEM_ACCESS,
        action="mfa_setup_initiated",
        user_id=current_user.id,
        severity=AuditSeverity.MEDIUM
    )
    
    return mfa_setup

@router.post("/enable-mfa")
async def enable_mfa(
    mfa_code: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Enable MFA after verifying setup code."""
    if current_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled"
        )
    
    if not current_user.mfa_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA setup not initiated"
        )
    
    # Verify the code
    if not auth_service.verify_mfa_code(current_user, mfa_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code"
        )
    
    # Enable MFA
    current_user.mfa_enabled = True
    await db.commit()
    
    await audit_logger.log_event(
        event_type=AuditEventType.SYSTEM_ACCESS,
        action="mfa_enabled",
        user_id=current_user.id,
        severity=AuditSeverity.MEDIUM
    )
    
    return {"message": "MFA enabled successfully"}

@router.post("/disable-mfa")
async def disable_mfa(
    password: str,
    mfa_code: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Disable MFA after verifying password and MFA code."""
    if not current_user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is not enabled"
        )
    
    # Verify password
    if not current_user.verify_password(password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password"
        )
    
    # Verify MFA code
    if not auth_service.verify_mfa_code(current_user, mfa_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MFA code"
        )
    
    # Disable MFA
    current_user.mfa_enabled = False
    current_user.mfa_secret = None
    current_user.backup_codes = None
    await db.commit()
    
    await audit_logger.log_event(
        event_type=AuditEventType.SYSTEM_ACCESS,
        action="mfa_disabled",
        user_id=current_user.id,
        severity=AuditSeverity.HIGH
    )
    
    return {"message": "MFA disabled successfully"}

@router.get("/sessions", response_model=List[SessionInfo])
async def get_user_sessions(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get all active sessions for current user."""
    return await auth_service.get_user_sessions(db, current_user.id)

@router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Revoke specific session."""
    await auth_service.revoke_session(db, current_user.id, session_id)
    return {"message": "Session revoked successfully"}

@router.post("/refresh")
async def refresh_token(
    refresh_token: str,
    db: AsyncSession = Depends(get_db)
):
    """Refresh access token using refresh token."""
    try:
        payload = auth_service.verify_token(refresh_token, "refresh")
        user_id = payload.get("sub")
        session_id = payload.get("session_id")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Get user and verify session
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive"
            )
        
        # Create new access token
        token_data = {
            "sub": user.id,
            "username": user.username,
            "role": user.role,
            "session_id": session_id
        }
        
        access_token = auth_service.create_access_token(token_data)
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": auth_service.access_token_expire_minutes * 60
        }
        
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

# User management endpoints (admin only)
@router.post("/users", response_model=UserResponse)
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(require_manage_users),
    db: AsyncSession = Depends(get_db)
):
    """Create new user (admin only)."""
    # Check if username or email already exists
    result = await db.execute(
        select(User).where(
            (User.username == user_data.username) | (User.email == user_data.email)
        )
    )
    existing_user = result.scalar_one_or_none()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already exists"
        )
    
    # Create new user
    new_user = User(
        username=user_data.username,
        email=user_data.email,
        full_name=user_data.full_name,
        role=user_data.role.value
    )
    new_user.set_password(user_data.password)
    
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    
    await audit_logger.log_event(
        event_type=AuditEventType.SYSTEM_ACCESS,
        action="user_created",
        user_id=current_user.id,
        resource=f"user:{new_user.id}",
        severity=AuditSeverity.MEDIUM,
        details={"created_user": new_user.username, "role": new_user.role}
    )
    
    return UserResponse(
        id=new_user.id,
        username=new_user.username,
        email=new_user.email,
        full_name=new_user.full_name,
        role=new_user.role,
        is_active=new_user.is_active,
        is_verified=new_user.is_verified,
        mfa_enabled=new_user.mfa_enabled,
        created_at=new_user.created_at,
        last_login=new_user.last_login,
        permissions=new_user.get_permissions()
    )

@router.get("/users", response_model=List[UserResponse])
async def list_users(
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(require_manage_users),
    db: AsyncSession = Depends(get_db)
):
    """List all users (admin only)."""
    result = await db.execute(select(User).offset(skip).limit(limit))
    users = result.scalars().all()
    
    return [
        UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_verified=user.is_verified,
            mfa_enabled=user.mfa_enabled,
            created_at=user.created_at,
            last_login=user.last_login,
            permissions=user.get_permissions()
        )
        for user in users
    ]

@router.put("/users/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    user_data: UserUpdate,
    current_user: User = Depends(require_manage_users),
    db: AsyncSession = Depends(get_db)
):
    """Update user (admin only)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update fields
    if user_data.email is not None:
        user.email = user_data.email
    if user_data.full_name is not None:
        user.full_name = user_data.full_name
    if user_data.role is not None:
        user.role = user_data.role.value
    if user_data.is_active is not None:
        user.is_active = user_data.is_active
    
    await db.commit()
    await db.refresh(user)
    
    await audit_logger.log_event(
        event_type=AuditEventType.DATA_MODIFICATION,
        action="user_updated",
        user_id=current_user.id,
        resource=f"user:{user.id}",
        severity=AuditSeverity.MEDIUM,
        details={"updated_user": user.username}
    )
    
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        is_verified=user.is_verified,
        mfa_enabled=user.mfa_enabled,
        created_at=user.created_at,
        last_login=user.last_login,
        permissions=user.get_permissions()
    )