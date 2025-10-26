from sqlalchemy import create_engine, MetaData, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger("satac.database.postgres")

# Synchronous engine for TimescaleDB
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Asynchronous engine for FastAPI
async_engine = create_async_engine(
    settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
)
AsyncSessionLocal = sessionmaker(
    async_engine, class_=AsyncSession, expire_on_commit=False
)

Base = declarative_base()
metadata = MetaData()


async def get_db():
    """Dependency to get database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


# Alias for backward compatibility
get_async_session = get_db


async def connect_to_postgres():
    """Create database connection."""
    try:
        async with async_engine.begin() as conn:
            # Test connection
            await conn.execute(text("SELECT 1"))
        logger.info("Connected to PostgreSQL/TimescaleDB successfully")
    except Exception as e:
        logger.error("Failed to connect to PostgreSQL", error=str(e))
        raise


async def close_postgres_connection():
    """Close database connection."""
    await async_engine.dispose()
    logger.info("Disconnected from PostgreSQL")