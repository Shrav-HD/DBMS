// =============================================================
// FundBridge - MongoDB queries (run in mongosh)
//   mongosh "<your MONGO_URI>" --file database/mongo_queries.js
// or paste the queries one by one into mongosh / Atlas Data Explorer.
//
// Collections: campaign_updates, notifications, activity_logs
// campaign_id, posted_by and user_id hold MySQL ids
// (campaigns.campaign_id and users.user_id in TiDB Cloud).
// =============================================================

use("fundbridge");


// -------------------------------------------------------------
// M1. (replaces SQL Q11) All campaign updates, newest first.
// SQL: SELECT ... FROM campaign_updates ORDER BY posted_at DESC;
// Campaign title and author name come from MySQL using campaign_id / posted_by.
// -------------------------------------------------------------
db.campaign_updates.find(
  {},
  { _id: 0, campaign_id: 1, posted_by: 1, update_title: 1, posted_at: 1 }
).sort({ posted_at: -1 });


// -------------------------------------------------------------
// M2. Updates of one campaign (used by the public updates page).
// SQL: SELECT update_id, update_title, update_content, posted_at
//      FROM campaign_updates WHERE campaign_id = 1 ORDER BY posted_at DESC;
// Uses index { campaign_id: 1, posted_at: -1 }.
// -------------------------------------------------------------
db.campaign_updates.find({ campaign_id: 1 }).sort({ posted_at: -1 });


// -------------------------------------------------------------
// M3. Notifications of one user (used by the notifications page).
// SQL: SELECT notification_id, notification_text, is_read, created_at
//      FROM notifications WHERE user_id = 4 ORDER BY created_at DESC;
// -------------------------------------------------------------
db.notifications.find({ user_id: 4 }).sort({ created_at: -1 });


// -------------------------------------------------------------
// M4. Unread notifications of one user.
// Uses index { user_id: 1, is_read: 1, created_at: -1 }.
// -------------------------------------------------------------
db.notifications.find({ user_id: 4, is_read: false }).sort({ created_at: -1 });


// -------------------------------------------------------------
// M5. Mark all notifications of a user as read.
// SQL: UPDATE notifications SET is_read = TRUE WHERE user_id = 4;
// -------------------------------------------------------------
// db.notifications.updateMany({ user_id: 4, is_read: false }, { $set: { is_read: true } });


// =============================================================
// Aggregation examples
// =============================================================

// A1. Number of updates per campaign (with date of the latest update)
// SQL idea: SELECT campaign_id, COUNT(*), MAX(posted_at) FROM campaign_updates GROUP BY campaign_id;
db.campaign_updates.aggregate([
  { $group: {
      _id: "$campaign_id",
      total_updates: { $sum: 1 },
      latest_update: { $max: "$posted_at" }
  } },
  { $sort: { total_updates: -1 } }
]);


// A2. Unread notifications per user
// SQL idea: SELECT user_id, COUNT(*) FROM notifications WHERE is_read = FALSE GROUP BY user_id;
db.notifications.aggregate([
  { $match: { is_read: false } },
  { $group: { _id: "$user_id", unread_count: { $sum: 1 } } },
  { $sort: { unread_count: -1 } }
]);


// A3. Notifications grouped by type
db.notifications.aggregate([
  { $group: { _id: "$type", total: { $sum: 1 } } },
  { $sort: { total: -1 } }
]);


// A4. Activity count by action (same pipeline as the /admin/activity page)
db.activity_logs.aggregate([
  { $group: { _id: "$action", total: { $sum: 1 } } },
  { $sort: { total: -1 } }
]);


// A5. Failed logins per day (useful for security monitoring)
db.activity_logs.aggregate([
  { $match: { action: "login_failed" } },
  { $group: {
      _id: { $dateToString: { format: "%Y-%m-%d", date: "$created_at" } },
      failed_logins: { $sum: 1 }
  } },
  { $sort: { _id: -1 } }
]);


// A6. Latest 100 activity logs (same as the /admin/activity table)
db.activity_logs.find().sort({ created_at: -1 }).limit(100);
