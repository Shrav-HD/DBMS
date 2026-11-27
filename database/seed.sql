USE fundbridge;

INSERT INTO categories (category_name, description) VALUES
('Technology','Software, electronics and digital products'),
('Healthcare','Health and medical innovation'),
('Education','Learning and education initiatives'),
('Environment','Sustainability and clean technology'),
('Agriculture','Agriculture and food innovation'),
('Social Impact','Community-focused solutions');

-- These accounts are database demonstration records only.
-- password_hash is deliberately non-login placeholder data.
INSERT INTO users (full_name,email,password_hash,phone,role) VALUES
('FundBridge Admin','admin@fundbridge.demo','NOT_FOR_LOGIN','9000000001','admin'),
('Aarav Mehta','aarav@fundbridge.demo','NOT_FOR_LOGIN','9000000002','entrepreneur'),
('Diya Shah','diya@fundbridge.demo','NOT_FOR_LOGIN','9000000003','entrepreneur'),
('Kabir Patil','kabir@fundbridge.demo','NOT_FOR_LOGIN','9000000004','contributor'),
('Anaya Rao','anaya@fundbridge.demo','NOT_FOR_LOGIN','9000000005','contributor'),
('Ishaan Kulkarni','ishaan@fundbridge.demo','NOT_FOR_LOGIN','9000000006','contributor'),
('Meera Joshi','meera@fundbridge.demo','NOT_FOR_LOGIN','9000000007','contributor'),
('Rohan Das','rohan@fundbridge.demo','NOT_FOR_LOGIN','9000000008','contributor'),
('Sara Khan','sara@fundbridge.demo','NOT_FOR_LOGIN','9000000009','contributor'),
('Vivaan Nair','vivaan@fundbridge.demo','NOT_FOR_LOGIN','9000000010','contributor');

INSERT INTO user_interests (user_id,category_id) VALUES
(4,1),(4,4),(5,2),(5,3),(6,1),(7,5),(8,4),(9,6),(10,3);

INSERT INTO startups (owner_user_id,startup_name,description,website_url,founded_year) VALUES
(2,'AgriSense Labs','Affordable sensor-based insights for small farms.',NULL,2025),
(3,'LearnLoop','Interactive learning tools for underserved learners.',NULL,2024),
(2,'ReNew Materials','A concept for converting local waste into reusable material.',NULL,2026);

INSERT INTO campaigns (startup_id,category_id,title,summary,funding_goal,start_date,end_date,approval_status,campaign_status) VALUES
(1,5,'Smart Irrigation Starter Kit','Build and pilot a low-cost soil moisture based irrigation kit.',150000,'2026-10-01','2027-02-28','approved','active'),
(2,3,'LearnLoop Digital Classroom','Develop and test accessible digital classroom content.',100000,'2026-10-10','2027-03-15','approved','active'),
(3,4,'Community Recycling Pilot','Test a small-scale waste sorting and reuse pilot.',200000,'2026-11-01','2027-04-30','pending','draft');

INSERT INTO contributions (campaign_id,contributor_user_id,amount,message) VALUES
(1,4,5000,'Wishing you success'),
(1,5,2500,'Great idea'),
(1,6,10000,'Happy to support'),
(2,4,4000,'All the best'),
(2,7,6000,'Keep going'),
(2,8,3000,'For accessible learning'),
(3,9,2000,'Looking forward to the pilot');

INSERT INTO transactions (contribution_id,transaction_reference,payment_method,transaction_status,processed_at) VALUES
(1,'FB-DEMO-0001','DEMO','success',NOW()),
(2,'FB-DEMO-0002','DEMO','success',NOW()),
(3,'FB-DEMO-0003','DEMO','pending',NULL),
(4,'FB-DEMO-0004','DEMO','success',NOW()),
(5,'FB-DEMO-0005','DEMO','success',NOW()),
(6,'FB-DEMO-0006','DEMO','failed',NOW()),
(7,'FB-DEMO-0007','DEMO','pending',NULL);

INSERT INTO milestones (campaign_id,milestone_title,description,allocated_amount,target_date,milestone_status) VALUES
(1,'Prototype design','Prepare circuit and enclosure design.',25000,'2026-12-15','in_progress'),
(1,'Pilot production','Assemble and test pilot kits.',65000,'2027-01-31','planned'),
(1,'Field testing','Test kits with pilot users.',40000,'2027-02-20','planned'),
(2,'Content planning','Prepare lesson structure and learning goals.',20000,'2026-12-20','in_progress'),
(2,'Platform prototype','Build the first classroom prototype.',50000,'2027-02-10','planned'),
(2,'Pilot evaluation','Collect feedback and improve content.',20000,'2027-03-10','planned'),
(3,'Collection setup','Prepare collection and sorting points.',50000,'2027-12-15','planned');

-- campaign_updates sample data now lives in MongoDB (database/migrate_to_mongo.py).

INSERT INTO fund_utilization (campaign_id,milestone_id,recorded_by,amount,expense_description,expense_date,receipt_reference) VALUES
(1,1,2,3500,'Prototype components for initial testing.','2026-11-05','DEMO-RECEIPT-001'),
(2,4,3,1800,'Learning content planning materials.','2026-11-08','DEMO-RECEIPT-002');

-- notifications sample data now lives in MongoDB (database/migrate_to_mongo.py).
