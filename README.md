# BusPay

**BusPay** — Location-Aware QR-Based Self-Ticketing and Real-Time Bus Transit Management System.

BusPay is an enterprise-grade, production-engineered transit ticketing and fleet telemetry backend built for modern public transit systems. It replaces conventional paper-ticketing and offline cash collection with dynamic, location-aware QR self-ticketing, cryptographic payment settlement, real-time conductor synchronization, and geodesic GPS transit corridor tracking.

---

## Table of Contents
1. [Core Domain Principles & Invariants](#core-domain-principles--invariants)
2. [Technology Stack](#technology-stack)
3. [Sprint-by-Sprint Engineering Overview (Sprints 1–10)](#sprint-by-sprint-engineering-overview-sprints-110)
4. [Consolidated API Reference](#consolidated-api-reference)
5. [Database Migrations & Relational Architecture](#database-migrations--relational-architecture)
6. [Security & Cryptographic Defenses](#security--cryptographic-defenses)
7. [Automated Test Suite (146 Tests)](#automated-test-suite-146-tests)
8. [Setup & Quick Start](#setup--quick-start)

---

## Core Domain Principles & Invariants

BusPay strictly enforces fundamental domain boundaries to prevent data model corruption and operational race conditions:

- **Entity Separation**:
  - `Bus ≠ Device ≠ QR`: A physical bus has its own fleet identity. Conductor POS devices have independent cryptographic identities and operational lifecycles. A static QR code represents the physical vehicle, never a route or ticket.
  - `Route ≠ Stop ≠ RouteStop ≠ Trip`: Routes are abstract service paths. Stops are physical geo-coordinates. RouteStops are ordered sequence links. Trips represent actual operational instances executing a route at a specific time.
  - `Fare ≠ Ticket ≠ Payment`: Fare calculation is a pure, authoritative policy engine. A ticket represents travel entitlement. A payment is a cryptographic monetary transaction.
- **Authoritative Server Pricing**:
  - Clients submit only route and stop identifiers. The backend calculates canonical distance along the route corridor and applies active tariff policies. Client-submitted prices are strictly rejected.
- **Zero-Trust Payment Settlement**:
  - Clients cannot mark tickets as paid. Ticket issuance occurs exclusively via cryptographic HMAC-SHA256 signature verification and exact amount matching from authoritative payment webhooks.
- **Scoped Synchronization**:
  - Ticket issuance events are delivered via WebSocket strictly to conductors operating the matching trip corridor. Telemetry is not broadcast globally across unrelated buses.
- **Deterministic Location Progression**:
  - GPS readings are filtered for quality and mapped against the route corridor using the geodesic Haversine formula, providing real-time stop progression and confidence metrics.

---

## Technology Stack

| Layer | Technology | Details |
|---|---|---|
| **Language & Runtime** | Python 3.12 / 3.11 | Type hints throughout, `asyncio` native concurrency |
| **Web Framework** | FastAPI (ASGI) | Starlette, Pydantic v2 schemas, OpenAPI documentation |
| **Relational Database** | PostgreSQL 16 | Strict foreign keys, check constraints, composite indices |
| **Database ORM** | SQLAlchemy 2.0 (Async) | `asyncpg` async driver for app runtime; `psycopg2` for Alembic |
| **Cache & Sessions** | Redis 7 | Token family revocation, session management |
| **Password Security** | Argon2id | Memory-hard hashing (`t=2, m=65536, p=1`) |
| **Token Security** | JWT + Refresh Sessions | Short-lived access tokens (15m), rotatable refresh tokens |
| **Migrations** | Alembic | Version-controlled schema migrations (`migrations/versions/`) |
| **Test Framework** | Pytest & pytest-asyncio | 146 deterministic tests, SQLite async in-memory isolation |
| **Containerization** | Docker & Docker Compose | Multi-container setup in `infrastructure/docker-compose.yml` |

---

## Sprint-by-Sprint Engineering Overview (Sprints 1–10)

### Sprint 1 — Backend Foundation
- Established production project skeleton, environment-based configuration management (`Settings` via Pydantic Settings), and async database connection pooling.
- Implemented `/health` (liveness probe) and `/ready` (readiness probe checking live PostgreSQL and Redis connectivity).
- Added centralized exception handling, structured JSON logging, and Docker Compose configurations.

### Sprint 2 — Authentication & Users
- Implemented Argon2id password hashing to prevent GPU cracking attacks.
- Configured short-lived JWT access tokens and long-lived refresh tokens.
- Built server-side `RefreshTokenSession` tracking with **refresh token rotation and family-based reuse detection**: if an expired or stolen refresh token is reused, the entire token family is revoked immediately.
- Enforced strict Role-Based Access Control (RBAC): `PASSENGER`, `CONDUCTOR`, `ADMIN`, `SUPER_ADMIN`.
- Protected against Insecure Direct Object References (IDOR/BOLA) across user profile endpoints.

### Sprint 3 — Bus Management
- Created physical `Bus` fleet entity and independent conductor `Device` entity.
- Implemented static physical vehicle QR identification (`BusQRCode`). Inverting QR scan resolves vehicle directly (`QR → Bus`).
- Enabled dynamic QR token regeneration (invalidating old physical sticker tokens if compromised).
- Conductor device provisioning, assignment to buses, and lifecycle management (`PENDING`, `ACTIVE`, `REVOKED`).

### Sprint 4 — Routes & Stops
- Modeled transport `Stop` entities with geographic coordinates (latitude $[-90, 90]$, longitude $[-180, 180]$).
- Modeled transit `Route` entities.
- Implemented `RouteStop` explicit association entity:
  - 1-indexed strictly unique sequence (`UNIQUE(route_id, sequence)`).
  - Cumulative distance from origin in kilometers (`distance_from_origin_km >= 0.0`), with origin stop sequence 1 enforced at $0.0\text{ km}$.

### Sprint 5 — Trips
- Implemented operational `Trip` entity linking `Bus + Route + Conductor + Device`.
- Strict lifecycle state machine:
  $$\text{SCHEDULED} \longrightarrow \text{ACTIVE} \longrightarrow \text{COMPLETED} \quad (\text{or } \text{CANCELLED})$$
- Vehicle conflict prevention: database and transactional logic enforce that a physical bus can operate **at most one active trip** at any given moment.
- Starting a trip automatically transitions the physical bus status to `IN_SERVICE`; completing or cancelling the trip releases the bus.
- Implemented QR vehicle-to-trip resolution: `QR → Bus → Active Trip`.

### Sprint 6 — Fare Engine
- Data-driven `FareConfiguration` tariff policies: base fare, base distance threshold, per-kilometer incremental rate, and minimum/maximum clamping bounds.
- Scope-aware tariff matching: route-specific tariff overrides fallback gracefully to global tariffs.
- **Pure Monetary Math**: implemented exclusively using Python `Decimal` and `ROUND_HALF_UP` rounding. Binary IEEE 754 floating-point arithmetic is strictly prohibited in financial paths.
- Authoritative journey calculation endpoint: validates stop sequence order (rejects backward journeys on unidirectional routes) and derives canonical distance.

### Sprint 7 — Ticketing Engine
- Self-ticketing engine with controlled state machine:
  $$\text{CREATED} \longrightarrow \text{PAYMENT\_PENDING} \longrightarrow \text{PAYMENT\_VERIFICATION} \longrightarrow \text{PAID} \longrightarrow \text{ISSUED} \longrightarrow \text{BOARDED} \longrightarrow \text{COMPLETED}$$
- Enforces terminal states (`CANCELLED`, `EXPIRED`, `REFUNDED`) that cannot transition further.
- Immutable passenger audit snapshots: `TicketPassenger` records capture the exact passenger name, category, and individual sub-fare at the moment of booking.
- Automatic ticket expiration timer (`TICKET_PAYMENT_EXPIRY_SECONDS`): dynamically rejects payment attempts for expired tickets.
- Cryptographic public reference numbers (e.g. `TKT-XXXXXXXXXXXX`) for passenger display and conductor QR validation.

### Sprint 8 — Payment Engine
- Decoupled `Payment` entity tracking transaction amounts, currency, status, external order IDs, and failure reasons.
- Payment provider abstraction interface with reference `MockUpiPaymentProvider`.
- Cryptographic webhook verification:
  - Rejects webhooks with missing, invalid, or tampered HMAC-SHA256 signatures.
  - Verifies exact monetary amount matching before fulfillment.
  - Idempotency guard: `PaymentWebhookEvent` table audits all inbound payloads to guarantee exactly-once processing.
- Automated fulfillment: successful payment confirmation automatically transitions the ticket from `PAYMENT_PENDING` to `ISSUED`.

### Sprint 9 — Real-Time Ticket Synchronization
- Scoped WebSocket conductor gateway (`/ws/conductor/{device_identifier}`):
  - Authenticates conductor credentials, verifies device assignment, and resolves active trip.
  - Delivers real-time ticket events strictly to the bus running that specific trip.
- Monotonic sequence ordering: guarantees in-order event reception so conductor terminals never display stale ticket counts.
- High-resolution latency benchmarking: tracks `issued_at → conductor_receipt_at` in milliseconds, surfaced via `/sync/metrics/latency`.
- Reconnect state recovery endpoint (`/sync/trips/{trip_id}/tickets`): enables offline conductor devices to reconstruct complete passenger rosters upon reconnection.

### Sprint 10 — GPS & Location Intelligence
- Dual-layer telemetry architecture:
  - `BusLocationUpdate`: immutable historical audit log storing coordinates, speed, heading, accuracy, and capture timestamps.
  - `BusLatestLocation`: single-row projection per vehicle for sub-millisecond dispatch queries.
- Geospatial sanity checks: validates coordinate bounds, non-negative speeds, future timestamp rejections ($> 5\text{ min}$), and stale timestamp rejections ($> 24\text{ hours}$).
- Geodesic route corridor positioning:
  - Uses the great-circle Haversine formula to compute distance from current bus coordinates to every sequential stop on the active route.
  - Calculates nearest stop, current corridor sequence, and next stop.
  - Classifies route confidence: `HIGH` ($\le 100\text{m}$), `MEDIUM` ($\le 500\text{m}$), `LOW` ($\le 1500\text{m}$), `OFF_ROUTE` ($> 1500\text{m}$).

---

## Consolidated API Reference

### 1. Foundation & Health
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Liveness probe — process health |
| `GET` | `/api/v1/ready` | Public | Readiness probe — checks PostgreSQL & Redis |

### 2. Authentication & Users (Sprint 2)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Public | Register passenger account (Argon2id hashing) |
| `POST` | `/api/v1/auth/login` | Public | Login credentials; returns access & refresh tokens |
| `POST` | `/api/v1/auth/refresh` | Public | Rotate refresh token with reuse detection |
| `POST` | `/api/v1/auth/logout` | Authenticated | Server-side refresh token revocation |
| `GET` | `/api/v1/auth/me` | Authenticated | Retrieve current user profile |
| `GET` | `/api/v1/users` | Admin | List system users (paginated) |
| `GET` | `/api/v1/users/{user_id}` | Admin / Self | Get user profile (IDOR protected) |
| `PATCH` | `/api/v1/users/{user_id}/status` | Admin | Update user status (`ACTIVE`, `SUSPENDED`, `DEACTIVATED`) |

### 3. Bus & Device Management (Sprint 3)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/buses` | Admin | Register physical bus & generate static QR identity |
| `GET` | `/api/v1/buses` | Authenticated | List fleet buses with optional status filter |
| `GET` | `/api/v1/buses/{bus_id}` | Authenticated | Get physical bus details |
| `PATCH` | `/api/v1/buses/{bus_id}` | Admin | Update bus details |
| `PATCH` | `/api/v1/buses/{bus_id}/status` | Admin | Update bus operational status (`ACTIVE`, `IN_SERVICE`, etc.) |
| `GET` | `/api/v1/buses/{bus_id}/qr` | Admin / Conductor | Retrieve static physical QR identity payload |
| `POST` | `/api/v1/buses/{bus_id}/qr/regenerate` | Admin | Replace static QR sticker token |
| `GET` | `/api/v1/buses/resolve-qr/{code}` | Authenticated | Resolve physical bus from static QR token (`QR → Bus`) |
| `POST` | `/api/v1/devices` | Admin | Provision conductor POS terminal |
| `GET` | `/api/v1/devices` | Admin | List registered conductor devices |
| `GET` | `/api/v1/devices/{device_id}` | Admin | Get device details |
| `POST` | `/api/v1/devices/{device_id}/assign` | Admin | Assign/unassign device to/from physical bus |
| `PATCH` | `/api/v1/devices/{device_id}/status` | Admin | Update device status (`PENDING`, `ACTIVE`, `REVOKED`) |

### 4. Routes & Stops (Sprint 4)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/stops` | Admin | Register transport stop with GPS coordinates |
| `GET` | `/api/v1/stops` | Authenticated | List stops with optional status filter |
| `GET` | `/api/v1/stops/{stop_id}` | Authenticated | Get stop details |
| `PATCH` | `/api/v1/stops/{stop_id}` | Admin | Update stop name or GPS coordinates |
| `PATCH` | `/api/v1/stops/{stop_id}/status` | Admin | Update stop status (`ACTIVE`, `INACTIVE`) |
| `POST` | `/api/v1/routes` | Admin | Create transit service route |
| `GET` | `/api/v1/routes` | Authenticated | List routes with optional status filter |
| `GET` | `/api/v1/routes/{route_id}` | Authenticated | Get route with sequential ordered stops |
| `PATCH` | `/api/v1/routes/{route_id}` | Admin | Update route number or name |
| `PATCH` | `/api/v1/routes/{route_id}/status` | Admin | Update route operational status |
| `POST` | `/api/v1/routes/{route_id}/stops` | Admin | Add stop with sequence order & cumulative distance |
| `GET` | `/api/v1/routes/{route_id}/stops` | Authenticated | List stops along route in canonical sequence |
| `PATCH` | `/api/v1/routes/{route_id}/stops/{stop_id}` | Admin | Update sequence or distance of stop on route |
| `DELETE` | `/api/v1/routes/{route_id}/stops/{stop_id}` | Admin | Detach stop from route |

### 5. Trips (Sprint 5)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/trips` | Admin | Schedule transit trip (Bus + Route + Conductor + Device) |
| `GET` | `/api/v1/trips` | Authenticated | List operational trips (filterable by bus, route, status) |
| `GET` | `/api/v1/trips/{trip_id}` | Authenticated | Retrieve trip operational details |
| `GET` | `/api/v1/trips/active/by-bus/{bus_id}` | Authenticated | Active trip lookup for vehicle (`QR → Bus → Active Trip`) |
| `PATCH` | `/api/v1/trips/{trip_id}` | Admin | Update trip operational assignments |
| `POST` | `/api/v1/trips/{trip_id}/activate` | Admin / Conductor | Activate trip (`SCHEDULED → ACTIVE`, marks bus `IN_SERVICE`) |
| `POST` | `/api/v1/trips/{trip_id}/complete` | Admin / Conductor | Complete trip (`ACTIVE → COMPLETED`, releases bus) |
| `POST` | `/api/v1/trips/{trip_id}/cancel` | Admin / Conductor | Cancel trip (`SCHEDULED/ACTIVE → CANCELLED`) |

### 6. Fare Engine (Sprint 6)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/fares/calculate` | Authenticated | Authoritatively calculate fare for boarding & destination stops |
| `POST` | `/api/v1/fares/configurations` | Admin | Create data-driven tariff policy |
| `GET` | `/api/v1/fares/configurations` | Authenticated | List configured fare tariffs |
| `GET` | `/api/v1/fares/configurations/{config_id}` | Authenticated | Get fare tariff policy details |
| `PATCH` | `/api/v1/fares/configurations/{config_id}/activate` | Admin | Activate fare tariff policy (deactivates conflicting tariffs) |

### 7. Ticketing Engine (Sprint 7)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/tickets` | Authenticated | Self-ticketing: creates ticket with authoritative fare |
| `GET` | `/api/v1/tickets/my` | Authenticated | List authenticated passenger's ticket history |
| `GET` | `/api/v1/tickets/{ticket_id}` | Owner / Conductor / Admin | Get ticket details (IDOR protected) |
| `GET` | `/api/v1/tickets/reference/{ticket_number}` | Owner / Conductor / Admin | Get ticket by reference code (IDOR protected) |
| `POST` | `/api/v1/tickets/{ticket_id}/cancel` | Owner / Admin | Cancel unpaid or pre-boarding ticket |
| `GET` | `/api/v1/tickets/validate/{ticket_number}` | Conductor / Admin | Operational ticket verification for boarding |

### 8. Payments (Sprint 8)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/payments/orders` | Authenticated | Create digital payment order for pending ticket |
| `POST` | `/api/v1/payments/webhook` | Provider Callback | Secure HMAC-SHA256 verified webhook for ticket issuance |
| `GET` | `/api/v1/payments/{payment_id}` | Owner / Conductor / Admin | Retrieve payment transaction details (IDOR protected) |
| `GET` | `/api/v1/payments/by-ticket/{ticket_id}` | Owner / Conductor / Admin | Retrieve payment associated with ticket (IDOR protected) |

### 9. Real-Time Ticket Synchronization (Sprint 9)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `GET (WS)` | `/api/v1/sync/ws/conductor/{device_identifier}` | Conductor / Admin | Scoped real-time WebSocket connection for bus conductor |
| `GET` | `/api/v1/sync/trips/{trip_id}/tickets` | Conductor / Admin | Reconnect state recovery returning active tickets on trip |
| `GET` | `/api/v1/sync/metrics/latency` | Admin | Real-time synchronization latency benchmark records |

### 10. GPS & Location Intelligence (Sprint 10)
| Method | Endpoint | RBAC Access | Description |
|---|---|---|---|
| `POST` | `/api/v1/location/ingest` | Operational Device | Ingest real-time GPS telemetry from authorized terminal |
| `GET` | `/api/v1/location/bus/{bus_id}/latest` | Authenticated | Retrieve latest real-time GPS coordinates for vehicle |
| `GET` | `/api/v1/location/trip/{trip_id}/position` | Authenticated | Geodesic route corridor positioning, nearest stop, next stop |

---

## Database Migrations & Relational Architecture

Alembic migrations are sequentially chained and fully reversible:

| Revision ID | Description | Key Tables Created |
|---|---|---|
| `20261008_01` | Initial schema & Users | `users`, `refresh_token_sessions` |
| `20261008_02` | Bus & Device management | `buses`, `bus_qr_codes`, `devices` |
| `20261008_03` | Routes & Stops | `stops`, `routes`, `route_stops` |
| `20261008_04` | Trips & operational schedules | `trips` |
| `20261008_05` | Fare tariff configurations | `fare_configurations` |
| `20261008_06` | Ticketing engine | `tickets`, `ticket_passengers` |
| `20261008_07` | Payment engine & webhooks | `payments`, `payment_webhook_events` |
| `20261008_08` | GPS & Location intelligence | `bus_location_updates`, `bus_latest_locations` |

To apply migrations:
```bash
cd backend
alembic upgrade head
```

---

## Security & Cryptographic Defenses

- **Argon2id Password Storage**: Memory-hard password hashing parameters ($t=2, m=65536, p=1$).
- **Token Family Replay Attack Defense**: Stored refresh token families detect token theft. If an already-rotated token is submitted, all active sessions in the chain are revoked immediately.
- **Strict Server-Side RBAC**: Role verification enforced via dependency injection (`require_roles(...)`). Self-registration is restricted to `PASSENGER`.
- **Zero-Trust Fare Calculation**: Prices are never accepted from clients; distance and active tariffs are resolved strictly on the backend.
- **HMAC-SHA256 Webhook Verification**: Constant-time signature comparison ensures webhooks originate exclusively from verified payment gateways.
- **Idempotency & Replay Defense**: Inbound payment webhooks record unique event IDs in `payment_webhook_events`, rejecting duplicate transmissions.
- **Geospatial Anomaly Filters**: GPS ingestion rejects timestamps in the future ($> 5\text{m}$) or older than 24 hours, alongside latitude/longitude coordinate bounds enforcement.

---

## Automated Test Suite (146 Tests)

The test suite runs with full test isolation using an async in-memory SQLite engine with foreign key support enabled.

```bash
cd backend
.\.venv\Scripts\pytest -v
```

### Full Test Execution Summary
```text
tests\test_auth.py ..................                                    [ 12%]
tests\test_buses.py .................                                    [ 23%]
tests\test_config.py ............                                        [ 32%]
tests\test_fares.py ..............                                       [ 41%]
tests\test_health.py ...........                                         [ 49%]
tests\test_location.py .................                                 [ 60%]
tests\test_payments.py ..........                                        [ 67%]
tests\test_routes.py ................                                    [ 78%]
tests\test_sync.py .......                                               [ 83%]
tests\test_tickets.py ...............                                    [ 93%]
tests\test_trips.py .........                                            [100%]

============================ 146 passed in 46.88s =============================
```

---

## Setup & Quick Start

### 1. Docker Compose (Recommended)
```bash
# 1. Clone repository
git clone <repository-url>
cd BusPay

# 2. Configure environment
cp .env.example .env

# 3. Launch PostgreSQL, Redis, and FastAPI Backend
docker compose -f infrastructure/docker-compose.yml up --build
```
- **Backend API**: `http://localhost:8000`
- **Interactive Swagger Docs**: `http://localhost:8000/docs`
- **Liveness Probe**: `http://localhost:8000/api/v1/health`
- **Readiness Probe**: `http://localhost:8000/api/v1/ready`

### 2. Local Development (Virtualenv)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows (or `source .venv/bin/activate` on Unix)
pip install -r requirements.txt

# Run migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```