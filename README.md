# Budget Tracker

A personal finance API built with Python, following the architectural patterns from *Architecture Patterns with Python* (Percival & Gregory) — pure domain model, service layer with message bus, CQRS read side, and async event processing via Redis.

## Stack

- **FastAPI** — HTTP entrypoint
- **PostgreSQL** — primary store (SQLAlchemy classical mapping)
- **Redis** — async event streaming (domain events published after writes, consumed by a worker)
- **Alembic** — database migrations
- **bcrypt / python-jose** — password hashing and JWT auth

## Architecture

```
HTTP request
    → FastAPI route
    → Command (dataclass)
    → MessageBus (pre-injected handlers)
    → Command handler (writes via UoW + repositories)
    → Domain events → Redis stream

Redis consumer (separate worker)
    → reads events → MessageBus → event handlers (email alerts etc.)

GET routes (read side)
    → raw SQL via UoW session (bypasses domain model entirely)
```

## Key Design Decisions

- **Classical ORM mapping** — domain model has zero SQLAlchemy imports; persistence is wired in the adapter layer, keeping the domain pure and independently testable.
- **Message bus with pre-injected handlers** — dependencies (UoW, hasher, notifier) are resolved once at startup and partially applied to each handler. The bus itself stays simple — it just routes messages.
- **CQRS read side** — GET endpoints bypass the domain model entirely and run raw SQL through the UoW session. No aggregate construction overhead on reads.
- **Redis streams for async events** — after a write, domain events are published to a Redis stream. A separate consumer process handles side-effects (budget alerts, welcome emails) outside the HTTP request cycle.
- **Budget threshold alerts** — when a transaction pushes monthly spend past 80% of a budget limit, a `BudgetThresholdBreached` event fires and the consumer sends an alert. This chain is fully tested end-to-end.

## Testing

99 tests across three layers:

- **Unit** — domain model and handlers tested with fake repositories and fake UoW; no I/O
- **Integration** — SQLAlchemy repositories, UoW, views, and Redis pipeline tested against SQLite in-memory and fakeredis
- **E2e** — full HTTP flows tested via FastAPI `TestClient` with a real SQLite database

```bash
pip install -r requirements.txt
pip install -e src/
pytest
```

No running database or Redis required for tests.

## Running locally

```bash
cp .env.example .env
podman-compose up --build
```

The API container runs `alembic upgrade head` before starting. The API is available at `http://localhost:8000/docs`.

## API overview

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | Register a new user |
| POST | `/auth/login` | Login, returns JWT |
| GET | `/transactions` | List transactions (filterable by category, type, date range) |
| POST | `/transactions` | Record a transaction |
| PUT | `/transactions/{id}` | Update a transaction |
| DELETE | `/transactions/{id}` | Delete a transaction |
| GET | `/transactions/summary` | Spending summary by category |
| GET | `/budgets` | List budgets |
| POST | `/budgets` | Set a budget |
| PUT | `/budgets/{id}` | Adjust budget limit |
| GET | `/budgets/{category}/{period}/status` | Budget status with spend tracking |

## What I would add in production

- Idempotency keys on transaction endpoints to handle duplicate submissions safely
- Audit log / event sourcing for full transaction history (important for financial compliance)
- Rate limiting on auth endpoints
- Pagination on list endpoints
- Dead letter queue for failed Redis consumer messages
- Structured logging and request tracing
