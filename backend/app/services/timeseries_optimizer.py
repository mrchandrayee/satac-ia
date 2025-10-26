"""
Time-series data storage optimization service.
Implements data compression, partitioning, and archival strategies.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, text, and_
import pandas as pd
import numpy as np

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db
from app.models.meter import MeterConsumption, MeterStatus

logger = get_logger("edg.services.timeseries_optimizer")


class TimeSeriesOptimizer:
    """
    Optimizes time-series data storage and retrieval.
    Implements compression, aggregation, and archival strategies.
    """
    
    def __init__(self):
        self.compression_rules = {
            'hourly_aggregation': timedelta(days=7),    # Aggregate to hourly after 7 days
            'daily_aggregation': timedelta(days=90),    # Aggregate to daily after 90 days
            'monthly_aggregation': timedelta(days=365), # Aggregate to monthly after 1 year
            'archival_threshold': timedelta(days=2555)  # Archive after 7 years
        }
        
        self.aggregation_functions = {
            'energy': 'max',      # Energy readings should use max (cumulative)
            'power': 'avg',       # Power readings should use average
            'voltage': 'avg',     # Voltage readings should use average
            'current': 'avg',     # Current readings should use average
            'frequency': 'avg',   # Frequency readings should use average
            'power_factor': 'avg' # Power factor should use average
        }
    
    async def optimize_storage(self):
        """Run the complete storage optimization process."""
        try:
            logger.info("Starting time-series storage optimization")
            
            # Run optimization tasks
            await asyncio.gather(
                self._create_hourly_aggregations(),
                self._create_daily_aggregations(),
                self._create_monthly_aggregations(),
                self._archive_old_data(),
                self._optimize_indexes(),
                self._cleanup_redundant_data()
            )
            
            logger.info("Time-series storage optimization completed")
            
        except Exception as e:
            logger.error(f"Error in storage optimization: {str(e)}")
            raise
    
    async def _create_hourly_aggregations(self):
        """Create hourly aggregated data for data older than 7 days."""
        try:
            db = next(get_db())
            cutoff_date = datetime.utcnow() - self.compression_rules['hourly_aggregation']
            
            # Check if hourly aggregation table exists, create if not
            await self._ensure_aggregation_tables_exist(db)
            
            # Get data that needs hourly aggregation
            query = text("""
                INSERT INTO meter_consumption_hourly (
                    meter_id, hour_timestamp, 
                    active_energy_import_max, active_energy_export_max,
                    reactive_energy_import_max, reactive_energy_export_max,
                    active_power_avg, reactive_power_avg, apparent_power_avg,
                    power_factor_avg, frequency_avg,
                    voltage_l1_avg, voltage_l2_avg, voltage_l3_avg,
                    current_l1_avg, current_l2_avg, current_l3_avg,
                    data_quality_avg, record_count
                )
                SELECT 
                    meter_id,
                    date_trunc('hour', timestamp) as hour_timestamp,
                    MAX(active_energy_import) as active_energy_import_max,
                    MAX(active_energy_export) as active_energy_export_max,
                    MAX(reactive_energy_import) as reactive_energy_import_max,
                    MAX(reactive_energy_export) as reactive_energy_export_max,
                    AVG(active_power) as active_power_avg,
                    AVG(reactive_power) as reactive_power_avg,
                    AVG(apparent_power) as apparent_power_avg,
                    AVG(power_factor) as power_factor_avg,
                    AVG(frequency) as frequency_avg,
                    AVG(voltage_l1) as voltage_l1_avg,
                    AVG(voltage_l2) as voltage_l2_avg,
                    AVG(voltage_l3) as voltage_l3_avg,
                    AVG(current_l1) as current_l1_avg,
                    AVG(current_l2) as current_l2_avg,
                    AVG(current_l3) as current_l3_avg,
                    AVG(data_quality_score) as data_quality_avg,
                    COUNT(*) as record_count
                FROM meter_consumption 
                WHERE timestamp < :cutoff_date
                AND NOT EXISTS (
                    SELECT 1 FROM meter_consumption_hourly h 
                    WHERE h.meter_id = meter_consumption.meter_id 
                    AND h.hour_timestamp = date_trunc('hour', meter_consumption.timestamp)
                )
                GROUP BY meter_id, date_trunc('hour', timestamp)
                ON CONFLICT (meter_id, hour_timestamp) DO NOTHING
            """)
            
            result = db.execute(query, {'cutoff_date': cutoff_date})
            db.commit()
            
            logger.info(f"Created hourly aggregations for {result.rowcount} records")
            db.close()
            
        except Exception as e:
            logger.error(f"Error creating hourly aggregations: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _create_daily_aggregations(self):
        """Create daily aggregated data for data older than 90 days."""
        try:
            db = next(get_db())
            cutoff_date = datetime.utcnow() - self.compression_rules['daily_aggregation']
            
            query = text("""
                INSERT INTO meter_consumption_daily (
                    meter_id, date_timestamp,
                    active_energy_import_max, active_energy_export_max,
                    reactive_energy_import_max, reactive_energy_export_max,
                    active_power_avg, active_power_max, active_power_min,
                    reactive_power_avg, apparent_power_avg,
                    power_factor_avg, frequency_avg,
                    voltage_l1_avg, voltage_l1_max, voltage_l1_min,
                    voltage_l2_avg, voltage_l3_avg,
                    current_l1_avg, current_l1_max,
                    current_l2_avg, current_l3_avg,
                    data_quality_avg, record_count
                )
                SELECT 
                    meter_id,
                    date_trunc('day', hour_timestamp) as date_timestamp,
                    MAX(active_energy_import_max) as active_energy_import_max,
                    MAX(active_energy_export_max) as active_energy_export_max,
                    MAX(reactive_energy_import_max) as reactive_energy_import_max,
                    MAX(reactive_energy_export_max) as reactive_energy_export_max,
                    AVG(active_power_avg) as active_power_avg,
                    MAX(active_power_avg) as active_power_max,
                    MIN(active_power_avg) as active_power_min,
                    AVG(reactive_power_avg) as reactive_power_avg,
                    AVG(apparent_power_avg) as apparent_power_avg,
                    AVG(power_factor_avg) as power_factor_avg,
                    AVG(frequency_avg) as frequency_avg,
                    AVG(voltage_l1_avg) as voltage_l1_avg,
                    MAX(voltage_l1_avg) as voltage_l1_max,
                    MIN(voltage_l1_avg) as voltage_l1_min,
                    AVG(voltage_l2_avg) as voltage_l2_avg,
                    AVG(voltage_l3_avg) as voltage_l3_avg,
                    AVG(current_l1_avg) as current_l1_avg,
                    MAX(current_l1_avg) as current_l1_max,
                    AVG(current_l2_avg) as current_l2_avg,
                    AVG(current_l3_avg) as current_l3_avg,
                    AVG(data_quality_avg) as data_quality_avg,
                    SUM(record_count) as record_count
                FROM meter_consumption_hourly 
                WHERE hour_timestamp < :cutoff_date
                AND NOT EXISTS (
                    SELECT 1 FROM meter_consumption_daily d 
                    WHERE d.meter_id = meter_consumption_hourly.meter_id 
                    AND d.date_timestamp = date_trunc('day', meter_consumption_hourly.hour_timestamp)
                )
                GROUP BY meter_id, date_trunc('day', hour_timestamp)
                ON CONFLICT (meter_id, date_timestamp) DO NOTHING
            """)
            
            result = db.execute(query, {'cutoff_date': cutoff_date})
            db.commit()
            
            logger.info(f"Created daily aggregations for {result.rowcount} records")
            db.close()
            
        except Exception as e:
            logger.error(f"Error creating daily aggregations: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _create_monthly_aggregations(self):
        """Create monthly aggregated data for data older than 1 year."""
        try:
            db = next(get_db())
            cutoff_date = datetime.utcnow() - self.compression_rules['monthly_aggregation']
            
            query = text("""
                INSERT INTO meter_consumption_monthly (
                    meter_id, month_timestamp,
                    active_energy_import_max, active_energy_export_max,
                    reactive_energy_import_max, reactive_energy_export_max,
                    active_power_avg, active_power_max, active_power_min,
                    reactive_power_avg, apparent_power_avg,
                    power_factor_avg, frequency_avg,
                    voltage_l1_avg, voltage_l1_max, voltage_l1_min,
                    voltage_l2_avg, voltage_l3_avg,
                    current_l1_avg, current_l1_max,
                    current_l2_avg, current_l3_avg,
                    data_quality_avg, record_count
                )
                SELECT 
                    meter_id,
                    date_trunc('month', date_timestamp) as month_timestamp,
                    MAX(active_energy_import_max) as active_energy_import_max,
                    MAX(active_energy_export_max) as active_energy_export_max,
                    MAX(reactive_energy_import_max) as reactive_energy_import_max,
                    MAX(reactive_energy_export_max) as reactive_energy_export_max,
                    AVG(active_power_avg) as active_power_avg,
                    MAX(active_power_max) as active_power_max,
                    MIN(active_power_min) as active_power_min,
                    AVG(reactive_power_avg) as reactive_power_avg,
                    AVG(apparent_power_avg) as apparent_power_avg,
                    AVG(power_factor_avg) as power_factor_avg,
                    AVG(frequency_avg) as frequency_avg,
                    AVG(voltage_l1_avg) as voltage_l1_avg,
                    MAX(voltage_l1_max) as voltage_l1_max,
                    MIN(voltage_l1_min) as voltage_l1_min,
                    AVG(voltage_l2_avg) as voltage_l2_avg,
                    AVG(voltage_l3_avg) as voltage_l3_avg,
                    AVG(current_l1_avg) as current_l1_avg,
                    MAX(current_l1_max) as current_l1_max,
                    AVG(current_l2_avg) as current_l2_avg,
                    AVG(current_l3_avg) as current_l3_avg,
                    AVG(data_quality_avg) as data_quality_avg,
                    SUM(record_count) as record_count
                FROM meter_consumption_daily 
                WHERE date_timestamp < :cutoff_date
                AND NOT EXISTS (
                    SELECT 1 FROM meter_consumption_monthly m 
                    WHERE m.meter_id = meter_consumption_daily.meter_id 
                    AND m.month_timestamp = date_trunc('month', meter_consumption_daily.date_timestamp)
                )
                GROUP BY meter_id, date_trunc('month', date_timestamp)
                ON CONFLICT (meter_id, month_timestamp) DO NOTHING
            """)
            
            result = db.execute(query, {'cutoff_date': cutoff_date})
            db.commit()
            
            logger.info(f"Created monthly aggregations for {result.rowcount} records")
            db.close()
            
        except Exception as e:
            logger.error(f"Error creating monthly aggregations: {str(e)}")
            if 'db' in locals():
                db.rollback()
                db.close()
    
    async def _ensure_aggregation_tables_exist(self, db: Session):
        """Ensure aggregation tables exist."""
        try:
            # Create hourly aggregation table
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS meter_consumption_hourly (
                    id SERIAL PRIMARY KEY,
                    meter_id VARCHAR(50) NOT NULL,
                    hour_timestamp TIMESTAMP NOT NULL,
                    active_energy_import_max FLOAT,
                    active_energy_export_max FLOAT,
                    reactive_energy_import_max FLOAT,
                    reactive_energy_export_max FLOAT,
                    active_power_avg FLOAT,
                    reactive_power_avg FLOAT,
                    apparent_power_avg FLOAT,
                    power_factor_avg FLOAT,
                    frequency_avg FLOAT,
                    voltage_l1_avg FLOAT,
                    voltage_l2_avg FLOAT,
                    voltage_l3_avg FLOAT,
                    current_l1_avg FLOAT,
                    current_l2_avg FLOAT,
                    current_l3_avg FLOAT,
                    data_quality_avg FLOAT,
                    record_count INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(meter_id, hour_timestamp)
                )
            """))
            
            # Create daily aggregation table
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS meter_consumption_daily (
                    id SERIAL PRIMARY KEY,
                    meter_id VARCHAR(50) NOT NULL,
                    date_timestamp DATE NOT NULL,
                    active_energy_import_max FLOAT,
                    active_energy_export_max FLOAT,
                    reactive_energy_import_max FLOAT,
                    reactive_energy_export_max FLOAT,
                    active_power_avg FLOAT,
                    active_power_max FLOAT,
                    active_power_min FLOAT,
                    reactive_power_avg FLOAT,
                    apparent_power_avg FLOAT,
                    power_factor_avg FLOAT,
                    frequency_avg FLOAT,
                    voltage_l1_avg FLOAT,
                    voltage_l1_max FLOAT,
                    voltage_l1_min FLOAT,
                    voltage_l2_avg FLOAT,
                    voltage_l3_avg FLOAT,
                    current_l1_avg FLOAT,
                    current_l1_max FLOAT,
                    current_l2_avg FLOAT,
                    current_l3_avg FLOAT,
                    data_quality_avg FLOAT,
                    record_count INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(meter_id, date_timestamp)
                )
            """))
            
            # Create monthly aggregation table
            db.execute(text("""
                CREATE TABLE IF NOT EXISTS meter_consumption_monthly (
                    id SERIAL PRIMARY KEY,
                    meter_id VARCHAR(50) NOT NULL,
                    month_timestamp DATE NOT NULL,
                    active_energy_import_max FLOAT,
                    active_energy_export_max FLOAT,
                    reactive_energy_import_max FLOAT,
                    reactive_energy_export_max FLOAT,
                    active_power_avg FLOAT,
                    active_power_max FLOAT,
                    active_power_min FLOAT,
                    reactive_power_avg FLOAT,
                    apparent_power_avg FLOAT,
                    power_factor_avg FLOAT,
                    frequency_avg FLOAT,
                    voltage_l1_avg FLOAT,
                    voltage_l1_max FLOAT,
                    voltage_l1_min FLOAT,
                    voltage_l2_avg FLOAT,
                    voltage_l3_avg FLOAT,
                    current_l1_avg FLOAT,
                    current_l1_max FLOAT,
                    current_l2_avg FLOAT,
                    current_l3_avg FLOAT,
                    data_quality_avg FLOAT,
                    record_count INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(meter_id, month_timestamp)
                )
            """))
            
            # Create indexes
            db.execute(text("CREATE INDEX IF NOT EXISTS idx_hourly_meter_time ON meter_consumption_hourly(meter_id, hour_timestamp)"))
            db.execute(text("CREATE INDEX IF NOT EXISTS idx_daily_meter_time ON meter_consumption_daily(meter_id, date_timestamp)"))
            db.execute(text("CREATE INDEX IF NOT EXISTS idx_monthly_meter_time ON meter_consumption_monthly(meter_id, month_timestamp)"))
            
            db.commit()
            
        except Exception as e:
            logger.error(f"Error ensuring aggregation tables exist: {str(e)}")
            db.rollback()
            raise
    
    async def _archive_old_data(self):
        """Archive very old data to cold storage."""
        try:
            db = next(get_db())
            archive_date = datetime.utcnow() - self.compression_rules['archival_threshold']
            
            # Count records to be archived
            count_query = text("""
                SELECT COUNT(*) FROM meter_consumption 
                WHERE timestamp < :archive_date
            """)
            
            result = db.execute(count_query, {'archive_date': archive_date})
            count = result.scalar()
            
            if count > 0:
                # In a production system, you would export this data to cold storage
                # For now, we'll just log the archival opportunity
                logger.info(f"Found {count} records eligible for archival (older than {archive_date})")
                
                # Optionally, delete very old raw data after ensuring aggregations exist
                # This should be done carefully with proper backup procedures
                
            db.close()
            
        except Exception as e:
            logger.error(f"Error in data archival: {str(e)}")
            if 'db' in locals():
                db.close()
    
    async def _optimize_indexes(self):
        """Optimize database indexes for time-series queries."""
        try:
            db = next(get_db())
            
            # Analyze table statistics
            db.execute(text("ANALYZE meter_consumption"))
            db.execute(text("ANALYZE meter_status"))
            
            # Reindex if needed (this should be done during maintenance windows)
            # db.execute(text("REINDEX TABLE meter_consumption"))
            
            logger.info("Database indexes optimized")
            db.close()
            
        except Exception as e:
            logger.error(f"Error optimizing indexes: {str(e)}")
            if 'db' in locals():
                db.close()
    
    async def _cleanup_redundant_data(self):
        """Clean up redundant data after aggregation."""
        try:
            db = next(get_db())
            
            # Clean up raw data that has been aggregated to hourly
            # Only do this after confirming aggregations are complete
            cutoff_date = datetime.utcnow() - self.compression_rules['hourly_aggregation'] - timedelta(days=1)
            
            # Check if hourly aggregations exist before deleting raw data
            check_query = text("""
                SELECT COUNT(*) FROM meter_consumption mc
                WHERE mc.timestamp < :cutoff_date
                AND EXISTS (
                    SELECT 1 FROM meter_consumption_hourly h
                    WHERE h.meter_id = mc.meter_id
                    AND h.hour_timestamp = date_trunc('hour', mc.timestamp)
                )
            """)
            
            result = db.execute(check_query, {'cutoff_date': cutoff_date})
            redundant_count = result.scalar()
            
            if redundant_count > 0:
                logger.info(f"Found {redundant_count} redundant raw records that could be cleaned up")
                # In production, implement careful cleanup with verification
            
            db.close()
            
        except Exception as e:
            logger.error(f"Error cleaning up redundant data: {str(e)}")
            if 'db' in locals():
                db.close()
    
    async def get_optimized_data(
        self, 
        meter_id: str, 
        start_date: datetime, 
        end_date: datetime,
        resolution: str = 'auto'
    ) -> List[Dict[str, Any]]:
        """
        Get optimized data based on date range and resolution.
        Automatically selects the best aggregation level.
        """
        try:
            db = next(get_db())
            
            # Determine optimal resolution based on date range
            date_range = end_date - start_date
            
            if resolution == 'auto':
                if date_range <= timedelta(days=2):
                    resolution = 'raw'
                elif date_range <= timedelta(days=30):
                    resolution = 'hourly'
                elif date_range <= timedelta(days=365):
                    resolution = 'daily'
                else:
                    resolution = 'monthly'
            
            # Query appropriate table based on resolution
            if resolution == 'raw':
                query = text("""
                    SELECT timestamp, active_energy_import, active_power, 
                           voltage_l1, current_l1, data_quality_score
                    FROM meter_consumption 
                    WHERE meter_id = :meter_id 
                    AND timestamp BETWEEN :start_date AND :end_date
                    ORDER BY timestamp
                """)
            elif resolution == 'hourly':
                query = text("""
                    SELECT hour_timestamp as timestamp, 
                           active_energy_import_max as active_energy_import,
                           active_power_avg as active_power,
                           voltage_l1_avg as voltage_l1,
                           current_l1_avg as current_l1,
                           data_quality_avg as data_quality_score
                    FROM meter_consumption_hourly 
                    WHERE meter_id = :meter_id 
                    AND hour_timestamp BETWEEN :start_date AND :end_date
                    ORDER BY hour_timestamp
                """)
            elif resolution == 'daily':
                query = text("""
                    SELECT date_timestamp as timestamp,
                           active_energy_import_max as active_energy_import,
                           active_power_avg as active_power,
                           voltage_l1_avg as voltage_l1,
                           current_l1_avg as current_l1,
                           data_quality_avg as data_quality_score
                    FROM meter_consumption_daily 
                    WHERE meter_id = :meter_id 
                    AND date_timestamp BETWEEN :start_date AND :end_date
                    ORDER BY date_timestamp
                """)
            else:  # monthly
                query = text("""
                    SELECT month_timestamp as timestamp,
                           active_energy_import_max as active_energy_import,
                           active_power_avg as active_power,
                           voltage_l1_avg as voltage_l1,
                           current_l1_avg as current_l1,
                           data_quality_avg as data_quality_score
                    FROM meter_consumption_monthly 
                    WHERE meter_id = :meter_id 
                    AND month_timestamp BETWEEN :start_date AND :end_date
                    ORDER BY month_timestamp
                """)
            
            result = db.execute(query, {
                'meter_id': meter_id,
                'start_date': start_date,
                'end_date': end_date
            })
            
            data = []
            for row in result:
                data.append({
                    'timestamp': row.timestamp.isoformat(),
                    'active_energy_import': row.active_energy_import,
                    'active_power': row.active_power,
                    'voltage_l1': row.voltage_l1,
                    'current_l1': row.current_l1,
                    'data_quality_score': row.data_quality_score
                })
            
            db.close()
            return data
            
        except Exception as e:
            logger.error(f"Error getting optimized data: {str(e)}")
            if 'db' in locals():
                db.close()
            return []


# Global optimizer instance
_timeseries_optimizer = TimeSeriesOptimizer()


async def run_storage_optimization():
    """Run storage optimization process."""
    await _timeseries_optimizer.optimize_storage()


async def get_optimized_meter_data(
    meter_id: str, 
    start_date: datetime, 
    end_date: datetime,
    resolution: str = 'auto'
) -> List[Dict[str, Any]]:
    """Get optimized meter data."""
    return await _timeseries_optimizer.get_optimized_data(
        meter_id, start_date, end_date, resolution
    )