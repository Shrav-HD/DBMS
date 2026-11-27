
-- ============================================================
-- PROJECT: FundBridge
-- Smart & Transparent Crowdfunding Platform for Startups
-- DBMS: MySQL
-- ============================================================


-- ============================================================
-- SECTION 1: DATABASE SETUP
-- Purpose: Select the FundBridge database for executing queries
-- ============================================================

USE fundbridge;

-- Verify the selected database
SELECT DATABASE();

-- Verify that the tables exist
SHOW TABLES;

-- ============================================================
-- SECTION 2: TABLE STRUCTURE & SCHEMA VERIFICATION
-- Purpose: Inspect the structure of the FundBridge database
-- ============================================================

-- 2.1 List all tables in FundBridge
SHOW TABLES;


-- 2.2 Display table names and storage engines
SELECT
    TABLE_NAME,
    ENGINE,
    TABLE_ROWS
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA = 'fundbridge'
ORDER BY TABLE_NAME;


-- 2.3 Display all columns of all tables
SELECT
    TABLE_NAME,
    COLUMN_NAME,
    COLUMN_TYPE,
    IS_NULLABLE,
    COLUMN_KEY,
    EXTRA
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'fundbridge'
ORDER BY TABLE_NAME, ORDINAL_POSITION;


-- 2.4 Display primary key columns
SELECT
    TABLE_NAME,
    COLUMN_NAME,
    CONSTRAINT_NAME
FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'fundbridge'
  AND CONSTRAINT_NAME = 'PRIMARY'
ORDER BY TABLE_NAME;


-- 2.5 Display foreign key relationships
SELECT
    TABLE_NAME,
    COLUMN_NAME,
    CONSTRAINT_NAME,
    REFERENCED_TABLE_NAME,
    REFERENCED_COLUMN_NAME
FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'fundbridge'
  AND REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY TABLE_NAME, COLUMN_NAME;

-- ============================================================
-- SECTION 3: DATA VERIFICATION & SAMPLE RECORDS
-- Purpose: Verify stored data and inspect sample records
-- ============================================================


-- 3.1 Verify registered users
SELECT * 
FROM users
LIMIT 5;


-- 3.2 Verify startup records
SELECT *
FROM startups
LIMIT 5;


-- 3.3 Verify campaign records
SELECT *
FROM campaigns
LIMIT 5;


-- 3.4 Verify contribution records
SELECT *
FROM contributions
LIMIT 5;


-- 3.5 Verify transaction records
SELECT *
FROM transactions
LIMIT 5;


-- 3.6 Count total registered users
SELECT COUNT(*) AS total_users
FROM users;


-- 3.7 Count total startups
SELECT COUNT(*) AS total_startups
FROM startups;


-- 3.8 Count total campaigns
SELECT COUNT(*) AS total_campaigns
FROM campaigns;


-- 3.9 Count total contributions
SELECT COUNT(*) AS total_contributions
FROM contributions;


-- 3.10 Count total transactions
SELECT COUNT(*) AS total_transactions
FROM transactions;

-- ============================================================
-- SECTION 4: CRUD OPERATIONS
-- Purpose: Demonstrate Create, Read, Update and Delete operations
-- ============================================================


-- ------------------------------------------------------------
-- 4.1 READ OPERATION (SELECT)
-- ------------------------------------------------------------

-- Retrieve all registered users
SELECT *
FROM users;


-- Retrieve all startups
SELECT *
FROM startups;


-- Retrieve all campaigns
SELECT *
FROM campaigns;


-- Retrieve approved campaigns
SELECT *
FROM campaigns
WHERE approval_status = 'approved';


-- Retrieve active campaigns
SELECT *
FROM campaigns
WHERE campaign_status = 'active';


-- Retrieve all contributions
SELECT *
FROM contributions;


-- Retrieve all transactions
SELECT *
FROM transactions;


-- ------------------------------------------------------------
-- 4.2 CREATE, UPDATE AND DELETE
-- ------------------------------------------------------------
-- These operations will be documented using safe examples
-- after verifying the actual table structure.
--
-- IMPORTANT:
-- Do not execute INSERT, UPDATE or DELETE examples directly
-- on the working FundBridge database without verification.
--
-- CREATE  = INSERT
-- READ    = SELECT
-- UPDATE  = UPDATE
-- DELETE  = DELETE
-- ============================================================
-- ============================================================
-- SECTION 5: CRUD OPERATIONS - CREATE (INSERT)
-- Purpose: Demonstrate insertion of new records
-- ============================================================

-- 5.1 CREATE OPERATION
-- INSERT is used to add new records into a table.

-- Example: Insert a new category
-- (Demonstration query only - do not execute directly)

-- INSERT INTO categories (category_name)
-- VALUES ('Technology');

-- 5.2 Verify inserted records
SELECT *
FROM categories;

-- ============================================================
-- ============================================================
-- SECTION 6: CRUD OPERATIONS - UPDATE
-- Purpose: Demonstrate modification of existing records
-- ============================================================

-- 6.1 UPDATE OPERATION
-- UPDATE is used to modify existing records in a table.

-- Example: Update the status of a campaign
-- (Demonstration query only - do not execute directly)

-- UPDATE campaigns
-- SET campaign_status = 'cancelled'
-- WHERE campaign_id = 1;

-- 6.2 Verify campaign records
SELECT
    campaign_id,
    title,
    approval_status,
    campaign_status
FROM campaigns
ORDER BY campaign_id;

-- ============================================================
-- ============================================================
-- SECTION 7: CRUD OPERATIONS - DELETE
-- Purpose: Demonstrate deletion of records
-- ============================================================

-- 7.1 DELETE OPERATION
-- DELETE is used to remove records from a table.

-- Example: Delete a campaign record
-- (Demonstration query only - do not execute directly)

-- DELETE FROM campaigns
-- WHERE campaign_id = 7;

-- 7.2 Verify campaign records after deletion
SELECT
    campaign_id,
    title,
    approval_status,
    campaign_status
FROM campaigns
ORDER BY campaign_id;
-- ============================================================
-- SECTION 8: JOIN QUERIES
-- Purpose: Retrieve related data from multiple tables
-- ============================================================

-- 8.1 INNER JOIN
-- Display campaigns along with their startup names

SELECT
    c.campaign_id,
    c.title AS campaign_title,
    s.startup_name,
    c.funding_goal,
    c.approval_status,
    c.campaign_status
FROM campaigns c
INNER JOIN startups s
    ON c.startup_id = s.startup_id
ORDER BY c.campaign_id;

-- ============================================================

-- ============================================================
SELECT
    campaign_id,
    title,
    approval_status,
    campaign_status
FROM campaigns
WHERE campaign_id = 1;
-- ============================================================
-- SECTION 8: JOIN QUERIES
-- Purpose: Retrieve related data from multiple tables
-- ============================================================

-- 8.1 INNER JOIN
-- Display campaigns along with their startup names

SELECT
    c.campaign_id,
    c.title AS campaign_title,
    s.startup_name,
    c.funding_goal,
    c.approval_status,
    c.campaign_status
FROM campaigns c
INNER JOIN startups s
    ON c.startup_id = s.startup_id
ORDER BY c.campaign_id;

-- ============================================================