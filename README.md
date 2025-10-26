# SATAC-IA System

The SATAC-IA (Automated System for Remote Meter Reading, Consumption Analysis, and Artificial Intelligence) is an integrated smart metering and AI-powered energy management solution for Électricité de Guinée (EDG).

## Project Structure

```
├── backend/                    # FastAPI backend services
│   ├── app/
│   │   ├── api/               # API routes
│   │   ├── core/              # Core configuration and utilities
│   │   ├── db/                # Database connections
│   │   ├── models/            # Database models
│   │   ├── schemas/           # Pydantic schemas
│   │   ├── services/          # Business logic services
│   │   │   ├── meter_data/    # Meter data processing
│   │   │   ├── fraud_detection/ # AI fraud detection
│   │   │   ├── notifications/ # Customer notifications
│   │   │   ├── predictive_maintenance/ # Equipment monitoring
│   │   │   ├── analytics/     # Analytics and reporting
│   │   │   └── automated_reading/ # Automated meter reading
│   │   └── utils/             # Utility functions
│   ├── tests/                 # Backend tests
│   └── requirements.txt       # Python dependencies
├── frontend/                  # Next.js frontend application
│   ├── src/                   # Source code
│   └── public/                # Static assets
├── shared/                    # Shared libraries
│   ├── models/                # Shared data models
│   ├── utils/                 # Shared utilities
│   └── security/              # Shared security functions
├── monitoring/                # Monitoring configuration
├── nginx/                     # Nginx configuration
├── scripts/                   # Development scripts
└── docker-compose.yml         # Docker services configuration
```

## Services

### Core Services
- **TimescaleDB**: Time-series database for meter data
- **MongoDB**: Document database for customer profiles and analytics
- **Redis**: Caching and session management
- **RabbitMQ**: Message queue for asynchronous processing

### Monitoring
- **Prometheus**: Metrics collection
- **Grafana**: Monitoring dashboards

## Quick Start

1. **Prerequisites**
   - Docker and Docker Compose
   - Git

2. **Setup Development Environment**
   ```bash
   # Clone the repository
   git clone <repository-url>
   cd satac-ia

   # Make scripts executable
   chmod +x scripts/*.sh

   # Start development environment
   ./scripts/setup-dev.sh
   ```

3. **Access Services**
   - Backend API: http://localhost:8000
   - Frontend: http://localhost:3000
   - Grafana: http://localhost:3001 (admin/admin)
   - Prometheus: http://localhost:9090
   - RabbitMQ Management: http://localhost:15672 (satac_user/satac_password)

4. **Stop Environment**
   ```bash
   ./scripts/teardown-dev.sh
   ```

## Development

### Backend Development
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Development
```bash
cd frontend
npm install
npm run dev
```

## Architecture

The system follows a microservices architecture with:
- **API Gateway**: Nginx reverse proxy
- **Backend Services**: FastAPI with async processing
- **Data Layer**: TimescaleDB for time-series, MongoDB for documents
- **Message Queue**: RabbitMQ for async communication
- **Caching**: Redis for performance optimization
- **Monitoring**: Prometheus + Grafana stack

## Security

- AES-256 encryption for data transmission
- JWT tokens for authentication
- Role-based access control (RBAC)
- IPsec VPN for network communications
- Audit logging for all system access

## Requirements Addressed

This infrastructure setup addresses the following requirements:
- **1.4**: System availability and performance monitoring
- **5.1**: Secure data transmission and encryption
- **5.3**: Backup and monitoring infrastructure

## Next Steps

1. Implement core data models (Task 2)
2. Develop meter data ingestion system (Task 3)
3. Build AI-powered fraud detection (Task 4)
4. Create customer engagement system (Task 5)
5. Implement predictive maintenance (Task 6)
6. Develop operator dashboard (Task 7)
7. Build customer mobile app (Task 8)
8. Create automated reading system (Task 9)
9. Implement security features (Task 10)
10. Deploy production infrastructure (Task 11)