"""
Copy the old campaign_updates and notifications rows from LOCAL MySQL into MongoDB.
- The local MySQL database is only read, never changed.
- The old ids are kept as mysql_update_id / mysql_notification_id.
- Safe to run twice: rows that are already in MongoDB are skipped (upsert on the old id).

Run from the project folder (after mongo_setup.py):  python database/migrate_to_mongo.py
"""

import os
import sys

import mysql.connector
from dotenv import load_dotenv

# Allow "from backend..." imports when run as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.mongo_connection import get_mongo_db

load_dotenv()


def get_local_connection():
    """Connection to the LOCAL MySQL server (only used for reading)."""
    return mysql.connector.connect(
        host=os.getenv("LOCAL_DB_HOST", "localhost"),
        port=int(os.getenv("LOCAL_DB_PORT", "3306")),
        user=os.getenv("LOCAL_DB_USER", "root"),
        password=os.getenv("LOCAL_DB_PASSWORD", ""),
        database=os.getenv("LOCAL_DB_NAME", "fundbridge"),
    )


def migrate_campaign_updates(cursor, db):
    cursor.execute("""
        SELECT update_id, campaign_id, posted_by, update_title, update_content, posted_at
        FROM campaign_updates
        ORDER BY update_id
    """)
    rows = cursor.fetchall()
    inserted = 0

    for row in rows:
        document = {
            "mysql_update_id": row["update_id"],
            "campaign_id": row["campaign_id"],
            "posted_by": row["posted_by"],
            "update_title": row["update_title"],
            "update_content": row["update_content"],
            "posted_at": row["posted_at"],
        }

        # $setOnInsert only writes when the document is new, so no duplicates
        result = db.campaign_updates.update_one(
            {"mysql_update_id": row["update_id"]},
            {"$setOnInsert": document},
            upsert=True
        )
        if result.upserted_id is not None:
            inserted += 1

    print(f"campaign_updates: {len(rows)} rows in MySQL, {inserted} newly inserted")


def migrate_notifications(cursor, db):
    cursor.execute("""
        SELECT notification_id, user_id, notification_text, is_read, created_at
        FROM notifications
        ORDER BY notification_id
    """)
    rows = cursor.fetchall()
    inserted = 0

    for row in rows:
        document = {
            "mysql_notification_id": row["notification_id"],
            "user_id": row["user_id"],
            "notification_text": row["notification_text"],
            "type": "general",   # old rows had no type column
            "is_read": bool(row["is_read"]),
            "created_at": row["created_at"],
        }

        result = db.notifications.update_one(
            {"mysql_notification_id": row["notification_id"]},
            {"$setOnInsert": document},
            upsert=True
        )
        if result.upserted_id is not None:
            inserted += 1

    print(f"notifications: {len(rows)} rows in MySQL, {inserted} newly inserted")


def main():
    connection = None
    cursor = None

    try:
        connection = get_local_connection()
        cursor = connection.cursor(dictionary=True)
        db = get_mongo_db()

        migrate_campaign_updates(cursor, db)
        migrate_notifications(cursor, db)

        print("\nMongoDB document counts:")
        print("campaign_updates:", db.campaign_updates.count_documents({}))
        print("notifications:", db.notifications.count_documents({}))

    except Exception as error:
        print("Migration failed:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    main()
