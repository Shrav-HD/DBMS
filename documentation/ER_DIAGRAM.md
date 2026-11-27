# FundBridge ER Diagram

Paste the Mermaid code below into a Mermaid-compatible Markdown preview or Mermaid Live Editor to render the ER diagram.

```mermaid
erDiagram
    USERS ||--o{ STARTUPS : owns
    USERS ||--o{ CONTRIBUTIONS : makes
    USERS ||--o{ CAMPAIGN_UPDATES : posts
    USERS ||--o{ FUND_UTILIZATION : records
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ USER_INTERESTS : selects
    CATEGORIES ||--o{ USER_INTERESTS : contains
    CATEGORIES ||--o{ CAMPAIGNS : classifies
    STARTUPS ||--o{ CAMPAIGNS : launches
    CAMPAIGNS ||--o{ CONTRIBUTIONS : receives
    CONTRIBUTIONS ||--|| TRANSACTIONS : has
    CAMPAIGNS ||--o{ MILESTONES : defines
    CAMPAIGNS ||--o{ CAMPAIGN_UPDATES : publishes
    CAMPAIGNS ||--o{ FUND_UTILIZATION : tracks
    MILESTONES ||--o{ FUND_UTILIZATION : supports

    USERS {
      int user_id PK
      varchar full_name
      varchar email UK
      varchar password_hash
      enum role
    }
    CATEGORIES {
      int category_id PK
      varchar category_name UK
    }
    USER_INTERESTS {
      int user_id PK,FK
      int category_id PK,FK
    }
    STARTUPS {
      int startup_id PK
      int owner_user_id FK
      varchar startup_name
      text description
    }
    CAMPAIGNS {
      int campaign_id PK
      int startup_id FK
      int category_id FK
      decimal funding_goal
      enum approval_status
      enum campaign_status
    }
    CONTRIBUTIONS {
      int contribution_id PK
      int campaign_id FK
      int contributor_user_id FK
      decimal amount
    }
    TRANSACTIONS {
      int transaction_id PK
      int contribution_id FK,UK
      varchar transaction_reference UK
      enum transaction_status
    }
    MILESTONES {
      int milestone_id PK
      int campaign_id FK
      decimal allocated_amount
      enum milestone_status
    }
    CAMPAIGN_UPDATES {
      int update_id PK
      int campaign_id FK
      int posted_by FK
    }
    FUND_UTILIZATION {
      int utilization_id PK
      int campaign_id FK
      int milestone_id FK
      int recorded_by FK
      decimal amount
    }
    NOTIFICATIONS {
      int notification_id PK
      int user_id FK
      boolean is_read
    }
```

## Relationship notes
- One user can own multiple startups; each startup has one owner.
- One startup can launch multiple campaigns.
- One category can classify multiple campaigns.
- Users and categories have a many-to-many relationship through `user_interests`.
- Each contribution belongs to one campaign and one contributor.
- Each contribution has at most one transaction; the unique foreign key enforces one transaction per contribution.
- A campaign can contain multiple milestones and updates.
- Fund-utilization entries reference a campaign, a milestone, and the user who recorded the expense.
