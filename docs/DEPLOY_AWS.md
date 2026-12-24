# Deploying to one AWS instance

This guide runs the published images on a single EC2 t3.small (2 vCPU, 2 GB RAM) behind
Caddy, which serves HTTPS with a Let's Encrypt certificate. Postgres and Redis run in
containers on the same host, and nothing but Caddy is reachable from outside. The files
are in [`deploy/aws/`](../deploy/aws/).

The instance runs vector search with the lighter MiniLM model
([ADR 0015](decisions/0015-lighter-embedding-model-zero-padded.md)). The whole stack takes
about 970 MiB of RAM.

## Cost

Accounts opened since 15 July 2025 can choose the **Free plan**. It comes with USD 100 in
credits plus up to USD 100 more for completing setup tasks, and it lasts 6 months.

The plan never charges a card. When the credits or the 6 months run out, AWS suspends the
account, and you can upgrade the plan to keep it.

| Item | About |
|---|---|
| t3.small, running all the time | USD 17 / month |
| Public IPv4 address (an Elastic IP is billed the same) | USD 3.60 / month |
| 30 GB gp3 disk | USD 2.90 / month |

That comes to about USD 24 a month, or about USD 140 over 6 months, so the full USD 200 in
credits covers it, but the first USD 100 alone does not. Avoid RDS, ElastiCache, load balancers and NAT gateways: each costs more
than the instance itself. Prices are for eu-central-1 (Frankfurt) at the time of writing.
Check the current ones in the Billing console.

## 1. Account

1. Create an AWS account and choose the **Free plan**.
2. In **Billing → Budgets**, create a cost budget with an email alert. This also earns credits.
3. Choose a region near your users, e.g. **eu-central-1**, and use it for everything below.

## 2. Images

`.github/workflows/publish-images.yml` publishes `auto-nexa-api` and `auto-nexa-web` to
GitHub Container Registry after each green CI run on main.

GHCR packages are private when first published. Make both public in **GitHub → your
profile → Packages → package → Package settings → Change visibility**, so the server can pull
them without credentials.

To keep them private instead, run `docker login ghcr.io` on the server with a token that has
`read:packages`.

## 3. Instance

Launch an instance in **EC2 → Instances → Launch instance**:

- **Image:** Ubuntu Server 24.04 LTS (x86_64).
- **Type:** t3.small.
- **Key pair:** create one and keep the `.pem` file.
- **Security group:**
  - SSH (22) from **My IP** only;
  - HTTP (80) and HTTPS (443) from anywhere. Caddy needs port 80 for the certificate and
    redirects it to HTTPS.
- **Storage:** 30 GB gp3.

Then go to **EC2 → Elastic IPs**, allocate an address and associate it with the instance. The
address then stays the same across stops and starts, and it costs the same as the automatic
one.

## 4. Server setup

```bash
ssh -i auto-nexa.pem ubuntu@<elastic-ip>

# Swap: headroom for image pulls and the first knowledge-base embedding.
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Docker Engine with the Compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit   # log in again for the group to apply
```

## 5. Configuration

From your machine, copy the three files:

```bash
ssh -i auto-nexa.pem ubuntu@<elastic-ip> mkdir -p auto-nexa
scp -i auto-nexa.pem deploy/aws/docker-compose.yml deploy/aws/Caddyfile deploy/aws/env.example ubuntu@<elastic-ip>:auto-nexa/
```

On the server, create `.env` from the example and fill in every value marked "set":

```bash
cd auto-nexa && cp env.example .env && chmod 600 .env && nano .env
```

- **The address without a domain:** use the IP through sslip.io. For example, 3.121.45.67
  becomes `3-121-45-67.sslip.io`. Put it in `SITE_ADDRESS`, and put it with `https://` in
  `API_PUBLIC_URL`, `WEB_PUBLIC_URL` and `CORS_ORIGINS`.
- **Secrets:** generate `SECRET_KEY` and `POSTGRES_PASSWORD` with
  `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. `DEMO_PASSWORD` is the
  password of `demo@example.com`. The seed refuses the published default.
- **Copilot:** with `ANTHROPIC_API_KEY` empty, it runs on the offline heuristics and is free.
  A key enables Claude; set a spending limit in the Anthropic console first.

## 6. Start

```bash
docker compose pull
docker compose up -d
docker compose logs -f release api   # first start: migrations, seed, model download (~0.2 GB)
```

Open `https://<SITE_ADDRESS>` and sign in as `demo@example.com` with your `DEMO_PASSWORD`.

## Updating and rolling back

```bash
docker compose pull && docker compose up -d   # newest image from main
```

Every start runs migrations and the seed. Both are idempotent: existing listings are kept,
the knowledge base is re-embedded only when it changed, and a new `DEMO_PASSWORD` is applied.

To roll back, set `IMAGE_TAG=sha-<first 12 characters of a commit>` in `.env` and run the
same commands. Migrations are not reversed automatically.

## Operations

| | |
|---|---|
| Status | `docker compose ps` |
| Logs | `docker compose logs -f api` |
| Memory | `docker stats --no-stream` |
| Database backup | `docker compose exec db pg_dump -U autocopilot autocopilot \| gzip > backup.sql.gz` |
| Stop billing | Terminate the instance and release the Elastic IP. A stopped instance still pays for its disk and address. |
