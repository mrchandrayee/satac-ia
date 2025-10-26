from pymongo import MongoClient
from motor.motor_asyncio import AsyncIOMotorClient
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger("satac.database.mongo")

# Synchronous MongoDB client
client = MongoClient(settings.mongodb_url)
database = client.get_default_database()

# Asynchronous MongoDB client for FastAPI
async_client = AsyncIOMotorClient(settings.mongodb_url)
async_database = async_client.get_default_database()


class MongoDB:
    def __init__(self):
        self.client = client
        self.db = database
        self.async_client = async_client
        self.async_db = async_database

    def get_collection(self, collection_name):
        return self.db[collection_name]
    
    def get_async_collection(self, collection_name):
        return self.async_db[collection_name]


async def connect_to_mongo():
    """Create database connection."""
    try:
        # Verify connection
        await async_client.admin.command('ping')
        logger.info("Connected to MongoDB successfully")
    except Exception as e:
        logger.error("Failed to connect to MongoDB", error=str(e))
        raise


async def close_mongo_connection():
    """Close database connection."""
    async_client.close()
    logger.info("Disconnected from MongoDB")


def get_database():
    """Get MongoDB database instance."""
    return database


mongo_db = MongoDB()