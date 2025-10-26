#!/bin/bash

# SATAC-IA Development Environment Teardown Script

echo "Tearing down SATAC-IA development environment..."

# Stop and remove containers
docker-compose down

# Remove volumes (optional - uncomment if you want to reset data)
# docker-compose down -v

# Remove images (optional - uncomment if you want to remove built images)
# docker-compose down --rmi all

echo "Development environment teardown complete!"