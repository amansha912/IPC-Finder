from pymongo import MongoClient
from pymongo.errors import ConfigurationError
from backend.config import settings
import logging

logger = logging.getLogger(__name__)

# Global cached MongoClient for serverless reuse
_mongo_client = None

def get_mongo_client() -> MongoClient:
    global _mongo_client
    if _mongo_client is None:
        try:
            logger.info("Attempting to connect to MONGODB_URI...")
            client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=3000)
            # Force server authentication/connection check
            client.admin.command("ping")
            _mongo_client = client
            logger.info("Successfully connected to primary MONGODB_URI.")
        except Exception as e:
            logger.warning(
                f"Failed to connect/authenticate to primary MONGODB_URI: {str(e)}. "
                "Falling back to local MongoDB at mongodb://127.0.0.1:27017/ipc_finder"
            )
            _mongo_client = MongoClient("mongodb://127.0.0.1:27017/ipc_finder")
    return _mongo_client

def get_db():
    client = get_mongo_client()
    try:
        return client.get_default_database()
    except ConfigurationError:
        return client["ipc_finder"]

def get_collection(name: str):
    return get_db()[name]
