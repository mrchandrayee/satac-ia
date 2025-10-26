"""Authentication and authorization service for EDG-IA system."""

import secrets
import pyotp
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import Optional, List, Tuple
from fastapi import HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, update
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.user import (
    User, UserSession, MFAToken, UserRole, Permission,
    LoginRequest, LoginResponse, UserResponse, MFASetupResponse,
    SessionInfo, pwd_context
)
from app.shared.security.audit import audit_logger, AuditEventType, AuditSeverity

security = HTTPBearer()

class AuthService:
    """Authentication and authorization service."""
    
    def __init__(self):
        self.secret_key = settings.secret_key
        self.algorithm = settings.algorithm
        self.access_token_expire_minutes = settings.access_token_expire_minutes
        self.refresh_token_expire_days = 7
        self.max_failed_attempts = 5
        self.lockout_duration_minutes = 30
        self.session_timeout_minutes = 480  # 8 hours
        self.mfa_token_expire_minutes = 5
    
    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """Create JWT access token."""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        to_encode.update({"exp": expire, "type": "access"})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def create_refresh_token(self, data: dict) -> str:
        """Create JWT refresh token."""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire_days)
        to_encode.update({"exp": expire, "type": "refresh"})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
    
    def verify_token(self, token: str, token_type: str = "access") -> dict:
        """Verify JWT token and return payload."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            if payload.get("type") != token_type:
                raise JWTError("Invalid token type")
            return payload
        except JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )
    
    async def authenticate_user(
        self, 
        db: AsyncSession, 
        username: str, 
        password: str,
        ip_address: str,
        user_agent: str
    ) -> Tuple[Optional[User], bool]:
        """Authenticate user with username and password."""
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        
        if not user:
            # Log failed login attempt
            await audit_logger.log_user_login(
                user_id="unknown",
                session_id="",
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="User not found"
            )
            return None, False
        
        # Check if account is locked
        if user.is_locked():
            await audit_logger.log_user_login(
                user_id=user.id,
                session_id="",
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Account locked"
            )
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account locked until {user.locked_until}"
            )
        
        # Check if account is active
        if not user.is_active:
            await audit_logger.log_user_login(
                user_id=user.id,
                session_id="",
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Account inactive"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is inactive"
            )
        
        # Verify password
        if not user.verify_password(password):
            # Increment failed attempts
            user.failed_login_attempts += 1
            
            # Lock account if too many failed attempts
            if user.failed_login_attempts >= self.max_failed_attempts:
                user.lock_account(self.lockout_duration_minutes)
                await db.commit()
                
                await audit_logger.log_user_login(
                    user_id=user.id,
                    session_id="",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    success=False,
                    error_message="Account locked due to failed attempts"
                )
                
                raise HTTPException(
                    status_code=status.HTTP_423_LOCKED,
                    detail="Account locked due to too many failed attempts"
                )
            
            await db.commit()
            
            await audit_logger.log_user_login(
                user_id=user.id,
                session_id="",
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                error_message="Invalid password"
            )
            return None, False
        
        # Reset failed attempts on successful password verification
        user.failed_login_attempts = 0
        user.last_login = datetime.utcnow()
        await db.commit()
        
        return user, True
    
    async def create_user_session(
        self,
        db: AsyncSession,
        user: User,
        ip_address: str,
        user_agent: str,
        device_fingerprint: Optional[str] = None
    ) -> UserSession:
        """Create new user session."""
        # Generate session tokens
        session_token = secrets.token_urlsafe(32)
        refresh_token = secrets.token_urlsafe(32)
        
        # Create session
        session = UserSession(
            user_id=user.id,
            session_token=session_token,
            refresh_token=refresh_token,
            ip_address=ip_address,
            user_agent=user_agent,
            device_fingerprint=device_fingerprint,
            expires_at=datetime.utcnow() + timedelta(minutes=self.session_timeout_minutes),
            mfa_verified=not user.mfa_enabled  # If MFA disabled, mark as verified
        )
        
        db.add(session)
        await db.commit()
        await db.refresh(session)
        
        return session
    
    async def login(
        self,
        db: AsyncSession,
        login_data: LoginRequest,
        ip_address: str,
        user_agent: str,
        device_fingerprint: Optional[str] = None
    ) -> LoginResponse:
        """Complete login process."""
        # Authenticate user
        user, authenticated = await self.authenticate_user(
            db, login_data.username, login_data.password, ip_address, user_agent
        )
        
        if not authenticated or not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        # Check if MFA is required
        if user.mfa_enabled:
            if not login_data.mfa_code:
                # Return response indicating MFA is required
                return LoginResponse(
                    access_token="",
                    refresh_token="",
                    expires_in=0,
                    user=UserResponse(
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
                    ),
                    requires_mfa=True
                )
            
            # Verify MFA code
            if not self.verify_mfa_code(user, login_data.mfa_code):
                await audit_logger.log_user_login(
                    user_id=user.id,
                    session_id="",
                    ip_address=ip_address,
                    user_agent=user_agent,
                    success=False,
                    error_message="Invalid MFA code"
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid MFA code"
                )
        
        # Create session
        session = await self.create_user_session(
            db, user, ip_address, user_agent, device_fingerprint
        )
        
        # Mark MFA as verified if code was provided
        if user.mfa_enabled and login_data.mfa_code:
            session.mfa_verified = True
            session.mfa_verified_at = datetime.utcnow()
            await db.commit()
        
        # Create JWT tokens
        token_data = {
            "sub": user.id,
            "username": user.username,
            "role": user.role,
            "session_id": session.id
        }
        
        access_token = self.create_access_token(token_data)
        refresh_token_jwt = self.create_refresh_token(token_data)
        
        # Log successful login
        await audit_logger.log_user_login(
            user_id=user.id,
            session_id=session.id,
            ip_address=ip_address,
            user_agent=user_agent,
            success=True
        )
        
        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token_jwt,
            expires_in=self.access_token_expire_minutes * 60,
            user=UserResponse(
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
        )
    
    async def logout(self, db: AsyncSession, session_id: str, user_id: str):
        """Logout user and invalidate session."""
        result = await db.execute(
            select(UserSession).where(
                and_(UserSession.id == session_id, UserSession.user_id == user_id)
            )
        )
        session = result.scalar_one_or_none()
        
        if session:
            session.is_active = False
            await db.commit()
            
            await audit_logger.log_event(
                event_type=AuditEventType.USER_LOGOUT,
                action="user_logout",
                user_id=user_id,
                session_id=session_id,
                severity=AuditSeverity.LOW
            )
    
    def verify_mfa_code(self, user: User, code: str) -> bool:
        """Verify MFA TOTP code."""
        if not user.mfa_enabled or not user.mfa_secret:
            return False
        
        totp = pyotp.TOTP(user.mfa_secret)
        return totp.verify(code, valid_window=1)  # Allow 1 window tolerance
    
    def setup_mfa(self, user: User) -> MFASetupResponse:
        """Setup MFA for user."""
        # Generate secret
        secret = pyotp.random_base32()
        
        # Create TOTP
        totp = pyotp.TOTP(secret)
        
        # Generate QR code URL
        qr_url = totp.provisioning_uri(
            name=user.email,
            issuer_name="EDG-IA System"
        )
        
        # Generate QR code image
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(qr_url)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        img_buffer = io.BytesIO()
        img.save(img_buffer, format='PNG')
        img_str = base64.b64encode(img_buffer.getvalue()).decode()
        qr_code_data_url = f"data:image/png;base64,{img_str}"
        
        # Generate backup codes
        backup_codes = [secrets.token_hex(4).upper() for _ in range(10)]
        
        return MFASetupResponse(
            secret=secret,
            qr_code_url=qr_code_data_url,
            backup_codes=backup_codes
        )
    
    async def get_current_user(self, db: AsyncSession, token: str) -> User:
        """Get current user from JWT token."""
        payload = self.verify_token(token)
        user_id = payload.get("sub")
        session_id = payload.get("session_id")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload"
            )
        
        # Get user
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found"
            )
        
        # Verify session is still valid
        if session_id:
            result = await db.execute(
                select(UserSession).where(
                    and_(
                        UserSession.id == session_id,
                        UserSession.user_id == user_id,
                        UserSession.is_active == True
                    )
                )
            )
            session = result.scalar_one_or_none()
            
            if not session or session.is_expired():
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Session expired"
                )
            
            # Update last activity
            session.last_activity = datetime.utcnow()
            await db.commit()
        
        return user
    
    def require_permission(self, permission: Permission):
        """Decorator to require specific permission."""
        def decorator(func):
            async def wrapper(*args, **kwargs):
                # Extract user from kwargs (should be injected by dependency)
                user = kwargs.get('current_user')
                if not user:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Authentication required"
                    )
                
                if not user.has_permission(permission):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Permission required: {permission.value}"
                    )
                
                return await func(*args, **kwargs)
            return wrapper
        return decorator
    
    def require_role(self, *roles: UserRole):
        """Decorator to require specific role(s)."""
        def decorator(func):
            async def wrapper(*args, **kwargs):
                user = kwargs.get('current_user')
                if not user:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Authentication required"
                    )
                
                if user.role not in [role.value for role in roles]:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Role required: {', '.join([role.value for role in roles])}"
                    )
                
                return await func(*args, **kwargs)
            return wrapper
        return decorator
    
    async def get_user_sessions(self, db: AsyncSession, user_id: str) -> List[SessionInfo]:
        """Get all active sessions for user."""
        result = await db.execute(
            select(UserSession).where(
                and_(
                    UserSession.user_id == user_id,
                    UserSession.is_active == True
                )
            )
        )
        sessions = result.scalars().all()
        
        return [
            SessionInfo(
                id=session.id,
                ip_address=session.ip_address,
                user_agent=session.user_agent,
                created_at=session.created_at,
                last_activity=session.last_activity,
                expires_at=session.expires_at,
                mfa_verified=session.mfa_verified
            )
            for session in sessions
        ]
    
    async def revoke_session(self, db: AsyncSession, user_id: str, session_id: str):
        """Revoke specific user session."""
        result = await db.execute(
            select(UserSession).where(
                and_(
                    UserSession.id == session_id,
                    UserSession.user_id == user_id
                )
            )
        )
        session = result.scalar_one_or_none()
        
        if session:
            session.is_active = False
            await db.commit()
            
            await audit_logger.log_event(
                event_type=AuditEventType.USER_LOGOUT,
                action="session_revoked",
                user_id=user_id,
                session_id=session_id,
                severity=AuditSeverity.MEDIUM
            )

# Global auth service instance
auth_service = AuthService()