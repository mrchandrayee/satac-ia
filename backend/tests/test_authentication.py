"""Tests for authentication and authorization system."""

import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import User, UserRole, Permission
from app.services.auth_service import auth_service
from app.db.postgres import get_db

client = TestClient(app)

@pytest.fixture
def test_user_data():
    """Test user data."""
    return {
        "username": "testuser",
        "email": "test@edg.com",
        "full_name": "Test User",
        "password": "testpassword123",
        "role": UserRole.NETWORK_OPERATOR
    }

@pytest.fixture
def test_admin_data():
    """Test admin user data."""
    return {
        "username": "admin",
        "email": "admin@edg.com", 
        "full_name": "Admin User",
        "password": "adminpassword123",
        "role": UserRole.SUPER_ADMIN
    }

def test_create_user(test_user_data):
    """Test user creation."""
    # Create user directly in database for testing
    db_gen = get_db()
    db: Session = next(db_gen)
    
    try:
        user = User(
            username=test_user_data["username"],
            email=test_user_data["email"],
            full_name=test_user_data["full_name"],
            role=test_user_data["role"].value
        )
        user.set_password(test_user_data["password"])
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        assert user.id is not None
        assert user.username == test_user_data["username"]
        assert user.verify_password(test_user_data["password"])
        assert user.role == test_user_data["role"].value
        
    finally:
        db.close()

def test_user_permissions():
    """Test user permission system."""
    user = User(role=UserRole.NETWORK_OPERATOR.value)
    
    # Test permissions for network operator
    assert user.has_permission(Permission.VIEW_NETWORK)
    assert user.has_permission(Permission.MANAGE_NETWORK)
    assert user.has_permission(Permission.VIEW_ALERTS)
    assert not user.has_permission(Permission.MANAGE_USERS)
    
    # Test admin permissions
    admin = User(role=UserRole.SUPER_ADMIN.value)
    assert admin.has_permission(Permission.MANAGE_USERS)
    assert admin.has_permission(Permission.VIEW_NETWORK)

def test_password_hashing():
    """Test password hashing and verification."""
    user = User()
    password = "testpassword123"
    
    user.set_password(password)
    
    assert user.hashed_password != password
    assert user.verify_password(password)
    assert not user.verify_password("wrongpassword")

def test_account_locking():
    """Test account locking mechanism."""
    user = User()
    
    # Initially not locked
    assert not user.is_locked()
    
    # Lock account
    user.lock_account(30)
    assert user.is_locked()
    
    # Unlock account
    user.unlock_account()
    assert not user.is_locked()

def test_jwt_token_creation():
    """Test JWT token creation and verification."""
    token_data = {
        "sub": "user123",
        "username": "testuser",
        "role": "network_operator"
    }
    
    # Create access token
    access_token = auth_service.create_access_token(token_data)
    assert access_token is not None
    
    # Verify token
    payload = auth_service.verify_token(access_token, "access")
    assert payload["sub"] == "user123"
    assert payload["username"] == "testuser"
    assert payload["role"] == "network_operator"
    assert payload["type"] == "access"

def test_mfa_setup():
    """Test MFA setup process."""
    user = User(
        username="testuser",
        email="test@edg.com",
        full_name="Test User"
    )
    
    # Setup MFA
    mfa_setup = auth_service.setup_mfa(user)
    
    assert mfa_setup.secret is not None
    assert mfa_setup.qr_code_url.startswith("data:image/png;base64,")
    assert len(mfa_setup.backup_codes) == 10
    
    # Test MFA verification with invalid code
    assert not auth_service.verify_mfa_code(user, "123456")

def test_login_endpoint_invalid_credentials():
    """Test login with invalid credentials."""
    response = client.post("/api/v1/auth/login", json={
        "username": "nonexistent",
        "password": "wrongpassword"
    })
    
    assert response.status_code == 401

def test_protected_endpoint_without_auth():
    """Test accessing protected endpoint without authentication."""
    response = client.get("/api/v1/auth/me")
    
    assert response.status_code == 401

def test_role_based_access():
    """Test role-based access control."""
    # This would require setting up a test database with users
    # For now, just test the permission logic
    
    viewer = User(role=UserRole.VIEWER.value)
    admin = User(role=UserRole.SUPER_ADMIN.value)
    
    # Viewer should not have manage permissions
    assert not viewer.has_permission(Permission.MANAGE_USERS)
    assert not viewer.has_permission(Permission.MANAGE_SYSTEM)
    
    # Admin should have all permissions
    assert admin.has_permission(Permission.MANAGE_USERS)
    assert admin.has_permission(Permission.MANAGE_SYSTEM)
    assert admin.has_permission(Permission.VIEW_NETWORK)

def test_session_expiration():
    """Test session expiration logic."""
    from app.models.user import UserSession
    
    # Create expired session
    session = UserSession(
        user_id="test_user",
        session_token="test_token",
        refresh_token="test_refresh",
        expires_at=datetime.utcnow() - timedelta(hours=1)  # Expired 1 hour ago
    )
    
    assert session.is_expired()
    assert not session.is_valid()
    
    # Create valid session
    valid_session = UserSession(
        user_id="test_user",
        session_token="test_token",
        refresh_token="test_refresh",
        expires_at=datetime.utcnow() + timedelta(hours=1)  # Expires in 1 hour
    )
    
    assert not valid_session.is_expired()
    assert valid_session.is_valid()

if __name__ == "__main__":
    pytest.main([__file__])