#!/bin/bash

# SATAC-IA Development Environment Setup Script

echo "Setting up SATAC-IA development environment..."

# Create necessary directories
echo "Creating directories..."
mkdir -p logs
mkdir -p backend/app/models
mkdir -p data/backups
mkdir -p data/exports

# Set permissions
chmod +x scripts/*.sh

# Build and start services
echo "Building and starting Docker services..."
docker-compose up -d --build

# Wait for services to be ready
echo "Waiting for services to start..."
sleep 30

# Check service health
echo "Checking service health..."
docker-compose ps

# Initialize TimescaleDB extension
echo "Initializing TimescaleDB..."
docker-compose exec timescaledb psql -U satac_user -d satac_db -c "CREATE EXTENSION IF NOT EXISTS timescaledb;"

# Create initial database schema
echo "Creating database schema..."
# This will be implemented in later tasks

echo "Development environment setup complete!"
echo "Services available at:"
echo "  - Backend API: http://localhost:8000"
echo "  - Frontend: http://localhost:3000"
echo "  - Grafana: http://localhost:3001 (admin/admin)"
echo "  - Prometheus: http://localhost:9090"
echo "  - RabbitMQ Management: http://localhost:15672 (satac_user/satac_password)"