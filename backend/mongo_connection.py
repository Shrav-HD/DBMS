import os
from pymongo import MongoClient
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# One shared MongoClient for the whole app.
# MongoClient keeps its own connection pool, so it is created only once
# (when this file is first imported) and not on every request.
_client = None


def get_mongo_client():
    """Return the shared MongoClient (created on first use)."""
    global _client

    if _client is None:
        _client = MongoClient(
            os.getenv("MONGO_URI"),
            serverSelectionTimeoutMS=10000
        )

    return _client


def get_mongo_db():
    """Return the FundBridge MongoDB database."""
    return get_mongo_client()[os.getenv("MONGO_DB_NAME", "fundbridge")]
