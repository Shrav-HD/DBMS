# FundBridge — DBMS Mini Project

FundBridge is a student crowdfunding platform prototype for startups. It focuses on relational database design, campaign management, milestone-based funding, and transparent fund-utilization records.

## Technology
- Python 3
- Flask
- MySQL 8+ compatible database - **TiDB Cloud** (cloud MySQL)
- **MongoDB Atlas** (cloud document database)
- `mysql-connector-python` and `pymongo`
- HTML, CSS, and a small amount of JavaScript

This is a **starter implementation**. It includes the database schema, sample data, reporting queries, and a Flask application. It does not connect to a real payment gateway. Contributions are recorded as demo transactions only.

## Databases
FundBridge uses two databases (hybrid design):

| Database | What is stored | Why |
|---|---|---|
| **MySQL (TiDB Cloud)** | users, categories, user_interests, startups, campaigns, contributions, transactions, milestones, fund_utilization + views `vw_campaign_fundraising`, `vw_campaign_utilization` | Related data with money values: foreign keys, CHECK constraints, transactions and SQL joins keep it correct |
| **MongoDB (Atlas)** | campaign_updates, notifications, activity_logs | Feed / log data: written often, read newest-first, flexible content, no joins or money rules |

Documents in MongoDB store MySQL ids (`campaign_id`, `user_id`, `posted_by`), and the Flask code checks ownership in MySQL before writing to MongoDB. See `documentation/DATABASE_DESIGN.md` for the document structures.

## 1. Create the project folder
Extract this ZIP (or clone the repository). On Windows, you can place the folder at `D:\FundBridge`.

## 2. Set up the cloud databases

### TiDB Cloud (MySQL)
1. Create a free TiDB Cloud cluster at https://tidbcloud.com.
2. Click **Connect**, choose **General**, generate a password and copy HOST, PORT, USERNAME and PASSWORD.
3. Download the **CA cert** and save it as `certs/isrgrootx1.pem` (already included in this repository).
4. Allow your IP address in the cluster's network settings.
5. In the SQL editor (or MySQL Workbench), run once:
   `SET GLOBAL tidb_enable_check_constraint = ON;`
6. Create the tables: run `database/schema.sql`, then `database/seed.sql`
   **or** copy an existing local database with the migration script (step 5 below).

### MongoDB Atlas
1. Create a free cluster at https://cloud.mongodb.com.
2. Create a database user and add your IP address in **Network Access**.
3. Click **Connect -> Drivers -> Python** and copy the `mongodb+srv://...` connection string.

## 3. Configure Python
Open the `FundBridge` folder in VS Code. Open the terminal in that folder and run:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in the values:

| Key | Meaning |
|---|---|
| `FLASK_SECRET_KEY` | Random secret: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `FLASK_DEBUG` | `1` = debug mode (development only), `0` = off (default) |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | TiDB Cloud connection (port 4000, database `fundbridge`) |
| `DB_SSL_CA` | `certs/isrgrootx1.pem` (leave empty for a local MySQL server) |
| `LOCAL_DB_HOST`, `LOCAL_DB_PORT`, `LOCAL_DB_USER`, `LOCAL_DB_PASSWORD`, `LOCAL_DB_NAME` | Local MySQL, only used by the one-time migration scripts |
| `MONGO_URI` | MongoDB Atlas connection string with your user and password |
| `MONGO_DB_NAME` | `fundbridge` |

Never commit `.env` - it is listed in `.gitignore`.

## 4. Create the MongoDB collections
```bash
python database/mongo_setup.py
```
Creates `campaign_updates`, `notifications` and `activity_logs` with `$jsonSchema` validators and indexes. Safe to run again.

## 5. (Optional) Copy existing local data to the cloud
Only needed if you already have data in a local MySQL `fundbridge` database. Both scripts only **read** the local database.
```bash
python database/migrate_mysql_to_cloud.py
python database/migrate_to_mongo.py
```
- `migrate_mysql_to_cloud.py` uses `mysqldump` to copy the 9 tables and 2 views to TiDB Cloud (keeps the same ids) and prints a local vs cloud row-count table.
- `migrate_to_mongo.py` copies the old `campaign_updates` and `notifications` rows to MongoDB (old ids kept as `mysql_update_id` / `mysql_notification_id`; running it twice does not create duplicates).

## 6. Test the connections
```bash
python test_db.py
```
Shows the MySQL host and tables, then pings MongoDB and lists collections with document counts.

## 7. Run the Flask app
```bash
python run.py
```
Open `http://127.0.0.1:5000/`.

## 8. Database design overview
MySQL (TiDB Cloud) - 9 tables:
1. `users`
2. `categories`
3. `user_interests`
4. `startups`
5. `campaigns`
6. `contributions`
7. `transactions`
8. `milestones`
9. `fund_utilization`

MongoDB (Atlas) - 3 collections:
1. `campaign_updates`
2. `notifications`
3. `activity_logs`

SQL queries: `database/queries.sql`, `FundBridge_Master_SQ.sql`. MongoDB queries: `database/mongo_queries.js`.

### Important business rules
- Campaign approval status and fundraising status are separate concepts.
- Only contributions with a successful transaction count toward collected funds.
- Every contribution has one transaction record.
- A campaign's milestone allocations must not exceed its funding goal.
- A utilization record must refer to a milestone belonging to the same campaign.
- Application-level checks are required for rules that compare values across multiple rows/tables.
- Demo transaction records do not represent real payments.

## 9. Sample login accounts
The seed file creates demonstration users with a temporary password hash marker. To avoid distributing a predictable shared password, the Flask app does not provide seeded-user login credentials. Register a new account through the application to test authentication.

## 10. Development checklist
- [x] Relational schema and foreign keys
- [x] Seed data for initial demonstration
- [x] Reporting and join queries
- [x] Flask database connection and basic pages
- [ ] Full role-specific dashboards
- [ ] Contribution workflow with transaction-safe updates
- [x] Admin campaign approval interface
- [x] Milestone and utilization management screens
- [x] Notification screens (MongoDB)
- [x] Admin activity log (MongoDB)
- [ ] Recommendation logic
- [ ] Complete automated tests and final report screenshots

See `documentation/DEVELOPMENT_PLAN.md` for the planned order.
