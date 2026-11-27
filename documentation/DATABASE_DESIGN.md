# Database Architecture and Design Decisions

FundBridge uses a **hybrid design**: a relational database (MySQL on TiDB Cloud) for the core business data, and a document database (MongoDB Atlas) for feed-style and log data.

| Data | Stored in | Why |
|---|---|---|
| Users, startups, campaigns, contributions, transactions, milestones, fund utilization | MySQL (TiDB Cloud) | Strongly related records, money values, foreign keys, CHECK constraints, ACID transactions and SQL joins for reports |
| Campaign updates, notifications, activity logs | MongoDB (Atlas) | Append-heavy, read as a "feed" sorted by date, flexible content, no joins or money rules needed |

## Why MySQL?
MySQL is a relational DBMS suitable for this project because the platform contains strongly related records such as users, startups, campaigns, contributions, transactions, milestones and expenses. Primary keys, foreign keys, unique constraints, transactions, indexes and SQL joins support data integrity and reporting.

TiDB Cloud is MySQL-compatible, so the same SQL, `mysql-connector-python` code and MySQL Workbench work with it. Notes for TiDB:
- Tables with an AUTO_INCREMENT column use `AUTO_ID_CACHE=1` so ids stay sequential (1, 2, 3, ...).
- CHECK constraints are only enforced when `tidb_enable_check_constraint = ON` (set before the tables are created).
- Connections must use TLS, with the CA certificate in `certs/isrgrootx1.pem`.

## Why MongoDB?
- **campaign_updates** and **notifications** are written once and read as a list, newest first. A document per update / notification fits this naturally and a compound index serves the page query directly.
- **activity_logs** grow fast and each action has different details (a contribution has an amount, a suspension has a target user). A flexible `details` object is easier in a document than in a fixed SQL table.
- Keeping these high-volume collections out of MySQL keeps the relational tables small and focused on money and integrity.

## MySQL tables (9) and views (2)
| Table | Purpose |
|---|---|
| users | Stores account details and role |
| categories | Stores campaign categories |
| user_interests | Stores contributor category preferences |
| startups | Stores startup profiles and owners |
| campaigns | Stores fundraising campaigns and approval state |
| contributions | Stores contribution intent and amount |
| transactions | Stores demo payment outcome |
| milestones | Stores planned stages and allocations |
| fund_utilization | Stores campaign expenditure records |

Views: `vw_campaign_fundraising` (collected amount per campaign) and `vw_campaign_utilization` (spent amount per campaign).

## MongoDB collections (3)
Ids such as `campaign_id`, `posted_by` and `user_id` are **MySQL ids**. They link the documents to MySQL rows (the application checks ownership in MySQL before writing to MongoDB). Each collection has a `$jsonSchema` validator (see `database/mongo_setup.py`).

### campaign_updates
```json
{
  "_id": ObjectId("..."),
  "campaign_id": 1,            // int, MySQL campaigns.campaign_id
  "posted_by": 2,              // int, MySQL users.user_id
  "update_title": "Project kickoff",   // string, max 150
  "update_content": "Initial planning has started.",
  "posted_at": ISODate("2026-11-10T10:00:00Z"),
  "mysql_update_id": 1         // only on rows migrated from MySQL
}
```
Index: `{ campaign_id: 1, posted_at: -1 }`

### notifications
```json
{
  "_id": ObjectId("..."),
  "user_id": 4,                // int, MySQL users.user_id
  "notification_text": "New update posted for campaign: Smart Irrigation Starter Kit",  // max 500
  "type": "campaign_update",   // campaign_update | campaign_approved | campaign_rejected | general
  "campaign_id": 1,            // optional
  "is_read": false,
  "created_at": ISODate("2026-11-10T10:00:00Z"),
  "mysql_notification_id": 1   // only on rows migrated from MySQL
}
```
Index: `{ user_id: 1, is_read: 1, created_at: -1 }`

### activity_logs
```json
{
  "_id": ObjectId("..."),
  "user_id": 4,                // int or null (e.g. failed login)
  "role": "contributor",       // string or null
  "action": "contribute",
  "details": { "campaign_id": 1, "amount": 1500, "status": "success" },
  "ip_address": "127.0.0.1",
  "created_at": ISODate("2026-11-10T10:00:00Z")
}
```
Indexes: `{ created_at: -1 }` and `{ user_id: 1, created_at: -1 }`

Logged actions: register, login, login_failed, logout, add_startup, add_campaign, contribute, approve_campaign, reject_campaign, suspend_user, reactivate_user, add_milestone, add_expense, post_update. Passwords are never logged.

## Index justification
- `idx_campaign_approval_deadline (approval_status, end_date)`: supports admin queues and campaign deadline filtering.
- `idx_contribution_campaign (campaign_id)`: supports campaign-level contribution totals and details.
- `idx_contribution_contributor (contributor_user_id)`: supports a contributor's contribution history.
- `idx_utilization_campaign_date (campaign_id, expense_date)`: supports campaign expense summaries and date-wise reports.
- MongoDB `{campaign_id, posted_at}` and `{user_id, is_read, created_at}`: match the exact filter + sort of the updates and notifications pages.

The `EXPLAIN` statement in `database/queries.sql` can be used to inspect the query plan. Index usage depends on table size and the optimizer.

## Integrity decisions
- Foreign keys maintain valid relationships.
- Unique email and transaction reference constraints prevent duplicate identifiers.
- A unique `contribution_id` in transactions enforces at most one transaction row per contribution.
- Positive-value checks reject zero or negative amounts (enforced by TiDB and also validated in Flask).
- Cross-row rules (e.g. sum of milestone allocations <= campaign goal) cannot be safely enforced by a simple row-level CHECK. They must be checked by application logic, preferably inside a database transaction.
- MongoDB cannot enforce foreign keys to MySQL, so the Flask code always checks the campaign / user in MySQL before writing a MongoDB document.

## Query files
- `database/queries.sql` and `FundBridge_Master_SQ.sql`: SQL queries (MySQL / TiDB).
- `database/mongo_queries.js`: mongosh versions of the update / notification queries and aggregation examples.
