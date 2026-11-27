
from werkzeug.security import generate_password_hash
from mysql.connector import Error
from getpass import getpass

from backend.db_connection import get_db_connection


def create_admin():
    print("\n--- FundBridge Admin Account Setup ---")

    full_name = input("Enter admin name: ").strip()
    email = input("Enter admin email: ").strip().lower()
    password = getpass("Enter admin password: ")

    if not full_name or not email or not password:
        print("All fields are required.")
        return

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s",
            (email,)
        )

        if cursor.fetchone():
            print("An account with this email already exists.")
            return

        password_hash = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash, role, account_status)
            VALUES (%s, %s, %s, 'admin', 'active')
        """, (full_name, email, password_hash))

        connection.commit()

        print("\nAdmin account created successfully!")

    except Error as error:
        print("Database error:", error)

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    create_admin()
