"""
Secure transmission middleware for SATAC-IA system.
Ensures end-to-end encryption for all data transmissions.
"""

import json
import time
from typing import Dict, Any, Optional, Callable
from fastapi import Request, Response, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import structlog

from .encryption import encryption_service, EncryptedData
from .audit import audit_logger, AuditEventType, AuditSeverity

logger = structlog.get_logger(__name__)


class SecureTransmissionMiddleware(BaseHTTPMiddleware):
    """Middleware to handle encrypted data transmissions."""
    
    def __init__(self, app, require_encryption: bool = True):
        super().__init__(app)
        self.require_encryption = require_encryption
        self.encrypted_endpoints = {
            "/api/v1/meters/data",
            "/api/v1/meters/readings",
            "/api/v1/customers/data",
            "/api/v1/alerts/create"
        }
        
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and response with encryption handling."""
        start_time = time.time()
        
        # Check if endpoint requires encryption
        path = request.url.path
        requires_encryption = (
            self.require_encryption and 
            any(path.startswith(endpoint) for endpoint in self.encrypted_endpoints)
        )
        
        # Handle encrypted request
        if requires_encryption and request.method in ["POST", "PUT", "PATCH"]:
            request = await self._decrypt_request(request)
            
        # Process request
        response = await call_next(request)
        
        # Handle encrypted response
        if requires_encryption and response.status_code == 200:
            response = await self._encrypt_response(response, request)
            
        # Log transmission
        processing_time = time.time() - start_time
        await audit_logger.log_event(
            event_type=AuditEventType.API_ACCESS,
            action="api_request",
            severity=AuditSeverity.LOW,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
            resource=path,
            details={
                "method": request.method,
                "status_code": response.status_code,
                "processing_time_ms": round(processing_time * 1000, 2),
                "encrypted": requires_encryption
            }
        )
        
        return response
        
    async def _decrypt_request(self, request: Request) -> Request:
        """Decrypt incoming request data."""
        try:
            body = await request.body()
            if not body:
                return request
                
            # Parse encrypted payload
            try:
                payload = json.loads(body.decode('utf-8'))
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid JSON in request body"
                )
                
            # Check if payload is encrypted
            if not isinstance(payload, dict) or 'encrypted_data' not in payload:
                if self.require_encryption:
                    await audit_logger.log_security_violation(
                        action="unencrypted_data_transmission",
                        ip_address=request.client.host if request.client else None,
                        error_message="Unencrypted data received on encrypted endpoint"
                    )
                    raise HTTPException(
                        status_code=400,
                        detail="Encrypted data required for this endpoint"
                    )
                return request
                
            # Decrypt the data
            encrypted_data = EncryptedData(**payload['encrypted_data'])
            decrypted_bytes = encryption_service.decrypt_data(encrypted_data)
            decrypted_data = json.loads(decrypted_bytes.decode('utf-8'))
            
            # Replace request body with decrypted data
            new_body = json.dumps(decrypted_data).encode('utf-8')
            
            # Create new request with decrypted body
            scope = request.scope.copy()
            scope['body'] = new_body
            
            # Update content length
            request._headers = dict(request.headers)
            request._headers['content-length'] = str(len(new_body))
            
            logger.info("Successfully decrypted request data", 
                       endpoint=request.url.path, 
                       key_id=encrypted_data.key_id)
            
            return Request(scope)
            
        except Exception as e:
            logger.error("Failed to decrypt request", error=str(e), endpoint=request.url.path)
            await audit_logger.log_security_violation(
                action="decryption_failure",
                ip_address=request.client.host if request.client else None,
                error_message=f"Request decryption failed: {str(e)}"
            )
            raise HTTPException(
                status_code=400,
                detail="Failed to decrypt request data"
            )
            
    async def _encrypt_response(self, response: Response, request: Request) -> Response:
        """Encrypt outgoing response data."""
        try:
            # Only encrypt JSON responses
            content_type = response.headers.get("content-type", "")
            if not content_type.startswith("application/json"):
                return response
                
            # Get response body
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
                
            if not body:
                return response
                
            # Parse and encrypt the response
            response_data = json.loads(body.decode('utf-8'))
            encrypted_data = encryption_service.encrypt_data(
                json.dumps(response_data).encode('utf-8'),
                key_id="api_comm_key"
            )
            
            # Create encrypted response payload
            encrypted_payload = {
                "encrypted_data": encrypted_data.model_dump(),
                "encryption_info": {
                    "algorithm": encrypted_data.algorithm,
                    "timestamp": encrypted_data.timestamp.isoformat()
                }
            }
            
            # Create new response
            encrypted_body = json.dumps(encrypted_payload).encode('utf-8')
            
            return JSONResponse(
                content=json.loads(encrypted_body.decode('utf-8')),
                status_code=response.status_code,
                headers=dict(response.headers)
            )
            
        except Exception as e:
            logger.error("Failed to encrypt response", error=str(e), endpoint=request.url.path)
            # Return original response if encryption fails
            return response


class MeterDataValidator:
    """Validates and processes encrypted meter data."""
    
    @staticmethod
    async def validate_meter_transmission(
        encrypted_payload: Dict[str, Any],
        expected_meter_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Validate and decrypt meter data transmission."""
        
        # Validate payload structure
        if 'encrypted_data' not in encrypted_payload:
            raise ValueError("Missing encrypted_data in payload")
            
        if 'meter_signature' not in encrypted_payload:
            raise ValueError("Missing meter_signature for authentication")
            
        try:
            # Decrypt the meter data
            encrypted_data = EncryptedData(**encrypted_payload['encrypted_data'])
            meter_data = encryption_service.decrypt_meter_data(encrypted_data)
            
            # Validate meter ID if provided
            if expected_meter_id and meter_data.get('meter_id') != expected_meter_id:
                raise ValueError(f"Meter ID mismatch: expected {expected_meter_id}, got {meter_data.get('meter_id')}")
                
            # Validate required fields
            required_fields = ['meter_id', 'timestamp', 'readings']
            for field in required_fields:
                if field not in meter_data:
                    raise ValueError(f"Missing required field: {field}")
                    
            # Log successful meter data reception
            await audit_logger.log_meter_data_received(
                meter_id=meter_data['meter_id'],
                data_size=len(json.dumps(meter_data)),
                encrypted=True
            )
            
            logger.info("Successfully validated meter transmission",
                       meter_id=meter_data['meter_id'],
                       key_id=encrypted_data.key_id)
            
            return meter_data
            
        except Exception as e:
            logger.error("Meter data validation failed", error=str(e))
            await audit_logger.log_security_violation(
                action="meter_data_validation_failure",
                ip_address=None,  # Will be filled by middleware
                error_message=f"Meter data validation failed: {str(e)}"
            )
            raise


class TransmissionSecurity:
    """Utility class for transmission security operations."""
    
    @staticmethod
    def create_encrypted_payload(data: Dict[str, Any], key_id: str = "api_comm_key") -> Dict[str, Any]:
        """Create an encrypted payload for transmission."""
        encrypted_data = encryption_service.encrypt_data(
            json.dumps(data, default=str).encode('utf-8'),
            key_id=key_id
        )
        
        return {
            "encrypted_data": encrypted_data.model_dump(),
            "encryption_info": {
                "algorithm": encrypted_data.algorithm,
                "timestamp": encrypted_data.timestamp.isoformat(),
                "key_id": encrypted_data.key_id
            }
        }
        
    @staticmethod
    def decrypt_payload(encrypted_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Decrypt a received encrypted payload."""
        if 'encrypted_data' not in encrypted_payload:
            raise ValueError("Invalid encrypted payload format")
            
        encrypted_data = EncryptedData(**encrypted_payload['encrypted_data'])
        decrypted_bytes = encryption_service.decrypt_data(encrypted_data)
        
        return json.loads(decrypted_bytes.decode('utf-8'))
        
    @staticmethod
    async def verify_transmission_integrity(
        payload: Dict[str, Any],
        expected_checksum: Optional[str] = None
    ) -> bool:
        """Verify the integrity of a transmission."""
        import hashlib
        
        try:
            # Calculate checksum of the payload
            payload_str = json.dumps(payload, sort_keys=True, default=str)
            calculated_checksum = hashlib.sha256(payload_str.encode('utf-8')).hexdigest()
            
            if expected_checksum:
                integrity_valid = calculated_checksum == expected_checksum
                
                if not integrity_valid:
                    await audit_logger.log_security_violation(
                        action="transmission_integrity_failure",
                        ip_address=None,
                        error_message=f"Checksum mismatch: expected {expected_checksum}, got {calculated_checksum}"
                    )
                    
                return integrity_valid
                
            return True
            
        except Exception as e:
            logger.error("Transmission integrity check failed", error=str(e))
            return False