"""Session management middleware for EDG-IA system."""

import asyncio
from datetime import datetime, timedelta
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.db.postgres import get_db
from app.models.user import UserSession
from app.shared.security.audit import audit_logger, AuditEventType, AuditSeverity

class SessionManagementMiddleware(BaseHTTPMiddleware):
    """Middleware to handle session management and cleanup."""
    
    def __init__(self, app, session_timeout_minutes: int = 480):
        super().__init__(app)
        self.session_timeout_minutes = session_timeout_minutes
        self.cleanup_interval_minutes = 60  # Run cleanup every hour
        self.last_cleanup = datetime.utcnow()
        
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and handle session management."""
        
        # Run periodic cleanup
        await self._periodic_cleanup()
        
        # Process the request
        response = await call_next(request)
        
        return response
    
    async def _periodic_cleanup(self):
        """Periodically clean up expired sessions."""
        now = datetime.utcnow()
        
        # Only run cleanup if enough time has passed
        if now - self.last_cleanup < timedelta(minutes=self.cleanup_interval_minutes):
            return
        
        try:
            # Get database session
            db_gen = get_db()
            db: Session = next(db_gen)
            
            try:
                # Find expired sessions
                expired_sessions = db.query(UserSession).filter(
                    and_(
                        UserSession.is_active == True,
                        UserSession.expires_at < now
                    )
                ).all()
                
                # Deactivate expired sessions
                for session in expired_sessions:
                    session.is_active = False
                    
                    # Log session expiration
                    await audit_logger.log_event(
                        event_type=AuditEventType.USER_LOGOUT,
                        action="session_expired",
                        user_id=session.user_id,
                        session_id=session.id,
                        severity=AuditSeverity.LOW
                    )
                
                # Find sessions that have been inactive for too long
                inactive_threshold = now - timedelta(minutes=self.session_timeout_minutes)
                inactive_sessions = db.query(UserSession).filter(
                    and_(
                        UserSession.is_active == True,
                        UserSession.last_activity < inactive_threshold
                    )
                ).all()
                
                # Deactivate inactive sessions
                for session in inactive_sessions:
                    session.is_active = False
                    
                    # Log session timeout
                    await audit_logger.log_event(
                        event_type=AuditEventType.USER_LOGOUT,
                        action="session_timeout",
                        user_id=session.user_id,
                        session_id=session.id,
                        severity=AuditSeverity.LOW
                    )
                
                # Commit changes
                db.commit()
                
                # Update last cleanup time
                self.last_cleanup = now
                
                if expired_sessions or inactive_sessions:
                    print(f"Cleaned up {len(expired_sessions)} expired and {len(inactive_sessions)} inactive sessions")
                    
            finally:
                db.close()
                
        except Exception as e:
            print(f"Error during session cleanup: {e}")

class SessionTimeoutMiddleware(BaseHTTPMiddleware):
    """Middleware to enforce session timeouts on API requests."""
    
    def __init__(self, app, idle_timeout_minutes: int = 30):
        super().__init__(app)
        self.idle_timeout_minutes = idle_timeout_minutes
        
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Check session timeout before processing request."""
        
        # Skip timeout check for auth endpoints
        if request.url.path.startswith("/api/v1/auth/login") or \
           request.url.path.startswith("/api/v1/auth/refresh") or \
           request.url.path in ["/health", "/metrics", "/"]:
            return await call_next(request)
        
        # Extract authorization header
        auth_header = request.headers.get("authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return await call_next(request)
        
        try:
            # Get database session
            db_gen = get_db()
            db: Session = next(db_gen)
            
            try:
                # Extract token and decode to get session ID
                from app.services.auth_service import auth_service
                token = auth_header.split(" ")[1]
                payload = auth_service.verify_token(token)
                session_id = payload.get("session_id")
                
                if session_id:
                    # Check if session exists and is active
                    session = db.query(UserSession).filter(
                        and_(
                            UserSession.id == session_id,
                            UserSession.is_active == True
                        )
                    ).first()
                    
                    if session:
                        # Check if session has been idle too long
                        idle_threshold = datetime.utcnow() - timedelta(minutes=self.idle_timeout_minutes)
                        
                        if session.last_activity < idle_threshold:
                            # Deactivate session due to inactivity
                            session.is_active = False
                            db.commit()
                            
                            # Log timeout
                            await audit_logger.log_event(
                                event_type=AuditEventType.USER_LOGOUT,
                                action="session_idle_timeout",
                                user_id=session.user_id,
                                session_id=session.id,
                                severity=AuditSeverity.LOW
                            )
                            
                            # Return unauthorized response
                            from fastapi import HTTPException, status
                            raise HTTPException(
                                status_code=status.HTTP_401_UNAUTHORIZED,
                                detail="Session expired due to inactivity"
                            )
                        
                        # Update last activity
                        session.last_activity = datetime.utcnow()
                        db.commit()
                        
                        # Store session ID in request state for logging
                        request.state.session_id = session_id
                        
            finally:
                db.close()
                
        except Exception as e:
            # If there's an error checking the session, let the request proceed
            # The auth dependency will handle invalid tokens
            pass
        
        return await call_next(request)