# System Architecture — Ledgera Personal Expense & Budget Management System

## Overview

Ledgera is a full-stack, security-first personal finance management application built with a clean separation between presentation, API/business logic, and persistence layers.

```mermaid
flowchart LR
    Browser["React SPA (Vite)"] -->|"HTTPS + HttpOnly Cookie + X-CSRF-Token"| API["FastAPI REST API"]
    API --> Security["Security Middleware\n(Headers, CORS, Rate Limiter, CSRF)"]
    Security --> Services["Domain Services\n(Auth, Finance/Decimal, CSV)"]
    Services --> ORM["SQLAlchemy 2.x ORM"]
    ORM --> DB["PostgreSQL 16 (prod)\nSQLite (local dev/tests)"]
```

## Layer Responsibilities

1. **Frontend (`frontend/`)**
   - React 18 + Vite single-page application.
   - Clean, minimal financial dashboard aesthetic using custom CSS design tokens.
   - Interactive charts powered by Recharts.
   - Zero auth tokens in `localStorage`/`sessionStorage`; relies solely on `HttpOnly` session cookies and reads the `ledgera_csrf` cookie to populate `X-CSRF-Token` on mutating requests.
   - Client-side validation for UX only — all rules are enforced on the backend.

2. **Backend (`backend/`)**
   - **API layer (`app/api/`)**: Thin RESTful route handlers using FastAPI dependencies for DB sessions, authentication, and CSRF validation.
   - **Core (`app/core/`)**: Environment configuration, Argon2id hashing, token hashing, security headers, sliding-window rate limiter, centralized error handling.
   - **Models (`app/models/`)**: Normalized SQLAlchemy 2.x ORM entities with foreign keys, check constraints, unique constraints, and indexes.
   - **Schemas (`app/schemas/`)**: Strict Pydantic v2 input/output models (`extra="forbid"` on write schemas).
   - **Services (`app/services/`)**: Pure business logic with `Decimal` arithmetic (`ROUND_HALF_UP`) for balances, budgets, alerts, reports, and safe CSV exports.

3. **Database (`database/`)**
   - Alembic migrations targeting both PostgreSQL and SQLite.
   - All monetary values use `Numeric(14, 2)`.
   - User ownership is enforced via `user_id` foreign keys with `ON DELETE CASCADE`.

## API Conventions

- Base path: `/api/v1`
- Content type: `application/json` (except CSV download `text/csv; charset=utf-8`).
- Consistent error format: `{ "detail": "...", "code": "..." }`.
- Destructive and mutating endpoints require both a valid session cookie and a matching `X-CSRF-Token` header.
- Ownership checks return `404 Not Found` for records belonging to other users to avoid leaking resource existence.
