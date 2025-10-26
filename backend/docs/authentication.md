# EDG-IA Authentication and Authorization System

## Overview

The EDG-IA system implements a comprehensive authentication and authorization system with the following features:

- **Role-Based Access Control (RBAC)** with granular permissions
- **Multi-Factor Authentication (MFA)** using TOTP
- **Session Management** with automatic timeout and cleanup
- **JWT Token-based Authentication** with refresh tokens
- **Account Security** with lockout mechanisms
- **Comprehensive Audit Logging** for all authentication events

## User Roles

### Super Admin
- Full system access
- User management capabilities
- All permissions granted

### System Admin
- System configuration and management
- User management (except super admin creation)
- Network and customer data access
- Analytics and reporting

### Network Operator
- Network monitoring and control
- Equipment control
- Alert management
- Fraud investigation
- Customer data viewing

### Maintenance Technician
- Equipment maintenance scheduling
- Maintenance task execution
- Network status viewing
- Alert viewing

### Customer Service
- Customer data management
- Consumption data viewing
- Alert viewing

### Analyst
- Data analysis and reporting
- Customer data viewing
- Export capabilities

### Viewer
- Read-only access to most system data
- No modification capabilities

## API Endpoints

### Authentication Endpoints

#### POST /api/v1/auth/login
Login with username/password and optional MFA code.

**Request:**
```json
{
  "username": "string",
  "password": "string",
  "mfa_code": "string" // Optional, required if MFA enabled
}
```

**Response:**
```json
{
  "access_token": "string",
  "refresh_token": "string", 
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": "string",
    "username": "string",
    "email": "string",
    "full_name": "string",
    "role": "string",
    "permissions": ["string"]
  },
  "requires_mfa": false
}
```

#### POST /api/v1/auth/logout
Logout and invalidate current session.

#### GET /api/v1/auth/me
Get current user information.

#### POST /api/v1/auth/refresh
Refresh access token using refresh token.

### MFA Endpoints

#### POST /api/v1/auth/setup-mfa
Setup MFA for current user. Returns QR code and backup codes.

#### POST /api/v1/auth/enable-mfa
Enable MFA after verifying setup code.

#### POST /api/v1/auth/disable-mfa
Disable MFA with password and MFA code verification.

### Session Management

#### GET /api/v1/auth/sessions
Get all active sessions for current user.

#### DELETE /api/v1/auth/sessions/{session_id}
Revoke specific session.

### User Management (Admin Only)

#### POST /api/v1/auth/users
Create new user.

#### GET /api/v1/auth/users
List all users.

#### PUT /api/v1/auth/users/{user_id}
Update user information.

## Security Features

### Password Requirements
- Minimum 8 characters
- Must contain uppercase, lowercase, numbers, and special characters
- Password history tracking
- Automatic expiration (configurable)

### Account Lockout
- 5 failed login attempts trigger lockout
- 30-minute lockout duration (configurable)
- Manual unlock by administrators

### Session Management
- 8-hour session timeout (configurable)
- 30-minute idle timeout (configurable)
- Automatic cleanup of expired sessions
- Device fingerprinting for session validation

### Multi-Factor Authentication
- TOTP-based (compatible with Google Authenticator, Authy)
- QR code setup
- 10 backup codes generated
- Required for admin and operator roles

### Audit Logging
All authentication events are logged including:
- Login attempts (successful and failed)
- Logout events
- Session creation and expiration
- MFA setup/disable
- User management actions
- Permission changes

## Usage Examples

### Basic Authentication
```python
from app.api.v1.dependencies import get_current_active_user
from app.models.user import User

@router.get("/protected")
async def protected_endpoint(
    current_user: User = Depends(get_current_active_user)
):
    return {"message": f"Hello {current_user.username}"}
```

### Permission-Based Access
```python
from app.api.v1.dependencies import require_manage_alerts

@router.post("/alerts")
async def create_alert(
    current_user: User = Depends(require_manage_alerts)
):
    # Only users with MANAGE_ALERTS permission can access
    pass
```

### Role-Based Access
```python
from app.api.v1.dependencies import require_admin

@router.post("/system/config")
async def update_system_config(
    current_user: User = Depends(require_admin)
):
    # Only admin users can access
    pass
```

## Default Users

The system creates default users for testing and initial setup:

| Username | Role | Default Password | Description |
|----------|------|------------------|-------------|
| admin | Super Admin | EDG@Admin2024! | System administrator |
| operator | Network Operator | Operator@2024! | Network operations |
| technician | Maintenance Technician | Tech@2024! | Maintenance tasks |
| analyst | Analyst | Analyst@2024! | Data analysis |

⚠️ **Important:** Change all default passwords immediately after first login!

## Configuration

Authentication settings in `app/core/config.py`:

```python
# Security settings
secret_key: str = "your-secret-key-change-in-production"
algorithm: str = "HS256"
access_token_expire_minutes: int = 30
```

## Database Schema

The authentication system uses the following tables:

- `users` - User accounts and profiles
- `user_sessions` - Active user sessions
- `mfa_tokens` - Temporary MFA verification codes
- `audit_events` - Authentication audit log

## Middleware

### SessionManagementMiddleware
- Periodic cleanup of expired sessions
- Session timeout enforcement
- Audit logging for session events

### SessionTimeoutMiddleware
- Idle timeout checking
- Automatic session invalidation
- Activity tracking

## Security Best Practices

1. **Use HTTPS** - All authentication endpoints require HTTPS in production
2. **Rotate Secrets** - Regularly rotate JWT signing keys
3. **Monitor Audit Logs** - Review authentication events regularly
4. **Enable MFA** - Require MFA for privileged accounts
5. **Session Limits** - Limit concurrent sessions per user
6. **Password Policies** - Enforce strong password requirements
7. **Regular Updates** - Keep authentication libraries updated