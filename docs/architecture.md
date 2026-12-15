# Food delivery marketplace: system architecture and build plan

This document is the build contract for a multi-restaurant food delivery web app on FastAPI and MongoDB, with the customer journey modelled on Swiggy and Zomato. Three decisions shape everything below: the platform is a marketplace with many restaurants, payments run through Razorpay with UPI plus cash on delivery, and delivery uses an in-house rider role that moves orders through status updates without a live map in the first release.

Once you approve this, Phase 0 is the first commit.

## Decisions at a glance

| Area | Choice | Why |
|---|---|---|
| Product shape | Multi-restaurant marketplace | Matches the Swiggy and Zomato reference, and the schema supports one restaurant on day one |
| Backend | FastAPI, Python 3.12, async | Fast, typed, WebSocket-native, strong ecosystem for payments and geospatial work |
| Database | MongoDB 7 replica set, Atlas | Menu and order documents are naturally nested; geo queries for riders and zones are first class |
| Frontends | One Next.js app with role-gated areas | Customer, restaurant, rider and admin share types, auth and design tokens |
| Payments | Razorpay Orders plus Checkout, UPI and cards, plus cash on delivery | India-first, hosted checkout keeps card data off our servers |
| Delivery | Rider PWA with status transitions and a door OTP | No map tiles, no GPS stream, no driver app store release in v1 |
| Realtime | WebSocket per order plus Redis pub/sub | Order status without polling |

## 1. Scope of the first release

### In scope

- Browse restaurants and menus by delivery location, with filters, search and sorting.
- Cart with item options, add-ons, single-restaurant enforcement and a live price quote.
- Checkout with saved addresses, coupons, UPI and card payment, and cash on delivery.
- Restaurant console: order accept and reject, kitchen status, menu and timings management.
- Rider PWA: offers, accept, pickup, deliver, door OTP, earnings.
- Admin console: vendor approval, refunds, zones, coupons, live operations board.
- Post-order: reviews, receipts, cancellation and refunds, order history.

### Out of scope in v1

- Live rider GPS on a map for the customer. Status bar and ETA only; the schema already stores the last known location so the map can be added without migration.
- Table booking, grocery or dark-store inventory, subscriptions, loyalty points, multi-city.
- Native iOS and Android apps. The rider PWA covers the phone case.
- Scheduled or pre-order meals, and split payments.

### The four roles

| Role | Who | What they do |
|---|---|---|
| Customer | Public web visitor | Finds food, builds a cart, pays, tracks the order |
| Restaurant partner | Vendor staff | Accepts orders, runs the kitchen, manages menu, prices and timings |
| Rider | Platform fleet | Accepts delivery offers, picks up, delivers, collects cash |
| Admin | Platform operator | Approves vendors, handles refunds, zones, coupons, disputes, payouts |

## 2. Technology stack and why

| Layer | Choice | Why this one |
|---|---|---|
| API framework | FastAPI 0.115 on Python 3.12, fully async | Typed dependency injection, automatic OpenAPI, native WebSockets |
| Validation | Pydantic v2 | One model definition for request bodies, responses and Mongo documents |
| MongoDB driver | Motor plus Beanie ODM | Beanie gives Pydantic documents and queries without an ORM mismatch |
| Database | MongoDB 7 replica set | Multi-document transactions need a replica set, so Atlas or a local single-node replica set |
| Cache and bus | Redis 7 | Cart cache, rate limits, OTP throttles, idempotency keys, WebSocket fan-out |
| Task queue | Celery with Redis broker and Celery Beat | Order timers, dispatch, refunds, settlement, nightly reconciliation |
| Realtime | FastAPI WebSockets, Redis pub/sub fan-out | Horizontally scalable, no extra service to run |
| Customer app | Next.js 14 App Router, TypeScript, Tailwind, TanStack Query | Server components for fast first paint, client cache for cart and status |
| State | Zustand for cart UI, server state in TanStack Query | Small surface, no Redux ceremony |
| Maps | Google Maps Platform: Places, Geocoding, Distance Matrix | Address autocomplete quality matters more than cost at this stage |
| Media | Cloudflare R2 with signed uploads | Cheap egress for menu photos, S3-compatible |
| Payments | Razorpay Orders plus Checkout plus webhooks | UPI intent flow, refunds, settlement reports |
| Messaging | MSG91 for SMS OTP, FCM for web push | India delivery for SMS, free web push for status |
| Observability | Sentry, OpenTelemetry, Prometheus and Grafana, structlog | Trace one order end to end across API, worker and webhook |
| Testing | pytest, httpx AsyncClient, testcontainers, Playwright | Real Mongo and Redis in tests, browser tests for the checkout path |
| Packaging | Docker Compose locally, ECS Fargate or Render in production | Same image in every environment |
| CI | GitHub Actions: lint, type check, test, build, deploy | Fails on mypy or pytest, not on review |

Beanie is the one opinionated pick. If you prefer plain PyMongo with hand-written repositories, the data model below is unchanged; only the repository layer differs.

## 3. System architecture

The system is one FastAPI application behind a proxy, one MongoDB replica set, one Redis instance and a set of Celery workers. Clients never touch the database; webhooks are the only inbound channel from outside that is not a user request.

```mermaid
flowchart LR
  subgraph Clients
    WEB[Customer web]
    REST[Restaurant console]
    RIDER[Rider PWA]
    ADMIN[Admin console]
  end
  subgraph Edge
    CDN[CDN and static assets]
    PROXY[Reverse proxy with TLS]
  end
  subgraph API[FastAPI application]
    ROUTES[REST API v1]
    WS[WebSocket gateway]
    HOOKS[Webhook handlers]
    AUTH[Auth and RBAC]
  end
  subgraph Async
    REDIS[(Redis)]
    WORKERS[Celery workers]
    BEAT[Celery beat]
  end
  DB[(MongoDB replica set)]
  PAY[Razorpay]
  MAPS[Maps and geocoding]
  MSG[SMS and push]
  R2[(Object storage)]
  WEB --> CDN
  WEB --> PROXY
  REST --> PROXY
  RIDER --> PROXY
  ADMIN --> PROXY
  PROXY --> ROUTES
  PROXY --> WS
  PAY --> HOOKS
  ROUTES --> AUTH
  ROUTES --> DB
  ROUTES --> REDIS
  ROUTES --> PAY
  ROUTES --> MAPS
  ROUTES --> R2
  WORKERS --> DB
  WORKERS --> REDIS
  WORKERS --> MSG
  WORKERS --> PAY
  BEAT --> WORKERS
  WS --> REDIS
  WS --> DB
  HOOKS --> DB
  HOOKS --> REDIS
```

### What each part does

- **FastAPI process.** Stateless. Any number of replicas behind the proxy. Holds no order state in memory, so a restart never loses an order.
- **WebSocket gateway.** Same process, a separate route. A client subscribes to `order:{id}` or `restaurant:{id}` and receives one JSON message per state change. Redis pub/sub lets any replica deliver a message published by any other replica.
- **Celery workers.** Own every clock: the three-minute restaurant acceptance timer, rider offer windows, auto-cancel, refund retries, payout runs, reconciliation.
- **MongoDB.** Source of truth for everything. Orders are immutable snapshots of prices, addresses and menu items at the moment of placement.
- **Redis.** Never source of truth. Losing it costs performance and in-flight timers, nothing else.
- **Razorpay.** Hosted checkout. We create the order, they take the money, the webhook tells us it landed.

### Why not microservices

At this scale a single well-structured service is faster to build and debug. The module boundaries below are strict enough that splitting orders, catalogue and dispatch into separate services later is a mechanical change, not a rewrite.

## 4. MongoDB data model

### Conventions

- All money is stored as integer paise, never floats. `24900` means ₹249.00.
- References are `ObjectId` in a `_id` field of the referenced document, or an embedded snapshot where history matters.
- Every document carries `created_at` and `updated_at` in UTC. The browser renders local time.
- Orders embed a price snapshot. If a restaurant edits a price tomorrow, yesterday's order must still show what the customer paid.
- Soft delete with `deleted_at` for vendors and menu items, hard delete only for carts.
- Every collection that grows without bound has a TTL or an archive job.

### Identity

| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `users` | Customers, partners, riders, admins in one table with roles | `phone`, `name`, `email`, `roles`, `status`, `default_address_id` | unique `phone`; `roles` |
| `addresses` | Saved delivery addresses | `user_id`, `label`, `line1`, `line2`, `city`, `pincode`, `location` as GeoJSON Point, `instructions` | `user_id`; `location` 2dsphere |
| `sessions` | Refresh token families | `user_id`, `refresh_hash`, `device`, `expires_at`, `rotated_at` | `user_id`; TTL on `expires_at` |
| `otp_requests` | Phone OTP state | `phone`, `code_hash`, `attempts`, `expires_at`, `consumed` | TTL 10 min |

Roles are an array, so one person can be a customer and a rider without a second account.

### Catalogue and vendors

| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `restaurants` | Vendor profile and settings | `name`, `slug`, `owner_user_id`, `status`, `cuisines`, `location`, `address`, `zone_id`, `timings`, `prep_time_min`, `rating_avg`, `commission_pct`, `min_order`, `packaging_fee`, `is_open_override`, `image_key` | unique `slug`; `location` 2dsphere; `zone_id` plus `status`; text index on `name` and `cuisines` |
| `restaurant_staff` | Who can act for a vendor | `restaurant_id`, `user_id`, `role` | unique compound `restaurant_id` plus `user_id` |
| `serviceability_zones` | Delivery polygons per city | `city`, `name`, `boundary` GeoJSON Polygon, `base_delivery_fee`, `per_km_fee`, `max_radius_km`, `active` | `boundary` 2dsphere; `city` |
| `menu_categories` | Menu sections | `restaurant_id`, `name`, `sort_order`, `active` | `restaurant_id` plus `sort_order` |
| `menu_items` | Dishes | `restaurant_id`, `category_id`, `name`, `description`, `price_paise`, `image_key`, `veg`, `available`, `option_groups`, `addons`, `sort_order` | `restaurant_id` plus `available`; text index on `name` |
| `coupons` | Discount rules | `code`, `type`, `value`, `max_discount_paise`, `min_order_paise`, `applies_to`, `restaurant_ids`, `zone_ids`, `starts_at`, `ends_at`, `usage_limit`, `per_user_limit`, `active` | unique `code`; `active` plus `ends_at` |
| `coupon_redemptions` | One row per use | `coupon_id`, `user_id`, `order_id`, `discount_paise` | unique `order_id`; `user_id` plus `coupon_id` |

Option groups live inside the menu item as an embedded array: a group has `name`, `min_select`, `max_select` and a list of choices with a price delta. That keeps a menu render to one query.

### Ordering

| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `carts` | One active cart per user and restaurant | `user_id` or `device_id`, `restaurant_id`, `items`, `coupon_code`, `updated_at` | unique `user_id` plus `restaurant_id` where active; TTL 30 days |
| `orders` | The order, with full snapshot | `order_number`, `user_id`, `restaurant_id`, `items`, `pricing`, `address`, `status`, `delivery_status`, `payment`, `rider_id`, `timeline`, `eta_at`, `cancel_reason` | unique `order_number`; `user_id` plus `created_at`; `restaurant_id` plus `status`; `status` plus `created_at`; `rider_id` plus `delivery_status` |
| `order_events` | Append-only audit of every transition | `order_id`, `from`, `to`, `actor_type`, `actor_id`, `reason`, `at` | `order_id` plus `at` |
| `payments` | Gateway attempts and results | `order_id`, `provider`, `provider_order_id`, `provider_payment_id`, `method`, `amount_paise`, `status`, `raw_webhook` | unique `provider_payment_id`; `order_id`; `status` |
| `refunds` | Refund records | `order_id`, `payment_id`, `amount_paise`, `reason`, `status`, `provider_refund_id`, `initiated_by` | `order_id`; `status` and `created_at` |
| `webhook_events` | Raw webhook log for replay and debugging | `provider`, `event_id`, `payload`, `signature_valid`, `processed_at` | unique `provider` plus `event_id` |

### Fulfilment

| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `riders` | Rider profile and availability | `user_id`, `vehicle`, `status`, `current_location`, `zone_id`, `rating_avg`, `cash_in_hand_paise`, `active` | unique `user_id`; `status` plus `zone_id`; `current_location` 2dsphere |
| `deliveries` | One per order fulfilment, decoupled from the order document | `order_id`, `rider_id`, `status`, `offers`, `picked_up_at`, `delivered_at`, `distance_km`, `rider_fee_paise`, `proof` | unique `order_id`; `rider_id` plus `status` |
| `rider_payouts` | Weekly earnings and cash settlement | `rider_id`, `period`, `deliveries`, `gross_paise`, `cash_collected_paise`, `net_paise`, `status` | `rider_id` plus `period` |

### Engagement and operations

| Collection | Purpose | Key fields | Indexes |
|---|---|---|---|
| `reviews` | Ratings per order | `order_id`, `user_id`, `restaurant_id`, `rider_id`, `food_rating`, `delivery_rating`, `comment`, `moderated` | unique `order_id`; `restaurant_id` plus `created_at` |
| `notifications` | Outbound message log | `user_id`, `channel`, `template`, `payload`, `status` | `user_id` plus `created_at` |
| `idempotency_keys` | Guards duplicate POSTs | `key`, `user_id`, `route`, `response_body`, `status` | unique `key`; TTL 24 h |
| `audit_logs` | Admin and support actions | `actor_id`, `action`, `entity`, `entity_id`, `before`, `after` | `entity` plus `entity_id`; `actor_id` |
| `settings` | Runtime config: fees, timers, COD limits | `key`, `value`, `updated_by` | unique `key` |

Fees and timers live in `settings`, not in code, so operations can change a delivery fee or the acceptance window without a deploy.

### The order document

```json
{
  "order_number": "FD-2603-000481",
  "user_id": "665f...",
  "restaurant_id": "6650...",
  "status": "ACCEPTED",
  "delivery_status": "UNASSIGNED",
  "items": [
    {
      "menu_item_id": "6661...",
      "name": "Paneer Butter Masala",
      "unit_price_paise": 32000,
      "quantity": 1,
      "options": [{"group": "Portion", "choice": "Half", "delta_paise": -4000}],
      "line_total_paise": 28000
    }
  ],
  "pricing": {
    "item_total_paise": 28000,
    "packaging_paise": 1500,
    "delivery_fee_paise": 2500,
    "platform_fee_paise": 500,
    "surge_paise": 0,
    "tax_paise": 1400,
    "coupon_code": "WELCOME50",
    "discount_paise": 5000,
    "total_paise": 28900
  },
  "address": {"label": "Home", "line1": "12 Baner Road", "city": "Pune", "location": {"type": "Point", "coordinates": [73.78, 18.56]}},
  "payment": {"method": "UPI", "status": "CAPTURED", "provider_payment_id": "pay_Nx..."},
  "eta_at": "2026-03-04T13:42:00Z",
  "timeline": [
    {"at": "2026-03-04T13:02:10Z", "event": "PLACED"},
    {"at": "2026-03-04T13:03:40Z", "event": "ACCEPTED"}
  ]
}
```

The `timeline` array is the customer-facing tracker. `order_events` holds the same transitions with actor identity and reasons, for disputes.

## 5. Two state machines, not one

Order status answers "how is the food". Delivery status answers "where is the rider". Keeping them separate means a rejection or cancellation does not corrupt fulfilment history, and rider reassignment does not rewrite the order.

```mermaid
stateDiagram-v2
  [*] --> PENDING_PAYMENT
  PENDING_PAYMENT --> PLACED: payment captured or COD confirmed
  PENDING_PAYMENT --> ABANDONED: 10 minutes pass
  PLACED --> ACCEPTED: restaurant accepts
  PLACED --> REJECTED: restaurant rejects
  PLACED --> EXPIRED: no response in 3 minutes
  ACCEPTED --> PREPARING: kitchen starts
  PREPARING --> READY: packed and waiting
  ACCEPTED --> CANCELLED: customer or support cancels
  PREPARING --> CANCELLED
  READY --> CANCELLED
  READY --> DISPATCHED: rider picked up
  DISPATCHED --> DELIVERED: handed over with OTP
  DELIVERED --> [*]
  REJECTED --> [*]
  EXPIRED --> [*]
  CANCELLED --> [*]
  ABANDONED --> [*]
```

```mermaid
stateDiagram-v2
  [*] --> UNASSIGNED
  UNASSIGNED --> ASSIGNED: rider accepts offer
  UNASSIGNED --> FAILED: no rider in 8 minutes
  ASSIGNED --> AT_STORE
  AT_STORE --> PICKED_UP
  PICKED_UP --> REACHED_CUSTOMER
  REACHED_CUSTOMER --> COMPLETED: door OTP verified
  ASSIGNED --> UNASSIGNED: offer expired or rider dropped
  AT_STORE --> UNASSIGNED: rider drops before pickup
  COMPLETED --> [*]
  FAILED --> [*]
```

Every transition runs through one function, `order_service.transition(order_id, to_status, actor, reason)`. It checks the allowed edge, writes `order_events`, updates the order, publishes a WebSocket message and schedules the next timer. No route writes `status` directly.

### Rider assignment

The dispatcher runs when an order reaches `ACCEPTED` and is due for pickup within the prep time, so the rider arrives as the food is packed.

1. Query `riders` with `status: AVAILABLE`, `active: true`, inside the zone, sorted by distance from the restaurant using a `2dsphere` near query, limit 10.
2. Offer to the nearest 3 at once, each with a 25-second window.
3. First acceptance wins through an atomic `findOneAndUpdate` on the delivery plus rider, so two riders cannot take the same order.
4. No acceptance: offer the next 3, up to 3 rounds.
5. Still nothing after 8 minutes: widen the radius, add a surge incentive, notify the operations channel, and let support assign manually.
6. A rider who drops after accepting returns the delivery to `UNASSIGNED` without touching the order status.

## 6. Pricing and checkout maths

The client never sends a price. It sends items, options and a coupon code, and the server computes the total from current menu data.

### Order of computation

1. Resolve each item and its chosen options against the live menu; reject anything unavailable or from another restaurant.
2. Sum line totals into `item_total_paise`.
3. Add packaging, from the restaurant document.
4. Compute road distance from restaurant to address with the Distance Matrix API, cache it for 24 hours, then apply the zone fee formula.
5. Add the platform fee and any surge, both from `settings`.
6. Validate the coupon: active window, minimum order, zone and restaurant scope, per-user limit, first-order-only rule.
7. Apply tax: 5% GST on food, 18% on delivery and platform fees. Rates are config, not constants.
8. Clamp the total so it never falls below a configured floor, round to the nearest rupee.
9. Re-run the same function inside `POST /orders` and store the result. The stored pricing is the invoice.

| Component | Typical default | Who receives it |
|---|---|---|
| Item subtotal | Menu price times quantity | Restaurant |
| Packaging | ₹10 to ₹20 per order | Restaurant |
| Delivery fee | ₹25 base, ₹7 per km beyond 3 km, capped ₹60 | Platform, shared with rider |
| Platform fee | ₹5 flat | Platform |
| Surge | ₹0 to ₹30 by demand | Platform |
| GST | 5% on food, 18% on fees | Government |
| Coupon | Rule based | Split as configured |

Cash on delivery is refused when any of these hold: total above the configured cap, address outside the inner zone, or the customer has two or more COD cancellations in 30 days.

## 7. The customer journey, step by step

This is the flow the whole system exists to serve. Each step names what the browser does and the endpoint it calls.

### Stage 1: arriving on the site

1. The visitor opens the site. Next.js serves a cached shell with a location prompt, so first paint does not wait for the database.
2. The browser asks for geolocation, or the visitor types an address and picks from Places autocomplete.
3. `POST /api/v1/serviceability/check` with latitude and longitude returns `serviceable`, the zone, the delivery fee rule, an ETA range and the count of open restaurants nearby.
4. Outside every zone: the page offers a waitlist form and captures the phone number. That list is how you pick the next zone.
5. The resolved location is stored in a cookie and local storage, so the next visit skips the prompt.

### Stage 2: discovery

1. `GET /api/v1/restaurants` with location, filters and a sort key returns the home feed: nearby, top rated, fastest, offers, plus a cuisine rail. Results are cached in Redis per zone for 60 seconds.
2. Filters map to query parameters: cuisine, pure veg, rating floor, price band, delivery time under 30 minutes, has offers.
3. `GET /api/v1/search?q=` runs a text query over restaurant and dish names, weighted by distance.
4. `GET /api/v1/restaurants/{slug}` returns the profile and the full menu grouped by category, with availability flags and the open or closed state derived from timings and the override flag.
5. A closed restaurant stays visible but cannot accept items; the item button is disabled with the next opening time.

### Stage 3: building the cart

1. `POST /api/v1/cart/items` sends the item id, quantity and chosen options. The server resolves the current price, validates availability and restaurant open state, and rejects an item from a second restaurant with `CART_RESTAURANT_MISMATCH`.
2. The cart lives in Mongo keyed by user or device plus restaurant, and is written through to Redis for fast reads.
3. `GET /api/v1/cart/quote` returns the full breakdown before checkout: item total, packaging, delivery fee for this address, taxes, coupon effect, minimum-order shortfall.
4. The cart screen nudges: add ₹40 more for free delivery, or a one-tap add-on row from the same kitchen.
5. Abandoned carts are nudged once by web push after 45 minutes, only if the visitor allowed notifications.

### Stage 4: identity and address

1. Login is required at checkout, not at browse. `POST /api/v1/auth/otp/request` sends a six-digit OTP over SMS, throttled to three sends per phone per hour.
2. `POST /api/v1/auth/otp/verify` returns a 15-minute access token and a 30-day rotating refresh token. The OTP is single-use and dies after five wrong attempts.
3. New users set a name; returning users skip straight to the address list.
4. Address: pick a saved one or drop a pin. The pin is reverse-geocoded, checked against the zone polygon, and saved with a label and rider instructions.
5. The address bar on the menu shows the ETA recomputed for that address, not just the zone average.

### Stage 5: checkout and payment

1. `GET /api/v1/checkout/summary` recomputes everything server-side one final time: items, fees, tax, coupon, ETA, and the list of payment methods allowed for this order.
2. The customer picks UPI, card or cash on delivery. COD availability is decided by the rules in section 6.
3. `POST /api/v1/orders` with an `Idempotency-Key` header creates the order in `PENDING_PAYMENT` with the pricing snapshot, the address snapshot and a 10-minute expiry.
4. Online payment: `POST /api/v1/payments/intent` creates a Razorpay order and returns its id. The browser opens Razorpay Checkout.
5. Razorpay calls the webhook `payment.captured`. The handler verifies the signature, stores the raw event, marks the payment `CAPTURED` and moves the order to `PLACED` in a single transaction. The browser learns the result over the WebSocket, so a closed tab never leaves a paid order looking unpaid.
6. COD: the order moves straight to `PLACED` with method cash, and `cash_expected_paise` is set for rider reconciliation.
7. Payment failure or dismissal: the order stays `PENDING_PAYMENT` and the customer can retry for 10 minutes. A Celery task then abandons it, releases the coupon redemption and frees the rider slot.

### Stage 6: restaurant acceptance

1. The restaurant console receives a WebSocket event and plays an alert tone. The order appears on the live board with a countdown of three minutes.
2. Accept: the order becomes `ACCEPTED`, the ETA is set from prep time plus travel time, and the customer sees the confirmed time.
3. Reject with a reason (out of stock, kitchen closed, too busy): the order is cancelled, a full refund is queued, and the customer is offered the same cart at a nearby restaurant.
4. No response in three minutes: Celery marks it `EXPIRED`, cancels, refunds fully and flags the vendor. Repeated expiries lower the vendor's ranking and eventually pause the listing.
5. The kitchen prints a ticket and moves the order to `PREPARING`, then `READY` when packed.

### Stage 7: rider assignment and delivery

1. The dispatcher offers the delivery to nearby available riders as described in section 5.
2. The rider sees the offer in the PWA with pickup distance, drop distance, payout and estimated time, and has 25 seconds to accept.
3. The rider taps Navigate, which opens the phone's own maps app. No in-app map in v1.
4. Status taps move the delivery: `AT_STORE`, `PICKED_UP`, `REACHED_CUSTOMER`. Each tap updates the customer's tracker within a second over WebSocket.
5. Door OTP: the customer sees a four-digit code. The rider types it to complete a cash order or any order above the configured value. This is the cheapest strong defence against false delivery claims.
6. Photo proof is optional and stored in object storage, attached to the delivery record.
7. If the rider cannot reach the customer, they wait three minutes, call through a masked number, then mark `UNDELIVERABLE`, which opens a support ticket rather than closing the order.

### Stage 8: after delivery

1. The order becomes `DELIVERED` and the receipt is emailed and stored on the order.
2. A rating prompt asks for food and delivery separately. Reviews are moderated and aggregated into `rating_avg` by a nightly job.
3. Cash orders add to the rider's `cash_in_hand_paise`, settled at the next payout run.
4. A complaint within 24 hours lets support raise a partial or full refund. `POST /api/v1/admin/refunds` calls Razorpay and tracks the state to completion.
5. The order stays in history with its full timeline. Nothing is deleted.

### The happy path in one picture

```mermaid
sequenceDiagram
  participant C as Customer
  participant W as Web app
  participant A as FastAPI
  participant DB as MongoDB
  participant P as Razorpay
  participant R as Restaurant
  participant D as Rider
  C->>W: Pick items and go to checkout
  W->>A: POST /orders with idempotency key
  A->>DB: Insert order PENDING_PAYMENT
  A->>P: Create gateway order
  P-->>W: Checkout widget
  W->>P: Pay with UPI
  P->>A: Webhook payment.captured
  A->>DB: Order PLACED, payment CAPTURED
  A-->>R: New order event
  R->>A: Accept then mark READY
  A->>D: Dispatch offer
  D->>A: Accept, pickup, deliver with OTP
  A-->>C: Status updates over WebSocket
```

## 8. Restaurant and admin workflows

### Vendor onboarding, in order

1. The restaurant applies from a public form: name, address, phone, cuisines, FSSAI licence number, GST number, bank details, menu photos.
2. Admin reviews documents in the console and approves, which creates the restaurant in `pending_menu` state.
3. The vendor uploads a menu through a CSV template or the UI, sets prep time, packaging fee, minimum order and weekly timings.
4. Admin maps the restaurant into a zone, sets the commission percentage and flips it live.
5. The vendor gets a console login bound through `restaurant_staff`. Every listing change is audited.

### Admin console, the daily jobs

- Live board: every active order with status, age, rider and a force-cancel action.
- Refunds and disputes: raise, approve, track.
- Riders: onboarding, documents, availability, payouts, cash settlement.
- Zones and fees: draw polygons, set delivery pricing, pause a zone during an outage.
- Promotions: coupons with budget caps so a wrong code cannot drain the margin.
- Health: order acceptance rate per vendor, cancellation rate, average prep time, refund rate.

## 9. API surface

### Conventions

- Base path `/api/v1`. Breaking changes get `/api/v2`, never a silent edit.
- Auth is `Authorization: Bearer` with a short-lived access token. Role checks are dependency guards per route, not per controller.
- `POST /orders` and `POST /payments/intent` require an `Idempotency-Key` header. Replays return the stored response.
- Lists paginate by cursor, not offset, because feeds shift under you.
- Money crosses the wire as integer paise; timestamps as ISO 8601 UTC.
- Errors share one envelope:

```json
{
  "error": {
    "code": "ITEM_UNAVAILABLE",
    "message": "Paneer Butter Masala is no longer available",
    "details": {"menu_item_id": "6661..."},
    "request_id": "req_8f2c"
  }
}
```

### Endpoints by domain

| Method and path | Who | What it does |
|---|---|---|
| `POST /auth/otp/request` | Public | Send an OTP to a phone |
| `POST /auth/otp/verify` | Public | Exchange OTP for tokens |
| `POST /auth/refresh` | Customer | Rotate refresh token |
| `GET /me` | Any role | Profile, roles, addresses |
| `POST /serviceability/check` | Public | Zone, ETA, fees for a point |
| `GET /restaurants` | Public | Feed by location and filters |
| `GET /restaurants/{slug}` | Public | Profile and menu |
| `GET /search` | Public | Restaurants and dishes |
| `GET /cart` | Customer | Current cart and quote |
| `POST /cart/items` | Customer | Add or change an item |
| `DELETE /cart` | Customer | Clear the cart |
| `POST /cart/coupon` | Customer | Apply or remove a code |
| `GET /checkout/summary` | Customer | Final priced summary |
| `POST /orders` | Customer | Place an order |
| `GET /orders` | Customer | Order history |
| `GET /orders/{id}` | Customer | Detail and timeline |
| `POST /orders/{id}/cancel` | Customer | Cancel within the window |
| `WS /ws/orders/{id}` | Customer | Live status stream |
| `POST /payments/intent` | Customer | Create a gateway order |
| `POST /payments/webhook` | Razorpay | Signed payment events |
| `GET /partner/orders` | Restaurant | Live board and history |
| `POST /partner/orders/{id}/accept` | Restaurant | Accept, with prep time |
| `POST /partner/orders/{id}/reject` | Restaurant | Reject with reason |
| `POST /partner/orders/{id}/ready` | Restaurant | Mark packed |
| `GET /partner/menu` and `POST /partner/menu/items` | Restaurant | Menu management |
| `PATCH /partner/availability` | Restaurant | Open, close, pause |
| `GET /rider/offers` | Rider | Current offer |
| `POST /rider/offers/{id}/accept` | Rider | Claim the delivery |
| `POST /rider/deliveries/{id}/status` | Rider | AT_STORE, PICKED_UP, REACHED_CUSTOMER, COMPLETE |
| `POST /rider/availability` | Rider | Go online or offline, send last location |
| `GET /rider/earnings` | Rider | Payouts and cash in hand |
| `GET /admin/orders` | Admin | Live operations board |
| `POST /admin/orders/{id}/cancel` | Admin | Force cancel with refund |
| `POST /admin/refunds` | Admin | Raise a refund |
| `POST /admin/restaurants/{id}/approve` | Admin | Approve a vendor |
| `GET /admin/metrics` | Admin | Marketplace health |

### Placing an order

```bash
curl -X POST https://api.example.com/api/v1/orders \
  -H "Authorization: Bearer [CREDENTIAL REDACTED] \
  -H "Idempotency-Key: 9f1c-order-1" \
  -H "Content-Type: application/json" \
  -d '{"cart_id":"665f...","address_id":"6660...","payment_method":"UPI","coupon_code":"WELCOME50"}'
```

The response is `201` with the order id, order number, total and the Razorpay order id when the method is online. A replay with the same key returns the same body and never creates a second order.

## 10. Security, privacy and compliance

- No card data ever reaches our servers. Razorpay Checkout is hosted and we store only ids and the last four digits.
- Every webhook is verified against its signature before parsing, and the raw body is stored for replay. Duplicate event ids are dropped.
- Access tokens are 15 minutes, refresh tokens rotate on use, and a reused refresh token revokes the whole family.
- Passwords do not exist. Phone OTP is the only login, with per-phone and per-IP throttles and a six-digit code hashed at rest.
- Role checks are dependency-level. A customer token can never reach a partner or admin route, and a partner can only touch its own restaurant id.
- Phone numbers and addresses are encrypted at field level with a key from the secret manager, and masked in logs and rider screens.
- Rate limits in Redis: 60 requests per minute per IP on public routes, 10 per minute on OTP, 5 per minute on order placement.
- Admin and support actions write to `audit_logs` with before and after state.
- Compliance for India: FSSAI and GST details on invoices, GST breakdown stored per order, DPDP Act consent captured at signup, and a documented retention period that keeps order and invoice records after account deletion.
- Secrets from the environment only, never in the repo. `.env` files stay out of git and the CI runs a secret scan.

## 11. Background jobs

| Job | Trigger | What it does |
|---|---|---|
| `order.expire_pending` | 10 min after creation | Abandon unpaid orders, release the coupon |
| `order.check_acceptance` | 3 min after PLACED | Expire, refund, flag the vendor |
| `dispatch.offer_order` | Order ACCEPTED, timed to prep | Find and offer to riders |
| `dispatch.offer_timeout` | 25 s per offer | Roll to the next rider or batch |
| `dispatch.escalate` | 8 min unassigned | Widen radius, surge, alert support |
| `payment.reconcile` | Hourly | Compare gateway settlements against `payments` and flag gaps |
| `refund.retry` | Every 10 min | Retry failed refunds with backoff |
| `review.aggregate` | Nightly | Recompute restaurant and rider ratings |
| `vendor.health` | Nightly | Acceptance rate, cancellations, prep time, ranking score |
| `payout.weekly` | Monday 06:00 | Rider earnings and cash settlement |
| `analytics.rollup` | Nightly | Daily order, revenue and refund facts |

## 12. Performance and scale

Design point for the first year: 200 restaurants, 20,000 customers, 3,000 orders a day, a peak of 300 orders in an hour around dinner.

- p95 API latency under 300 ms for reads, under 800 ms for order placement.
- Restaurant sees a new order within 2 seconds of payment capture.
- Customer sees a status change within 1 second.
- Home feed cached in Redis per zone for 60 seconds; menu cached per restaurant for 30 seconds and invalidated on edit.
- Every query in the model above is covered by an index; no collection scans in the order path.
- WebSocket fan-out through Redis pub/sub, so API replicas stay stateless and scale horizontally.
- Read replicas for admin analytics, never for the order path.
- A load test at 3 times peak runs before launch, with the checkout path as the target.

## 13. Deployment

| Environment | What runs there | Notes |
|---|---|---|
| Local | Docker Compose: Mongo single-node replica set, Redis, API, worker, web | Seeded fixtures and Razorpay test keys |
| Staging | Same as production at one replica, real test gateway | Webhook tunnel for Razorpay, seeded demo data |
| Production | 2 or more API tasks behind a load balancer, 2 workers, Atlas M10, managed Redis, R2 | Autoscale on CPU and request count |

```bash
# Local stack
cp .env.example .env
docker compose up -d
uvicorn app.main:app --reload --port 8000
npm run dev --workspace web
```

Mongo has no migrations in the SQL sense. Schema changes ship as idempotent scripts in `scripts/migrations/`, each with a dry-run flag and a run log.

## 14. Repository layout

```text
fooddelivery/
  apps/
    web/                  Next.js: customer, partner, rider, admin route groups
  services/
    api/
      app/
        main.py
        core/             config, security, logging, errors, rate limits
        db/               mongo client, indexes, migrations runner
        modules/
          auth/  users/  catalog/  cart/  orders/
          payments/  dispatch/  partners/  admin/  reviews/
        realtime/         websocket manager, redis pubsub
        workers/          celery app, tasks, schedules
      tests/
  packages/
    shared-types/         generated from OpenAPI, shared with web
  infra/
    docker/  github-actions/  terraform/
  docs/
    architecture.md       this document
```

Each module holds `router.py`, `schemas.py`, `models.py`, `service.py` and `repository.py`. Routes stay thin; business rules live in services, and only services call repositories.

## 15. Build phases

| Phase | What ships | Exit criteria | Days |
|---|---|---|---|
| 0. Foundation | Repo, Docker Compose, CI, config, logging, error envelope, Mongo indexes, auth with OTP and roles | A logged-in user can call a protected route in staging | 3 |
| 1. Catalogue | Zones, restaurants, menus, admin vendor approval, home feed, search, restaurant page | A seeded restaurant is browsable end to end | 5 |
| 2. Cart and pricing | Cart service, option groups, single-restaurant rule, pricing engine, coupons, quote endpoint | Quote matches a hand-computed total on 10 test cases | 4 |
| 3. Orders and payments | Order placement, idempotency, Razorpay checkout, webhooks, COD, history, cancellation | A real test payment moves an order to PLACED and survives a webhook replay | 7 |
| 4. Partner console | Live board, accept, reject, ready, menu management, timers and expiry | Vendor accepts in under 10 seconds from a phone | 5 |
| 5. Dispatch and delivery | Rider PWA, offers, atomic acceptance, status transitions, door OTP, earnings | One order completes end to end with three devices | 5 |
| 6. Post-order and admin | Reviews, refunds, receipts, admin board, metrics, payouts, notifications | A refund reaches completed against the test gateway | 5 |
| 7. Hardening | Rates, security review, load test at 3 times peak, runbooks, observability dashboards | Load test passes, Sentry quiet, on-call runbook written | 4 |

That is roughly 38 working days for one developer, before design polish and content. Phases 1 to 3 are the critical path; 4 and 5 can run in parallel with a second pair of hands.

## 16. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Scope creep into live maps, loyalty or native apps | Launch slips by weeks | The out-of-scope list in section 1 is contractual for v1 |
| Rider supply too thin at launch | Orders expire before pickup | Launch in a single dense zone, cap orders per rider, keep the escalation path to manual assignment |
| Lost webhook leaves a paid order unpaid | Chargebacks and angry customers | Reconciliation job hourly, plus a client-side status poll after checkout |
| Vendor acceptance is slow on a shared phone | Orders expire | Loud console alerts, a 3-minute SLA, ranking penalties, and a phone-number fallback with a one-tap accept link |
| Address and pin errors in dense Indian streets | Wrong deliveries | Reverse geocode plus a rider-facing landmark field, and a call-masked contact button |
| Mongo writes without a replica set | Transactions unavailable | Atlas, or a single-node replica set in Compose from day one |
| Fee rules hardcoded | Every pricing change needs a deploy | All fees, timers and limits read from `settings` |

## 17. What I need from you before Phase 0

1. Product name, domain, and the city and zone you launch in. Zones need a polygon; I can start with a pincode list and draw the polygon later.
2. Razorpay account with test keys, and whether the business entity and bank account are ready for live mode.
3. SMS provider: MSG91 or Twilio. Indian SMS needs DLT template registration, which takes a few days, so start it now.
4. A Google Maps Platform key with Places, Geocoding and Distance Matrix enabled, and a billing cap.
5. Commission model: flat percentage of the item subtotal, or a per-order fee. This changes the payout and settlement tables.
6. Cash on delivery limits: maximum order value and whether new customers get it at all.
7. Menu and brand assets for the first three to five restaurants: names, prices, photos, prep times, timings.
8. FSSAI and GST details that must appear on the invoice, and the legal entity name.
9. Whether the rider PWA should be in this same Next.js app or its own smaller app. My recommendation is the same app at `/rider`, deployed together.
10. Design direction: a colour and type reference you like, or I pick a clean modern palette and you approve it at the first screen.

Answer 1 through 8 and Phase 0 can start. Until then this document is the plan of record.
