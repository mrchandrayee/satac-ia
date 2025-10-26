"""
Database migration script for creating meter-related tables.
Sets up TimescaleDB hypertables for time-series data storage.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from ..postgres import async_engine, Base
from ..models.meter import Meter, MeterConsumption, PowerQuality, MeterStatus
from ..core.logging import get_logger

logger = get_logger("satac.migration.meter_tables")


async def create_meter_tables():
    """Create all meter-related tables and TimescaleDB hypertables."""
    
    async with async_engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Created all meter tables")
        
        # Enable TimescaleDB extension
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
            logger.info("TimescaleDB extension enabled")
        except Exception as e:
            logger.warning(f"Could not enable TimescaleDB extension: {e}")
        
        # Create hypertables for time-series data
        hypertables = [
            {
                'table': 'meter_consumption',
                'time_column': 'timestamp',
                'chunk_interval': '1 day'
            },
            {
                'table': 'power_quality',
                'time_column': 'timestamp',
                'chunk_interval': '1 day'
            },
            {
                'table': 'meter_status',
                'time_column': 'timestamp',
                'chunk_interval': '1 day'
            }
        ]
        
        for hypertable in hypertables:
            try:
                # Create hypertable
                await conn.execute(text(
                    f"SELECT create_hypertable('{hypertable['table']}', "
                    f"'{hypertable['time_column']}', "
                    f"chunk_time_interval => INTERVAL '{hypertable['chunk_interval']}', "
                    f"if_not_exists => TRUE);"
                ))
                logger.info(f"Created hypertable for {hypertable['table']}")
                
                # Set up compression policy (compress chunks older than 7 days)
                await conn.execute(text(
                    f"SELECT add_compression_policy('{hypertable['table']}', "
                    f"INTERVAL '7 days', if_not_exists => TRUE);"
                ))
                logger.info(f"Added compression policy for {hypertable['table']}")
                
                # Set up retention policy (keep data for 5 years)
                await conn.execute(text(
                    f"SELECT add_retention_policy('{hypertable['table']}', "
                    f"INTERVAL '5 years', if_not_exists => TRUE);"
                ))
                logger.info(f"Added retention policy for {hypertable['table']}")
                
            except Exception as e:
                logger.warning(f"Could not create hypertable for {hypertable['table']}: {e}")
        
        # Create additional indexes for performance
        indexes = [
            # Meter consumption indexes
            "CREATE INDEX IF NOT EXISTS idx_consumption_meter_day ON meter_consumption (meter_id, date_trunc('day', timestamp));",
            "CREATE INDEX IF NOT EXISTS idx_consumption_energy ON meter_consumption (active_energy_import);",
            "CREATE INDEX IF NOT EXISTS idx_consumption_quality ON meter_consumption (data_quality_score);",
            
            # Power quality indexes
            "CREATE INDEX IF NOT EXISTS idx_power_quality_thd ON power_quality (thd_voltage, thd_current);",
            "CREATE INDEX IF NOT EXISTS idx_power_quality_events ON power_quality (voltage_sag_events, voltage_swell_events);",
            
            # Meter status indexes
            "CREATE INDEX IF NOT EXISTS idx_status_tamper ON meter_status (tamper_detected, timestamp);",
            "CREATE INDEX IF NOT EXISTS idx_status_battery ON meter_status (battery_level);",
            "CREATE INDEX IF NOT EXISTS idx_status_signal ON meter_status (signal_strength);",
            
            # Meter table indexes
            "CREATE INDEX IF NOT EXISTS idx_meter_zone_status ON meters (zone, status);",
            "CREATE INDEX IF NOT EXISTS idx_meter_communication ON meters (communication_type, status);",
        ]
        
        for index_sql in indexes:
            try:
                await conn.execute(text(index_sql))
                logger.info(f"Created index: {index_sql.split()[5]}")
            except Exception as e:
                logger.warning(f"Could not create index: {e}")
        
        # Create materialized views for common aggregations
        materialized_views = [
            """
            CREATE MATERIALIZED VIEW IF NOT EXISTS daily_consumption_summary AS
            SELECT 
                meter_id,
                date_trunc('day', timestamp) as day,
                COUNT(*) as reading_count,
                AVG(active_energy_import) as avg_consumption,
                MAX(active_energy_import) - MIN(active_energy_import) as daily_consumption,
                AVG(data_quality_score) as avg_quality_score,
                COUNT(*) FILTER (WHERE data_quality_score < 0.8) as low_quality_readings
            FROM meter_consumption
            GROUP BY meter_id, date_trunc('day', timestamp);
            """,
            
            """
            CREATE MATERIALIZED VIEW IF NOT EXISTS meter_health_summary AS
            SELECT 
                m.meter_id,
                m.status,
                m.zone,
                COALESCE(ms.latest_battery_level, 100) as battery_level,
                COALESCE(ms.latest_signal_strength, -50) as signal_strength,
                COALESCE(ms.tamper_count, 0) as tamper_events,
                COALESCE(mc.avg_quality_score, 1.0) as avg_data_quality
            FROM meters m
            LEFT JOIN (
                SELECT DISTINCT ON (meter_id) 
                    meter_id,
                    battery_level as latest_battery_level,
                    signal_strength as latest_signal_strength,
                    COUNT(*) FILTER (WHERE tamper_detected) OVER (PARTITION BY meter_id) as tamper_count
                FROM meter_status
                ORDER BY meter_id, timestamp DESC
            ) ms ON m.meter_id = ms.meter_id
            LEFT JOIN (
                SELECT 
                    meter_id,
                    AVG(data_quality_score) as avg_quality_score
                FROM meter_consumption
                WHERE timestamp > NOW() - INTERVAL '7 days'
                GROUP BY meter_id
            ) mc ON m.meter_id = mc.meter_id;
            """
        ]
        
        for view_sql in materialized_views:
            try:
                await conn.execute(text(view_sql))
                logger.info("Created materialized view")
            except Exception as e:
                logger.warning(f"Could not create materialized view: {e}")
        
        # Create refresh policies for materialized views
        try:
            await conn.execute(text(
                "SELECT add_continuous_aggregate_policy('daily_consumption_summary', "
                "start_offset => INTERVAL '1 month', "
                "end_offset => INTERVAL '1 hour', "
                "schedule_interval => INTERVAL '1 hour', "
                "if_not_exists => TRUE);"
            ))
            logger.info("Added refresh policy for daily_consumption_summary")
        except Exception as e:
            logger.warning(f"Could not add refresh policy: {e}")
        
        logger.info("Meter tables migration completed successfully")


async def drop_meter_tables():
    """Drop all meter-related tables (for rollback)."""
    
    async with async_engine.begin() as conn:
        # Drop materialized views first
        views_to_drop = [
            "daily_consumption_summary",
            "meter_health_summary"
        ]
        
        for view in views_to_drop:
            try:
                await conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {view} CASCADE;"))
                logger.info(f"Dropped materialized view: {view}")
            except Exception as e:
                logger.warning(f"Could not drop view {view}: {e}")
        
        # Drop tables in reverse dependency order
        tables_to_drop = [
            "meter_status",
            "power_quality", 
            "meter_consumption",
            "meters"
        ]
        
        for table in tables_to_drop:
            try:
                await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE;"))
                logger.info(f"Dropped table: {table}")
            except Exception as e:
                logger.warning(f"Could not drop table {table}: {e}")
        
        logger.info("Meter tables rollback completed")


if __name__ == "__main__":
    import asyncio
    
    async def main():
        await create_meter_tables()
    
    asyncio.run(main())