# Auto Nexa — commands, URLs, accounts

## URLs (after `docker compose up`)

| What | URL |
|------|-----|
| Frontend | http://localhost:5173 |
| API (Swagger) | http://localhost:8000/docs |
| API liveness | http://localhost:8000/health/live |
| API readiness | http://localhost:8000/health/ready |
| Media (local storage) | http://localhost:8000/api/media/... |
| ReDoc | http://localhost:8000/redoc |

Optional MinIO (`docker compose --profile s3` only):

| What | URL |
|------|-----|
| MinIO API | http://localhost:9000 |
| MinIO Console | http://localhost:9001 |

---

## Demo accounts

| | |
|--|--|
| Email | `demo@example.com` |
| Password | `demo12345`, or `DEMO_PASSWORD` from `.env` |

The seed creates this account and, when `DEMO_PASSWORD` changes, sets the new password on the
next run (`docker compose exec api python -m scripts.seed`). With `APP_ENV=production` the seed
refuses the default, which is published here.

Login: http://localhost:5173/login · Register: http://localhost:5173/register  

`DEMO_MODE=true` (default) — registration without email confirmation.  
`DEMO_MODE=false` — verification required. Without SMTP, verification and password-reset links are only written to the API log:

```powershell
docker compose logs api | Select-String email_console
```

### Listing photos (seed)

Files live under `assets/seed_cars/{Make_Model}/01.jpg…`. Refresh on a running DB:

```powershell
docker compose exec api python -m scripts.refresh_listing_images
```

## Catalog / filters

| What | URL |
|------|-----|
| Makes | http://localhost:8000/api/catalog/makes |
| Models | http://localhost:8000/api/catalog/models?make=Seat |
| Generations | http://localhost:8000/api/catalog/generations?make=Seat&model=Altea |
| Enum options | http://localhost:8000/api/catalog/options |

Home: basic filters (make, year, price, fuel) plus expandable **Advanced filters**.

---

## Start / stop

```powershell
cd <repo-root>

# One-time: local env
Copy-Item .env.example .env
# (optional) add ANTHROPIC_API_KEY / EMBEDDING_API_KEY

# Start (default: local storage, no MinIO)
docker compose up --build

# Detached
docker compose up --build -d

# Logs
docker compose logs -f api
docker compose logs -f web

# Restart (does NOT reload .env into containers)
docker compose restart
docker compose restart api web

# After changing .env (API keys, etc.) — recreate containers:
docker compose up -d --force-recreate api
# or:
docker compose down
docker compose up -d

# Stop
docker compose down

# Stop and wipe DB/upload volumes (destructive)
docker compose down -v
```

### Optional S3 / MinIO storage

Set `STORAGE_BACKEND=s3` in `.env`, then:

```powershell
docker compose --profile s3 up --build
```

---

## Useful curl / API

```powershell
# Health
curl http://localhost:8000/health/ready

# Listings
curl "http://localhost:8000/api/listings?page=1&page_size=5"

# Login → token
curl -X POST http://localhost:8000/api/auth/login `
  -H "Content-Type: application/json" `
  -d "{\"email\":\"demo@example.com\",\"password\":\"demo12345\"}"

# Copilot (buy). Signed-in users only; send the returned thread_id with the next turn
# to continue the conversation (omit it to start a new one).
curl -X POST http://localhost:8000/api/copilot/turn `
  -H "Content-Type: application/json" -H "Authorization: Bearer <token>" `
  -d "{\"message\":\"Looking to buy petrol, up to 100k, from 2020\",\"lang\":\"en\"}"

# The same turn streamed as Server-Sent Events (-N: print events as they arrive)
curl -N -X POST http://localhost:8000/api/copilot/turn/stream `
  -H "Content-Type: application/json" -H "Authorization: Bearer <token>" `
  -d "{\"message\":\"How long do I have to edit a listing?\",\"lang\":\"en\"}"

# Delete copilot conversations idle for more than 30 days (schedule this in a deployment)
docker compose exec api python -m scripts.purge_copilot_threads --days 30

# Reindex RAG (admin only). Grant the role once, then use that user's token:
docker compose exec api python -m scripts.grant_admin demo@example.com
curl -X POST http://localhost:8000/api/admin/reindex -H "Authorization: Bearer <token>"
```

---

## Tests and eval (host venv)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Database tests: dedicated empty database (run once), then point the tests at it
docker compose exec db createdb -U autocopilot autocopilot_test
$env:TEST_DATABASE_URL="postgresql+psycopg://autocopilot:autocopilot@localhost:5432/autocopilot_test"
$env:TEST_REDIS_URL="redis://localhost:6379/15"

pytest -q
python -m eval.retrieval --check      # --check: exit 1 below eval/thresholds.json, as in CI
python -m eval.copilot --check
python -m eval.conversations --check   # whole conversations through the production turn
# Live Claude (costs money; about $0.005 and $0.008 per run on Haiku):
# python -m eval.copilot --live --check --save my-run
# python -m eval.conversations --live --check --save my-run
# --runs 3: repeat, report means and how many runs each case passed (costs N times as much)
```

On GitHub the live eval runs only by hand: Actions → "Eval (live LLM)" → Run workflow,
choose the model. It uses the `ANTHROPIC_API_KEY` repository secret.

### End-to-end tests (Playwright)

They run against the production images with a fixed test config: offline copilot, no API
key, demo data. The stack has its own project name and ports (18000 / 18080), so it can run
next to the dev stack, and `down -v` removes only its own volumes.

```powershell
docker compose -p auto-nexa-e2e -f docker-compose.yml -f docker-compose.e2e.yml up -d --build --wait
cd frontend
npx playwright install chromium   # once
npm run e2e                       # npx playwright test --ui to watch them run
cd ..
docker compose -p auto-nexa-e2e -f docker-compose.yml -f docker-compose.e2e.yml down -v
```

After a change to the frontend or the API, add `--build` again so the images are rebuilt.

---

## Demo prompts (copilot)

| Mode | Paste into Copilot |
|------|--------------------|
| Buy | `Looking to buy petrol, up to 100k, from 2020` |
| Sell | `Selling a Seat Altea 2012, 180k km, diesel, 19k` |
| RAG / FAQ | `How long do I have to edit a listing?` |

Recording notes: [DEMO_SCRIPT.md](./DEMO_SCRIPT.md) · video: [demo.mp4](./demo.mp4)

---

## Ports

| Port | Service |
|------|---------|
| 5173 | web (Vite) |
| 8000 | api |
| 5432 | Postgres |
| 6379 | Redis |
| 9000 / 9001 | MinIO (`s3` profile) |
| 18000 / 18080 | api / web of the end-to-end test stack |

---

## Important `.env` variables

| Variable | Meaning |
|----------|---------|
| `STORAGE_BACKEND` | `local` (default) or `s3` |
| `LOCAL_STORAGE_DIR` | upload directory inside the API container |
| `API_PUBLIC_URL` | base URL for `/api/media/...` |
| `ANTHROPIC_API_KEY` | Claude; without a key the copilot uses offline heuristics |
| `COPILOT_MODEL` | Model for the copilot, default `claude-haiku-5-5` (ADR 0009) |
| `EMBEDDING_PROVIDER` | RAG embeddings: `hash` (tests only), `local` (offline model, downloaded once to a volume) or `api` (with `EMBEDDING_API_KEY`) |
| `DATABASE_URL` / `REDIS_URL` | also set by Compose |

Full template: [../.env.example](../.env.example)

---

## Docs in this folder

| File | Contents |
|------|----------|
| [COMMANDS.md](./COMMANDS.md) | This file |
| [DEPLOY_AWS.md](./DEPLOY_AWS.md) | Deploying to one EC2 instance behind Caddy |
| [DEMO_SCRIPT.md](./DEMO_SCRIPT.md) | Recording scenario |
| [demo.mp4](./demo.mp4) | Product demo video |
