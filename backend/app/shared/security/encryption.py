"""
End-to-end encryption service for SATAC-IA system.
Implements AES-256 encryption for data transmissions and secure key management.
"""

import os
import base64
import secrets
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, Any
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.backends import default_backend
from pydantic import BaseModel
import structlog

logger = structlog.get_logger(__name__)


class EncryptionKey(BaseModel):
    """Encryption key model for key management."""
    key_id: str
    key_data: str
    algorithm: str
    created_at: datetime
    expires_at: Optional[datetime] = None
    is_active: bool = True
    key_type: str  # 'symmetric', 'asymmetric_public', 'asymmetric_private'


class EncryptedData(BaseModel):
    """Encrypted data container."""
    data: str  # Base64 encoded encrypted data
    key_id: str
    algorithm: str
    iv: Optional[str] = None  # Initialization vector for symmetric encryption
    timestamp: datetime


class KeyManager:
    """Secure key management and rotation system."""
    
    def __init__(self, key_storage_path: str = "/app/keys"):
        self.key_storage_path = key_storage_path
        self.active_keys: Dict[str, EncryptionKey] = {}
        self._ensure_key_directory()
        
    def _ensure_key_directory(self):
        """Ensure key storage directory exists with proper permissions."""
        os.makedirs(self.key_storage_path, mode=0o700, exist_ok=True)
        
    def generate_symmetric_key(self, key_id: str, expires_in_days: int = 90) -> EncryptionKey:
        """Generate a new AES-256 symmetric key."""
        key_data = Fernet.generate_key()
        expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        
        encryption_key = EncryptionKey(
            key_id=key_id,
            key_data=base64.b64encode(key_data).decode('utf-8'),
            algorithm="AES-256-GCM",
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            key_type="symmetric"
        )
        
        self.active_keys[key_id] = encryption_key
        self._store_key(encryption_key)
        
        logger.info("Generated new symmetric key", key_id=key_id, expires_at=expires_at)
        return encryption_key
        
    def generate_asymmetric_keypair(self, key_id: str, expires_in_days: int = 365) -> Tuple[EncryptionKey, EncryptionKey]:
        """Generate RSA-2048 asymmetric key pair."""
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        public_key = private_key.public_key()
        
        expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        
        # Serialize keys
        private_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        
        private_key_obj = EncryptionKey(
            key_id=f"{key_id}_private",
            key_data=base64.b64encode(private_pem).decode('utf-8'),
            algorithm="RSA-2048",
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            key_type="asymmetric_private"
        )
        
        public_key_obj = EncryptionKey(
            key_id=f"{key_id}_public",
            key_data=base64.b64encode(public_pem).decode('utf-8'),
            algorithm="RSA-2048",
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            key_type="asymmetric_public"
        )
        
        self.active_keys[private_key_obj.key_id] = private_key_obj
        self.active_keys[public_key_obj.key_id] = public_key_obj
        
        self._store_key(private_key_obj)
        self._store_key(public_key_obj)
        
        logger.info("Generated new asymmetric key pair", key_id=key_id, expires_at=expires_at)
        return private_key_obj, public_key_obj
        
    def rotate_key(self, key_id: str) -> EncryptionKey:
        """Rotate an existing key by generating a new one."""
        old_key = self.active_keys.get(key_id)
        if not old_key:
            raise ValueError(f"Key {key_id} not found")
            
        # Deactivate old key
        old_key.is_active = False
        self._store_key(old_key)
        
        # Generate new key with same parameters
        if old_key.key_type == "symmetric":
            new_key = self.generate_symmetric_key(key_id)
        else:
            raise NotImplementedError("Asymmetric key rotation not implemented")
            
        logger.info("Rotated key", old_key_id=key_id, new_key_id=new_key.key_id)
        return new_key
        
    def get_key(self, key_id: str) -> Optional[EncryptionKey]:
        """Retrieve a key by ID."""
        return self.active_keys.get(key_id)
        
    def _store_key(self, key: EncryptionKey):
        """Store key securely (in production, use HSM or key vault)."""
        # In production, this should use a Hardware Security Module (HSM)
        # or cloud key management service like AWS KMS, Azure Key Vault, etc.
        key_file = os.path.join(self.key_storage_path, f"{key.key_id}.key")
        with open(key_file, 'w', mode=0o600) as f:
            f.write(key.model_dump_json())


class EncryptionService:
    """End-to-end encryption service for data transmissions."""
    
    def __init__(self, key_manager: KeyManager):
        self.key_manager = key_manager
        
    def encrypt_data(self, data: bytes, key_id: str) -> EncryptedData:
        """Encrypt data using AES-256-GCM."""
        key = self.key_manager.get_key(key_id)
        if not key or not key.is_active:
            raise ValueError(f"Active key {key_id} not found")
            
        if key.key_type != "symmetric":
            raise ValueError("Only symmetric keys supported for data encryption")
            
        # Decode the key
        key_data = base64.b64decode(key.key_data.encode('utf-8'))
        
        # Generate random IV
        iv = os.urandom(12)  # 96-bit IV for GCM
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(key_data),
            modes.GCM(iv),
            backend=default_backend()
        )
        encryptor = cipher.encryptor()
        
        # Encrypt data
        ciphertext = encryptor.update(data) + encryptor.finalize()
        
        # Combine ciphertext and authentication tag
        encrypted_data = ciphertext + encryptor.tag
        
        return EncryptedData(
            data=base64.b64encode(encrypted_data).decode('utf-8'),
            key_id=key_id,
            algorithm=key.algorithm,
            iv=base64.b64encode(iv).decode('utf-8'),
            timestamp=datetime.utcnow()
        )
        
    def decrypt_data(self, encrypted_data: EncryptedData) -> bytes:
        """Decrypt data using AES-256-GCM."""
        key = self.key_manager.get_key(encrypted_data.key_id)
        if not key:
            raise ValueError(f"Key {encrypted_data.key_id} not found")
            
        # Decode components
        key_data = base64.b64decode(key.key_data.encode('utf-8'))
        iv = base64.b64decode(encrypted_data.iv.encode('utf-8'))
        ciphertext_and_tag = base64.b64decode(encrypted_data.data.encode('utf-8'))
        
        # Split ciphertext and authentication tag
        ciphertext = ciphertext_and_tag[:-16]  # All but last 16 bytes
        tag = ciphertext_and_tag[-16:]  # Last 16 bytes
        
        # Create cipher
        cipher = Cipher(
            algorithms.AES(key_data),
            modes.GCM(iv, tag),
            backend=default_backend()
        )
        decryptor = cipher.decryptor()
        
        # Decrypt data
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        
        return plaintext
        
    def encrypt_meter_data(self, meter_data: Dict[str, Any], key_id: str = "meter_data_key") -> EncryptedData:
        """Encrypt meter data for transmission."""
        import json
        data_json = json.dumps(meter_data, default=str)
        data_bytes = data_json.encode('utf-8')
        
        return self.encrypt_data(data_bytes, key_id)
        
    def decrypt_meter_data(self, encrypted_data: EncryptedData) -> Dict[str, Any]:
        """Decrypt meter data from transmission."""
        import json
        data_bytes = self.decrypt_data(encrypted_data)
        data_json = data_bytes.decode('utf-8')
        
        return json.loads(data_json)


# Global instances
key_manager = KeyManager()
encryption_service = EncryptionService(key_manager)


def initialize_default_keys():
    """Initialize default encryption keys for the system."""
    try:
        # Generate meter data encryption key
        if not key_manager.get_key("meter_data_key"):
            key_manager.generate_symmetric_key("meter_data_key", expires_in_days=90)
            
        # Generate API communication key
        if not key_manager.get_key("api_comm_key"):
            key_manager.generate_symmetric_key("api_comm_key", expires_in_days=30)
            
        # Generate system keypair for asymmetric operations
        if not key_manager.get_key("system_private"):
            key_manager.generate_asymmetric_keypair("system", expires_in_days=365)
            
        logger.info("Default encryption keys initialized")
        
    except Exception as e:
        logger.error("Failed to initialize default keys", error=str(e))
        raise