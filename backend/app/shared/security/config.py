"""
Security configuration for SATAC-IA system.
Manages security settings, policies, and compliance requirements.
"""

from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from enum import Enum
import os


class EncryptionAlgorithm(str, Enum):
    """Supported encryption algorithms."""
    AES_256_GCM = "AES-256-GCM"
    AES_256_CBC = "AES-256-CBC"
    RSA_2048 = "RSA-2048"
    RSA_4096 = "RSA-4096"


class SecurityLevel(str, Enum):
    """Security levels for different data types."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SecurityPolicy(BaseModel):
    """Security policy configuration."""
    name: str
    description: str
    encryption_required: bool = True
    encryption_algorithm: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    key_rotation_days: int = 90
    audit_required: bool = True
    access_logging: bool = True
    data_retention_days: int = 2555  # 7 years for compliance
    anonymization_required: bool = False


class SecurityConfig(BaseModel):
    """Main security configuration."""
    
    # Encryption settings
    default_encryption_algorithm: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    key_storage_path: str = "/app/keys"
    key_rotation_enabled: bool = True
    key_rotation_check_hours: int = 24
    
    # Audit settings
    audit_enabled: bool = True
    audit_buffer_size: int = 100
    audit_retention_days: int = 2555  # 7 years
    audit_critical_events_immediate: bool = True
    
    # Transmission security
    require_encryption_endpoints: List[str] = Field(default_factory=lambda: [
        "/api/v1/meters/data",
        "/api/v1/meters/readings", 
        "/api/v1/customers/data",
        "/api/v1/alerts/create",
        "/api/v1/fraud/report"
    ])
    
    transmission_timeout_seconds: int = 30
    max_payload_size_mb: int = 10
    
    # Data policies by type
    policies: Dict[str, SecurityPolicy] = Field(default_factory=lambda: {
        "meter_data": SecurityPolicy(
            name="Meter Data Policy",
            description="Security policy for smart meter consumption data",
            encryption_required=True,
            encryption_algorithm=EncryptionAlgorithm.AES_256_GCM,
            key_rotation_days=30,
            audit_required=True,
            access_logging=True,
            data_retention_days=2555,
            anonymization_required=False
        ),
        "customer_data": SecurityPolicy(
            name="Customer Data Policy", 
            description="Security policy for customer personal information",
            encryption_required=True,
            encryption_algorithm=EncryptionAlgorithm.AES_256_GCM,
            key_rotation_days=90,
            audit_required=True,
            access_logging=True,
            data_retention_days=2555,
            anonymization_required=True
        ),
        "fraud_data": SecurityPolicy(
            name="Fraud Investigation Policy",
            description="Security policy for fraud detection and investigation data",
            encryption_required=True,
            encryption_algorithm=EncryptionAlgorithm.AES_256_GCM,
            key_rotation_days=60,
            audit_required=True,
            access_logging=True,
            data_retention_days=3650,  # 10 years for legal compliance
            anonymization_required=False
        ),
        "system_logs": SecurityPolicy(
            name="System Logs Policy",
            description="Security policy for system and audit logs",
            encryption_required=True,
            encryption_algorithm=EncryptionAlgorithm.AES_256_GCM,
            key_rotation_days=180,
            audit_required=False,  # Logs don't need to be audited
            access_logging=True,
            data_retention_days=2555,
            anonymization_required=False
        )
    })
    
    # Compliance settings
    gdpr_compliance: bool = True
    data_protection_officer_email: str = "dpo@edg.gn"
    privacy_policy_url: str = "https://edg.gn/privacy"
    
    # Security monitoring
    failed_login_threshold: int = 5
    failed_login_lockout_minutes: int = 30
    suspicious_activity_threshold: int = 10
    security_alert_email: str = "security@edg.gn"
    
    # IP restrictions
    allowed_ip_ranges: List[str] = Field(default_factory=lambda: [
        "10.0.0.0/8",      # Private network
        "172.16.0.0/12",   # Private network  
        "192.168.0.0/16"   # Private network
    ])
    
    blocked_countries: List[str] = Field(default_factory=list)
    
    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 100
    rate_limit_burst_size: int = 200
    
    @classmethod
    def from_env(cls) -> "SecurityConfig":
        """Load security configuration from environment variables."""
        return cls(
            key_storage_path=os.getenv("SECURITY_KEY_STORAGE_PATH", "/app/keys"),
            audit_enabled=os.getenv("SECURITY_AUDIT_ENABLED", "true").lower() == "true",
            audit_retention_days=int(os.getenv("SECURITY_AUDIT_RETENTION_DAYS", "2555")),
            transmission_timeout_seconds=int(os.getenv("SECURITY_TRANSMISSION_TIMEOUT", "30")),
            max_payload_size_mb=int(os.getenv("SECURITY_MAX_PAYLOAD_MB", "10")),
            gdpr_compliance=os.getenv("SECURITY_GDPR_COMPLIANCE", "true").lower() == "true",
            data_protection_officer_email=os.getenv("SECURITY_DPO_EMAIL", "dpo@edg.gn"),
            security_alert_email=os.getenv("SECURITY_ALERT_EMAIL", "security@edg.gn"),
            failed_login_threshold=int(os.getenv("SECURITY_FAILED_LOGIN_THRESHOLD", "5")),
            rate_limit_requests_per_minute=int(os.getenv("SECURITY_RATE_LIMIT_RPM", "100"))
        )
        
    def get_policy(self, data_type: str) -> SecurityPolicy:
        """Get security policy for a specific data type."""
        return self.policies.get(data_type, self.policies["system_logs"])
        
    def is_encryption_required(self, endpoint: str) -> bool:
        """Check if encryption is required for an endpoint."""
        return any(endpoint.startswith(ep) for ep in self.require_encryption_endpoints)
        
    def should_audit_event(self, event_type: str) -> bool:
        """Check if an event type should be audited."""
        if not self.audit_enabled:
            return False
            
        # Always audit critical security events
        critical_events = [
            "user_login_failed",
            "security_violation", 
            "fraud_detected",
            "key_rotation",
            "data_modification",
            "configuration_change"
        ]
        
        return event_type in critical_events or self.audit_critical_events_immediate


# Global security configuration
security_config = SecurityConfig.from_env()


def get_security_config() -> SecurityConfig:
    """Get the global security configuration."""
    return security_config


def update_security_config(**kwargs) -> SecurityConfig:
    """Update security configuration with new values."""
    global security_config
    
    # Create new config with updated values
    current_dict = security_config.model_dump()
    current_dict.update(kwargs)
    security_config = SecurityConfig(**current_dict)
    
    return security_config