# Project notes for agents

Food delivery marketplace MVP. Plan of record: `docs/architecture.md`. Built: auth, catalogue with photos, vendor lifecycle, guest cart, shared pricing engine, COD orders with idempotency, partner order board, rider app with dispatch and door OTP, customer order history. Not built: online payments/refunds, reviews, payouts, notifications, background timers, live GPS. Consoles: /partner (orders, menu, shop), /rider (offers, run, OTP), /admin (vendors, zones, riders).

## Commands

Backend, from `services/api`; `make` targets at the repo root wrap these.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e . --group dev

.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check app tests scripts
.venv/bin/python -m mypy app
.venv/bin/python -m scripts.seed --reset
```

Web, from `apps/web`:

```bash
npm install
npm run dev        # port 3000
npm run build
npx tsc --noEmit
```

`make check` runs lint, type check and tests.

## Environment

Copy `env.example` to `.env`; `.env` files are never committed or opened by the agent.

- `APP_ENV=local` turns on `DEV_OTP_ECHO`, which returns the OTP in the API response so no SMS provider is needed. Production refuses to boot with echo on or with dev secrets.
- `MONGO_URI` must point at a replica set. Transactions arrive in Phase 3.
- `REDIS_URL` is optional; without it the rate limiter counts in process memory and warns.
- The web app reads `API_BASE` and defaults to `http://127.0.0.1:8000`.

## Local MongoDB

```bash
mongod --dbpath .localdb --port 27017 --replSet rs0 --bind_ip 127.0.0.1
mongosh --quiet --eval 'rs.initiate({_id:"rs0",members:[{_id:0,host:"127.0.0.1:27017"}]})'
```

Where a process may not create a UNIX socket, mongod exits with code 48; add `--nounixsocket`. The test harness already does.

## Tests

`tests/conftest.py` starts a real mongod on a free port with a replica set and points the app at it. `MONGO_TEST_URI` uses an existing database instead; CI does that with a service container.

- Each test gets a fresh app, a fresh limiter and an emptied database.
- `tests/factories.py` builds zones, restaurants with menus, and users with roles. Prefer it over hand-rolling documents.
- `tests/test_partner_flow.py:admin_tokens` promotes a logged-in user to admin; reuse it instead of inventing another path.

## Conventions

- Money is integer paise. Never a float, never a formatted string.
- Failures raise `AppError` or a subclass with a stable `code`; the client parses one envelope.
- Every status change goes through a service function, never a route writing a field directly.
- Roles are checked by `require_roles`, read from the database, never from the token claim alone.
- Indexes are declared on each Beanie model's `Settings` class.
- Restaurant visibility is decided in `catalog.service`: the public only ever sees `live` and `paused`.

## Gotchas in this codebase

- **Beanie 2** dropped `FindMany.first()`; use `.sort((field, SortDirection.DESCENDING)).limit(1).to_list()`. Sorting also takes `(field, SortDirection)` tuples, not `-Model.field`, which mypy rejects.
- **PyMongo async aggregate** returns a coroutine that must be awaited before `.to_list()`: `cursor = await collection.aggregate(pipeline)`.
- **Tailwind content globs must include `lib/`**. Colours returned from `lib/format.ts` are otherwise never generated, and cards render blank.
- **`useSearchParams` needs a Suspense boundary** in the root layout or the build fails prerendering `/_not-found`.
- Token response fields use aliases (`access` on the model, `access_token` on the wire) and serialize by alias. Keep the JSON stable.
- `get_settings` is `lru_cache`d; tests clear it. Runtime config changes need a process restart by design.
- Seed `--reset` drops the database so stale indexes go too, then reconnects to rebuild them.
- **Photos are local files, not URLs.** The API stores a bare filename in `image_key`; the web app serves it with `imageUrl()` from `lib/format.ts` at `/images/<key>`. Keep it that way when object storage arrives: change the resolver, not every component.
- **Review any new image batch.** CC0 pools return wrong subjects for vague food queries. Build a contact sheet in `public/`, look at it in the browser, delete it afterwards.

## Scope discipline

`docs/architecture.md` section 1 lists what is out of scope in v1: live rider GPS, native apps, loyalty, scheduling, grocery. The MVP ships cash on delivery only. Payments, refunds, reviews, payouts and the admin UI are the next milestones and are listed under Known gaps in the README. Acceptance timers and offer expiry are enforced lazily on request, not by Celery.
