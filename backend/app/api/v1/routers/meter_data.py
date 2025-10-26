"""
Meter data ingestion API endpoints.
Implements secure data reception with AES decryption and authentication.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime, timedelta
import json
import hashlib
import hmac
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import asyncio
from pydantic import BaseModel, Field, validator

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db
from app.models.meter import (
    MeterConsumption, 
    MeterStatus, 
    MeterConsumptionCreate,
    MeterStatusData,
    MeterReadingData,
    SensorData,
    DataTransmissionLog
)
from app.services.rate_limiter import RateLimiter
from app.services.data_validator import DataValidator
from app.services.message_queue import publish_meter_data
from app.shared.security import (
    encryption_service,
    audit_logger,
    AuditEventType,
    AuditSeverity,
    MeterDataValidator,
    EncryptedData
)

logger = get_logger("edg.api.meter_data")
router = APIRouter(prefix="/meter-data", tags=["meter-data"])
security = HTTPBearer()
rate_limiter = RateLimiter()
data_validator = DataValidator()


class EncryptedMeterData(BaseModel):
    """Model for encrypted meter data submission."""
    
    meter_id: str = Field(..., description="Meter identifier")
    encrypted_data: str = Field(..., description="AES encrypted meter data")
    signature: str = Field(..., description="HMAC signature for data integrity")
    timestamp: datetime = Field(..., description="Data collection timestamp")
    nonce: str = Field(..., description="Cryptographic nonce")
    
    @validator('encrypted_data')
    def validate_encrypted_data(cls, v):
        try:
            base64.b64decode(v)
        except Exception:
            raise ValueError('Invalid base64 encoded encrypted data')
        return v
    
    @validator('signature')
    def validate_signature(cls, v):
        try:
            base64.b64decode(v)
        except Exception:
            raise ValueError('Invalid base64 encoded signature')
        return v


class MeterDataBatch(BaseModel):
    """Model for batch meter data submission."""
    
    batch_id: str = Field(..., description="Unique batch identifier")
    meter_data: List[EncryptedMeterData] = Field(..., description="List of encrypted meter readings")
    batch_timestamp: datetime = Field(..., description="Batch creation timestamp")
    
    @validator('meter_data')
    def validate_batch_size(cls, v):
        if len(v) > 1000:  # Limit batch size
            raise ValueError('Batch size cannot exceed 1000 records')
        if len(v) == 0:
            raise ValueError('Batch cannot be empty')
        return v


class DataSubmissionResponse(BaseModel):
    """Response model for data submission."""
    
    success: bool
    message: str
    processed_count: int
    failed_count: int
    batch_id: str
    errors: List[Dict[str, Any]] = []


def get_encryption_key(meter_id: str) -> bytes:
    """
    Generate encryption key for specific meter.
    In production, this should retrieve meter-specific keys from secure storage.
    """
    # This is a simplified implementation - in production, use proper key management
    master_key = settings.secret_key.encode()
    meter_salt = f"meter_{meter_id}".encode()
    
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=meter_salt,
        iterations=100000,
    )
    key = base64.urlsafe_b64encode(kdf.derive(master_key))
    return key


def verify_signature(data: str, signature: str, meter_id: str) -> bool:
    """Verify HMAC signature for data integrity."""
    try:
        key = get_encryption_key(meter_id)
        expected_signature = hmac.new(
            key, 
            data.encode(), 
            hashlib.sha256
        ).digest()
        received_signature = base64.b64decode(signature)
        return hmac.compare_digest(expected_signature, received_signature)
    except Exception as e:
        logger.error(f"Signature verification failed for meter {meter_id}: {str(e)}")
        return False


def decrypt_meter_data(encrypted_data: str, meter_id: str) -> Dict[str, Any]:
    """Decrypt AES encrypted meter data."""
    try:
        key = get_encryption_key(meter_id)
        fernet = Fernet(key)
        
        encrypted_bytes = base64.b64decode(encrypted_data)
        decrypted_data = fernet.decrypt(encrypted_bytes)
        
        return json.loads(decrypted_data.decode())
    except Exception as e:
        logger.error(f"Decryption failed for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to decrypt meter data"
        )


async def authenticate_meter(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    """
    Authenticate meter using bearer token.
    In production, implement proper meter authentication.
    """
    token = credentials.credentials
    
    # Simplified authentication - in production, validate against meter registry
    if not token or len(token) < 32:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Extract meter ID from token (simplified)
    try:
        # In production, decode JWT or validate against secure storage
        meter_id = token[:20]  # Simplified extraction
        return meter_id
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token format",
            headers={"WWW-Authenticate": "Bearer"},
        )


@router.post("/submit", response_model=DataSubmissionResponse)
async def submit_meter_data(
    request: Request,
    data: EncryptedMeterData,
    db: Session = Depends(get_db),
    meter_id: str = Depends(authenticate_meter)
):
    """
    Submit encrypted meter data from smart meters.
    Implements AES decryption, signature verification, and data validation.
    """
    client_ip = request.client.host
    
    # Rate limiting
    if not await rate_limiter.check_rate_limit(f"meter_{meter_id}", client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )
    
    try:
        # Verify data integrity
        if not verify_signature(data.encrypted_data, data.signature, meter_id):
            logger.warning(f"Invalid signature for meter {meter_id} from IP {client_ip}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid data signature"
            )
        
        # Decrypt meter data
        decrypted_data = decrypt_meter_data(data.encrypted_data, meter_id)
        
        # Validate timestamp (prevent replay attacks)
        data_age = datetime.utcnow() - data.timestamp
        if data_age > timedelta(hours=1):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Data timestamp too old"
            )
        
        # Validate decrypted data structure
        reading_data = MeterReadingData(**decrypted_data.get('readings', {}))
        status_data = MeterStatusData(**decrypted_data.get('status', {}))
        
        # Additional data validation
        validation_result = await data_validator.validate_meter_reading(
            meter_id, reading_data, data.timestamp
        )
        
        if not validation_result.is_valid:
            logger.warning(f"Data validation failed for meter {meter_id}: {validation_result.errors}")
        
        # Log data transmission
        transmission_log = DataTransmissionLog(
            meter_id=meter_id,
            transmission_time=data.timestamp,
            data_packet_size_bytes=len(data.encrypted_data),
            transmission_protocol='https',
            success_flag=True,
            processing_time_ms=int((datetime.utcnow() - data.timestamp).total_seconds() * 1000)
        )
        db.add(transmission_log)
        
        # Store enhanced sensor data in time-series format
        sensor_readings = [
            ('active_energy_import', reading_data.active_energy_import, 'kWh'),
            ('active_energy_export', reading_data.active_energy_export, 'kWh'),
            ('active_power', reading_data.active_power, 'kW'),
            ('reactive_power', reading_data.reactive_power, 'kVAR'),
            ('voltage_l1', reading_data.voltage_l1, 'V'),
            ('voltage_l2', reading_data.voltage_l2, 'V'),
            ('voltage_l3', reading_data.voltage_l3, 'V'),
            ('current_l1', reading_data.current_l1, 'A'),
            ('current_l2', reading_data.current_l2, 'A'),
            ('current_l3', reading_data.current_l3, 'A'),
            ('frequency', reading_data.frequency, 'Hz'),
            ('power_factor', reading_data.power_factor, 'ratio')
        ]
        
        for param_name, param_value, unit in sensor_readings:
            if param_value is not None:
                sensor_record = SensorData(
                    time=data.timestamp,
                    meter_id=meter_id,
                    parameter_name=param_name,
                    parameter_value=param_value,
                    data_quality=1 if validation_result.is_valid else 0,
                    unit=unit,
                    anomaly_score=1.0 - validation_result.quality_score
                )
                db.add(sensor_record)
        
        # Store consumption data
        consumption_record = MeterConsumption(
            meter_id=meter_id,
            timestamp=data.timestamp,
            active_energy_import=reading_data.active_energy_import,
            active_energy_export=reading_data.active_energy_export,
            reactive_energy_import=reading_data.reactive_energy_import,
            reactive_energy_export=reading_data.reactive_energy_export,
            active_power=reading_data.active_power,
            reactive_power=reading_data.reactive_power,
            apparent_power=reading_data.apparent_power,
            power_factor=reading_data.power_factor,
            frequency=reading_data.frequency,
            voltage_l1=reading_data.voltage_l1,
            voltage_l2=reading_data.voltage_l2,
            voltage_l3=reading_data.voltage_l3,
            current_l1=reading_data.current_l1,
            current_l2=reading_data.current_l2,
            current_l3=reading_data.current_l3,
            data_quality_score=validation_result.quality_score,
            is_estimated=not validation_result.is_valid,
            validation_flags=validation_result.flags
        )
        
        db.add(consumption_record)
        
        # Store status data if provided
        if any([status_data.tamper_detected, status_data.signal_strength, 
                status_data.battery_level, status_data.internal_temperature]):
            status_record = MeterStatus(
                meter_id=meter_id,
                timestamp=data.timestamp,
                tamper_detected=status_data.tamper_detected,
                tamper_type=status_data.tamper_type,
                signal_strength=status_data.signal_strength,
                communication_errors=status_data.communication_errors,
                battery_level=status_data.battery_level,
                internal_temperature=status_data.internal_temperature,
                memory_usage=status_data.memory_usage,
                diagnostic_flags=status_data.diagnostic_flags,
                error_codes=status_data.error_codes
            )
            db.add(status_record)
        
        db.commit()
        
        # Publish to message queue for real-time processing
        await publish_meter_data({
            'meter_id': meter_id,
            'timestamp': data.timestamp.isoformat(),
            'readings': reading_data.dict(),
            'status': status_data.dict(),
            'validation': validation_result.dict()
        })
        
        logger.info(f"Successfully processed data from meter {meter_id}")
        
        return DataSubmissionResponse(
            success=True,
            message="Data processed successfully",
            processed_count=1,
            failed_count=0,
            batch_id=f"single_{meter_id}_{int(data.timestamp.timestamp())}"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing data from meter {meter_id}: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.post("/submit-batch", response_model=DataSubmissionResponse)
async def submit_meter_data_batch(
    request: Request,
    batch: MeterDataBatch,
    db: Session = Depends(get_db),
    meter_id: str = Depends(authenticate_meter)
):
    """
    Submit batch of encrypted meter data.
    Optimized for high-throughput data ingestion.
    """
    client_ip = request.client.host
    
    # Rate limiting for batch operations
    if not await rate_limiter.check_rate_limit(f"batch_{meter_id}", client_ip, limit=10):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Batch rate limit exceeded"
        )
    
    processed_count = 0
    failed_count = 0
    errors = []
    
    try:
        for idx, data in enumerate(batch.meter_data):
            try:
                # Verify signature
                if not verify_signature(data.encrypted_data, data.signature, data.meter_id):
                    errors.append({
                        'index': idx,
                        'meter_id': data.meter_id,
                        'error': 'Invalid signature'
                    })
                    failed_count += 1
                    continue
                
                # Decrypt and validate
                decrypted_data = decrypt_meter_data(data.encrypted_data, data.meter_id)
                reading_data = MeterReadingData(**decrypted_data.get('readings', {}))
                
                # Validate timestamp
                data_age = datetime.utcnow() - data.timestamp
                if data_age > timedelta(hours=2):  # More lenient for batch
                    errors.append({
                        'index': idx,
                        'meter_id': data.meter_id,
                        'error': 'Data timestamp too old'
                    })
                    failed_count += 1
                    continue
                
                # Store data
                consumption_record = MeterConsumption(
                    meter_id=data.meter_id,
                    timestamp=data.timestamp,
                    active_energy_import=reading_data.active_energy_import,
                    active_energy_export=reading_data.active_energy_export,
                    reactive_energy_import=reading_data.reactive_energy_import,
                    reactive_energy_export=reading_data.reactive_energy_export,
                    active_power=reading_data.active_power,
                    reactive_power=reading_data.reactive_power,
                    apparent_power=reading_data.apparent_power,
                    power_factor=reading_data.power_factor,
                    frequency=reading_data.frequency,
                    voltage_l1=reading_data.voltage_l1,
                    voltage_l2=reading_data.voltage_l2,
                    voltage_l3=reading_data.voltage_l3,
                    current_l1=reading_data.current_l1,
                    current_l2=reading_data.current_l2,
                    current_l3=reading_data.current_l3
                )
                
                db.add(consumption_record)
                processed_count += 1
                
            except Exception as e:
                errors.append({
                    'index': idx,
                    'meter_id': data.meter_id,
                    'error': str(e)
                })
                failed_count += 1
        
        db.commit()
        
        # Publish batch completion event
        await publish_meter_data({
            'type': 'batch_processed',
            'batch_id': batch.batch_id,
            'processed_count': processed_count,
            'failed_count': failed_count,
            'timestamp': datetime.utcnow().isoformat()
        })
        
        logger.info(f"Processed batch {batch.batch_id}: {processed_count} success, {failed_count} failed")
        
        return DataSubmissionResponse(
            success=processed_count > 0,
            message=f"Batch processed: {processed_count} success, {failed_count} failed",
            processed_count=processed_count,
            failed_count=failed_count,
            batch_id=batch.batch_id,
            errors=errors
        )
        
    except Exception as e:
        logger.error(f"Error processing batch {batch.batch_id}: {str(e)}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Batch processing failed"
        )


@router.get("/meter/{meter_id}/latest")
async def get_meter_latest_readings(meter_id: str):
    """Get latest readings for a specific meter using TimescaleDB optimization."""
    from app.services.timescaledb_manager import get_meter_latest_readings
    
    try:
        readings = await get_meter_latest_readings(meter_id)
        return {
            "meter_id": meter_id,
            "readings": readings,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting latest readings for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve meter readings"
        )


@router.get("/meter/{meter_id}/health")
async def get_meter_health(meter_id: str):
    """Get health score for a specific meter."""
    from app.services.timescaledb_manager import get_meter_health_score
    
    try:
        health_score = await get_meter_health_score(meter_id)
        return {
            "meter_id": meter_id,
            "health_score": health_score,
            "health_status": "good" if health_score > 0.8 else "warning" if health_score > 0.5 else "critical",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting health score for meter {meter_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to calculate meter health score"
        )


@router.get("/statistics")
async def get_system_statistics(
    start_date: datetime = None,
    end_date: datetime = None
):
    """Get system-wide statistics using TimescaleDB aggregates."""
    from app.services.timescaledb_manager import get_system_statistics
    
    try:
        if start_date is None:
            start_date = datetime.utcnow() - timedelta(days=1)
        if end_date is None:
            end_date = datetime.utcnow()
        
        statistics = await get_system_statistics(start_date, end_date)
        return statistics
    except Exception as e:
        logger.error(f"Error getting system statistics: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system statistics"
        )


@router.post("/submit-encrypted", response_model=DataSubmissionResponse)
async def submit_encrypted_meter_data(
    request: Request,
    encrypted_payload: Dict[str, Any],
    db: Session = Depends(get_db),
    meter_id: str = Depends(authenticate_meter)
):
    """
    Submit meter data using the new encryption service.
    Implements end-to-end encryption with audit logging.
    """
    client_ip = request.client.host
    
    # Rate limiting
    if not await rate_limiter.check_rate_limit(f"meter_{meter_id}", client_ip):
        await audit_logger.log_security_violation(
            action="rate_limit_exceeded",
            ip_address=client_ip,
            user_id=meter_id,
            error_message="Rate limit exceeded for meter data submission"
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded"
        )
    
    try:
        # Validate and decrypt meter data using new security service
        meter_data = await MeterDataValidator.validate_meter_transmission(
            encrypted_payload, expected_meter_id=meter_id
        )
        
        # Extract data components
        reading_data = MeterReadingData(**meter_data.get('readings', {}))
        status_data = MeterStatusData(**meter_data.get('status', {}))
        timestamp = datetime.fromisoformat(meter_data['timestamp'])
        
        # Validate timestamp (prevent replay attacks)
        data_age = datetime.utcnow() - timestamp
        if data_age > timedelta(hours=1):
            await audit_logger.log_security_violation(
                action="replay_attack_attempt",
                ip_address=client_ip,
                user_id=meter_id,
                error_message=f"Data timestamp too old: {data_age}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Data timestamp too old"
            )
        
        # Additional data validation
        validation_result = await data_validator.validate_meter_reading(
            meter_id, reading_data, timestamp
        )
        
        if not validation_result.is_valid:
            logger.warning(f"Data validation failed for meter {meter_id}: {validation_result.errors}")
            await audit_logger.log_event(
                event_type=AuditEventType.DATA_ACCESS,
                action="meter_data_validation_warning",
                severity=AuditSeverity.MEDIUM,
                user_id=meter_id,
                ip_address=client_ip,
                resource=f"meter:{meter_id}",
                details={
                    "validation_errors": validation_result.errors,
                    "quality_score": validation_result.quality_score
                }
            )
        
        # Log data transmission
        transmission_log = DataTransmissionLog(
            meter_id=meter_id,
            transmission_time=timestamp,
            data_packet_size_bytes=len(json.dumps(encrypted_payload)),
            transmission_protocol='https_encrypted',
            success_flag=True,
            processing_time_ms=int((datetime.utcnow() - timestamp).total_seconds() * 1000)
        )
        db.add(transmission_log)
        
        # Store enhanced sensor data in time-series format
        sensor_readings = [
            ('active_energy_import', reading_data.active_energy_import, 'kWh'),
            ('active_energy_export', reading_data.active_energy_export, 'kWh'),
            ('active_power', reading_data.active_power, 'kW'),
            ('reactive_power', reading_data.reactive_power, 'kVAR'),
            ('voltage_l1', reading_data.voltage_l1, 'V'),
            ('voltage_l2', reading_data.voltage_l2, 'V'),
            ('voltage_l3', reading_data.voltage_l3, 'V'),
            ('current_l1', reading_data.current_l1, 'A'),
            ('current_l2', reading_data.current_l2, 'A'),
            ('current_l3', reading_data.current_l3, 'A'),
            ('frequency', reading_data.frequency, 'Hz'),
            ('power_factor', reading_data.power_factor, 'ratio')
        ]
        
        for param_name, param_value, unit in sensor_readings:
            if param_value is not None:
                sensor_record = SensorData(
                    time=timestamp,
                    meter_id=meter_id,
                    parameter_name=param_name,
                    parameter_value=param_value,
                    data_quality=1 if validation_result.is_valid else 0,
                    unit=unit,
                    anomaly_score=1.0 - validation_result.quality_score
                )
                db.add(sensor_record)
        
        # Store consumption data
        consumption_record = MeterConsumption(
            meter_id=meter_id,
            timestamp=timestamp,
            active_energy_import=reading_data.active_energy_import,
            active_energy_export=reading_data.active_energy_export,
            reactive_energy_import=reading_data.reactive_energy_import,
            reactive_energy_export=reading_data.reactive_energy_export,
            active_power=reading_data.active_power,
            reactive_power=reading_data.reactive_power,
            apparent_power=reading_data.apparent_power,
            power_factor=reading_data.power_factor,
            frequency=reading_data.frequency,
            voltage_l1=reading_data.voltage_l1,
            voltage_l2=reading_data.voltage_l2,
            voltage_l3=reading_data.voltage_l3,
            current_l1=reading_data.current_l1,
            current_l2=reading_data.current_l2,
            current_l3=reading_data.current_l3,
            data_quality_score=validation_result.quality_score,
            is_estimated=not validation_result.is_valid,
            validation_flags=validation_result.flags
        )
        
        db.add(consumption_record)
        
        # Store status data if provided
        if any([status_data.tamper_detected, status_data.signal_strength, 
                status_data.battery_level, status_data.internal_temperature]):
            status_record = MeterStatus(
                meter_id=meter_id,
                timestamp=timestamp,
                tamper_detected=status_data.tamper_detected,
                tamper_type=status_data.tamper_type,
                signal_strength=status_data.signal_strength,
                communication_errors=status_data.communication_errors,
                battery_level=status_data.battery_level,
                internal_temperature=status_data.internal_temperature,
                memory_usage=status_data.memory_usage,
                diagnostic_flags=status_data.diagnostic_flags,
                error_codes=status_data.error_codes
            )
            db.add(status_record)
        
        db.commit()
        
        # Publish to message queue for real-time processing
        await publish_meter_data({
            'meter_id': meter_id,
            'timestamp': timestamp.isoformat(),
            'readings': reading_data.dict(),
            'status': status_data.dict(),
            'validation': validation_result.dict(),
            'encrypted': True
        })
        
        # Log successful data processing
        await audit_logger.log_data_modification(
            user_id=meter_id,
            resource=f"meter:{meter_id}",
            action="meter_data_stored",
            ip_address=client_ip,
            details={
                "data_points": len(sensor_readings),
                "validation_score": validation_result.quality_score,
                "encrypted": True
            }
        )
        
        logger.info(f"Successfully processed encrypted data from meter {meter_id}")
        
        return DataSubmissionResponse(
            success=True,
            message="Encrypted data processed successfully",
            processed_count=1,
            failed_count=0,
            batch_id=f"encrypted_{meter_id}_{int(timestamp.timestamp())}"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing encrypted data from meter {meter_id}: {str(e)}")
        await audit_logger.log_event(
            event_type=AuditEventType.SYSTEM_ERROR,
            action="meter_data_processing_error",
            severity=AuditSeverity.HIGH,
            user_id=meter_id,
            ip_address=client_ip,
            success=False,
            error_message=str(e),
            details={"endpoint": "/submit-encrypted"}
        )
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error"
        )


@router.get("/health")
async def health_check():
    """Health check endpoint for meter data API."""
    return {
        "status": "healthy",
        "service": "meter-data-api",
        "timestamp": datetime.utcnow().isoformat()
    }