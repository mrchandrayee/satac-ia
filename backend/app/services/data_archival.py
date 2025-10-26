"""
Historical data archiving system.
Implements data lifecycle management and cold storage strategies.
"""

import asyncio
import os
import gzip
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import func, text, and_

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db
from app.db.mongo import get_database
from app.models.meter import MeterConsumption, MeterStatus

logger = get_logger("edg.services.data_archival")


class DataArchivalService:
    """
    Manages historical data archiving and lifecycle policies.
    Implements tiered storage and data retention strategies.
    """
    
    def __init__(self):
        self.retention_policies = {
            'raw_data': timedelta(days=90),        # Keep raw data for 90 days
            'hourly_data': timedelta(days=365),    # Keep hourly aggregates for 1 year
            'daily_data': timedelta(days=2555),    # Keep daily aggregates for 7 years
            'monthly_data': timedelta(days=3650),  # Keep monthly aggregates for 10 years
            'archive_data': timedelta(days=10950)  # Archive data for 30 years
        }
        
        self.archive_path = getattr(settings, 'archive_path', '/app/archives')
        self.compression_enabled = True
        
        # Ensure archive directory exists
        os.makedirs(self.archive_path, exist_ok=True)
    
    async def run_archival_process(self):
        """Run the complete data archival process."""
        try:
            logger.info("Starting data archival process")
            
            # Run archival tasks
            await asyncio.gather(
                self._archive_old_raw_data(),
                self._archive_old_status_data(),
                self._cleanup_expired_archives(),
                self._generate_archival_reports(),
                self._verify_archive_integrity()
            )
            
            logger.info("Data archival process completed")
            
        except Exception as e:
            logger.error(f"Error in data archival process: {str(e)}")
            raise
    
    async def _archive_old_raw_data(self):
        """Archive old raw consumption data."""
        try:
            db = next(get_db())
            archive_cutoff = datetime.utcnow() - self.retention_policies['raw_data']
            
            # Get data to archive
            archive_query = text("""
                SELECT 
                    meter_id,
                    timestamp,
                    active_energy_import,
                    active_energy_export,
                    reactive_energy_import,
                    reactive_energy_export,
                    active_power,
                    reactive_power,
                    apparent_power,
                    power_factor,
                    frequency,
                    voltage_l1,
                    voltage_l2,
                    voltage_l3,
                    current_l1,
                    current_l2,
                    current_l3,
                    data_quality_score,
                    is_estimated,
                    validation_flags
                FROM meter_consumption
                WHERE timestamp < :archive_cutoff
                ORDER BY meter_id, timestamp
            """)
            
            result = db.execute(archive_query, {'archive_cutoff': archive_cutoff})
            
            # Group data by meter and month for efficient archiving
            archive_data = {}
            record_count = 0
            
            for row in result:
                meter_id = row.meter_id
                month_key = row.timestamp.strftime('%Y-%m')
                
                if meter_id not in archive_data:
                    archive_data[meter_id] = {}
                
                if month_key not in archive_data[meter_id]:
                    archive_data[meter_id][month_key] = []
                
                archive_data[meter_id][month_key].append({
                    'timestamp': row.timestamp.isoformat(),
                    'active_energy_import': row.active_energy_import,
                    'active_energy_export': row.active_energy_export,
                    'reactive_energy_import': row.reactive_energy_import,
                    'reactive_energy_export': row.reactive_energy_export,
                    'active_power': row.active_power,
                    'reactive_power': row.reactive_power,
                    'apparent_power': row.apparent_power,
                    'power_factor': row.power_factor,
                    'frequency': row.frequency,
                    'voltage_l1': row.voltage_l1,
                    'voltage_l2': row.voltage_l2,
                    'voltage_l3': row.voltage_l3,
                    'current_l1': row.current_l1,
                    'current_l2': row.current_l2,
                    'current_l3': row.current_l3,
                    'data_quality_score': row.data_quality_score,
                    'is_estimated': row.is_estimated,
                    'validation_flags': row.validation_flags
                })
                record_count += 1
            
            # Archive data to files
            archived_count = 0
            for meter_id, months_data in archive_data.items():
                for month_key, records in months_data.items():
                    archive_file = await self._create_archive_file(
                        'consumption', meter_id, month_key, records
                    )
                    if archive_file:
                        archived_count += len(records)
            
            # Delete archived data from database
            if archived_count > 0:
                delete_query = text("""
                    DELETE FROM meter_consumption 
                    WHERE timestamp < :archive_cutoff
                """)
                db.execute(delete_query, {'archive_cutoff': archive_cutoff})
                db.commit()
            
            db.close()
            logger.info(f"Archived {archived_count} consumption records")
            
        except Exception as e:
            logger.error(f"Error archiving raw data: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _archive_old_status_data(self):
        """Archive old meter status data."""
        try:
            db = next(get_db())
            archive_cutoff = datetime.utcnow() - self.retention_policies['raw_data']
            
            # Get status data to archive
            status_query = text("""
                SELECT 
                    meter_id,
                    timestamp,
                    tamper_detected,
                    tamper_type,
                    tamper_details,
                    signal_strength,
                    communication_errors,
                    last_successful_communication,
                    battery_level,
                    internal_temperature,
                    memory_usage,
                    diagnostic_flags,
                    error_codes
                FROM meter_status
                WHERE timestamp < :archive_cutoff
                ORDER BY meter_id, timestamp
            """)
            
            result = db.execute(status_query, {'archive_cutoff': archive_cutoff})
            
            # Group status data by meter and month
            status_archive_data = {}
            status_record_count = 0
            
            for row in result:
                meter_id = row.meter_id
                month_key = row.timestamp.strftime('%Y-%m')
                
                if meter_id not in status_archive_data:
                    status_archive_data[meter_id] = {}
                
                if month_key not in status_archive_data[meter_id]:
                    status_archive_data[meter_id][month_key] = []
                
                status_archive_data[meter_id][month_key].append({
                    'timestamp': row.timestamp.isoformat(),
                    'tamper_detected': row.tamper_detected,
                    'tamper_type': row.tamper_type,
                    'tamper_details': row.tamper_details,
                    'signal_strength': row.signal_strength,
                    'communication_errors': row.communication_errors,
                    'last_successful_communication': row.last_successful_communication.isoformat() if row.last_successful_communication else None,
                    'battery_level': row.battery_level,
                    'internal_temperature': row.internal_temperature,
                    'memory_usage': row.memory_usage,
                    'diagnostic_flags': row.diagnostic_flags,
                    'error_codes': row.error_codes
                })
                status_record_count += 1
            
            # Archive status data to files
            status_archived_count = 0
            for meter_id, months_data in status_archive_data.items():
                for month_key, records in months_data.items():
                    archive_file = await self._create_archive_file(
                        'status', meter_id, month_key, records
                    )
                    if archive_file:
                        status_archived_count += len(records)
            
            # Delete archived status data from database
            if status_archived_count > 0:
                delete_status_query = text("""
                    DELETE FROM meter_status 
                    WHERE timestamp < :archive_cutoff
                """)
                db.execute(delete_status_query, {'archive_cutoff': archive_cutoff})
                db.commit()
            
            db.close()
            logger.info(f"Archived {status_archived_count} status records")
            
        except Exception as e:
            logger.error(f"Error archiving status data: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _create_archive_file(
        self, 
        data_type: str, 
        meter_id: str, 
        month_key: str, 
        records: List[Dict[str, Any]]
    ) -> Optional[str]:
        """Create compressed archive file for data."""
        try:
            # Create directory structure
            archive_dir = os.path.join(self.archive_path, data_type, meter_id)
            os.makedirs(archive_dir, exist_ok=True)
            
            # Create filename
            filename = f"{data_type}_{meter_id}_{month_key}.json"
            if self.compression_enabled:
                filename += ".gz"
            
            filepath = os.path.join(archive_dir, filename)
            
            # Prepare archive metadata
            archive_metadata = {
                'data_type': data_type,
                'meter_id': meter_id,
                'month': month_key,
                'record_count': len(records),
                'archive_timestamp': datetime.utcnow().isoformat(),
                'compression': 'gzip' if self.compression_enabled else 'none',
                'records': records
            }
            
            # Write archive file
            if self.compression_enabled:
                with gzip.open(filepath, 'wt', encoding='utf-8') as f:
                    json.dump(archive_metadata, f, indent=2)
            else:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(archive_metadata, f, indent=2)
            
            # Store archive metadata in MongoDB
            await self._store_archive_metadata(archive_metadata, filepath)
            
            logger.debug(f"Created archive file: {filepath} with {len(records)} records")
            return filepath
            
        except Exception as e:
            logger.error(f"Error creating archive file: {str(e)}")
            return None
    
    async def _store_archive_metadata(self, metadata: Dict[str, Any], filepath: str):
        """Store archive metadata in MongoDB."""
        try:
            mongo_db = get_database()
            collection = mongo_db['archive_metadata']
            
            # Remove records from metadata for storage (too large)
            storage_metadata = metadata.copy()
            storage_metadata.pop('records', None)
            storage_metadata['filepath'] = filepath
            storage_metadata['file_size'] = os.path.getsize(filepath)
            
            # Store metadata
            collection.insert_one(storage_metadata)
            
        except Exception as e:
            logger.error(f"Error storing archive metadata: {str(e)}")
    
    async def _cleanup_expired_archives(self):
        """Clean up expired archive files."""
        try:
            mongo_db = get_database()
            collection = mongo_db['archive_metadata']
            
            # Find expired archives
            expiry_date = datetime.utcnow() - self.retention_policies['archive_data']
            expired_archives = collection.find({
                'archive_timestamp': {'$lt': expiry_date.isoformat()}
            })
            
            deleted_count = 0
            for archive in expired_archives:
                filepath = archive.get('filepath')
                if filepath and os.path.exists(filepath):
                    try:
                        os.remove(filepath)
                        collection.delete_one({'_id': archive['_id']})
                        deleted_count += 1
                    except Exception as e:
                        logger.error(f"Error deleting archive file {filepath}: {str(e)}")
            
            logger.info(f"Cleaned up {deleted_count} expired archive files")
            
        except Exception as e:
            logger.error(f"Error cleaning up expired archives: {str(e)}")
    
    async def _generate_archival_reports(self):
        """Generate archival status reports."""
        try:
            mongo_db = get_database()
            collection = mongo_db['archive_metadata']
            
            # Generate summary statistics
            pipeline = [
                {
                    '$group': {
                        '_id': {
                            'data_type': '$data_type',
                            'month': {'$substr': ['$archive_timestamp', 0, 7]}
                        },
                        'total_records': {'$sum': '$record_count'},
                        'total_files': {'$sum': 1},
                        'total_size': {'$sum': '$file_size'}
                    }
                },
                {
                    '$sort': {'_id.month': -1}
                }
            ]
            
            archive_summary = list(collection.aggregate(pipeline))
            
            # Store report in MongoDB
            reports_collection = mongo_db['archival_reports']
            report = {
                'report_timestamp': datetime.utcnow().isoformat(),
                'summary': archive_summary,
                'total_archives': collection.count_documents({}),
                'retention_policies': {
                    key: value.days for key, value in self.retention_policies.items()
                }
            }
            
            reports_collection.insert_one(report)
            
            logger.info(f"Generated archival report with {len(archive_summary)} summary entries")
            
        except Exception as e:
            logger.error(f"Error generating archival reports: {str(e)}")
    
    async def _verify_archive_integrity(self):
        """Verify integrity of archive files."""
        try:
            mongo_db = get_database()
            collection = mongo_db['archive_metadata']
            
            # Check recent archives
            recent_cutoff = datetime.utcnow() - timedelta(days=7)
            recent_archives = collection.find({
                'archive_timestamp': {'$gte': recent_cutoff.isoformat()}
            })
            
            verified_count = 0
            error_count = 0
            
            for archive in recent_archives:
                filepath = archive.get('filepath')
                if not filepath or not os.path.exists(filepath):
                    logger.warning(f"Archive file missing: {filepath}")
                    error_count += 1
                    continue
                
                try:
                    # Verify file can be read
                    if filepath.endswith('.gz'):
                        with gzip.open(filepath, 'rt', encoding='utf-8') as f:
                            data = json.load(f)
                    else:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                    
                    # Verify record count matches metadata
                    if len(data.get('records', [])) != archive.get('record_count', 0):
                        logger.warning(f"Record count mismatch in archive: {filepath}")
                        error_count += 1
                    else:
                        verified_count += 1
                        
                except Exception as e:
                    logger.error(f"Error verifying archive {filepath}: {str(e)}")
                    error_count += 1
            
            logger.info(f"Archive integrity check: {verified_count} verified, {error_count} errors")
            
        except Exception as e:
            logger.error(f"Error verifying archive integrity: {str(e)}")
    
    async def retrieve_archived_data(
        self, 
        meter_id: str, 
        start_date: datetime, 
        end_date: datetime,
        data_type: str = 'consumption'
    ) -> List[Dict[str, Any]]:
        """Retrieve data from archives."""
        try:
            mongo_db = get_database()
            collection = mongo_db['archive_metadata']
            
            # Find relevant archive files
            start_month = start_date.strftime('%Y-%m')
            end_month = end_date.strftime('%Y-%m')
            
            archives = collection.find({
                'meter_id': meter_id,
                'data_type': data_type,
                'month': {'$gte': start_month, '$lte': end_month}
            })
            
            retrieved_data = []
            
            for archive in archives:
                filepath = archive.get('filepath')
                if not filepath or not os.path.exists(filepath):
                    continue
                
                try:
                    # Read archive file
                    if filepath.endswith('.gz'):
                        with gzip.open(filepath, 'rt', encoding='utf-8') as f:
                            archive_data = json.load(f)
                    else:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            archive_data = json.load(f)
                    
                    # Filter records by date range
                    for record in archive_data.get('records', []):
                        record_timestamp = datetime.fromisoformat(record['timestamp'])
                        if start_date <= record_timestamp <= end_date:
                            retrieved_data.append(record)
                            
                except Exception as e:
                    logger.error(f"Error reading archive file {filepath}: {str(e)}")
            
            # Sort by timestamp
            retrieved_data.sort(key=lambda x: x['timestamp'])
            
            logger.info(f"Retrieved {len(retrieved_data)} records from archives for meter {meter_id}")
            return retrieved_data
            
        except Exception as e:
            logger.error(f"Error retrieving archived data: {str(e)}")
            return []
    
    async def get_archival_statistics(self) -> Dict[str, Any]:
        """Get archival system statistics."""
        try:
            mongo_db = get_database()
            metadata_collection = mongo_db['archive_metadata']
            
            # Get basic statistics
            total_archives = metadata_collection.count_documents({})
            
            # Get size statistics
            size_pipeline = [
                {
                    '$group': {
                        '_id': None,
                        'total_size': {'$sum': '$file_size'},
                        'total_records': {'$sum': '$record_count'}
                    }
                }
            ]
            
            size_stats = list(metadata_collection.aggregate(size_pipeline))
            total_size = size_stats[0]['total_size'] if size_stats else 0
            total_records = size_stats[0]['total_records'] if size_stats else 0
            
            # Get data type breakdown
            type_pipeline = [
                {
                    '$group': {
                        '_id': '$data_type',
                        'count': {'$sum': 1},
                        'records': {'$sum': '$record_count'},
                        'size': {'$sum': '$file_size'}
                    }
                }
            ]
            
            type_breakdown = list(metadata_collection.aggregate(type_pipeline))
            
            return {
                'total_archives': total_archives,
                'total_size_bytes': total_size,
                'total_records': total_records,
                'data_type_breakdown': type_breakdown,
                'retention_policies': {
                    key: value.days for key, value in self.retention_policies.items()
                },
                'archive_path': self.archive_path,
                'compression_enabled': self.compression_enabled
            }
            
        except Exception as e:
            logger.error(f"Error getting archival statistics: {str(e)}")
            return {}


# Global archival service instance
_data_archival_service = DataArchivalService()


async def run_data_archival():
    """Run data archival process."""
    await _data_archival_service.run_archival_process()


async def retrieve_archived_meter_data(
    meter_id: str, 
    start_date: datetime, 
    end_date: datetime,
    data_type: str = 'consumption'
) -> List[Dict[str, Any]]:
    """Retrieve archived meter data."""
    return await _data_archival_service.retrieve_archived_data(
        meter_id, start_date, end_date, data_type
    )


async def get_archival_stats() -> Dict[str, Any]:
    """Get archival system statistics."""
    return await _data_archival_service.get_archival_statistics()