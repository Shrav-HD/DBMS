# FundBridge System Architecture

```mermaid
flowchart TD
    A[Contributor / Entrepreneur / Admin] --> B[Web Browser]
    B --> C[HTML, CSS and JavaScript]
    C --> D[Flask Application]
    D --> E[Authentication and Role Checks]
    D --> F[Application Modules]
    F --> G[MySQL Connector]
    F --> M[PyMongo - one shared MongoClient]
    G -->|TLS| H[(TiDB Cloud - MySQL<br/>users, campaigns, contributions,<br/>transactions, milestones, expenses)]
    M -->|TLS| N[(MongoDB Atlas<br/>campaign_updates, notifications,<br/>activity_logs)]
    H --> I[Reports, Campaign Progress and Utilization]
    N --> J[Update feed, Notifications, Activity log]
    I --> D
    J --> D
    D --> B
```

## Layers
1. **Presentation layer:** browser pages built with HTML, CSS and JavaScript.
2. **Application layer:** Flask routes and Python functions for validation, sessions and business rules.
3. **Database access layer:**
   - `backend/db_connection.py` - MySQL Connector/Python with parameterized SQL statements (SSL through `DB_SSL_CA`).
   - `backend/mongo_connection.py` - one shared `MongoClient` created once for the whole app; `get_mongo_db()` returns the database.
   - `backend/activity_log.py` - `log_activity(action, details)` writes to `activity_logs` and never breaks the main action.
4. **Database layer:**
   - MySQL (TiDB Cloud): 9 tables, relationships, constraints, indexes and 2 views.
   - MongoDB (Atlas): 3 collections with `$jsonSchema` validators and indexes.

## How the two databases work together
- **Posting a campaign update:** ownership is checked in MySQL -> the update is inserted into MongoDB `campaign_updates` -> contributors with a successful transaction are found in MySQL -> one notification per contributor is inserted with `insert_many` into MongoDB `notifications`.
- **Admin approve / reject:** the campaign is updated in MySQL -> the owner is found in MySQL -> a `campaign_approved` / `campaign_rejected` notification is inserted into MongoDB.
- **Activity log:** important actions (login, contribute, approve, ...) are written to MongoDB `activity_logs`. The admin page `/admin/activity` shows the latest 100 logs and a "count by action" summary built with an aggregation pipeline.

## Security and integrity
- Store password hashes, never plain-text passwords. Passwords are never written to the activity log.
- All credentials are kept in `.env` (not committed to Git). `.env.example` lists the key names.
- Both cloud connections use TLS.
- Use Flask sessions and role checks for protected pages.
- Use parameterized SQL queries.
- Use database transactions for multi-step contribution processing.
- Never count pending, failed or refunded transactions as collected funds.
- Validate cross-table monetary rules in application logic within a transaction.
- Debug mode is controlled by `FLASK_DEBUG` in `.env` (off by default).
- The academic demo uses simulated payment statuses; no real payment is collected.
