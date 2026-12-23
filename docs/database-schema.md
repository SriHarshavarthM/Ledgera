# Database Schema & ER Diagram

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--|| USER_PREFERENCES : has
    USERS ||--o{ SESSIONS : owns
    USERS ||--o{ PASSWORD_RESET_TOKENS : requests
    USERS ||--o{ CATEGORIES : defines
    USERS ||--o{ TRANSACTIONS : records
    USERS ||--o{ BUDGETS : sets
    CATEGORIES ||--o{ TRANSACTIONS : classifies
    CATEGORIES ||--o{ BUDGETS : caps

    USERS {
        int id PK
        string email UK
        string full_name
        string password_hash
        bool is_active
        datetime created_at
        datetime updated_at
    }

    USER_PREFERENCES {
        int id PK
        int user_id FK, UK
        string currency_code
        string timezone
        int budget_warning_threshold
        datetime created_at
        datetime updated_at
    }

    SESSIONS {
        int id PK
        int user_id FK
        string token_hash UK
        string csrf_token_hash
        string user_agent
        string ip_address
        datetime expires_at
        datetime last_seen_at
        datetime revoked_at
        datetime created_at
    }

    PASSWORD_RESET_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime used_at
        datetime created_at
    }

    CATEGORIES {
        int id PK
        int user_id FK
        string name
        string type
        string color
        bool is_default
        datetime created_at
        datetime updated_at
    }

    TRANSACTIONS {
        int id PK
        int user_id FK
        int category_id FK
        string title
        numeric amount
        string type
        date transaction_date
        string description
        bool is_recurring
        string recurrence_interval
        string idempotency_key
        datetime created_at
        datetime updated_at
    }

    BUDGETS {
        int id PK
        int user_id FK
        int category_id FK "nullable = overall"
        int year
        int month
        numeric amount
        int warning_threshold
        datetime created_at
        datetime updated_at
    }
```

## Relationships & Integrity Constraints

- **`users` -> `user_preferences` (1:1)**: Created automatically on registration with defaults (`USD`, `UTC`, warning threshold `80%`).
- **`users` -> `sessions` (1:N)**: Only SHA-256 hashes of opaque session tokens are persisted. Revoking a session sets `revoked_at`.
- **`users` -> `password_reset_tokens` (1:N)**: Single-use SHA-256-hashed tokens with short expiry. Using one invalidates active sessions.
- **`users` -> `categories` (1:N)**: Unique constraint on `(user_id, name, type)` prevents duplicate category names per user/type.
- **`users` -> `transactions` (1:N)**:
  - `amount` stored as `Numeric(14, 2)` with `CHECK (amount > 0)`.
  - `type` constrained to `income` or `expense`.
  - Optional `idempotency_key` unique per `(user_id, idempotency_key)` prevents duplicate form submissions.
  - Indexed on `(user_id, transaction_date)` and `(user_id, type, category_id)`.
- **`users` -> `budgets` (1:N)**:
  - `category_id = NULL` represents the **overall monthly budget**.
  - `category_id != NULL` represents a **category-wise monthly budget**.
  - `amount` stored as `Numeric(14, 2)` with `CHECK (amount > 0)`.
  - `month` constrained to `1..12`; `warning_threshold` constrained to `1..100`.
  - Application & unique constraints ensure at most one overall budget and one budget per category per `(user_id, year, month)`.

## Database Migrations

Migrations live in `database/migrations/` and are managed by Alembic (`backend/alembic.ini`).

```bash
cd backend
alembic upgrade head
```

## Backup & Recovery (PostgreSQL Production)

```bash
# Daily logical backup
pg_dump -U ledgera_user -Fc -f backup_$(date +%F).dump ledgera_db

# Restore into a fresh database
pg_restore -U ledgera_user -d ledgera_db --clean --if-exists backup_YYYY-MM-DD.dump
```

In production, run the application under a least-privilege PostgreSQL role that has only `SELECT`, `INSERT`, `UPDATE`, and `DELETE` on application tables (separate from the migration role that owns DDL).
