USE fundbridge;

-- Q1. Display campaigns with startup and category details.
SELECT c.campaign_id, c.title, s.startup_name, cat.category_name, c.funding_goal
FROM campaigns c
JOIN startups s ON c.startup_id = s.startup_id
JOIN categories cat ON c.category_id = cat.category_id;

-- Q2. Show collected amount for each campaign (successful transactions only).
SELECT * FROM vw_campaign_fundraising;

-- Q3. Show campaign progress percentage.
SELECT campaign_id, title, funding_goal, collected_amount,
       ROUND((collected_amount / NULLIF(funding_goal,0))*100,2) AS progress_percent
FROM vw_campaign_fundraising;

-- Q4. Find contributors and their successful contribution totals.
SELECT u.user_id, u.full_name, SUM(co.amount) AS total_contributed
FROM users u
JOIN contributions co ON co.contributor_user_id = u.user_id
JOIN transactions t ON t.contribution_id = co.contribution_id
WHERE t.transaction_status = 'success'
GROUP BY u.user_id, u.full_name
ORDER BY total_contributed DESC;

-- Q5. Count successful contributions per campaign.
SELECT c.title, COUNT(t.transaction_id) AS successful_count
FROM campaigns c
LEFT JOIN contributions co ON co.campaign_id = c.campaign_id
LEFT JOIN transactions t ON t.contribution_id = co.contribution_id
 AND t.transaction_status = 'success'
GROUP BY c.campaign_id, c.title;

-- Q6. Show milestones and expenditure recorded against each milestone.
SELECT c.title AS campaign, m.milestone_title, m.allocated_amount,
       COALESCE(SUM(fu.amount),0) AS spent_amount
FROM campaigns c
JOIN milestones m ON m.campaign_id = c.campaign_id
LEFT JOIN fund_utilization fu ON fu.milestone_id = m.milestone_id
GROUP BY c.campaign_id, c.title, m.milestone_id, m.milestone_title, m.allocated_amount;

-- Q7. Compare campaign funds collected and funds utilized.
SELECT f.campaign_id, f.title, f.collected_amount,
       COALESCE(v.utilized_amount,0) AS utilized_amount,
       f.collected_amount - COALESCE(v.utilized_amount,0) AS remaining_after_recorded_expenses
FROM vw_campaign_fundraising f
LEFT JOIN vw_campaign_utilization v ON v.campaign_id = f.campaign_id;

-- Q8. Find campaigns that have not yet reached their goal.
SELECT campaign_id, title, funding_goal, collected_amount
FROM vw_campaign_fundraising
WHERE collected_amount < funding_goal;

-- Q9. List campaigns by category and number of campaigns.
SELECT cat.category_name, COUNT(c.campaign_id) AS campaign_count
FROM categories cat
LEFT JOIN campaigns c ON c.category_id = cat.category_id
GROUP BY cat.category_id, cat.category_name
ORDER BY campaign_count DESC;

-- Q10. Show pending transactions for administrative monitoring.
SELECT t.transaction_reference, co.amount, c.title, u.full_name, t.transaction_status
FROM transactions t
JOIN contributions co ON co.contribution_id = t.contribution_id
JOIN campaigns c ON c.campaign_id = co.campaign_id
JOIN users u ON u.user_id = co.contributor_user_id
WHERE t.transaction_status = 'pending';

-- NOTE: campaign_updates data is now stored in MongoDB.
-- See database/mongo_queries.js for the MongoDB version of this query (Q11).
-- Q11. Show campaign updates with author names.
SELECT c.title, cu.update_title, u.full_name AS posted_by, cu.posted_at
FROM campaign_updates cu
JOIN campaigns c ON c.campaign_id = cu.campaign_id
JOIN users u ON u.user_id = cu.posted_by
ORDER BY cu.posted_at DESC;

-- Q12. Show campaigns with milestone allocation totals.
SELECT c.title, c.funding_goal, COALESCE(SUM(m.allocated_amount),0) AS allocated_total
FROM campaigns c
LEFT JOIN milestones m ON m.campaign_id = c.campaign_id
GROUP BY c.campaign_id, c.title, c.funding_goal;

-- Q13. Show contributors interested in Technology.
SELECT DISTINCT u.full_name, u.email
FROM users u
JOIN user_interests ui ON ui.user_id = u.user_id
JOIN categories cat ON cat.category_id = ui.category_id
WHERE cat.category_name = 'Technology';

-- Q14. Find startups and the number of campaigns they have created.
SELECT s.startup_name, COUNT(c.campaign_id) AS campaign_count
FROM startups s
LEFT JOIN campaigns c ON c.startup_id = s.startup_id
GROUP BY s.startup_id, s.startup_name;

-- Q15. Display expenses in date order with campaign and milestone names.
SELECT fu.expense_date, c.title, m.milestone_title, fu.amount, fu.expense_description
FROM fund_utilization fu
JOIN campaigns c ON c.campaign_id = fu.campaign_id
JOIN milestones m ON m.milestone_id = fu.milestone_id
ORDER BY fu.expense_date DESC;

-- Q16. Check the query plan for the campaign contributions index.
EXPLAIN SELECT contribution_id, amount
FROM contributions
WHERE campaign_id = 1;
