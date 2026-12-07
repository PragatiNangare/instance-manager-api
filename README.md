# Instance Manager API

[![CI](https://github.com/PragatiNangare/instance-manager-api/actions/workflows/ci.yml/badge.svg)](https://github.com/PragatiNangare/instance-manager-api/actions)

A REST API for managing virtual server instances, modelled on how cloud providers expose compute resources. Built with **Python 3.12, FastAPI, PostgreSQL, SQLAlchemy 2.0 and Alembic**, containerised with **Docker** and tested in **GitHub Actions** against a real PostgreSQL service.

## Features

- JWT authentication (bcrypt-hashed passwords, expiring tokens) and role-based access: users manage their own instances, admins can see all
- Instance CRUD with validated input (allowed regions and plans, label format), pagination and filtering by `status` and `region`
- Power-action state machine (`boot`, `shutdown`, `reboot`) that rejects invalid transitions with `409`
- Other users' instances return `404`, not `403`, so IDs are not leaked
- Schema managed by Alembic migrations; unique `(owner_id, label)` constraint and composite index
- Auto-generated OpenAPI docs at `/docs`

## Run it

```bash
docker compose up --build
# API: http://localhost:8000    Docs: http://localhost:8000/docs
```

Without Docker:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+psycopg://app:app@localhost:5432/instances
alembic upgrade head
uvicorn app.main:app --reload
```

To get an admin account, set `ADMIN_EMAIL` and register with that address.

## Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Get a JWT (form: `username`, `password`) |
| GET | `/auth/me` | Current user |
| POST | `/instances` | Create an instance |
| GET | `/instances?page=&page_size=&status=&region=` | List (paginated, filtered) |
| GET / PATCH / DELETE | `/instances/{id}` | Read, rename, delete |
| POST | `/instances/{id}/{boot,shutdown,reboot}` | Power actions |
| GET | `/health` | Health check |

## Tests

```bash
pytest --cov=app
```

30 tests cover authentication, token expiry, validation, ownership and admin access, pagination, filters and the state machine (98% coverage). Locally they run on in-memory SQLite. In CI, `TEST_DATABASE_URL` points them at PostgreSQL, and the workflow also checks that migrations apply and roll back cleanly.
![Test results](docs/tests.png)
## Load testing

```bash
locust -f locustfile.py --host http://localhost:8000
```

Results from my run

Run: 20 simulated users, ramp-up 5/s, about 1 minute, API running in Docker with PostgreSQL on a Linux machine. 472 requests in total, 0 failures.

| Endpoint | Requests | Median | p95 | Failures |
|---|---|---|---|---|
| POST /auth/login | 20 | 220 ms | 240 ms | 0 |
| POST /auth/register | 20 | 240 ms | 260 ms | 0 |
| POST /instances | 125 | 14 ms | 18 ms | 0 |
| GET /instances | 174 | 14 ms | 19 ms | 0 |
| GET /instances/{id} | 87 | 12 ms | 17 ms | 0 |
| DELETE /instances/{id} | 46 | 15 ms | 19 ms | 0 |

**Finding:** login and register were roughly 15 to 20 times slower than every other endpoint (about 220 to 240 ms against 12 to 15 ms). This is expected, because bcrypt is deliberately slow to make password cracking expensive. I kept the default cost factor for security. A sensible next step would be rate-limiting the auth endpoints.

![Locust results](docs/locust.png)
**Finding:** `/auth/register` and `/auth/login` were far slower than every other endpoint, because bcrypt is deliberately CPU-expensive. 

## Project layout

```
app/            FastAPI app (routers, models, schemas, security, deps)
migrations/     Alembic migrations
tests/          pytest suite
locustfile.py   Load test scenario
Dockerfile, docker-compose.yml, .github/workflows/ci.yml
```

## Possible next steps

Refresh tokens, rate limiting, async SQLAlchemy, structured logging and metrics.
