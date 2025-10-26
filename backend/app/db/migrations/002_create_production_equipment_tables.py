"""
Database migration script for creating production equipment tables.
Sets up TimescaleDB hypertables for equipment monitoring data.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from ..postgres import async_engine, Base
from ..models.production_equipment import (
    ProductionEquipment, Transformer, Generator, TransmissionLine,
    EquipmentMeasurement, MaintenanceRecord, ConditionAssessment
)
from ..core.logging import get_logger

logger = get_logger("edg.migration.production_equipment")


async def create_production_equipment_tables():
    """Create all production equipment tables and TimescaleDB hypertables."""
    
    async with async_engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Created all production equipment tables")
        
        # Enable TimescaleDB extension (if not already enabled)
        try:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
            logger.info("TimescaleDB extension enabled")
        except Exception as e:
            logger.warning(f"Could not enable TimescaleDB extension: {e}")
        
        # Create hypertables for time-series data
        hypertables = [
            {
                'table': 'equipment_measurements',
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
                
                # Set up retention policy (keep data for 10 years for production equipment)
                await conn.execute(text(
                    f"SELECT add_retention_policy('{hypertable['table']}', "
                    f"INTERVAL '10 years', if_not_exists => TRUE);"
                ))
                logger.info(f"Added retention policy for {hypertable['table']}")
                
            except Exception as e:
                logger.warning(f"Could not create hypertable for {hypertable['table']}: {e}")
        
        # Create additional indexes for performance
        indexes = [
            # Production equipment indexes
            "CREATE INDEX IF NOT EXISTS idx_equipment_substation_criticality ON production_equipment (substation_name, criticality_level);",
            "CREATE INDEX IF NOT EXISTS idx_equipment_voltage_power ON production_equipment (voltage_level, rated_power);",
            "CREATE INDEX IF NOT EXISTS idx_equipment_maintenance_overdue ON production_equipment (next_maintenance_due) WHERE next_maintenance_due < NOW();",
            
            # Equipment measurements indexes
            "CREATE INDEX IF NOT EXISTS idx_measurement_equipment_day ON equipment_measurements (equipment_id, date_trunc('day', timestamp));",
            "CREATE INDEX IF NOT EXISTS idx_measurement_power ON equipment_measurements (active_power, reactive_power);",
            "CREATE INDEX IF NOT EXISTS idx_measurement_temperature ON equipment_measurements (winding_temp_1, oil_temp_top);",
            "CREATE INDEX IF NOT EXISTS idx_measurement_vibration ON equipment_measurements (vibration_x, vibration_y, vibration_z);",
            
            # Transformer specific indexes
            "CREATE INDEX IF NOT EXISTS idx_transformer_mva_voltage ON transformers (rated_mva, primary_voltage);",
            "CREATE INDEX IF NOT EXISTS idx_transformer_oltc ON transformers (has_oltc, current_tap_position);",
            "CREATE INDEX IF NOT EXISTS idx_transformer_oil_test ON transformers (next_oil_test_due) WHERE next_oil_test_due IS NOT NULL;",
            
            # Generator specific indexes
            "CREATE INDEX IF NOT EXISTS idx_generator_fuel_capacity ON generators (fuel_type, rated_mw);",
            "CREATE INDEX IF NOT EXISTS idx_generator_running_hours ON generators (running_hours);",
            "CREATE INDEX IF NOT EXISTS idx_generator_overhaul_due ON generators (next_major_overhaul_hours) WHERE next_major_overhaul_hours IS NOT NULL;",
            
            # Transmission line indexes
            "CREATE INDEX IF NOT EXISTS idx_transmission_line_corridor ON transmission_lines (from_substation, to_substation);",
            "CREATE INDEX IF NOT EXISTS idx_transmission_line_rating ON transmission_lines (thermal_rating_summer, thermal_rating_winter);",
            
            # Maintenance record indexes
            "CREATE INDEX IF NOT EXISTS idx_maintenance_equipment_type ON maintenance_records (equipment_id, maintenance_type);",
            "CREATE INDEX IF NOT EXISTS idx_maintenance_cost ON maintenance_records (total_cost) WHERE total_cost IS NOT NULL;",
            "CREATE INDEX IF NOT EXISTS idx_maintenance_work_order ON maintenance_records (work_order_number) WHERE work_order_number IS NOT NULL;",
            
            # Condition assessment indexes
            "CREATE INDEX IF NOT EXISTS idx_assessment_condition_risk ON condition_assessments (overall_condition_score, risk_score);",
            "CREATE INDEX IF NOT EXISTS idx_assessment_health_index ON condition_assessments (health_index) WHERE health_index IS NOT NULL;",
            "CREATE INDEX IF NOT EXISTS idx_assessment_remaining_life ON condition_assessments (remaining_life_years) WHERE remaining_life_years IS NOT NULL;",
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
            CREATE MATERIALIZED VIEW IF NOT EXISTS equipment_health_summary AS
            SELECT 
                pe.equipment_id,
                pe.equipment_type,
                pe.equipment_name,
                pe.substation_name,
                pe.status,
                pe.criticality_level,
                pe.rated_voltage,
                pe.rated_power,
                COALESCE(ca.overall_condition_score, 10) as condition_score,
                COALESCE(ca.health_index, 1.0) as health_index,
                COALESCE(ca.risk_score, 0.0) as risk_score,
                COALESCE(ca.remaining_life_years, pe.expected_life_years) as remaining_life_years,
                pe.last_maintenance_date,
                pe.next_maintenance_due,
                CASE 
                    WHEN pe.next_maintenance_due < NOW() THEN 'overdue'
                    WHEN pe.next_maintenance_due < NOW() + INTERVAL '30 days' THEN 'due_soon'
                    ELSE 'scheduled'
                END as maintenance_status
            FROM production_equipment pe
            LEFT JOIN (
                SELECT DISTINCT ON (equipment_id) 
                    equipment_id,
                    overall_condition_score,
                    health_index,
                    risk_score,
                    remaining_life_years
                FROM condition_assessments
                ORDER BY equipment_id, assessment_date DESC
            ) ca ON pe.equipment_id = ca.equipment_id;
            """,
            
            """
            CREATE MATERIALIZED VIEW IF NOT EXISTS substation_capacity_summary AS
            SELECT 
                pe.substation_name,
                pe.voltage_level,
                COUNT(*) as equipment_count,
                COUNT(*) FILTER (WHERE pe.equipment_type = 'transformer') as transformer_count,
                COUNT(*) FILTER (WHERE pe.equipment_type = 'generator') as generator_count,
                COUNT(*) FILTER (WHERE pe.equipment_type = 'transmission_line') as line_count,
                SUM(pe.rated_power) FILTER (WHERE pe.equipment_type = 'transformer') as total_transformer_mva,
                SUM(g.rated_mw) as total_generation_mw,
                COUNT(*) FILTER (WHERE pe.status = 'operational') as operational_count,
                COUNT(*) FILTER (WHERE pe.status = 'fault') as fault_count,
                COUNT(*) FILTER (WHERE pe.criticality_level <= 2) as critical_equipment_count
            FROM production_equipment pe
            LEFT JOIN generators g ON pe.equipment_id = g.equipment_id
            GROUP BY pe.substation_name, pe.voltage_level;
            """,
            
            """
            CREATE MATERIALIZED VIEW IF NOT EXISTS maintenance_performance_summary AS
            SELECT 
                pe.equipment_type,
                pe.substation_name,
                mr.maintenance_type,
                COUNT(*) as maintenance_count,
                AVG(mr.duration_hours) as avg_duration_hours,
                AVG(mr.total_cost) as avg_cost,
                COUNT(*) FILTER (WHERE mr.actual_start_date > mr.scheduled_date) as delayed_count,
                COUNT(*) FILTER (WHERE mr.status = 'completed') as completed_count
            FROM maintenance_records mr
            JOIN production_equipment pe ON mr.equipment_id = pe.equipment_id
            WHERE mr.actual_start_date >= NOW() - INTERVAL '1 year'
            GROUP BY pe.equipment_type, pe.substation_name, mr.maintenance_type;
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
            # Refresh equipment health summary every hour
            await conn.execute(text(
                "SELECT add_continuous_aggregate_policy('equipment_health_summary', "
                "start_offset => INTERVAL '1 month', "
                "end_offset => INTERVAL '1 hour', "
                "schedule_interval => INTERVAL '1 hour', "
                "if_not_exists => TRUE);"
            ))
            logger.info("Added refresh policy for equipment_health_summary")
        except Exception as e:
            logger.warning(f"Could not add refresh policy: {e}")
        
        # Create functions for equipment analytics
        functions = [
            """
            CREATE OR REPLACE FUNCTION calculate_equipment_health_index(
                condition_score FLOAT,
                age_years FLOAT,
                maintenance_score FLOAT DEFAULT 1.0
            ) RETURNS FLOAT AS $$
            BEGIN
                -- Health index calculation based on condition, age, and maintenance
                -- Returns value between 0 (poor) and 1 (excellent)
                RETURN GREATEST(0, LEAST(1, 
                    (condition_score / 10.0) * 
                    (1 - LEAST(0.8, age_years / 40.0)) * 
                    maintenance_score
                ));
            END;
            $$ LANGUAGE plpgsql;
            """,
            
            """
            CREATE OR REPLACE FUNCTION get_equipment_criticality_matrix(
                failure_probability FLOAT,
                consequence_score FLOAT
            ) RETURNS TEXT AS $$
            BEGIN
                -- Risk matrix classification
                IF failure_probability * consequence_score >= 8 THEN
                    RETURN 'very_high';
                ELSIF failure_probability * consequence_score >= 6 THEN
                    RETURN 'high';
                ELSIF failure_probability * consequence_score >= 4 THEN
                    RETURN 'medium';
                ELSIF failure_probability * consequence_score >= 2 THEN
                    RETURN 'low';
                ELSE
                    RETURN 'very_low';
                END IF;
            END;
            $$ LANGUAGE plpgsql;
            """
        ]
        
        for function_sql in functions:
            try:
                await conn.execute(text(function_sql))
                logger.info("Created database function")
            except Exception as e:
                logger.warning(f"Could not create function: {e}")
        
        logger.info("Production equipment tables migration completed successfully")


async def drop_production_equipment_tables():
    """Drop all production equipment tables (for rollback)."""
    
    async with async_engine.begin() as conn:
        # Drop materialized views first
        views_to_drop = [
            "equipment_health_summary",
            "substation_capacity_summary", 
            "maintenance_performance_summary"
        ]
        
        for view in views_to_drop:
            try:
                await conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {view} CASCADE;"))
                logger.info(f"Dropped materialized view: {view}")
            except Exception as e:
                logger.warning(f"Could not drop view {view}: {e}")
        
        # Drop functions
        functions_to_drop = [
            "calculate_equipment_health_index",
            "get_equipment_criticality_matrix"
        ]
        
        for function in functions_to_drop:
            try:
                await conn.execute(text(f"DROP FUNCTION IF EXISTS {function} CASCADE;"))
                logger.info(f"Dropped function: {function}")
            except Exception as e:
                logger.warning(f"Could not drop function {function}: {e}")
        
        # Drop tables in reverse dependency order
        tables_to_drop = [
            "condition_assessments",
            "maintenance_records",
            "equipment_measurements",
            "transmission_lines",
            "generators", 
            "transformers",
            "production_equipment"
        ]
        
        for table in tables_to_drop:
            try:
                await conn.execute(text(f"DROP TABLE IF EXISTS {table} CASCADE;"))
                logger.info(f"Dropped table: {table}")
            except Exception as e:
                logger.warning(f"Could not drop table {table}: {e}")
        
        logger.info("Production equipment tables rollback completed")


if __name__ == "__main__":
    import asyncio
    
    async def main():
        await create_production_equipment_tables()
    
    asyncio.run(main())