"""
Billing system integration service for automated meter reading.
Handles integration with existing EDG billing systems and data export.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func, desc
import json
import csv
import xml.etree.ElementTree as ET
from io import StringIO
import aiohttp
import ftplib
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import os

from ...db.postgres import get_db
from ...models.meter import Meter, MeterConsumption
from ...models.customer import Customer
from ...services.data_validator import DataValidator
from ...services.message_queue import MessageQueueService


logger = logging.getLogger(__name__)


class ExportFormat(str, Enum):
    """Export data formats."""
    CSV = "csv"
    JSON = "json"
    XML = "xml"
    FIXED_WIDTH = "fixed_width"
    EDI = "edi"


class BillingSystem(str, Enum):
    """Supported billing systems."""
    SAP_ISU = "sap_isu"
    ORACLE_CC_B = "oracle_cc_b"
    ITRON_MV90 = "itron_mv90"
    LANDIS_GYR = "landis_gyr"
    GENERIC_API = "generic_api"
    CUSTOM_EDG = "custom_edg"


class ExportStatus(str, Enum):
    """Export operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class DeliveryMethod(str, Enum):
    """Data delivery methods."""
    API = "api"
    FTP = "ftp"
    SFTP = "sftp"
    EMAIL = "email"
    FILE_SHARE = "file_share"
    DATABASE = "database"


@dataclass
class BillingExportConfig:
    """Configuration for billing system export."""
    system_type: BillingSystem
    export_format: ExportFormat
    delivery_method: DeliveryMethod
    schedule_cron: str  # Cron expression for scheduling
    endpoint_url: Optional[str] = None
    ftp_host: Optional[str] = None
    ftp_username: Optional[str] = None
    ftp_password: Optional[str] = None
    email_recipients: Optional[List[str]] = None
    database_connection: Optional[str] = None
    file_path: Optional[str] = None
    include_estimated: bool = True
    include_validation_flags: bool = True
    max_records_per_file: int = 10000
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "system_type": self.system_type,
            "export_format": self.export_format,
            "delivery_method": self.delivery_method,
            "schedule_cron": self.schedule_cron,
            "endpoint_url": self.endpoint_url,
            "ftp_host": self.ftp_host,
            "ftp_username": self.ftp_username,
            "email_recipients": self.email_recipients,
            "database_connection": self.database_connection,
            "file_path": self.file_path,
            "include_estimated": self.include_estimated,
            "include_validation_flags": self.include_validation_flags,
            "max_records_per_file": self.max_records_per_file
        }


@dataclass
class ExportJob:
    """Represents a billing export job."""
    job_id: str
    config: BillingExportConfig
    start_date: datetime
    end_date: datetime
    created_at: datetime
    status: ExportStatus = ExportStatus.PENDING
    total_records: int = 0
    exported_records: int = 0
    failed_records: int = 0
    error_message: Optional[str] = None
    file_paths: List[str] = None
    completed_at: Optional[datetime] = None
    
    def __post_init__(self):
        if self.file_paths is None:
            self.file_paths = []
    
    @property
    def success_rate(self) -> float:
        """Calculate export success rate."""
        if self.total_records == 0:
            return 0.0
        return (self.exported_records / self.total_records) * 100
    
    @property
    def duration(self) -> float:
        """Calculate job duration in seconds."""
        if not self.completed_at:
            return 0.0
        return (self.completed_at - self.created_at).total_seconds()


class BillingIntegrationService:
    """
    Advanced billing system integration service.
    Handles automated data export and integration with various billing systems.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.data_validator = DataValidator()
        self.message_queue = MessageQueueService()
        
        # Export jobs tracking
        self.active_jobs: Dict[str, ExportJob] = {}
        self.export_configs: Dict[str, BillingExportConfig] = {}
        
        # Load configurations
        self._load_export_configurations()
        
        # Start background scheduler
        asyncio.create_task(self._export_scheduler_loop())
    
    def _load_export_configurations(self):
        """Load export configurations from environment or database."""
        try:
            # Default EDG billing system configuration
            default_config = BillingExportConfig(
                system_type=BillingSystem.CUSTOM_EDG,
                export_format=ExportFormat.CSV,
                delivery_method=DeliveryMethod.FTP,
                schedule_cron="0 2 * * *",  # Daily at 2 AM
                ftp_host=os.getenv("BILLING_FTP_HOST", "billing.edg.gn"),
                ftp_username=os.getenv("BILLING_FTP_USER", "satac_export"),
                ftp_password=os.getenv("BILLING_FTP_PASS", ""),
                include_estimated=True,
                include_validation_flags=True
            )
            
            self.export_configs["default"] = default_config
            
            # Additional configurations can be loaded from database
            # This would typically query a billing_configs table
            
            logger.info(f"Loaded {len(self.export_configs)} export configurations")
            
        except Exception as e:
            logger.error(f"Error loading export configurations: {str(e)}")
    
    async def create_export_job(
        self,
        config_name: str,
        start_date: datetime,
        end_date: datetime,
        meter_ids: Optional[List[str]] = None
    ) -> str:
        """
        Create a new billing export job.
        
        Args:
            config_name: Export configuration name
            start_date: Start date for data export
            end_date: End date for data export
            meter_ids: Specific meter IDs to export (optional)
            
        Returns:
            Job ID
        """
        try:
            if config_name not in self.export_configs:
                raise ValueError(f"Export configuration '{config_name}' not found")
            
            config = self.export_configs[config_name]
            
            # Generate job ID
            job_id = f"export_{config_name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Count records to export
            query = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.timestamp >= start_date,
                    MeterConsumption.timestamp <= end_date
                )
            )
            
            if meter_ids:
                query = query.filter(MeterConsumption.meter_id.in_(meter_ids))
            
            if not config.include_estimated:
                query = query.filter(MeterConsumption.is_estimated == False)
            
            total_records = query.count()
            
            # Create export job
            job = ExportJob(
                job_id=job_id,
                config=config,
                start_date=start_date,
                end_date=end_date,
                created_at=datetime.utcnow(),
                total_records=total_records
            )
            
            self.active_jobs[job_id] = job
            
            logger.info(f"Created export job {job_id} for {total_records} records")
            
            # Start export in background
            asyncio.create_task(self._execute_export_job(job, meter_ids))
            
            return job_id
            
        except Exception as e:
            logger.error(f"Error creating export job: {str(e)}")
            raise
    
    async def _execute_export_job(self, job: ExportJob, meter_ids: Optional[List[str]] = None):
        """Execute a billing export job."""
        try:
            job.status = ExportStatus.IN_PROGRESS
            logger.info(f"Executing export job {job.job_id}")
            
            # Query data to export
            query = self.db.query(MeterConsumption).filter(
                and_(
                    MeterConsumption.timestamp >= job.start_date,
                    MeterConsumption.timestamp <= job.end_date
                )
            )
            
            if meter_ids:
                query = query.filter(MeterConsumption.meter_id.in_(meter_ids))
            
            if not job.config.include_estimated:
                query = query.filter(MeterConsumption.is_estimated == False)
            
            # Order by meter_id and timestamp for consistent export
            query = query.order_by(MeterConsumption.meter_id, MeterConsumption.timestamp)
            
            # Process data in batches
            batch_size = min(job.config.max_records_per_file, 5000)
            offset = 0
            file_counter = 1
            
            while offset < job.total_records:
                batch_data = query.offset(offset).limit(batch_size).all()
                
                if not batch_data:
                    break
                
                # Generate export file for this batch
                file_path = await self._generate_export_file(
                    job, batch_data, file_counter
                )
                
                if file_path:
                    job.file_paths.append(file_path)
                    job.exported_records += len(batch_data)
                else:
                    job.failed_records += len(batch_data)
                
                offset += batch_size
                file_counter += 1
                
                logger.debug(f"Processed batch {file_counter-1} for job {job.job_id}")
            
            # Deliver export files
            if job.file_paths:
                delivery_success = await self._deliver_export_files(job)
                
                if not delivery_success:
                    job.status = ExportStatus.PARTIAL
                    job.error_message = "File generation succeeded but delivery failed"
                else:
                    job.status = ExportStatus.COMPLETED
            else:
                job.status = ExportStatus.FAILED
                job.error_message = "No files generated"
            
            job.completed_at = datetime.utcnow()
            
            logger.info(
                f"Export job {job.job_id} completed: {job.success_rate:.1f}% success rate, "
                f"{len(job.file_paths)} files generated"
            )
            
        except Exception as e:
            job.status = ExportStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.utcnow()
            logger.error(f"Error executing export job {job.job_id}: {str(e)}")
    
    async def _generate_export_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        file_counter: int
    ) -> Optional[str]:
        """Generate export file in the specified format."""
        try:
            # Generate filename
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            filename = f"meter_readings_{job.job_id}_{file_counter:03d}_{timestamp}"
            
            if job.config.export_format == ExportFormat.CSV:
                filename += ".csv"
                file_path = await self._generate_csv_file(job, data, filename)
            elif job.config.export_format == ExportFormat.JSON:
                filename += ".json"
                file_path = await self._generate_json_file(job, data, filename)
            elif job.config.export_format == ExportFormat.XML:
                filename += ".xml"
                file_path = await self._generate_xml_file(job, data, filename)
            elif job.config.export_format == ExportFormat.FIXED_WIDTH:
                filename += ".txt"
                file_path = await self._generate_fixed_width_file(job, data, filename)
            elif job.config.export_format == ExportFormat.EDI:
                filename += ".edi"
                file_path = await self._generate_edi_file(job, data, filename)
            else:
                raise ValueError(f"Unsupported export format: {job.config.export_format}")
            
            return file_path
            
        except Exception as e:
            logger.error(f"Error generating export file: {str(e)}")
            return None
    
    async def _generate_csv_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        filename: str
    ) -> str:
        """Generate CSV export file."""
        file_path = f"/tmp/{filename}"
        
        with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = [
                'meter_id', 'timestamp', 'active_energy_import', 'active_energy_export',
                'reactive_energy_import', 'reactive_energy_export', 'active_power',
                'reactive_power', 'apparent_power', 'power_factor', 'frequency',
                'voltage_l1', 'voltage_l2', 'voltage_l3', 'current_l1', 'current_l2',
                'current_l3', 'data_quality_score', 'communication_quality', 'is_estimated'
            ]
            
            if job.config.include_validation_flags:
                fieldnames.extend(['validation_flags'])
            
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for record in data:
                row = {
                    'meter_id': record.meter_id,
                    'timestamp': record.timestamp.isoformat(),
                    'active_energy_import': record.active_energy_import,
                    'active_energy_export': record.active_energy_export,
                    'reactive_energy_import': record.reactive_energy_import,
                    'reactive_energy_export': record.reactive_energy_export,
                    'active_power': record.active_power,
                    'reactive_power': record.reactive_power,
                    'apparent_power': record.apparent_power,
                    'power_factor': record.power_factor,
                    'frequency': record.frequency,
                    'voltage_l1': record.voltage_l1,
                    'voltage_l2': record.voltage_l2,
                    'voltage_l3': record.voltage_l3,
                    'current_l1': record.current_l1,
                    'current_l2': record.current_l2,
                    'current_l3': record.current_l3,
                    'data_quality_score': record.data_quality_score,
                    'communication_quality': record.communication_quality,
                    'is_estimated': record.is_estimated
                }
                
                if job.config.include_validation_flags:
                    row['validation_flags'] = json.dumps(record.validation_flags) if record.validation_flags else ''
                
                writer.writerow(row)
        
        return file_path
    
    async def _generate_json_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        filename: str
    ) -> str:
        """Generate JSON export file."""
        file_path = f"/tmp/{filename}"
        
        export_data = {
            "export_info": {
                "job_id": job.job_id,
                "export_date": datetime.utcnow().isoformat(),
                "period_start": job.start_date.isoformat(),
                "period_end": job.end_date.isoformat(),
                "record_count": len(data)
            },
            "meter_readings": []
        }
        
        for record in data:
            reading = {
                "meter_id": record.meter_id,
                "timestamp": record.timestamp.isoformat(),
                "energy": {
                    "active_import": record.active_energy_import,
                    "active_export": record.active_energy_export,
                    "reactive_import": record.reactive_energy_import,
                    "reactive_export": record.reactive_energy_export
                },
                "power": {
                    "active": record.active_power,
                    "reactive": record.reactive_power,
                    "apparent": record.apparent_power,
                    "factor": record.power_factor
                },
                "electrical": {
                    "frequency": record.frequency,
                    "voltages": [record.voltage_l1, record.voltage_l2, record.voltage_l3],
                    "currents": [record.current_l1, record.current_l2, record.current_l3]
                },
                "quality": {
                    "data_quality_score": record.data_quality_score,
                    "communication_quality": record.communication_quality,
                    "is_estimated": record.is_estimated
                }
            }
            
            if job.config.include_validation_flags and record.validation_flags:
                reading["validation_flags"] = record.validation_flags
            
            export_data["meter_readings"].append(reading)
        
        with open(file_path, 'w', encoding='utf-8') as jsonfile:
            json.dump(export_data, jsonfile, indent=2, ensure_ascii=False)
        
        return file_path
    
    async def _generate_xml_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        filename: str
    ) -> str:
        """Generate XML export file."""
        file_path = f"/tmp/{filename}"
        
        root = ET.Element("MeterReadings")
        
        # Export info
        export_info = ET.SubElement(root, "ExportInfo")
        ET.SubElement(export_info, "JobId").text = job.job_id
        ET.SubElement(export_info, "ExportDate").text = datetime.utcnow().isoformat()
        ET.SubElement(export_info, "PeriodStart").text = job.start_date.isoformat()
        ET.SubElement(export_info, "PeriodEnd").text = job.end_date.isoformat()
        ET.SubElement(export_info, "RecordCount").text = str(len(data))
        
        # Readings
        readings_elem = ET.SubElement(root, "Readings")
        
        for record in data:
            reading_elem = ET.SubElement(readings_elem, "Reading")
            ET.SubElement(reading_elem, "MeterId").text = record.meter_id
            ET.SubElement(reading_elem, "Timestamp").text = record.timestamp.isoformat()
            
            # Energy values
            energy_elem = ET.SubElement(reading_elem, "Energy")
            ET.SubElement(energy_elem, "ActiveImport").text = str(record.active_energy_import)
            ET.SubElement(energy_elem, "ActiveExport").text = str(record.active_energy_export)
            ET.SubElement(energy_elem, "ReactiveImport").text = str(record.reactive_energy_import)
            ET.SubElement(energy_elem, "ReactiveExport").text = str(record.reactive_energy_export)
            
            # Power values
            power_elem = ET.SubElement(reading_elem, "Power")
            if record.active_power is not None:
                ET.SubElement(power_elem, "Active").text = str(record.active_power)
            if record.reactive_power is not None:
                ET.SubElement(power_elem, "Reactive").text = str(record.reactive_power)
            if record.apparent_power is not None:
                ET.SubElement(power_elem, "Apparent").text = str(record.apparent_power)
            if record.power_factor is not None:
                ET.SubElement(power_elem, "Factor").text = str(record.power_factor)
            
            # Quality info
            quality_elem = ET.SubElement(reading_elem, "Quality")
            ET.SubElement(quality_elem, "DataQualityScore").text = str(record.data_quality_score)
            ET.SubElement(quality_elem, "CommunicationQuality").text = str(record.communication_quality)
            ET.SubElement(quality_elem, "IsEstimated").text = str(record.is_estimated).lower()
        
        # Write XML file
        tree = ET.ElementTree(root)
        tree.write(file_path, encoding='utf-8', xml_declaration=True)
        
        return file_path
    
    async def _generate_fixed_width_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        filename: str
    ) -> str:
        """Generate fixed-width format export file."""
        file_path = f"/tmp/{filename}"
        
        with open(file_path, 'w', encoding='utf-8') as txtfile:
            # Write header
            header = (
                f"{'METER_ID':<20}"
                f"{'TIMESTAMP':<20}"
                f"{'ACTIVE_IMPORT':<15}"
                f"{'ACTIVE_EXPORT':<15}"
                f"{'VOLTAGE_L1':<10}"
                f"{'CURRENT_L1':<10}"
                f"{'POWER_FACTOR':<12}"
                f"{'QUALITY':<8}"
                f"{'EST':<3}\n"
            )
            txtfile.write(header)
            
            # Write data records
            for record in data:
                line = (
                    f"{record.meter_id:<20}"
                    f"{record.timestamp.strftime('%Y%m%d%H%M%S'):<20}"
                    f"{record.active_energy_import:<15.3f}"
                    f"{record.active_energy_export:<15.3f}"
                    f"{record.voltage_l1 or 0:<10.1f}"
                    f"{record.current_l1 or 0:<10.2f}"
                    f"{record.power_factor or 0:<12.3f}"
                    f"{record.data_quality_score:<8.3f}"
                    f"{'Y' if record.is_estimated else 'N':<3}\n"
                )
                txtfile.write(line)
        
        return file_path
    
    async def _generate_edi_file(
        self,
        job: ExportJob,
        data: List[MeterConsumption],
        filename: str
    ) -> str:
        """Generate EDI format export file."""
        file_path = f"/tmp/{filename}"
        
        with open(file_path, 'w', encoding='utf-8') as edifile:
            # EDI header
            edifile.write(f"UNB+UNOC:3+SATAC+EDG+{datetime.utcnow().strftime('%y%m%d:%H%M')}+{job.job_id}'\n")
            edifile.write(f"UNH+1+UTILMD:D:11B:UN:2.3e'\n")
            
            # Message header
            edifile.write(f"BGM+E01+{job.job_id}+9'\n")
            edifile.write(f"DTM+137:{job.start_date.strftime('%Y%m%d')}:{job.end_date.strftime('%Y%m%d')}:718'\n")
            
            # Process each meter's data
            current_meter = None
            sequence = 1
            
            for record in data:
                if current_meter != record.meter_id:
                    if current_meter is not None:
                        edifile.write("UNT+1+1'\n")  # End previous meter
                    
                    current_meter = record.meter_id
                    edifile.write(f"NAD+MS+{record.meter_id}'\n")
                    sequence = 1
                
                # Consumption data
                edifile.write(
                    f"CCI+E01+KWH:KWH'\n"
                    f"SEQ+{sequence}'\n"
                    f"QTY+220:{record.active_energy_import}:KWH'\n"
                    f"DTM+163:{record.timestamp.strftime('%Y%m%d%H%M')}:203'\n"
                )
                
                sequence += 1
            
            # EDI trailer
            edifile.write("UNT+1+1'\n")
            edifile.write("UNZ+1+1'\n")
        
        return file_path
    
    async def _deliver_export_files(self, job: ExportJob) -> bool:
        """Deliver export files using the configured method."""
        try:
            if job.config.delivery_method == DeliveryMethod.FTP:
                return await self._deliver_via_ftp(job)
            elif job.config.delivery_method == DeliveryMethod.EMAIL:
                return await self._deliver_via_email(job)
            elif job.config.delivery_method == DeliveryMethod.API:
                return await self._deliver_via_api(job)
            elif job.config.delivery_method == DeliveryMethod.FILE_SHARE:
                return await self._deliver_via_file_share(job)
            else:
                logger.warning(f"Unsupported delivery method: {job.config.delivery_method}")
                return False
                
        except Exception as e:
            logger.error(f"Error delivering export files: {str(e)}")
            return False
    
    async def _deliver_via_ftp(self, job: ExportJob) -> bool:
        """Deliver files via FTP."""
        try:
            if not all([job.config.ftp_host, job.config.ftp_username, job.config.ftp_password]):
                raise ValueError("FTP configuration incomplete")
            
            with ftplib.FTP(job.config.ftp_host) as ftp:
                ftp.login(job.config.ftp_username, job.config.ftp_password)
                
                for file_path in job.file_paths:
                    filename = os.path.basename(file_path)
                    
                    with open(file_path, 'rb') as file:
                        ftp.storbinary(f'STOR {filename}', file)
                    
                    logger.info(f"Uploaded {filename} via FTP")
            
            return True
            
        except Exception as e:
            logger.error(f"FTP delivery failed: {str(e)}")
            return False
    
    async def _deliver_via_email(self, job: ExportJob) -> bool:
        """Deliver files via email."""
        try:
            if not job.config.email_recipients:
                raise ValueError("No email recipients configured")
            
            # Create email message
            msg = MIMEMultipart()
            msg['From'] = os.getenv('SMTP_FROM', 'satac@edg.gn')
            msg['To'] = ', '.join(job.config.email_recipients)
            msg['Subject'] = f'SATAC-IA Meter Reading Export - {job.job_id}'
            
            # Email body
            body = f"""
            Meter Reading Export Completed
            
            Job ID: {job.job_id}
            Export Period: {job.start_date.strftime('%Y-%m-%d')} to {job.end_date.strftime('%Y-%m-%d')}
            Total Records: {job.total_records}
            Files Generated: {len(job.file_paths)}
            Success Rate: {job.success_rate:.1f}%
            
            Please find the exported files attached.
            
            Best regards,
            SATAC-IA System
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Attach files
            for file_path in job.file_paths:
                with open(file_path, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())
                
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(file_path)}'
                )
                msg.attach(part)
            
            # Send email
            smtp_server = os.getenv('SMTP_SERVER', 'localhost')
            smtp_port = int(os.getenv('SMTP_PORT', '587'))
            smtp_user = os.getenv('SMTP_USER', '')
            smtp_pass = os.getenv('SMTP_PASS', '')
            
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                if smtp_user and smtp_pass:
                    server.starttls()
                    server.login(smtp_user, smtp_pass)
                
                server.send_message(msg)
            
            logger.info(f"Sent export files via email to {len(job.config.email_recipients)} recipients")
            return True
            
        except Exception as e:
            logger.error(f"Email delivery failed: {str(e)}")
            return False
    
    async def _deliver_via_api(self, job: ExportJob) -> bool:
        """Deliver files via API."""
        try:
            if not job.config.endpoint_url:
                raise ValueError("API endpoint URL not configured")
            
            async with aiohttp.ClientSession() as session:
                for file_path in job.file_paths:
                    with open(file_path, 'rb') as file:
                        data = aiohttp.FormData()
                        data.add_field('file', file, filename=os.path.basename(file_path))
                        data.add_field('job_id', job.job_id)
                        data.add_field('export_date', datetime.utcnow().isoformat())
                        
                        async with session.post(job.config.endpoint_url, data=data) as response:
                            if response.status == 200:
                                logger.info(f"Successfully uploaded {os.path.basename(file_path)} via API")
                            else:
                                logger.error(f"API upload failed for {os.path.basename(file_path)}: {response.status}")
                                return False
            
            return True
            
        except Exception as e:
            logger.error(f"API delivery failed: {str(e)}")
            return False
    
    async def _deliver_via_file_share(self, job: ExportJob) -> bool:
        """Deliver files to shared file system."""
        try:
            if not job.config.file_path:
                raise ValueError("File share path not configured")
            
            # Ensure destination directory exists
            os.makedirs(job.config.file_path, exist_ok=True)
            
            for file_path in job.file_paths:
                filename = os.path.basename(file_path)
                destination = os.path.join(job.config.file_path, filename)
                
                # Copy file to destination
                import shutil
                shutil.copy2(file_path, destination)
                
                logger.info(f"Copied {filename} to file share")
            
            return True
            
        except Exception as e:
            logger.error(f"File share delivery failed: {str(e)}")
            return False
    
    async def _export_scheduler_loop(self):
        """Background loop for scheduled exports."""
        while True:
            try:
                await asyncio.sleep(3600)  # Check every hour
                
                # Check for scheduled exports
                # This would typically check a schedule table or cron-like configuration
                current_time = datetime.utcnow()
                
                # Example: Daily export at 2 AM
                if current_time.hour == 2 and current_time.minute < 5:
                    yesterday = current_time - timedelta(days=1)
                    start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
                    end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
                    
                    logger.info("Starting scheduled daily export")
                    await self.create_export_job("default", start_date, end_date)
                
            except Exception as e:
                logger.error(f"Error in export scheduler loop: {str(e)}")
    
    def get_export_job_status(self, job_id: str) -> Dict[str, Any]:
        """
        Get status of an export job.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job status information
        """
        try:
            if job_id not in self.active_jobs:
                return {"error": f"Job {job_id} not found"}
            
            job = self.active_jobs[job_id]
            
            return {
                "job_id": job_id,
                "status": job.status,
                "created_at": job.created_at.isoformat(),
                "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                "total_records": job.total_records,
                "exported_records": job.exported_records,
                "failed_records": job.failed_records,
                "success_rate": job.success_rate,
                "duration": job.duration,
                "files_generated": len(job.file_paths),
                "error_message": job.error_message,
                "config": job.config.to_dict()
            }
            
        except Exception as e:
            logger.error(f"Error getting job status: {str(e)}")
            return {"error": str(e)}
    
    def get_export_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get export statistics for the specified period.
        
        Args:
            start_date: Start date for statistics (optional)
            end_date: End date for statistics (optional)
            
        Returns:
            Export statistics
        """
        try:
            # Filter jobs by date range
            filtered_jobs = []
            for job in self.active_jobs.values():
                if start_date and job.created_at < start_date:
                    continue
                if end_date and job.created_at > end_date:
                    continue
                filtered_jobs.append(job)
            
            if not filtered_jobs:
                return {"message": "No export jobs found for the specified period"}
            
            # Calculate statistics
            total_jobs = len(filtered_jobs)
            completed_jobs = len([j for j in filtered_jobs if j.status == ExportStatus.COMPLETED])
            failed_jobs = len([j for j in filtered_jobs if j.status == ExportStatus.FAILED])
            
            total_records = sum(j.total_records for j in filtered_jobs)
            exported_records = sum(j.exported_records for j in filtered_jobs)
            
            return {
                "period": {
                    "start_date": start_date.isoformat() if start_date else None,
                    "end_date": end_date.isoformat() if end_date else None
                },
                "job_statistics": {
                    "total_jobs": total_jobs,
                    "completed_jobs": completed_jobs,
                    "failed_jobs": failed_jobs,
                    "success_rate": (completed_jobs / total_jobs * 100) if total_jobs > 0 else 0
                },
                "record_statistics": {
                    "total_records": total_records,
                    "exported_records": exported_records,
                    "export_rate": (exported_records / total_records * 100) if total_records > 0 else 0
                },
                "recent_jobs": [
                    {
                        "job_id": job.job_id,
                        "status": job.status,
                        "success_rate": job.success_rate,
                        "duration": job.duration
                    }
                    for job in sorted(filtered_jobs, key=lambda x: x.created_at, reverse=True)[:10]
                ]
            }
            
        except Exception as e:
            logger.error(f"Error generating export statistics: {str(e)}")
            return {"error": str(e)}