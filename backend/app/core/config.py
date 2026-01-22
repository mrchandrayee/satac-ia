from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Application settings
    app_name: str = "EDG-IA System"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # Database settings
    database_url: str = "postgresql://edg_user:edg_password@localhost:5432/edg_db"
    mongodb_url: str = "mongodb://admin:password@localhost:27018/satac_analytics"
    
    # Cache settings
    redis_url: str = "redis://localhost:6379"
    
    # Message queue settings
    rabbitmq_url: str = "amqp://edg_user:edg_password@localhost:5672/"
    
    # Security settings
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # API settings
    api_v1_prefix: str = "/api/v1"
    
    # CORS settings
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:3001", "http://localhost:3002", "http://localhost:3003"]
    
    # Monitoring settings
    enable_metrics: bool = True
    log_level: str = "INFO"
    
    # External services
    sms_gateway_url: Optional[str] = None
    email_service_url: Optional[str] = None
    
    # AI/ML settings
    model_storage_path: str = "/app/models"
    fraud_detection_threshold: float = 0.8
    
    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()