from datetime import datetime
from flask import session, request

from backend.mongo_connection import get_mongo_db


def log_activity(action, details=None, user_id=None, role=None):
    """
    Save one activity log document in MongoDB (activity_logs collection).
    Logging must never break the main action, so any error is only printed.
    user_id / role default to the logged-in user in the session.
    """
    try:
        document = {
            "user_id": user_id if user_id is not None else session.get("user_id"),
            "role": role if role is not None else session.get("role"),
            "action": action,
            "details": details or {},
            "ip_address": request.remote_addr,
            "created_at": datetime.now(),
        }

        get_mongo_db().activity_logs.insert_one(document)

    except Exception as error:
        print("Activity log failed:", error)
