"""
Create the FundBridge MongoDB collections with $jsonSchema validators and indexes.
Safe to run again: existing collections only get their validator and indexes updated.

Run from the project folder:  python database/mongo_setup.py
"""

import os
import sys

from pymongo import ASCENDING, DESCENDING

# Allow "from backend..." imports when run as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.mongo_connection import get_mongo_db


# ---------- Validators ($jsonSchema) ----------

CAMPAIGN_UPDATES_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["campaign_id", "posted_by", "update_title", "update_content", "posted_at"],
        "properties": {
            "campaign_id": {"bsonType": "int", "description": "MySQL campaigns.campaign_id"},
            "posted_by": {"bsonType": "int", "description": "MySQL users.user_id"},
            "update_title": {"bsonType": "string", "maxLength": 150},
            "update_content": {"bsonType": "string"},
            "posted_at": {"bsonType": "date"},
            "mysql_update_id": {"bsonType": "int", "description": "old MySQL id (migrated rows only)"},
        },
    }
}

NOTIFICATIONS_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["user_id", "notification_text", "type", "is_read", "created_at"],
        "properties": {
            "user_id": {"bsonType": "int", "description": "MySQL users.user_id"},
            "notification_text": {"bsonType": "string", "maxLength": 500},
            "type": {"bsonType": "string", "description": "campaign_update, campaign_approved, ..."},
            "campaign_id": {"bsonType": "int", "description": "optional MySQL campaigns.campaign_id"},
            "is_read": {"bsonType": "bool"},
            "created_at": {"bsonType": "date"},
            "mysql_notification_id": {"bsonType": "int", "description": "old MySQL id (migrated rows only)"},
        },
    }
}

ACTIVITY_LOGS_SCHEMA = {
    "$jsonSchema": {
        "bsonType": "object",
        "required": ["action", "created_at"],
        "properties": {
            "user_id": {"bsonType": ["int", "null"]},
            "role": {"bsonType": ["string", "null"]},
            "action": {"bsonType": "string"},
            "details": {"bsonType": "object"},
            "ip_address": {"bsonType": ["string", "null"]},
            "created_at": {"bsonType": "date"},
        },
    }
}

COLLECTIONS = {
    "campaign_updates": CAMPAIGN_UPDATES_SCHEMA,
    "notifications": NOTIFICATIONS_SCHEMA,
    "activity_logs": ACTIVITY_LOGS_SCHEMA,
}


def create_or_update_collection(db, name, schema):
    """Create the collection with a validator, or update the validator if it exists."""
    if name in db.list_collection_names():
        db.command("collMod", name, validator=schema, validationLevel="strict")
        print("Updated validator:", name)
    else:
        db.create_collection(name, validator=schema, validationLevel="strict")
        print("Created collection:", name)


def create_indexes(db):
    """Indexes for the most common queries (create_index does nothing if it already exists)."""
    db.campaign_updates.create_index([("campaign_id", ASCENDING), ("posted_at", DESCENDING)])
    db.notifications.create_index(
        [("user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)]
    )
    db.activity_logs.create_index([("created_at", DESCENDING)])
    db.activity_logs.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

    # Unique (sparse) indexes stop the migration from inserting the same old row twice
    db.campaign_updates.create_index("mysql_update_id", unique=True, sparse=True)
    db.notifications.create_index("mysql_notification_id", unique=True, sparse=True)
    print("Indexes ready.")


def main():
    try:
        db = get_mongo_db()
        db.client.admin.command("ping")

        for name, schema in COLLECTIONS.items():
            create_or_update_collection(db, name, schema)

        create_indexes(db)

        for name in COLLECTIONS:
            print(name, "indexes:", list(db[name].index_information().keys()))

    except Exception as error:
        print("MongoDB setup failed:", error)


if __name__ == "__main__":
    main()
