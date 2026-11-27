
import os
import mysql.connector
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

def get_db_connection():
    """Create and return a new MySQL connection (local or cloud)."""

    settings = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "fundbridge"),
    }

    # Cloud databases (like TiDB Cloud) need a secure SSL connection.
    # Set DB_SSL_CA in .env to the CA certificate file to turn it on.
    ssl_ca = os.getenv("DB_SSL_CA")
    if ssl_ca:
        settings["ssl_ca"] = ssl_ca
        settings["ssl_verify_cert"] = True
        settings["ssl_verify_identity"] = True

    connection = mysql.connector.connect(**settings)

    return connection
