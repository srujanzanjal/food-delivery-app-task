# Food delivery marketplace — MVP

A multi-restaurant food delivery marketplace built end to end: **FastAPI + MongoDB** backend and a **Next.js** frontend with four surfaces — customer, restaurant console, rider app and admin console. The design document is [docs/architecture.md](docs/architecture.md).

**The full loop works on cash on delivery:** browse → cart → order → restaurant accepts and packs → rider claims, picks up and delivers with a door OTP → order history and rider earnings. Restaurants manage their menu and shop settings; admins approve vendors, run delivery zones and manage the rider roster.

Online payments, refunds, reviews and live rider GPS are deliberately out of scope for this submission.

## Stack

| Layer | Choice |
|---|---|
| API | FastAPI (Python 3.12+), Beanie ODM, Pydantic v2 |
| Database | MongoDB 7/8, single-node replica set |
| Web | Next.js 16 App Router, React 19, TypeScript, Tailwind CSS |
| Auth | Phone OTP (dev echo), JWT access + rotating refresh tokens, database-backed roles |
| Tests | pytest against a real `mongod`, ruff, mypy |

Redis is optional: set `REDIS_URL` and the rate limiter uses it; without it the limiter counts in process memory.

## What is built

| Area | Where |
|---|---|
| Phone OTP login, rotating refresh tokens, role guards | API |
| Delivery zones with polygons, per-zone fees, serviceability check | API |
| Feed with distance, ETA, filters, sorting; restaurant page; search | Web `/`, `/r/:slug`, `/search` |
| Restaurant covers and dish photos (13 CC0 photos) | `apps/web/public/images/` |
| Guest cart keyed by device, option groups, quantity rules | Web `/cart` |
| One pricing engine for quotes and orders (packaging, distance fee, platform fee, GST, minimum order, COD ceiling) | `services/api/app/core/pricing.py` |
| COD order placement with idempotency key, immutable snapshot, readable order numbers | Web `/checkout`, `/orders` |
| Restaurant console: live orders (accept, reject, prepare, packed), menu manager, shop settings | Web `/partner` |
| Rider app: go online, offers, atomic claim, at store → picked up → at door, complete with OTP, earnings | Web `/rider` |
| Admin console: vendors (approve, reject, publish, pause), zones (create, pause), rider roster | Web `/admin` |
| Vendor lifecycle APIs: apply → approve → menu → publish | API |
| 95 automated tests, lint and type checks | `services/api/tests` |

## Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- MongoDB 7+ (`mongod` on PATH) — or Docker
- Optional: Docker + Docker Compose for the one-command stack

## Quick start (native)

```bash
# 1. API dependencies
make install

# 2. MongoDB as a single-node replica set
mkdir -p .localdb
mongod --dbpath .localdb --port 27017 --replSet rs0 --bind_ip 127.0.0.1 &
mongosh --quiet --eval 'rs.initiate({_id:"rs0",members:[{_id:0,host:"127.0.0.1:27017"}]})'

# 3. Seed five Pune restaurants, menus, photos metadata and demo accounts
cd services/api && python -m scripts.seed --reset && cd ../..

# 4. Run the API (http://127.0.0.1:8000, docs at /docs)
make dev

# 5. In a second terminal: the web app (http://localhost:3000)
cd apps/web && npm install && npm run dev
```

On machines where `mongod` cannot create a UNIX socket, add `--nounixsocket`.

### Quick start (Docker Compose)

```bash
cp env.example .env
docker compose up -d
```

Brings up MongoDB (replica set, auto-init), Redis and the API. Run the seed inside the container:

```bash
docker compose exec api python -m scripts.seed --reset
```

The web app runs on the host with `npm run dev` as above.

## Demo accounts

Outside production (`APP_ENV=local`) the OTP is returned in the API response, and the web login screens display it. No SMS provider is needed.

| Login | Role | Signs in at | Who |
|---|---|---|---|
| `+919000000001` | admin | `/admin` | Ops admin |
| `+919000000002` | partner | `/partner` | Konkani Spice |
| `+919000000003` … `+919000000026` | partner | `/partner` | One per remaining restaurant |
| `+919000000030` | rider | `/rider` | Ravi Rider |
| any other number | customer | `/checkout` | e.g. `9876543210` |

## Demo script — the whole loop in five minutes

1. **Customer** — open `http://localhost:3000`, pick a restaurant, add a dish (options open inline where required), open the cart, continue to checkout, sign in with `9876543210`, add an address, place the order. The order page shows the order number and status.
2. **Restaurant** — open `/partner`, sign in with `+919000000002`, press **Accept**, then **Start preparing**, then **Mark packed**.
3. **Rider** — open `/rider`, sign in with `+919000000030`, press **Go online**, accept the offer, then **At the store → Picked up → At the door**.
4. **Customer** — reload the order page: status is `dispatched` and the four-digit **door code** is shown.
5. **Rider** — type the door code, press **Complete**. The order turns `delivered`, the rider's cash in hand equals the bill total, and the timeline reads `placed → accepted → rider_assigned → ready → dispatched → delivered`.
6. **Admin** — open `/admin`, sign in with `+919000000001`: approve or reject vendor applications, publish an approved kitchen, pause/resume listings, create or pause zones, add riders.

Or run the whole loop headlessly against a running API:

```bash
cd services/api
python -m scripts.smoke_loop
```

## Tests and checks

```bash
make test     # pytest — starts its own mongod on a free port, never touches dev data
make lint     # ruff check + format check
make type     # mypy
make check    # all three
```

Set `MONGO_TEST_URI` to point the suite at an existing replica set instead; CI does this with a service container.

What the 95 tests cover: pricing arithmetic (hand-computed bill, minimum order, fee cap), cart rules (options, merging, single-restaurant, sold-out, closed, quantity limits), orders (snapshot, idempotency replay, COD ceiling, cancellation), fulfilment (accept, reject, foreign-order guard, two riders racing for one delivery, wrong door code, earnings), catalogue, vendor lifecycle and role guards.

## Project layout

```text
.
├── apps/web/                     Next.js app
│   ├── app/                      /, /r/[slug], /search, /cart, /checkout, /orders, /partner, /rider, /admin
│   ├── components/               cards, add-to-cart, order view, phone login, partner/*, admin/*
│   ├── lib/                      typed API clients (customer, partner, admin), formatting, location
│   ├── public/images/            13 CC0 photos + CREDITS.md
│   └── scripts/fetch-photos.py   refetch tool for images
├── services/api/                 FastAPI service
│   ├── app/core/                 config, logging, errors, security, geo, pricing, rate limit
│   ├── app/modules/
│   │   ├── auth/ users/          login, sessions, profile, addresses
│   │   ├── catalog/              zones, restaurants, menus, feed, search
│   │   ├── cart/                 guest cart, option resolution, quote
│   │   ├── orders/               placement, idempotency, history, cancellation
│   │   ├── fulfilment/           partner board, dispatch, rider actions, door OTP
│   │   └── partners/ admin/      vendor lifecycle, admin routes
│   ├── scripts/seed.py           demo data
│   ├── scripts/smoke_loop.py     live end-to-end loop
│   └── tests/                    95 tests
├── docs/architecture.md          system design and build plan
├── docker-compose.yml            MongoDB replica set + Redis + API
├── Makefile                      install / dev / test / lint / type / check
└── env.example                  every setting with local defaults
```

## API overview

All routes are under `/api/v1`; interactive docs at `http://127.0.0.1:8000/docs`.

| Domain | Endpoints |
|---|---|
| Health | `GET /health`, `GET /health/ready` |
| Auth | `POST /auth/otp/request`, `POST /auth/otp/verify`, `POST /auth/refresh`, `POST /auth/logout` |
| Profile | `GET/PATCH /me`, `GET/POST/DELETE /me/addresses` |
| Catalogue | `GET /serviceability/check`, `GET /serviceability/zones`, `GET /restaurants`, `GET /restaurants/{slug}`, `GET /search`, `GET /cuisines` |
| Cart | `GET /cart`, `GET /cart/quote`, `POST /cart/items`, `PATCH /cart/items/{line}`, `DELETE /cart` |
| Orders | `POST /orders`, `GET /orders`, `GET /orders/{id}`, `POST /orders/{id}/cancel` |
| Restaurant | `POST/GET /partner/applications|application`, `PATCH /partner/restaurant|availability`, `GET /partner/orders`, `POST /partner/orders/{id}/accept|reject|preparing|ready`, menu CRUD under `/partner/menu` |
| Rider | `GET /rider/me`, `POST /rider/availability`, `GET /rider/offers`, `POST /rider/offers/{id}/accept`, `POST /rider/deliveries/{id}/status|complete`, `GET /rider/earnings` |
| Admin | `GET /admin/restaurants`, `POST /admin/restaurants/{id}/approve|reject|publish`, `PATCH /admin/restaurants/{id}`, `GET/POST/PATCH /admin/zones`, `GET/POST /admin/riders` |

## Design decisions worth knowing

- **One pricing engine.** Quotes and order placement both call `compute_breakdown`; a quote can never disagree with the bill.
- **Orders are immutable snapshots.** Items, options, prices and the delivery address are copied in at placement.
- **The cart belongs to a device, the order to a user.** Browsing and adding need no login; checkout does.
- **Two state machines.** Order status (`placed → accepted → preparing → ready → dispatched → delivered`) and delivery status (`unassigned → assigned → at_store → picked_up → reached_customer → completed`) meet only at pickup and at handover.
- **The door OTP closes the loop.** A rider cannot mark delivered without the customer's four-digit code, and the code is only revealed once the order is dispatched.
- **One delivery claim is atomic.** Two riders tapping accept produce one success and one `409 DELIVERY_TAKEN`.
- **Money is integer paise everywhere.**
- **Roles are read from the database on every request**, so an approval or a removal applies on the next call, not at token expiry.

## Known gaps

- **Payments:** cash on delivery only — no Razorpay/UPI/card integration, refunds or settlement.
- **Timers:** no background worker; the acceptance SLA and offer expiry are enforced lazily on request, not by a scheduler.
- **Notifications:** none; customers see status by reloading the order page.
- **Token refresh in the web client:** access tokens last 15 minutes and the client does not auto-refresh on 401 — sign in again when it expires.
- **Carts are not merged on login:** the cart is device-scoped; adding on one device and signing in on another gives two carts.
- **Distance** is straight-line × 1.3, not a routing call; `road_distance_km` is the single swap point.
- **Order placement** is not rate limited (OTP requests are).

## Image credits

The 13 photos in `apps/web/public/images` are CC0 / public domain, sourced via the Openverse API. Provenance is listed in `apps/web/public/images/CREDITS.md`; `apps/web/scripts/fetch-photos.py` can refetch any of them.

## Publishing to GitHub

```bash
git init -b main          # already done if you received this as a repository
git add -A
git commit -m "Food delivery marketplace MVP"
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```

`.env`, `.venv/`, `node_modules/`, `.next/`, `.localdb/` and `.pytest-mongo/` are git-ignored.
