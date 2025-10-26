"""
TimescaleDB management service for EDG-IA system.
Handles hypertable operations, continuous aggregates, and time-series optimizations.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text, func

from app.core.config import settings
from app.core.logging import get_logger
from app.db.postgres import get_db, AsyncSessionLocal
from app.models.meter import SensorData, DataTransmissionLog, MeterConsumption

logger = get_logger("edg.services.timescaledb_manager")


class TimescaleDBManager:
    """
    Manages TimescaleDB-specific operations for the EDG-IA system.
    Handles hypertables, continuous aggregates, and time-series optimizations.
    """
    
    def __init__(self):
        self.hypertables = [
            'time_series_data',
            'data_transmission_logs', 
            'meter_consumption',
            'meter_status'
        ]
        
        self.continuous_aggregates = [
            'meter_hourly_stats',
            'meter_daily_stats'
        ]
    
    async def initialize_timescaledb(self):
        """Initialize TimescaleDB extensions and hypertables."""
        try:
            # Create a new async session
            async with AsyncSessionLocal() as db:
                # Enable TimescaleDB extension
                await db.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
                
                # Create hypertables if they don't exist
                await self._create_hypertables(db)
                
                # Set up compression policies
                await self._setup_compression_policies(db)
                
                # Set up retention policies
                await self._setup_retention_policies(db)
                
                # Create continuous aggregates
                await self._create_continuous_aggregates(db)
                
                await db.commit()
            
            logger.info("TimescaleDB initialization completed successfully")
            
        except Exception as e:
            logger.error(f"Error initializing TimescaleDB: {str(e)}")
            raise
    
    async def _create_hypertables(self, db):
        """Create hypertables for time-series data."""
        try:
            hypertable_configs = [
                ('time_series_data', 'time'),
                ('data_transmission_logs', 'transmission_time'),
                ('meter_consumption', 'timestamp'),
                ('meter_status', 'timestamp')
            ]
            
            for table_name, time_column in hypertable_configs:
                try:
                    # Check if table exists and is not already a hypertable
                    check_query = text("""
                        SELECT EXISTS (
                            SELECT 1 FROM timescaledb_information.hypertables 
                            WHERE hypertable_name = :table_name
                        )
                    """)
                    
                    result = await db.execute(check_query, {'table_name': table_name})
                    is_hypertable = result.scalar()
                    
                    if not is_hypertable:
                        # Create hypertable
                        create_query = text(f"""
                            SELECT create_hypertable('{table_name}', '{time_column}', 
                                                    if_not_exists => TRUE)
                        """)
                        await db.execute(create_query)
                        logger.info(f"Created hypertable: {table_name}")
                    else:
                        logger.info(f"Hypertable already exists: {table_name}")
                        
                except Exception as e:
                    logger.warning(f"Could not create hypertable {table_name}: {str(e)}")
                    
        except Exception as e:
            logger.error(f"Error creating hypertables: {str(e)}")
            raise
    
    async def _setup_compression_policies(self, db):
        """Set up compression policies for hypertables."""
        try:
            compression_configs = [
                ('time_series_data', '7 days'),
                ('data_transmission_logs', '7 days'),
                ('meter_consumption', '7 days'),
                ('meter_status', '7 days')
            ]
            
            for table_name, compress_after in compression_configs:
                try:
                    # Check if compression policy already exists
                    check_query = text("""
                        SELECT COUNT(*) FROM timescaledb_information.compression_settings 
                        WHERE hypertable_name = :table_name
                    """)
                    
                    result = await db.execute(check_query, {'table_name': table_name})
                    policy_exists = result.scalar() > 0
                    
                    if not policy_exists:
                        # Add compression policy
                        policy_query = text(f"""
                            SELECT add_compression_policy('{table_name}', 
                                                        INTERVAL '{compress_after}')
                        """)
                        await db.execute(policy_query)
                        logger.info(f"Added compression policy for {table_name}")
                    else:
                        logger.info(f"Compression policy already exists for {table_name}")
                        
                except Exception as e:
                    logger.warning(f"Could not add compression policy for {table_name}: {str(e)}")
                    
        except Exception as e:
            logger.error(f"Error setting up compression policies: {str(e)}")
    
    async def _setup_retention_policies(self, db):
        """Set up retention policies for hypertables."""
        try:
            retention_configs = [
                ('time_series_data', '7 years'),
                ('data_transmission_logs', '2 years'),
                ('meter_consumption', '7 years'),
                ('meter_status', '2 years')
            ]
            
            for table_name, retain_for in retention_configs:
                try:
                    # Check if retention policy already exists
                    check_query = text("""
                        SELECT COUNT(*) FROM timescaledb_information.drop_chunks_policies 
                        WHERE hypertable_name = :table_name
                    """)
                    
                    result = await db.execute(check_query, {'table_name': table_name})
                    policy_exists = result.scalar() > 0
                    
                    if not policy_exists:
                        # Add retention policy
                        policy_query = text(f"""
                            SELECT add_retention_policy('{table_name}', 
                                                      INTERVAL '{retain_for}')
                        """)
                        await db.execute(policy_query)
                        logger.info(f"Added retention policy for {table_name}")
                    else:
                        logger.info(f"Retention policy already exists for {table_name}")
                        
                except Exception as e:
                    logger.warning(f"Could not add retention policy for {table_name}: {str(e)}")
                    
        except Exception as e:
            logger.error(f"Error setting up retention policies: {str(e)}")
    
    async def _create_continuous_aggregates(self, db):
        """Create continuous aggregates for common queries."""
        try:
            # Create hourly stats aggregate
            hourly_aggregate_query = text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS meter_hourly_stats
                WITH (timescaledb.continuous) AS
                SELECT 
                    time_bucket('1 hour', time) AS hour,
                    meter_id,
                    parameter_name,
                    AVG(parameter_value) AS avg_value,
                    MAX(parameter_value) AS max_value,
                    MIN(parameter_value) AS min_value,
                    COUNT(*) AS reading_count
                FROM time_series_data
                GROUP BY hour, meter_id, parameter_name
            """)
            
            await db.execute(hourly_aggregate_query)
            
            # Add refresh policy for hourly aggregate
            hourly_policy_query = text("""
                SELECT add_continuous_aggregate_policy('meter_hourly_stats',
                    start_offset => INTERVAL '1 day',
                    end_offset => INTERVAL '1 hour',
                    schedule_interval => INTERVAL '1 hour')
            """)
            
            try:
                await db.execute(hourly_policy_query)
            except Exception as e:
                logger.warning(f"Hourly aggregate policy may already exist: {str(e)}")
            
            # Create daily stats aggregate
            daily_aggregate_query = text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS meter_daily_stats
                WITH (timescaledb.continuous) AS
                SELECT 
                    time_bucket('1 day', time) AS day,
                    meter_id,
                    parameter_name,
                    AVG(parameter_value) AS avg_value,
                    MAX(parameter_value) AS max_value,
                    MIN(parameter_value) AS min_value,
                    COUNT(*) AS reading_count
                FROM time_series_data
                GROUP BY day, meter_id, parameter_name
            """)
            
            await db.execute(daily_aggregate_query)
            
            # Add refresh policy for daily aggregate
            daily_policy_query = text("""
                SELECT add_continuous_aggregate_policy('meter_daily_stats',
                    start_offset => INTERVAL '7 days',
                    end_offset => INTERVAL '1 day',
                    schedule_interval => INTERVAL '1 day')
            """)
            
            try:
                await db.execute(daily_policy_query)
            except Exception as e:
                logger.warning(f"Daily aggregate policy may already exist: {str(e)}")
            
            logger.info("Created continuous aggregates successfully")
            
        except Exception as e:
            logger.error(f"Error creating continuous aggregates: {str(e)}")
    
    async def get_meter_latest_readings(self, meter_id: str) -> List[Dict[str, Any]]:
        """Get latest readings for a specific meter using TimescaleDB functions."""
        try:
            async with AsyncSessionLocal() as db:
                query = text("""
                    SELECT * FROM get_latest_meter_readings(:meter_id)
                """)
                
                result = await db.execute(query, {'meter_id': meter_id})
                rows = result.fetchall()
                
                readings = []
                for row in rows:
                    readings.append({
                        'parameter_name': row.parameter_name,
                        'parameter_value': float(row.parameter_value),
                        'unit': row.unit,
                        'reading_time': row.reading_time.isoformat(),
                        'data_quality': row.data_quality
                    })
                
                return readings
                
        except Exception as e:
            logger.error(f"Error getting latest readings for meter {meter_id}: {str(e)}")
            return []
    
    async def get_meter_health_score(self, meter_id: str) -> float:
        """Calculate meter health score using TimescaleDB function."""
        try:
            async with AsyncSessionLocal() as db:
                query = text("""
                    SELECT calculate_meter_health_score(:meter_id)
                """)
                
                result = await db.execute(query, {'meter_id': meter_id})
                health_score = result.scalar()
                
                return float(health_score) if health_score else 0.0
                
        except Exception as e:
            logger.error(f"Error calculating health score for meter {meter_id}: {str(e)}")
            return 0.0
    
    async def log_transmission(
        self, 
        meter_id: str, 
        packet_size: int, 
        protocol: str, 
        success: bool, 
        error_message: str = None
    ) -> int:
        """Log data transmission using TimescaleDB function."""
        try:
            async with AsyncSessionLocal() as db:
                query = text("""
                    SELECT log_meter_transmission(:meter_id, :packet_size, :protocol, 
                                                :success, :error_message)
                """)
                
                result = await db.execute(query, {
                    'meter_id': meter_id,
                    'packet_size': packet_size,
                    'protocol': protocol,
                    'success': success,
                    'error_message': error_message
                })
                
                transmission_id = result.scalar()
                await db.commit()
                
                return transmission_id
                
        except Exception as e:
            logger.error(f"Error logging transmission for meter {meter_id}: {str(e)}")
            return 0
    
    async def get_meter_statistics(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Get comprehensive meter statistics using TimescaleDB aggregates."""
        try:
            async with AsyncSessionLocal() as db:
                # Get reading statistics
                reading_stats_query = text("""
                    SELECT 
                        COUNT(DISTINCT meter_id) as active_meters,
                        COUNT(*) as total_readings,
                        AVG(CASE WHEN data_quality = 1 THEN 1.0 ELSE 0.0 END) as data_quality_rate
                    FROM time_series_data 
                    WHERE time BETWEEN :start_date AND :end_date
                """)
                
                reading_result = await db.execute(reading_stats_query, {
                    'start_date': start_date,
                    'end_date': end_date
                })
                reading_stats = reading_result.fetchone()
                
                # Get transmission statistics
                transmission_stats_query = text("""
                    SELECT 
                        COUNT(*) as total_transmissions,
                        AVG(CASE WHEN success_flag THEN 1.0 ELSE 0.0 END) as success_rate,
                        AVG(processing_time_ms) as avg_processing_time_ms
                    FROM data_transmission_logs 
                    WHERE transmission_time BETWEEN :start_date AND :end_date
                """)
                
                transmission_result = await db.execute(transmission_stats_query, {
                    'start_date': start_date,
                    'end_date': end_date
                })
                transmission_stats = transmission_result.fetchone()
                
                return {
                    'period': {
                        'start_date': start_date.isoformat(),
                        'end_date': end_date.isoformat()
                    },
                    'readings': {
                        'active_meters': reading_stats.active_meters or 0,
                        'total_readings': reading_stats.total_readings or 0,
                        'data_quality_rate': float(reading_stats.data_quality_rate or 0)
                    },
                    'transmissions': {
                        'total_transmissions': transmission_stats.total_transmissions or 0,
                        'success_rate': float(transmission_stats.success_rate or 0),
                        'avg_processing_time_ms': float(transmission_stats.avg_processing_time_ms or 0)
                    }
                }
                
        except Exception as e:
            logger.error(f"Error getting meter statistics: {str(e)}")
            return {}
    
    async def optimize_hypertables(self):
        """Run optimization tasks for hypertables."""
        try:
            async with AsyncSessionLocal() as db:
                # Refresh continuous aggregates
                for aggregate in self.continuous_aggregates:
                    try:
                        refresh_query = text(f"""
                            CALL refresh_continuous_aggregate('{aggregate}', NULL, NULL)
                        """)
                        await db.execute(refresh_query)
                        logger.info(f"Refreshed continuous aggregate: {aggregate}")
                    except Exception as e:
                        logger.warning(f"Could not refresh aggregate {aggregate}: {str(e)}")
                
                # Update table statistics
                for table in self.hypertables:
                    try:
                        analyze_query = text(f"ANALYZE {table}")
                        await db.execute(analyze_query)
                        logger.info(f"Analyzed table: {table}")
                    except Exception as e:
                        logger.warning(f"Could not analyze table {table}: {str(e)}")
                
                await db.commit()
                
                logger.info("Hypertable optimization completed")
                
        except Exception as e:
            logger.error(f"Error optimizing hypertables: {str(e)}")


# Global TimescaleDB manager instance
_timescaledb_manager = TimescaleDBManager()


async def initialize_timescaledb():
    """Initialize TimescaleDB for the application."""
    await _timescaledb_manager.initialize_timescaledb()


async def get_meter_latest_readings(meter_id: str) -> List[Dict[str, Any]]:
    """Get latest readings for a meter."""
    return await _timescaledb_manager.get_meter_latest_readings(meter_id)


async def get_meter_health_score(meter_id: str) -> float:
    """Get health score for a meter."""
    return await _timescaledb_manager.get_meter_health_score(meter_id)


async def log_meter_transmission(
    meter_id: str, 
    packet_size: int, 
    protocol: str, 
    success: bool, 
    error_message: str = None
) -> int:
    """Log meter data transmission."""
    return await _timescaledb_manager.log_transmission(
        meter_id, packet_size, protocol, success, error_message
    )


async def get_system_statistics(start_date: datetime, end_date: datetime) -> Dict[str, Any]:
    """Get system statistics."""
    return await _timescaledb_manager.get_meter_statistics(start_date, end_date)


async def optimize_timescaledb():
    """Run TimescaleDB optimization tasks."""
    await _timescaledb_manager.optimize_hypertables()