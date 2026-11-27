import mysql.connector
from backend.db_connection import get_db_connection
from backend.mongo_connection import get_mongo_db

# Uses the same settings as the app (.env), so it works for local and cloud


def test_mysql():
    """Connect to MySQL (TiDB Cloud) and list the tables."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()

        if connection.is_connected():
            print("Successfully connected to FundBridge MySQL database!")
            print("Host:", connection.server_host)

            cursor = connection.cursor()
            cursor.execute("SHOW TABLES")

            print("\nTables in FundBridge:")
            for table in cursor.fetchall():
                print(table[0])

    except mysql.connector.Error as error:
        print("MySQL connection failed!")
        print("Error:", error)

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def test_mongodb():
    """Ping MongoDB (Atlas) and list collections with document counts."""
    try:
        db = get_mongo_db()
        db.client.admin.command("ping")

        print("\nSuccessfully connected to FundBridge MongoDB database!")
        print("Database:", db.name)

        print("\nCollections in FundBridge:")
        for name in sorted(db.list_collection_names()):
            print(name, "-", db[name].count_documents({}), "documents")

    except Exception as error:
        print("MongoDB connection failed!")
        print("Error:", error)


if __name__ == "__main__":
    test_mysql()
    test_mongodb()
