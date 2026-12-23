# Security Architecture & Threat Model

## 1. Authentication & Session Security

| Control | Implementation |
| --- | --- |
| Password hashing | Argon2id (`argon2-cffi`, `memory_cost=65536`, `time_cost=3`, `parallelism=2`). Plaintext passwords are never stored or logged. |
| Password policy | Minimum 10 characters with uppercase, lowercase, digit, and special character requirements. |
| Session storage | Server-managed opaque 256-bit random tokens. Only SHA-256 hashes are persisted in the `sessions` table. |
| Cookie flags | `HttpOnly`, `SameSite=Lax`, `Secure` (enabled via `COOKIE_SECURE=true` in HTTPS production). Zero tokens in `localStorage`. |
| Session expiration | Both idle timeout (`SESSION_IDLE_MINUTES`) and absolute timeout (`SESSION_ABSOLUTE_HOURS`). |
| Logout & revocation | Logout revokes the server-side session row and clears cookies. Password change/reset revokes all active sessions. |
| User enumeration | Login returns a generic error message; forgot-password always returns the same success response whether or not the email exists. |
| Brute-force protection | Sliding-window rate limiting on `/auth/login`, `/auth/register`, `/auth/forgot-password`, and `/auth/reset-password`. |

## 2. API & Web Application Security

- **CSRF Protection**: Double-submit token pattern pairing the `ledgera_csrf` cookie with the `X-CSRF-Token` request header (verified with `secrets.compare_digest` and bound to the server-side session hash).
- **IDOR / Broken Access Control Prevention**: Every read, update, and delete scopes SQL queries to `user_id == current_user.id`. Accessing another user's resource returns `404 Not Found`.
- **Mass Assignment Protection**: Pydantic v2 request schemas use `extra="forbid"` and explicit field assignment.
- **SQL Injection Prevention**: Exclusive use of SQLAlchemy ORM parameterized queries; no string-interpolated SQL.
- **XSS Protection**: React escapes all rendered text by default; backend sets a strict `Content-Security-Policy` header and strips dangerous control characters.
- **CSV Formula Injection Protection**: Exported CSV fields starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'`.
- **Security Headers**: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Content-Security-Policy`, and `Strict-Transport-Security` (when `COOKIE_SECURE=true`).
- **Centralized Error Handling**: Unhandled exceptions log safely server-side without leaking stack traces, SQL queries, or internal paths to clients.

## 3. Financial Data Integrity

- Monetary columns use `Numeric(14, 2)` — never `FLOAT`/`DOUBLE`.
- All calculations use Python `Decimal` with `ROUND_HALF_UP`.
- Positive amount constraints enforced in both Pydantic schemas and database `CHECK` constraints.
- Database transactions commit atomically for multi-step operations (e.g., registration + default categories + preferences).
- Optional `idempotency_key` protects against duplicate transaction submissions.

## 4. Known Limitations & Production Checklist

- **In-memory rate limiter**: The built-in sliding-window limiter works cleanly for single-instance deployments. For multi-worker or horizontally scaled deployments, swap it for a Redis-backed limiter.
- **Email delivery**: When `SMTP_HOST` is not configured in development, password reset links are returned in a safe server-side dev hook (not leaked in API responses). Configure a transactional SMTP provider before production deployment.
- **HTTPS termination**: Terminate TLS at a reverse proxy (Nginx/Caddy/ALB) and set `COOKIE_SECURE=true`, `ENVIRONMENT=production`, and a strong random `SECRET_KEY`.
- **PostgreSQL least privilege**: Use separate migration and runtime database roles in production.
