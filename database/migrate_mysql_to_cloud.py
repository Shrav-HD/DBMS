"""
Copy the FundBridge MySQL tables (structure + data) from LOCAL MySQL
to the cloud MySQL database (TiDB Cloud).

- Uses mysqldump to read the local database (read-only, nothing is changed locally).
- Removes DEFINER clauses from views (TiDB Cloud does not have the local root user).
- Adds AUTO_ID_CACHE=1 so TiDB keeps AUTO_INCREMENT ids sequential.
- Keeps the existing ids, so all foreign keys still match.
- campaign_updates and notifications are NOT copied here (they move to MongoDB).

Run from the project folder:  python database/migrate_mysql_to_cloud.py
"""

import glob
import os
import re
import subprocess
import sys
import tempfile

import mysql.connector
from dotenv import load_dotenv

# Allow "from backend..." imports when run as a script
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.db_connection import get_db_connection

load_dotenv()

# The 9 tables and 2 views that stay in MySQL (order matters for foreign keys)
TABLES = [
    "users", "categories", "user_interests", "startups", "campaigns",
    "contributions", "transactions", "milestones", "fund_utilization",
]
VIEWS = ["vw_campaign_fundraising", "vw_campaign_utilization"]

DUMP_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fundbridge_local_dump.sql")


def find_mysqldump():
    """Look for mysqldump.exe in the usual MySQL install folders."""
    matches = glob.glob(r"C:\Program Files\MySQL\MySQL Server*\bin\mysqldump.exe")
    if matches:
        return matches[0]
    return "mysqldump"  # hope it is on PATH


def get_local_connection():
    """Connection to the LOCAL MySQL server (only used for reading)."""
    return mysql.connector.connect(
        host=os.getenv("LOCAL_DB_HOST", "localhost"),
        port=int(os.getenv("LOCAL_DB_PORT", "3306")),
        user=os.getenv("LOCAL_DB_USER", "root"),
        password=os.getenv("LOCAL_DB_PASSWORD", ""),
        database=os.getenv("LOCAL_DB_NAME", "fundbridge"),
    )


def run_mysqldump():
    """Dump the 9 tables and 2 views from local MySQL into DUMP_FILE."""

    # Put the password in a temporary option file so it never shows in the command line
    option_file = tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False)
    try:
        option_file.write("[client]\n")
        option_file.write("password=" + os.getenv("LOCAL_DB_PASSWORD", "") + "\n")
        option_file.close()

        command = [
            find_mysqldump(),
            "--defaults-extra-file=" + option_file.name,
            "--host=" + os.getenv("LOCAL_DB_HOST", "localhost"),
            "--port=" + os.getenv("LOCAL_DB_PORT", "3306"),
            "--user=" + os.getenv("LOCAL_DB_USER", "root"),
            "--single-transaction",   # consistent read, no locks
            "--skip-triggers",
            "--no-tablespaces",
            "--set-gtid-purged=OFF",
            "--skip-add-locks",
            "--skip-comments",
            "--result-file=" + DUMP_FILE,
            os.getenv("LOCAL_DB_NAME", "fundbridge"),
        ] + TABLES + VIEWS

        subprocess.run(command, check=True)
        print("mysqldump finished:", os.path.basename(DUMP_FILE))

    finally:
        os.remove(option_file.name)


def clean_dump(sql_text):
    """Make the dump TiDB friendly."""

    # 1. Remove DEFINER / SQL SECURITY clauses from views
    sql_text = re.sub(r"/\*!50013 DEFINER=.*?\*/\s*", "", sql_text)
    sql_text = re.sub(r"DEFINER=`[^`]*`@`[^`]*`\s*", "", sql_text)
    sql_text = re.sub(r"SQL SECURITY DEFINER\s*", "", sql_text)

    # 2. Add AUTO_ID_CACHE=1 to every table that has an AUTO_INCREMENT column
    def add_auto_id_cache(match):
        create_statement = match.group(0)
        if "AUTO_INCREMENT" in create_statement and "AUTO_ID_CACHE" not in create_statement:
            create_statement = create_statement.replace(
                "ENGINE=InnoDB", "ENGINE=InnoDB AUTO_ID_CACHE=1", 1
            )
        return create_statement

    sql_text = re.sub(r"CREATE TABLE .*?;\n", add_auto_id_cache, sql_text, flags=re.S)

    return sql_text


def split_statements(sql_text):
    """mysqldump puts one statement per line block ending with ';' at line end."""
    statements = []
    current = []

    for line in sql_text.splitlines():
        if not line.strip() or line.startswith("--"):
            continue
        current.append(line)
        if line.rstrip().endswith(";"):
            statements.append("\n".join(current))
            current = []

    return statements


def load_into_cloud(statements, use_bin_collation=False):
    """Run every statement on the cloud database in one session."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")

        # Remove old copies first so the script is safe to run again
        for view in VIEWS:
            cursor.execute(f"DROP VIEW IF EXISTS {view}")
        for table in reversed(TABLES):
            cursor.execute(f"DROP TABLE IF EXISTS {table}")

        for statement in statements:
            if use_bin_collation:
                statement = statement.replace("utf8mb4_0900_ai_ci", "utf8mb4_bin")

            try:
                cursor.execute(statement)
            except mysql.connector.Error as error:
                # Session SET lines from mysqldump are not important,
                # but a failed CREATE / INSERT / DROP must stop the script
                upper = statement.upper()
                is_setting = "SET " in upper and not any(
                    word in upper for word in ("CREATE ", "INSERT ", "DROP ")
                )
                if is_setting:
                    print("Skipped setting:", statement[:60], "->", error.msg)
                else:
                    raise

        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        connection.commit()

    except Exception:
        if connection:
            connection.rollback()
        raise

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def compare_row_counts():
    """Print local vs cloud row counts for every table and view."""
    local = get_local_connection()
    cloud = get_db_connection()
    local_cursor = local.cursor()
    cloud_cursor = cloud.cursor()
    all_match = True

    try:
        print("\n{:<26}{:>8}{:>8}  {}".format("table / view", "local", "cloud", "match"))
        print("-" * 50)

        for name in TABLES + VIEWS:
            local_cursor.execute(f"SELECT COUNT(*) FROM {name}")
            cloud_cursor.execute(f"SELECT COUNT(*) FROM {name}")
            local_count = local_cursor.fetchone()[0]
            cloud_count = cloud_cursor.fetchone()[0]
            same = local_count == cloud_count
            all_match = all_match and same
            print("{:<26}{:>8}{:>8}  {}".format(name, local_count, cloud_count, "yes" if same else "NO"))

    finally:
        local_cursor.close()
        cloud_cursor.close()
        local.close()
        cloud.close()

    return all_match


def main():
    run_mysqldump()

    with open(DUMP_FILE, encoding="utf-8") as dump:
        sql_text = clean_dump(dump.read())

    statements = split_statements(sql_text)
    print("Statements to run on cloud:", len(statements))

    try:
        load_into_cloud(statements)
        print("Loaded with the original utf8mb4_0900_ai_ci collation.")
    except mysql.connector.Error as error:
        if "collation" in str(error).lower():
            print("utf8mb4_0900_ai_ci not supported, switching to utf8mb4_bin.")
            load_into_cloud(statements, use_bin_collation=True)
        else:
            raise

    if compare_row_counts():
        print("\nAll row counts match.")
    else:
        print("\nWARNING: some row counts do not match.")


if __name__ == "__main__":
    main()
