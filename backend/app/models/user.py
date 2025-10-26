"""User and authentication models for EDG-IA system."""

from datetime import datetime, timedelta
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy import Column, String, DateTime, Boolean, Text, Integer, ForeignKey, Table
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from passlib.context import CryptContext
import secrets

Base = declarative_base()

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class UserRole(str, Enum):
    """User roles for RBAC system."""
    SUPER_ADMIN = "super_admin"
    SYSTEM_ADMIN = "system_admin"
    NETWORK_OPERATOR = "network_operator"
    MAINTENANCE_TECHNICIAN = "maintenance_technician"
    CUSTOMER_SERVICE = "customer_service"
    ANALYST = "analyst"
    VIEWER = "viewer"

class Permission(str, Enum):
    """System permissions."""
    # System management
    MANAGE_USERS = "manage_users"
    MANAGE_SYSTEM = "manage_system"
    
    # Network operations
    VIEW_NETWORK = "view_network"
    MANAGE_NETWORK = "manage_network"
    CONTROL_EQUIPMENT = "control_equipment"
    
    # Data access
    VIEW_CUSTOMER_DATA = "view_customer_data"
    MODIFY_CUSTOMER_DATA = "modify_customer_data"
    VIEW_CONSUMPTION_DATA = "view_consumption_data"
    EXPORT_DATA = "export_data"
    
    # Alerts and fraud
    VIEW_ALERTS = "view_alerts"
    MANAGE_ALERTS = "manage_alerts"
    INVESTIGATE_FRAUD = "investigate_fraud"
    
    # Maintenance
    VIEW_MAINTENANCE = "view_maintenance"
    SCHEDULE_MAINTENANCE = "schedule_maintenance"
    EXECUTE_MAINTENANCE = "execute_maintenance"
    
    # Analytics
    VIEW_ANALYTICS = "view_analytics"
    CREATE_REPORTS = "create_reports"

# Role-Permission mapping table
role_permissions = Table(
    'role_permissions',
    Base.metadata,
    Column('role', String(50), primary_key=True),
    Column('permission', String(50), primary_key=True)
)

class User(Base):
    """User model for authentication and authorization."""
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=lambda: str(secrets.token_urlsafe(27)))
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    full_name = Column(String(100), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    
    # Role and status
    role = Column(String(50), nullable=False, default=UserRole.VIEWER.value)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    
    # MFA settings
    mfa_enabled = Column(Boolean, default=False)
    mfa_secret = Column(String(32), nullable=True)
    backup_codes = Column(Text, nullable=True)  # JSON array of backup codes
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    password_changed_at = Column(DateTime, default=datetime.utcnow)
    
    # Account security
    failed_login_attempts = Column(Integer, default=0)
    locked_until = Column(DateTime, nullable=True)
    
    # Relationships
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    
    def verify_password(self, password: str) -> bool:
        """Verify password against hash."""
        return pwd_context.verify(password, self.hashed_password)
    
    def set_password(self, password: str):
        """Set password hash."""
        self.hashed_password = pwd_context.hash(password)
        self.password_changed_at = datetime.utcnow()
    
    def is_locked(self) -> bool:
        """Check if account is locked."""
        if self.locked_until is None:
            return False
        return datetime.utcnow() < self.locked_until
    
    def lock_account(self, duration_minutes: int = 30):
        """Lock account for specified duration."""
        self.locked_until = datetime.utcnow() + timedelta(minutes=duration_minutes)
    
    def unlock_account(self):
        """Unlock account."""
        self.locked_until = None
        self.failed_login_attempts = 0
    
    def has_permission(self, permission: Permission) -> bool:
        """Check if user has specific permission."""
        return permission.value in ROLE_PERMISSIONS.get(self.role, [])
    
    def get_permissions(self) -> List[str]:
        """Get all permissions for user's role."""
        return ROLE_PERMISSIONS.get(self.role, [])

class UserSession(Base):
    """User session model for session management."""
    __tablename__ = "user_sessions"
    
    id = Column(String(36), primary_key=True, default=lambda: str(secrets.token_urlsafe(27)))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    session_token = Column(String(255), unique=True, nullable=False, index=True)
    refresh_token = Column(String(255), unique=True, nullable=False, index=True)
    
    # Session metadata
    ip_address = Column(String(45), nullable=True)  # IPv6 compatible
    user_agent = Column(Text, nullable=True)
    device_fingerprint = Column(String(255), nullable=True)
    
    # Session lifecycle
    created_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    is_active = Column(Boolean, default=True)
    
    # MFA status for this session
    mfa_verified = Column(Boolean, default=False)
    mfa_verified_at = Column(DateTime, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="sessions")
    
    def is_expired(self) -> bool:
        """Check if session is expired."""
        return datetime.utcnow() > self.expires_at
    
    def is_valid(self) -> bool:
        """Check if session is valid (active and not expired)."""
        return self.is_active and not self.is_expired()
    
    def extend_session(self, minutes: int = 30):
        """Extend session expiration."""
        self.expires_at = datetime.utcnow() + timedelta(minutes=minutes)
        self.last_activity = datetime.utcnow()

class MFAToken(Base):
    """MFA token model for temporary verification codes."""
    __tablename__ = "mfa_tokens"
    
    id = Column(String(36), primary_key=True, default=lambda: str(secrets.token_urlsafe(27)))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    token = Column(String(10), nullable=False)  # 6-digit code
    token_type = Column(String(20), nullable=False)  # 'totp', 'sms', 'email'
    
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    is_used = Column(Boolean, default=False)
    
    def is_expired(self) -> bool:
        """Check if token is expired."""
        return datetime.utcnow() > self.expires_at
    
    def is_valid(self) -> bool:
        """Check if token is valid (not used and not expired)."""
        return not self.is_used and not self.is_expired()

# Role-Permission mappings
ROLE_PERMISSIONS = {
    UserRole.SUPER_ADMIN.value: [p.value for p in Permission],  # All permissions
    
    UserRole.SYSTEM_ADMIN.value: [
        Permission.MANAGE_USERS.value,
        Permission.VIEW_NETWORK.value,
        Permission.MANAGE_NETWORK.value,
        Permission.VIEW_CUSTOMER_DATA.value,
        Permission.MODIFY_CUSTOMER_DATA.value,
        Permission.VIEW_CONSUMPTION_DATA.value,
        Permission.EXPORT_DATA.value,
        Permission.VIEW_ALERTS.value,
        Permission.MANAGE_ALERTS.value,
        Permission.VIEW_MAINTENANCE.value,
        Permission.SCHEDULE_MAINTENANCE.value,
        Permission.VIEW_ANALYTICS.value,
        Permission.CREATE_REPORTS.value,
    ],
    
    UserRole.NETWORK_OPERATOR.value: [
        Permission.VIEW_NETWORK.value,
        Permission.MANAGE_NETWORK.value,
        Permission.CONTROL_EQUIPMENT.value,
        Permission.VIEW_CUSTOMER_DATA.value,
        Permission.VIEW_CONSUMPTION_DATA.value,
        Permission.VIEW_ALERTS.value,
        Permission.MANAGE_ALERTS.value,
        Permission.INVESTIGATE_FRAUD.value,
        Permission.VIEW_ANALYTICS.value,
    ],
    
    UserRole.MAINTENANCE_TECHNICIAN.value: [
        Permission.VIEW_NETWORK.value,
        Permission.VIEW_MAINTENANCE.value,
        Permission.SCHEDULE_MAINTENANCE.value,
        Permission.EXECUTE_MAINTENANCE.value,
        Permission.VIEW_ALERTS.value,
    ],
    
    UserRole.CUSTOMER_SERVICE.value: [
        Permission.VIEW_CUSTOMER_DATA.value,
        Permission.MODIFY_CUSTOMER_DATA.value,
        Permission.VIEW_CONSUMPTION_DATA.value,
        Permission.VIEW_ALERTS.value,
    ],
    
    UserRole.ANALYST.value: [
        Permission.VIEW_CUSTOMER_DATA.value,
        Permission.VIEW_CONSUMPTION_DATA.value,
        Permission.EXPORT_DATA.value,
        Permission.VIEW_ANALYTICS.value,
        Permission.CREATE_REPORTS.value,
    ],
    
    UserRole.VIEWER.value: [
        Permission.VIEW_NETWORK.value,
        Permission.VIEW_CUSTOMER_DATA.value,
        Permission.VIEW_CONSUMPTION_DATA.value,
        Permission.VIEW_ALERTS.value,
        Permission.VIEW_MAINTENANCE.value,
        Permission.VIEW_ANALYTICS.value,
    ],
}

# Pydantic schemas for API
class UserBase(BaseModel):
    """Base user schema."""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=100)
    role: UserRole = UserRole.VIEWER

class UserCreate(UserBase):
    """User creation schema."""
    password: str = Field(..., min_length=8, max_length=100)

class UserUpdate(BaseModel):
    """User update schema."""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(None, min_length=1, max_length=100)
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None

class UserResponse(UserBase):
    """User response schema."""
    id: str
    is_active: bool
    is_verified: bool
    mfa_enabled: bool
    created_at: datetime
    last_login: Optional[datetime]
    permissions: List[str]
    
    class Config:
        from_attributes = True

class LoginRequest(BaseModel):
    """Login request schema."""
    username: str
    password: str
    mfa_code: Optional[str] = None

class LoginResponse(BaseModel):
    """Login response schema."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
    requires_mfa: bool = False

class MFASetupResponse(BaseModel):
    """MFA setup response schema."""
    secret: str
    qr_code_url: str
    backup_codes: List[str]

class SessionInfo(BaseModel):
    """Session information schema."""
    id: str
    ip_address: Optional[str]
    user_agent: Optional[str]
    created_at: datetime
    last_activity: datetime
    expires_at: datetime
    mfa_verified: bool
    
    class Config:
        from_attributes = True