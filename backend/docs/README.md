# SATAC-IA Monitoring and Alerting System

This directory contains the comprehensive monitoring and alerting system for the SATAC-IA (Automated System for Remote Meter Reading, Consumption Analysis, and Artificial Intelligence) platform.

## Overview

The monitoring system provides:

- **Application Performance Monitoring (APM)** - Detailed metrics on API performance, response times, and error rates
- **System Health Checks** - Automated health monitoring for all system components
- **Operational Alerting** - Multi-channel alert delivery to system administrators
- **Real-time Dashboards** - Grafana dashboards for system visualization
- **Prometheus Integration** - Metrics collection and alerting rules

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   SATAC-IA      │    │   Prometheus    │    │   Grafana       │
│   Backend       │───▶│   Metrics       │───▶│   Dashboards    │
│                 │    │   Collection    │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │                       ▼                       │
         │              ┌─────────────────┐              │
         │              │  Alertmanager   │              │
         │              │   Alert         │              │
         │              │   Routing       │              │
         │              └─────────────────┘              │
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Health        │    │   Email/SMS     │    │   Webhook       │
│   Checks        │    │   Notifications │    │   Notifications │
│                 │    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Components

### 1. Application Performance Monitoring (APM)

**File**: `backend/app/core/monitoring.py`

**Features**:
- HTTP request metrics (count, duration, size)
- Response time percentiles
- Error rate tracking
- Business logic metrics (fraud alerts, meter data processing)
- AI model performance metrics
- Queue size and processing time metrics

**Key Metrics**:
```python
# HTTP Metrics
satac_http_requests_total{method, endpoint, status_code}
satac_http_request_duration_seconds{method, endpoint}
satac_http_request_size_bytes{method, endpoint}
satac_http_response_size_bytes{method, endpoint}

# Business Metrics
satac_meter_data_processed_total{status}
satac_fraud_alerts_total{alert_type, severity}
satac_notifications_sent_total{channel, status}
satac_ai_predictions_total{model_type, result}

# System Metrics
satac_cpu_usage_percent
satac_memory_usage_bytes{type}
satac_disk_usage_bytes{device, type}
satac_system_health{component}
```

### 2. Health Checking System

**File**: `backend/app/core/health_checks.py`

**Features**:
- PostgreSQL database health and performance monitoring
- MongoDB connectivity and resource usage tracking
- Redis health and memory usage monitoring
- System resource monitoring (CPU, memory, disk)
- External service connectivity checks
- Automated health check scheduling

**Health Check Components**:
- **PostgreSQL**: Connection, query performance, active connections, long-running queries
- **MongoDB**: Connection, server status, database size, connection usage
- **Redis**: Connection, memory usage, read/write operations
- **System Resources**: CPU usage, memory usage, disk usage, load average
- **External Services**: SMS gateway, email service connectivity

### 3. Operational Alerting System

**File**: `backend/app/core/alerting.py`

**Features**:
- Multi-channel alert delivery (Email, SMS, Webhook)
- Alert severity classification (Critical, High, Medium, Low, Info)
- Rate limiting to prevent alert spam
- Alert acknowledgment and resolution tracking
- Integration with health check system
- Configurable alert rules per component

**Alert Channels**:
- **Email**: SMTP-based email notifications with HTML templates
- **SMS**: Integration with SMS gateway for critical alerts
- **Webhook**: HTTP webhook delivery for Slack, Teams, etc.
- **Prometheus**: Integration with Alertmanager

### 4. Prometheus Configuration

**File**: `monitoring/prometheus.yml`

**Features**:
- Service discovery for all SATAC-IA components
- Scraping configuration for metrics collection
- Alert rule evaluation
- Alertmanager integration

**Monitored Services**:
- SATAC-IA Backend API
- PostgreSQL (TimescaleDB)
- MongoDB
- Redis
- RabbitMQ

### 5. Alert Rules

**File**: `monitoring/alert_rules.yml`

**Alert Categories**:
- **System Alerts**: CPU, memory, disk usage thresholds
- **Database Alerts**: Database connectivity and performance
- **Application Alerts**: Error rates, response times
- **Business Alerts**: Fraud detection rates, meter data processing
- **Infrastructure Alerts**: Service availability, network connectivity

**Example Alert Rules**:
```yaml
# High CPU usage
- alert: HighCPUUsage
  expr: satac_cpu_usage_percent > 80
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High CPU usage detected"

# Database down
- alert: DatabaseDown
  expr: satac_system_health{component=~"postgresql|mongodb|redis"} == 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Database {{ $labels.component }} is down"
```

### 6. Alertmanager Configuration

**File**: `monitoring/alertmanager.yml`

**Features**:
- Alert routing based on severity and component
- Multi-channel notification delivery
- Alert grouping and deduplication
- Escalation policies
- Inhibition rules to prevent alert storms

**Notification Routes**:
- **Critical Alerts**: Immediate email + SMS + webhook
- **Warning Alerts**: Email + webhook with 2-minute delay
- **Database Alerts**: Database team + operations team
- **Security Alerts**: Security team + operations team

### 7. Grafana Dashboards

**File**: `monitoring/grafana-dashboard-satac.json`

**Dashboard Panels**:
- System overview with health status
- HTTP request rate and response time trends
- Error rate monitoring
- CPU and memory usage graphs
- Database connection monitoring
- Business metrics (fraud alerts, meter data processing)
- Notification delivery status

### 8. API Endpoints

**File**: `backend/app/api/v1/routers/monitoring.py`

**Endpoints**:
- `GET /api/v1/monitoring/health` - Comprehensive health status
- `GET /api/v1/monitoring/health/{component}` - Component-specific health
- `POST /api/v1/monitoring/health/check` - Trigger health check
- `GET /api/v1/monitoring/alerts` - Active alerts
- `GET /api/v1/monitoring/alerts/history` - Alert history
- `POST /api/v1/monitoring/alerts/{id}/acknowledge` - Acknowledge alert
- `POST /api/v1/monitoring/alerts/{id}/resolve` - Resolve alert
- `GET /api/v1/monitoring/status` - Monitoring system status

## Deployment

### 1. Docker Compose Setup

The monitoring stack is integrated into the main `docker-compose.yml`:

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
      - ./monitoring/alert_rules.yml:/etc/prometheus/alert_rules.yml

  alertmanager:
    image: prom/alertmanager:latest
    ports:
      - "9093:9093"
    volumes:
      - ./monitoring/alertmanager.yml:/etc/alertmanager/alertmanager.yml

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3001:3000"
    volumes:
      - ./monitoring/grafana-datasources.yml:/etc/grafana/provisioning/datasources/datasources.yml
```

### 2. Start Monitoring Stack

```bash
# Start all services including monitoring
docker-compose up -d

# Check monitoring services
docker-compose ps prometheus alertmanager grafana
```

### 3. Access Monitoring Interfaces

- **Prometheus**: http://localhost:9090
- **Alertmanager**: http://localhost:9093
- **Grafana**: http://localhost:3001 (admin/admin)

## Configuration

### 1. Email Notifications

Update `backend/app/core/alerting.py`:

```python
channels[AlertChannel.EMAIL] = {
    "enabled": True,
    "smtp_server": "your-smtp-server.com",
    "smtp_port": 587,
    "username": "alerts@your-domain.com",
    "password": "your-email-password",
    "recipients": [
        "ops-team@your-domain.com",
        "admin@your-domain.com"
    ]
}
```

### 2. SMS Notifications

Configure SMS gateway in `backend/app/core/config.py`:

```python
sms_gateway_url: str = "https://your-sms-gateway.com/api"
```

Update recipients in `backend/app/core/alerting.py`:

```python
channels[AlertChannel.SMS] = {
    "enabled": True,
    "gateway_url": settings.sms_gateway_url,
    "recipients": [
        "+1234567890",  # Operations manager
        "+0987654321"   # System administrator
    ]
}
```

### 3. Webhook Notifications

Configure webhook URLs in `backend/app/core/alerting.py`:

```python
channels[AlertChannel.WEBHOOK] = {
    "enabled": True,
    "urls": [
        "https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK",
        "https://your-monitoring-system.com/webhook"
    ]
}
```

## Testing

### 1. Run Monitoring Demo

```bash
cd backend
python scripts/test_monitoring_demo.py
```

### 2. Test Health Checks

```bash
# Test health endpoint
curl http://localhost:8000/health

# Test comprehensive health check
curl http://localhost:8000/api/v1/monitoring/health
```

### 3. Test Alert Creation

```bash
# Create test alert
curl -X POST http://localhost:8000/api/v1/monitoring/alerts/test \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 4. Run Unit Tests

```bash
cd backend
python -m pytest tests/test_monitoring_system.py -v
```

## Monitoring Best Practices

### 1. Alert Fatigue Prevention

- Use appropriate alert thresholds
- Implement rate limiting
- Group related alerts
- Use inhibition rules

### 2. Health Check Intervals

- Critical components: Every 30 seconds
- Non-critical components: Every 2 minutes
- External services: Every 5 minutes

### 3. Metric Retention

- High-resolution metrics: 7 days
- Medium-resolution metrics: 30 days
- Low-resolution metrics: 1 year

### 4. Dashboard Organization

- System overview dashboard for operations
- Component-specific dashboards for troubleshooting
- Business metrics dashboard for management
- SLA/SLO tracking dashboard

## Troubleshooting

### 1. Common Issues

**Prometheus not scraping metrics**:
- Check service discovery configuration
- Verify network connectivity
- Check firewall rules

**Alerts not firing**:
- Verify alert rule syntax
- Check Prometheus rule evaluation
- Verify Alertmanager configuration

**Health checks failing**:
- Check database connectivity
- Verify credentials and permissions
- Check network configuration

### 2. Log Analysis

```bash
# Check monitoring service logs
docker-compose logs prometheus
docker-compose logs alertmanager
docker-compose logs grafana

# Check backend monitoring logs
docker-compose logs backend | grep "satac.monitoring"
```

### 3. Metrics Debugging

```bash
# Check if metrics are being generated
curl http://localhost:8000/metrics

# Query specific metrics in Prometheus
curl 'http://localhost:9090/api/v1/query?query=satac_system_health'
```

## Security Considerations

### 1. Authentication

- Enable authentication for Grafana
- Secure Prometheus and Alertmanager interfaces
- Use API tokens for monitoring endpoints

### 2. Network Security

- Use internal networks for monitoring traffic
- Implement firewall rules
- Enable TLS for external communications

### 3. Data Privacy

- Avoid logging sensitive customer data
- Implement data retention policies
- Use secure credential storage

## Performance Impact

### 1. Metrics Collection

- Minimal CPU overhead (< 1%)
- Memory usage: ~50MB for metrics storage
- Network overhead: ~1KB/s per monitored service

### 2. Health Checks

- Database queries: < 100ms per check
- System resource checks: < 50ms per check
- Total overhead: < 0.1% CPU usage

### 3. Alerting

- Alert processing: < 10ms per alert
- Notification delivery: Asynchronous, no blocking
- Memory usage: ~10MB for alert history

## Maintenance

### 1. Regular Tasks

- Review and update alert thresholds monthly
- Clean up resolved alerts weekly
- Update dashboard configurations quarterly
- Review notification channels monthly

### 2. Capacity Planning

- Monitor metrics storage growth
- Plan for increased monitoring load
- Scale monitoring infrastructure as needed

### 3. Updates

- Keep Prometheus, Grafana, and Alertmanager updated
- Review new monitoring features quarterly
- Update alert rules based on operational experience

## Support

For issues with the monitoring system:

1. Check the troubleshooting section above
2. Review service logs for error messages
3. Verify configuration files
4. Test individual components in isolation
5. Contact the development team with specific error details

## Requirements Compliance

This monitoring system implementation satisfies the following requirements:

- **Requirement 1.4**: Real-time system monitoring and 99.9% availability tracking
- **Requirement 5.3**: Comprehensive system health monitoring and alerting
- **APM Implementation**: Detailed application performance monitoring with response time tracking
- **Health Checks**: Automated health monitoring for all system components
- **Operational Alerting**: Multi-channel alert delivery to system administrators