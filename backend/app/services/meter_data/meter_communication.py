"""
Meter communication service for SATAC-IA system.
Handles communication with smart meters using various protocols.
"""

import asyncio
import aiohttp
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum
import struct
import socket
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import os

from ...models.meter import Meter


logger = logging.getLogger(__name__)


class CommunicationProtocol(str, Enum):
    """Communication protocol types."""
    GPRS = "gprs"
    LTE = "lte"
    LORAWAN = "lorawan"
    MODBUS = "modbus"
    DLMS = "dlms"
    HTTP = "http"
    MQTT = "mqtt"


class MeterCommunicationService:
    """
    Service for communicating with smart meters.
    Supports multiple communication protocols and handles encryption/decryption.
    """
    
    def __init__(self):
        self.session_timeout = 30  # seconds
        self.max_retries = 3
        self.retry_delay = 2  # seconds
        self.encryption_key = self._get_encryption_key()
        
    def _get_encryption_key(self) -> bytes:
        """Get or generate encryption key for meter communications."""
        key_env = os.getenv("METER_ENCRYPTION_KEY")
        if key_env:
            return base64.urlsafe_b64decode(key_env.encode())
        
        # Generate key from password (in production, use proper key management)
        password = os.getenv("METER_ENCRYPTION_PASSWORD", "default_password").encode()
        salt = os.getenv("METER_ENCRYPTION_SALT", "default_salt").encode()
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return kdf.derive(password)
    
    async def read_meter_data(self, meter: Meter) -> Dict[str, Any]:
        """
        Read data from a meter using the appropriate communication protocol.
        
        Args:
            meter: Meter object with communication details
            
        Returns:
            Dictionary containing meter reading data
        """
        try:
            protocol = CommunicationProtocol(meter.communication_type.lower())
            
            if protocol in [CommunicationProtocol.GPRS, CommunicationProtocol.LTE]:
                return await self._read_cellular_meter(meter)
            elif protocol == CommunicationProtocol.LORAWAN:
                return await self._read_lorawan_meter(meter)
            elif protocol == CommunicationProtocol.HTTP:
                return await self._read_http_meter(meter)
            elif protocol == CommunicationProtocol.MQTT:
                return await self._read_mqtt_meter(meter)
            elif protocol == CommunicationProtocol.MODBUS:
                return await self._read_modbus_meter(meter)
            elif protocol == CommunicationProtocol.DLMS:
                return await self._read_dlms_meter(meter)
            else:
                raise ValueError(f"Unsupported communication protocol: {protocol}")
                
        except Exception as e:
            logger.error(f"Error reading meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_cellular_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from cellular-connected meter (GPRS/LTE)."""
        try:
            # Simulate cellular communication
            # In production, this would use actual cellular protocols
            
            # Create reading request
            request_data = {
                "meter_id": meter.meter_id,
                "command": "read_current_data",
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Encrypt request
            encrypted_request = self._encrypt_data(json.dumps(request_data))
            
            # Simulate network communication delay
            await asyncio.sleep(0.5)
            
            # Simulate meter response (in production, this would be actual meter data)
            response_data = {
                "meter_id": meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_energy_import": 1234.56,
                "active_energy_export": 0.0,
                "reactive_energy_import": 123.45,
                "reactive_energy_export": 0.0,
                "active_power": 2.5,
                "reactive_power": 0.8,
                "apparent_power": 2.6,
                "power_factor": 0.96,
                "frequency": 50.0,
                "voltage_l1": 230.5,
                "voltage_l2": 229.8,
                "voltage_l3": 231.2,
                "current_l1": 10.8,
                "current_l2": 10.5,
                "current_l3": 11.2,
                "signal_strength": -65.0,
                "communication_quality": 0.95,
                "processing_time": 450
            }
            
            # Decrypt and validate response
            decrypted_data = self._decrypt_data(self._encrypt_data(json.dumps(response_data)))
            return json.loads(decrypted_data)
            
        except Exception as e:
            logger.error(f"Error in cellular communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_lorawan_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from LoRaWAN-connected meter."""
        try:
            # Simulate LoRaWAN communication
            # In production, this would use LoRaWAN network server APIs
            
            # LoRaWAN typically has lower data rates, so we get essential data only
            await asyncio.sleep(1.0)  # Simulate longer communication time
            
            response_data = {
                "meter_id": meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_energy_import": 1234.56,
                "active_power": 2.5,
                "voltage_l1": 230.5,
                "current_l1": 10.8,
                "signal_strength": -85.0,
                "communication_quality": 0.80,
                "processing_time": 1200
            }
            
            return response_data
            
        except Exception as e:
            logger.error(f"Error in LoRaWAN communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_http_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from HTTP-enabled meter."""
        try:
            if not meter.network_address:
                raise ValueError(f"No network address configured for meter {meter.meter_id}")
            
            url = f"http://{meter.network_address}/api/readings"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._generate_meter_token(meter.meter_id)}"
            }
            
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.session_timeout)) as session:
                async with session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        return self._process_meter_response(data)
                    else:
                        raise Exception(f"HTTP error {response.status}: {await response.text()}")
                        
        except Exception as e:
            logger.error(f"Error in HTTP communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_mqtt_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from MQTT-enabled meter."""
        try:
            # Simulate MQTT communication
            # In production, this would use actual MQTT client
            
            topic = f"meters/{meter.meter_id}/readings"
            
            # Simulate MQTT publish/subscribe
            await asyncio.sleep(0.3)
            
            response_data = {
                "meter_id": meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_energy_import": 1234.56,
                "active_energy_export": 0.0,
                "active_power": 2.5,
                "voltage_l1": 230.5,
                "current_l1": 10.8,
                "power_factor": 0.96,
                "frequency": 50.0,
                "communication_quality": 0.92,
                "processing_time": 300
            }
            
            return response_data
            
        except Exception as e:
            logger.error(f"Error in MQTT communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_modbus_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from Modbus-enabled meter."""
        try:
            if not meter.network_address:
                raise ValueError(f"No network address configured for meter {meter.meter_id}")
            
            # Parse network address (format: "ip:port:slave_id")
            parts = meter.network_address.split(":")
            if len(parts) != 3:
                raise ValueError(f"Invalid Modbus address format: {meter.network_address}")
            
            host, port, slave_id = parts[0], int(parts[1]), int(parts[2])
            
            # Simulate Modbus TCP communication
            await asyncio.sleep(0.4)
            
            # In production, this would use actual Modbus library
            response_data = {
                "meter_id": meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_energy_import": 1234.56,
                "active_power": 2.5,
                "voltage_l1": 230.5,
                "current_l1": 10.8,
                "power_factor": 0.96,
                "frequency": 50.0,
                "communication_quality": 0.98,
                "processing_time": 400
            }
            
            return response_data
            
        except Exception as e:
            logger.error(f"Error in Modbus communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    async def _read_dlms_meter(self, meter: Meter) -> Dict[str, Any]:
        """Read data from DLMS/COSEM-enabled meter."""
        try:
            # Simulate DLMS/COSEM communication
            # In production, this would use actual DLMS library
            
            await asyncio.sleep(0.6)  # DLMS can be slower due to protocol overhead
            
            response_data = {
                "meter_id": meter.meter_id,
                "timestamp": datetime.utcnow().isoformat(),
                "active_energy_import": 1234.56,
                "active_energy_export": 0.0,
                "reactive_energy_import": 123.45,
                "reactive_energy_export": 0.0,
                "active_power": 2.5,
                "reactive_power": 0.8,
                "apparent_power": 2.6,
                "power_factor": 0.96,
                "frequency": 50.0,
                "voltage_l1": 230.5,
                "voltage_l2": 229.8,
                "voltage_l3": 231.2,
                "current_l1": 10.8,
                "current_l2": 10.5,
                "current_l3": 11.2,
                "communication_quality": 0.94,
                "processing_time": 600
            }
            
            return response_data
            
        except Exception as e:
            logger.error(f"Error in DLMS communication with meter {meter.meter_id}: {str(e)}")
            raise
    
    def _encrypt_data(self, data: str) -> bytes:
        """Encrypt data using AES encryption."""
        try:
            fernet = Fernet(base64.urlsafe_b64encode(self.encryption_key))
            return fernet.encrypt(data.encode())
        except Exception as e:
            logger.error(f"Error encrypting data: {str(e)}")
            raise
    
    def _decrypt_data(self, encrypted_data: bytes) -> str:
        """Decrypt data using AES encryption."""
        try:
            fernet = Fernet(base64.urlsafe_b64encode(self.encryption_key))
            return fernet.decrypt(encrypted_data).decode()
        except Exception as e:
            logger.error(f"Error decrypting data: {str(e)}")
            raise
    
    def _generate_meter_token(self, meter_id: str) -> str:
        """Generate authentication token for meter communication."""
        # In production, this would use proper JWT or OAuth tokens
        token_data = {
            "meter_id": meter_id,
            "timestamp": datetime.utcnow().isoformat(),
            "scope": "read_data"
        }
        return base64.b64encode(json.dumps(token_data).encode()).decode()
    
    def _process_meter_response(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process and normalize meter response data."""
        try:
            # Normalize field names and validate data types
            processed_data = {
                "meter_id": str(raw_data.get("meter_id", "")),
                "timestamp": raw_data.get("timestamp", datetime.utcnow().isoformat()),
                "active_energy_import": float(raw_data.get("active_energy_import", 0)),
                "active_energy_export": float(raw_data.get("active_energy_export", 0)),
                "reactive_energy_import": float(raw_data.get("reactive_energy_import", 0)),
                "reactive_energy_export": float(raw_data.get("reactive_energy_export", 0)),
                "active_power": float(raw_data.get("active_power", 0)) if raw_data.get("active_power") is not None else None,
                "reactive_power": float(raw_data.get("reactive_power", 0)) if raw_data.get("reactive_power") is not None else None,
                "apparent_power": float(raw_data.get("apparent_power", 0)) if raw_data.get("apparent_power") is not None else None,
                "power_factor": float(raw_data.get("power_factor", 0)) if raw_data.get("power_factor") is not None else None,
                "frequency": float(raw_data.get("frequency", 50)) if raw_data.get("frequency") is not None else None,
                "voltage_l1": float(raw_data.get("voltage_l1", 0)) if raw_data.get("voltage_l1") is not None else None,
                "voltage_l2": float(raw_data.get("voltage_l2", 0)) if raw_data.get("voltage_l2") is not None else None,
                "voltage_l3": float(raw_data.get("voltage_l3", 0)) if raw_data.get("voltage_l3") is not None else None,
                "current_l1": float(raw_data.get("current_l1", 0)) if raw_data.get("current_l1") is not None else None,
                "current_l2": float(raw_data.get("current_l2", 0)) if raw_data.get("current_l2") is not None else None,
                "current_l3": float(raw_data.get("current_l3", 0)) if raw_data.get("current_l3") is not None else None,
                "signal_strength": float(raw_data.get("signal_strength", -70)) if raw_data.get("signal_strength") is not None else None,
                "communication_quality": float(raw_data.get("communication_quality", 1.0)),
                "processing_time": int(raw_data.get("processing_time", 0))
            }
            
            return processed_data
            
        except Exception as e:
            logger.error(f"Error processing meter response: {str(e)}")
            raise
    
    async def test_meter_communication(self, meter: Meter) -> Dict[str, Any]:
        """
        Test communication with a meter.
        
        Args:
            meter: Meter object to test
            
        Returns:
            Test results
        """
        try:
            start_time = datetime.utcnow()
            
            # Attempt to read meter data
            data = await self.read_meter_data(meter)
            
            end_time = datetime.utcnow()
            response_time = (end_time - start_time).total_seconds() * 1000  # milliseconds
            
            return {
                "meter_id": meter.meter_id,
                "communication_type": meter.communication_type,
                "test_result": "success",
                "response_time_ms": response_time,
                "data_received": bool(data),
                "signal_strength": data.get("signal_strength"),
                "communication_quality": data.get("communication_quality"),
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            return {
                "meter_id": meter.meter_id,
                "communication_type": meter.communication_type,
                "test_result": "failed",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
    
    async def send_meter_command(
        self,
        meter: Meter,
        command: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Send a command to a meter.
        
        Args:
            meter: Meter object
            command: Command to send
            parameters: Command parameters (optional)
            
        Returns:
            Command execution result
        """
        try:
            command_data = {
                "meter_id": meter.meter_id,
                "command": command,
                "parameters": parameters or {},
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Encrypt command
            encrypted_command = self._encrypt_data(json.dumps(command_data))
            
            # Send command based on communication type
            protocol = CommunicationProtocol(meter.communication_type.lower())
            
            # Simulate command execution
            await asyncio.sleep(0.5)
            
            return {
                "meter_id": meter.meter_id,
                "command": command,
                "status": "executed",
                "response": f"Command '{command}' executed successfully",
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error sending command to meter {meter.meter_id}: {str(e)}")
            return {
                "meter_id": meter.meter_id,
                "command": command,
                "status": "failed",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }