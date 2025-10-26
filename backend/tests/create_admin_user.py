#!/usr/bin/env python3
"""Script to create default admin user for EDG-IA system."""

import asyncio
import sys
from sqlalchemy.orm import Session
from app.db.postgres import get_db
from app.models.user import User, UserRole
from app.shared.security.audit import audit_logger, AuditEventType, AuditSeverity

async def create_admin_user():
    """Create default admin user."""
    
    # Get database session
    db_gen = get_db()
    db: Session = next(db_gen)
    
    try:
        # Check if admin user already exists
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if existing_admin:
            print("Admin user already exists!")
            return
        
        # Create admin user
        admin_user = User(
            username="admin",
            email="admin@edg.com",
            full_name="System Administrator",
            role=UserRole.SUPER_ADMIN.value,
            is_active=True,
            is_verified=True
        )
        
        # Set default password (should be changed on first login)
        default_password = "EDG@Admin2024!"
        admin_user.set_password(default_password)
        
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        
        # Log admin user creation
        await audit_logger.log_event(
            event_type=AuditEventType.SYSTEM_ACCESS,
            action="admin_user_created",
            user_id=admin_user.id,
            severity=AuditSeverity.HIGH,
            details={"username": admin_user.username}
        )
        
        print(f"Admin user created successfully!")
        print(f"Username: {admin_user.username}")
        print(f"Email: {admin_user.email}")
        print(f"Default Password: {default_password}")
        print("\n⚠️  IMPORTANT: Change the default password immediately after first login!")
        
        # Create additional default users for testing
        test_users = [
            {
                "username": "operator",
                "email": "operator@edg.com",
                "full_name": "Network Operator",
                "role": UserRole.NETWORK_OPERATOR,
                "password": "Operator@2024!"
            },
            {
                "username": "technician",
                "email": "technician@edg.com", 
                "full_name": "Maintenance Technician",
                "role": UserRole.MAINTENANCE_TECHNICIAN,
                "password": "Tech@2024!"
            },
            {
                "username": "analyst",
                "email": "analyst@edg.com",
                "full_name": "Data Analyst", 
                "role": UserRole.ANALYST,
                "password": "Analyst@2024!"
            }
        ]
        
        for user_data in test_users:
            existing_user = db.query(User).filter(User.username == user_data["username"]).first()
            if not existing_user:
                user = User(
                    username=user_data["username"],
                    email=user_data["email"],
                    full_name=user_data["full_name"],
                    role=user_data["role"].value,
                    is_active=True,
                    is_verified=True
                )
                user.set_password(user_data["password"])
                
                db.add(user)
                db.commit()
                
                print(f"Created {user_data['role'].value}: {user_data['username']} / {user_data['password']}")
        
        print("\n✅ All default users created successfully!")
        
    except Exception as e:
        print(f"Error creating admin user: {e}")
        db.rollback()
        sys.exit(1)
        
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(create_admin_user())