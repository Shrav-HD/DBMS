-- FundBridge relational schema (MySQL 8 / TiDB Cloud).
-- campaign_updates and notifications are stored in MongoDB (see database/mongo_setup.py).
-- On TiDB, run this once BEFORE creating tables so CHECK constraints are enforced:
--   SET GLOBAL tidb_enable_check_constraint = ON;
-- AUTO_ID_CACHE=1 keeps AUTO_INCREMENT ids sequential on TiDB (MySQL ignores it inside the comment).

CREATE DATABASE IF NOT EXISTS fundbridge
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE fundbridge;

SET FOREIGN_KEY_CHECKS = 0;
DROP VIEW IF EXISTS vw_campaign_utilization;
DROP VIEW IF EXISTS vw_campaign_fundraising;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS fund_utilization;
DROP TABLE IF EXISTS campaign_updates;
DROP TABLE IF EXISTS milestones;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS contributions;
DROP TABLE IF EXISTS campaigns;
DROP TABLE IF EXISTS startups;
DROP TABLE IF EXISTS user_interests;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  phone VARCHAR(20),
  role ENUM('admin','entrepreneur','contributor') NOT NULL DEFAULT 'contributor',
  account_status ENUM('active','suspended') NOT NULL DEFAULT 'active',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE categories (
  category_id INT AUTO_INCREMENT PRIMARY KEY,
  category_name VARCHAR(80) NOT NULL UNIQUE,
  description VARCHAR(255)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE user_interests (
  user_id INT NOT NULL,
  category_id INT NOT NULL,
  PRIMARY KEY (user_id, category_id),
  CONSTRAINT fk_interest_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_interest_category FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE startups (
  startup_id INT AUTO_INCREMENT PRIMARY KEY,
  owner_user_id INT NOT NULL,
  startup_name VARCHAR(120) NOT NULL,
  description TEXT NOT NULL,
  website_url VARCHAR(255),
  founded_year YEAR,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_startup_owner FOREIGN KEY (owner_user_id) REFERENCES users(user_id)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE campaigns (
  campaign_id INT AUTO_INCREMENT PRIMARY KEY,
  startup_id INT NOT NULL,
  category_id INT NOT NULL,
  title VARCHAR(160) NOT NULL,
  summary VARCHAR(500) NOT NULL,
  funding_goal DECIMAL(12,2) NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  approval_status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  campaign_status ENUM('draft','active','successful','unsuccessful','cancelled') NOT NULL DEFAULT 'draft',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_campaign_startup FOREIGN KEY (startup_id) REFERENCES startups(startup_id),
  CONSTRAINT fk_campaign_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
  CONSTRAINT chk_campaign_goal CHECK (funding_goal > 0),
  CONSTRAINT chk_campaign_dates CHECK (end_date >= start_date),
  INDEX idx_campaign_approval_deadline (approval_status, end_date),
  INDEX idx_campaign_category_status (category_id, campaign_status)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE contributions (
  contribution_id INT AUTO_INCREMENT PRIMARY KEY,
  campaign_id INT NOT NULL,
  contributor_user_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  message VARCHAR(500),
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_contribution_campaign FOREIGN KEY (campaign_id) REFERENCES campaigns(campaign_id),
  CONSTRAINT fk_contribution_user FOREIGN KEY (contributor_user_id) REFERENCES users(user_id),
  CONSTRAINT chk_contribution_amount CHECK (amount > 0),
  INDEX idx_contribution_campaign (campaign_id),
  INDEX idx_contribution_contributor (contributor_user_id)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE transactions (
  transaction_id INT AUTO_INCREMENT PRIMARY KEY,
  contribution_id INT NOT NULL UNIQUE,
  transaction_reference VARCHAR(50) NOT NULL UNIQUE,
  payment_method ENUM('UPI','CARD','NET_BANKING','DEMO') NOT NULL DEFAULT 'DEMO',
  transaction_status ENUM('pending','success','failed','refunded') NOT NULL DEFAULT 'pending',
  processed_at TIMESTAMP NULL,
  CONSTRAINT fk_transaction_contribution FOREIGN KEY (contribution_id) REFERENCES contributions(contribution_id) ON DELETE CASCADE,
  INDEX idx_transaction_status (transaction_status)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE milestones (
  milestone_id INT AUTO_INCREMENT PRIMARY KEY,
  campaign_id INT NOT NULL,
  milestone_title VARCHAR(150) NOT NULL,
  description TEXT,
  allocated_amount DECIMAL(12,2) NOT NULL,
  target_date DATE,
  milestone_status ENUM('planned','in_progress','completed','delayed') NOT NULL DEFAULT 'planned',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_milestone_campaign FOREIGN KEY (campaign_id) REFERENCES campaigns(campaign_id) ON DELETE CASCADE,
  CONSTRAINT chk_milestone_allocation CHECK (allocated_amount > 0),
  INDEX idx_milestone_campaign (campaign_id)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE TABLE fund_utilization (
  utilization_id INT AUTO_INCREMENT PRIMARY KEY,
  campaign_id INT NOT NULL,
  milestone_id INT NOT NULL,
  recorded_by INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  expense_description VARCHAR(500) NOT NULL,
  expense_date DATE NOT NULL,
  receipt_reference VARCHAR(255),
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_utilization_campaign FOREIGN KEY (campaign_id) REFERENCES campaigns(campaign_id),
  CONSTRAINT fk_utilization_milestone FOREIGN KEY (milestone_id) REFERENCES milestones(milestone_id),
  CONSTRAINT fk_utilization_user FOREIGN KEY (recorded_by) REFERENCES users(user_id),
  CONSTRAINT chk_utilization_amount CHECK (amount > 0),
  INDEX idx_utilization_campaign_date (campaign_id, expense_date)
) ENGINE=InnoDB /*T![auto_id_cache] AUTO_ID_CACHE=1 */;

CREATE OR REPLACE VIEW vw_campaign_fundraising AS
SELECT c.campaign_id, c.title, c.funding_goal, c.approval_status, c.campaign_status,
       COALESCE(SUM(CASE WHEN t.transaction_status = 'success' THEN co.amount ELSE 0 END), 0) AS collected_amount,
       COUNT(CASE WHEN t.transaction_status = 'success' THEN 1 END) AS successful_contributions
FROM campaigns c
LEFT JOIN contributions co ON co.campaign_id = c.campaign_id
LEFT JOIN transactions t ON t.contribution_id = co.contribution_id
GROUP BY c.campaign_id, c.title, c.funding_goal, c.approval_status, c.campaign_status;

CREATE OR REPLACE VIEW vw_campaign_utilization AS
SELECT c.campaign_id, c.title,
       COALESCE(SUM(fu.amount), 0) AS utilized_amount
FROM campaigns c
LEFT JOIN fund_utilization fu ON fu.campaign_id = c.campaign_id
GROUP BY c.campaign_id, c.title;
