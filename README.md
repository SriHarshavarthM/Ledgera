# Ledgera — Secure Personal Expense & Budget Management System

Ledgera is a full-stack, security-first web application for managing personal income, expenses, monthly budgets, and financial reports. Built with **React (Vite)**, **FastAPI**, **SQLAlchemy 2.x**, **Alembic**, and **PostgreSQL** (with zero-setup SQLite support for local development and testing).

## Key Features

- **Secure Authentication & Session Management**
  - Registration, login, logout, forgot/reset password, and password change.
  - Passwords hashed with **Argon2id** (`argon2-cffi`).
  - Server-managed opaque sessions stored as **SHA-256 hashes** in the database.
  - `HttpOnly`, `SameSite=Lax` cookies (zero tokens in `localStorage`).
  - Double-submit **CSRF** protection (`ledgera_csrf` + `X-CSRF-Token`).
  - Active session listing and individual revocation in Settings.
  - Brute-force sliding-window rate limiting and user-enumeration protection.
- **Expense & Transaction Management**
  - Full CRUD with confirmation dialog on deletion.
  - Live search, filtering by type, category, date range, and amount range.
  - Sorting by date and amount with pagination.
  - Custom expense and income categories with color tags.
  - Idempotency key support to prevent duplicate submissions.
- **Income Management**
  - Dedicated view for income history, monthly/yearly totals, and recurring income tracking.
- **Interactive Dashboard**
  - Real-time DB-backed KPIs: monthly income, monthly expenses, available balance, remaining monthly budget, and highest spending category.
  - Interactive Recharts visualizations: 6-month Income vs. Expenses, Category Expense Distribution, and Daily Spending Trend.
- **Budget Management**
  - Overall monthly budget and category-wise budgets.
  - Configurable warning thresholds with visual statuses: **On track**, **Approaching limit**, and **Budget exceeded**.
- **Reports & Analytics**
  - Custom date-range financial summaries, savings rate, highest/lowest spending categories.
  - Formula-injection-safe **CSV export**.

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite 6, React Router 6, Recharts, Lucide Icons, custom CSS design tokens |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| Database | PostgreSQL 16 (Docker/production), SQLite (local dev & automated tests) |
| Security | Argon2id, SHA-256 session tokens, CSRF protection, security headers/CSP, rate limiting |

## Project Structure

```text
Expense_tracker/
├── backend/
│   ├── app/
│   │   ├── api/         # REST endpoints (auth, profile, categories, transactions, budgets, dashboard, reports)
│   │   ├── core/        # Config, Argon2id security, rate limiter, headers, error handling
│   │   ├── database/    # SQLAlchemy engine & session setup
│   │   ├── models/      # ORM models (User, UserPreference, UserSession, PasswordResetToken, Category, Transaction, Budget)
│   │   ├── schemas/     # Strict Pydantic v2 request/response models (extra="forbid")
│   │   └── services/    # Auth lifecycle, Decimal financial calculations, CSV export
│   ├── tests/           # Auth, security, financial integrity, and CSV tests (pytest)
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── database/
│   └── migrations/      # Alembic migration scripts
├── docs/
│   ├── architecture.md
│   ├── database-schema.md  # Includes Mermaid ER diagram & backup/recovery guide
│   └── security.md         # Threat model, controls & known limitations
├── frontend/
│   ├── src/
│   │   ├── components/  # Modal, ConfirmDialog, TransactionModal, BudgetModal
│   │   ├── hooks/       # useAuth, useToast
│   │   ├── layouts/     # Responsive AppLayout sidebar & mobile drawer
│   │   ├── pages/       # Login, Register, Forgot/Reset Password, Dashboard, Transactions, Income, Budgets, Reports, Settings
│   │   ├── services/    # API client with credentials: "include" & CSRF header
│   │   ├── styles/      # Clean fintech CSS design tokens
│   │   └── utils/       # Formatters & helpers
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Quick Start (Local Development)

### 1. Configure Environment

```bash
cp .env.example .env
```

Generate a strong `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API health check: `http://127.0.0.1:8000/api/health`
Swagger docs (non-production): `http://127.0.0.1:8000/api/docs`

### 3. Frontend Setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to the backend on port `8000` so cookies work seamlessly as same-origin requests.

### 4. Docker Compose (PostgreSQL Production-Style Stack)

```bash
docker compose up --build
```

App runs on `http://localhost:8080`, API on `http://localhost:8000`, backed by PostgreSQL 16.

## Running Automated Tests

```bash
cd backend
.\.venv\Scripts\pytest.exe -v
```

Test coverage includes:
- Registration, login, logout, Argon2id hashing, password strength policy, and password reset session revocation.
- Unauthenticated access rejection, CSRF enforcement, IDOR cross-user isolation, mass assignment rejection, SQLi/XSS handling, security headers, and login rate limiting.
- Empty dashboard edge cases, `Decimal` precision (`0.10 + 0.20 = 0.30`), budget statuses (`normal` / `warning` / `exceeded`), idempotency keys, and negative/zero amount rejection.
- Date-range reports and CSV formula-injection neutralization.

## API Overview (`/api/v1`)

- **Auth**: `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/change-password`, `GET /auth/sessions`, `DELETE /auth/sessions/{id}`
- **Profile**: `GET /profile`, `PATCH /profile`
- **Categories**: `GET /categories`, `POST /categories`, `PATCH /categories/{id}`, `DELETE /categories/{id}`
- **Transactions**: `GET /transactions`, `GET /transactions/{id}`, `POST /transactions`, `PATCH /transactions/{id}`, `DELETE /transactions/{id}`
- **Budgets**: `GET /budgets`, `POST /budgets`, `PATCH /budgets/{id}`, `DELETE /budgets/{id}`
- **Dashboard**: `GET /dashboard?year=YYYY&month=M`
- **Reports**: `GET /reports/summary`, `GET /reports/income-summary`, `GET /reports/export-csv`

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema & ER Diagram](docs/database-schema.md)
- [Security Architecture & Threat Model](docs/security.md)

## Known Limitations

- The default sliding-window rate limiter is in-memory (single-instance). Use Redis for multi-worker deployments.
- Without `SMTP_HOST` configured, password reset displays a development-only link inside the UI when `ENVIRONMENT=development`. Configure SMTP before production.
- See [docs/security.md](docs/security.md) for the full production hardening checklist.
