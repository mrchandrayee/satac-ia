-- TimescaleDB setup for EDG-IA meter data system
-- This script sets up hypertables for time-series data optimization

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS postgis;

-- Convert existing time_series_data table to hypertable
-- This will be created by SQLAlchemy first, then converted
SELECT create_hypertable('time_series_data', 'time', if_not_exists => TRUE);

-- Convert data_transmission_logs to hypertable
SELECT create_hypertable('data_transmission_logs', 'transmission_time', if_not_exists => TRUE);

-- Convert meter_consumption to hypertable for better performance
SELECT create_hypertable('meter_consumption', 'timestamp', if_not_exists => TRUE);

-- Convert meter_status to hypertable
SELECT create_hypertable('meter_status', 'timestamp', if_not_exists => TRUE);

-- Create compression policy for older data (compress data older than 7 days)
SELECT add_compression_policy('time_series_data', INTERVAL '7 days');
SELECT add_compression_policy('data_transmission_logs', INTERVAL '7 days');
SELECT add_compression_policy('meter_consumption', INTERVAL '7 days');
SELECT add_compression_policy('meter_status', INTERVAL '7 days');

-- Create retention policy (drop data older than 7 years)
SELECT add_retention_policy('time_series_data', INTERVAL '7 years');
SELECT add_retention_policy('data_transmission_logs', INTERVAL '2 years');
SELECT add_retention_policy('meter_consumption', INTERVAL '7 years');
SELECT add_retention_policy('meter_status', INTERVAL '2 years');

-- Create continuous aggregates for common queries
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
GROUP BY hour, meter_id, parameter_name;

-- Add refresh policy for continuous aggregate
SELECT add_continuous_aggregate_policy('meter_hourly_stats',
    start_offset => INTERVAL '1 day',
    end_offset => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour');

-- Create daily stats aggregate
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
GROUP BY day, meter_id, parameter_name;

-- Add refresh policy for daily aggregate
SELECT add_continuous_aggregate_policy('meter_daily_stats',
    start_offset => INTERVAL '7 days',
    end_offset => INTERVAL '1 day',
    schedule_interval => INTERVAL '1 day');

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_time_series_meter_param_time 
ON time_series_data (meter_id, parameter_name, time DESC);

CREATE INDEX IF NOT EXISTS idx_transmission_logs_meter_success 
ON data_transmission_logs (meter_id, success_flag, transmission_time DESC);

-- Create function to get latest meter readings
CREATE OR REPLACE FUNCTION get_latest_meter_readings(p_meter_id TEXT)
RETURNS TABLE(
    parameter_name TEXT,
    parameter_value DECIMAL(12,6),
    unit TEXT,
    reading_time TIMESTAMPTZ,
    data_quality INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT DISTINCT ON (tsd.parameter_name)
        tsd.parameter_name::TEXT,
        tsd.parameter_value,
        tsd.unit::TEXT,
        tsd.time,
        tsd.data_quality
    FROM time_series_data tsd
    WHERE tsd.meter_id = p_meter_id
    ORDER BY tsd.parameter_name, tsd.time DESC;
END;
$$ LANGUAGE plpgsql;

-- Create function to log data transmission
CREATE OR REPLACE FUNCTION log_meter_transmission(
    p_meter_id TEXT,
    p_packet_size INTEGER,
    p_protocol TEXT,
    p_success BOOLEAN,
    p_error_message TEXT DEFAULT NULL
) RETURNS INTEGER AS $$
DECLARE
    v_transmission_id INTEGER;
BEGIN
    INSERT INTO data_transmission_logs (
        meter_id, 
        transmission_time, 
        data_packet_size_bytes, 
        transmission_protocol,
        success_flag, 
        error_message
    ) VALUES (
        p_meter_id, 
        NOW(), 
        p_packet_size, 
        p_protocol,
        p_success, 
        p_error_message
    ) RETURNING transmission_id INTO v_transmission_id;
    
    RETURN v_transmission_id;
END;
$$ LANGUAGE plpgsql;

-- Create function to get meter health score
CREATE OR REPLACE FUNCTION calculate_meter_health_score(p_meter_id TEXT)
RETURNS DECIMAL(4,3) AS $$
DECLARE
    health_score DECIMAL(4,3);
    transmission_success_rate DECIMAL(4,3);
    data_quality_avg DECIMAL(4,3);
    recent_errors INTEGER;
BEGIN
    -- Calculate transmission success rate (last 24 hours)
    SELECT COALESCE(
        AVG(CASE WHEN success_flag THEN 1.0 ELSE 0.0 END), 
        1.0
    ) INTO transmission_success_rate
    FROM data_transmission_logs 
    WHERE meter_id = p_meter_id 
    AND transmission_time > NOW() - INTERVAL '24 hours';
    
    -- Calculate average data quality (last 24 hours)
    SELECT COALESCE(
        AVG(CASE WHEN data_quality = 1 THEN 1.0 ELSE 0.5 END), 
        1.0
    ) INTO data_quality_avg
    FROM time_series_data 
    WHERE meter_id = p_meter_id 
    AND time > NOW() - INTERVAL '24 hours';
    
    -- Count recent errors
    SELECT COUNT(*) INTO recent_errors
    FROM data_transmission_logs 
    WHERE meter_id = p_meter_id 
    AND transmission_time > NOW() - INTERVAL '24 hours'
    AND success_flag = FALSE;
    
    -- Calculate composite health score
    health_score := (transmission_success_rate * 0.4) + 
                   (data_quality_avg * 0.4) + 
                   (GREATEST(0, 1.0 - (recent_errors * 0.1)) * 0.2);
    
    RETURN GREATEST(0.0, LEAST(1.0, health_score));
END;
$$ LANGUAGE plpgsql;

-- Create view for meter monitoring dashboard
CREATE OR REPLACE VIEW meter_monitoring_dashboard AS
SELECT 
    m.meter_id,
    m.zone,
    m.status,
    m.communication_type,
    latest.last_reading_time,
    latest.reading_count_24h,
    trans.transmission_success_rate_24h,
    trans.last_transmission_time,
    calculate_meter_health_score(m.meter_id) as health_score
FROM meters m
LEFT JOIN (
    SELECT 
        meter_id,
        MAX(time) as last_reading_time,
        COUNT(*) as reading_count_24h
    FROM time_series_data 
    WHERE time > NOW() - INTERVAL '24 hours'
    GROUP BY meter_id
) latest ON m.meter_id = latest.meter_id
LEFT JOIN (
    SELECT 
        meter_id,
        AVG(CASE WHEN success_flag THEN 1.0 ELSE 0.0 END) as transmission_success_rate_24h,
        MAX(transmission_time) as last_transmission_time
    FROM data_transmission_logs 
    WHERE transmission_time > NOW() - INTERVAL '24 hours'
    GROUP BY meter_id
) trans ON m.meter_id = trans.meter_id;

-- Grant necessary permissions
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO edg_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO edg_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO edg_user;