# Deploying the platform

## One server with Docker
```bash
cp deploy/.env.example deploy/.env        # set DOMAIN (DNS A record to this server), HUB_PUBLIC_ADDR, optional Stripe and SMTP
docker compose run --rm init              # once: creates the hub master key in the data volume
cp my-pricing.json ...                    # optional: put your price list in the data volume as /data/pricing.json
docker compose --env-file deploy/.env up -d --build
```
Services: `hub` (fleet hub on port 7700), `platform` (console and API, internal port 8090), `caddy` (HTTPS with an automatic certificate, ports 80 and 443). One image (`Dockerfile`) runs as a non-root user and keeps everything in the `data` volume.

Open to the internet: 80 and 443 (console) and 7700 (agents and API clients; SWP/2 is authenticated and encrypted). Restrict 7700 to the networks that need it.

## Stripe
Set `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` in `deploy/.env`; in the Stripe dashboard add a webhook to `https://DOMAIN/api/billing/webhook` for `checkout.session.completed`. Use test keys first. Prices: `/data/pricing.json` (`free_compute_hours_per_month`, `compute_usd_per_hour`, `min_invoice_usd`, `currency`).

## Backups
`deploy/backup.sh` copies a consistent snapshot of the account database and the hub state. The hub master key is not in it: it can issue any credential, store it separately (a password manager or secret store) and rotate it by re-issuing keys.

## Checked here / not checked here
- Checked: the console, hub and agent run together on one machine (see PLATFORM.md); the image builds and the compose services start under Docker (Colima) on this Mac, see the result in the changelog.
- Not checked: a public server, TLS issuance by Caddy, real Stripe, real SMTP, load, upgrades with data in the volume. The compose file is a starting point, not a hardened reference: add monitoring, off-site backups and a firewall.

## Console on Render (sign-up, sign-in, dashboard)

`render.yaml` at the repository root describes one web service for the console. The start command was run locally with the same flags and a real sign-up worked; it has **never been deployed on Render**.

1. Create a Render account and connect your GitHub account to it (Render needs read access to the repository).
2. New, Blueprint, choose `abraham1116/sparse-computing`. Render reads `render.yaml`.
3. When Render asks for `HUB_MASTER_KEY`, paste the output of `openssl rand -hex 32`. Keep a copy: it signs the API keys the console issues.
4. Wait for the first deploy, then open the service URL (`https://<name>.onrender.com`). **Create your own account first**: on a fresh database the first account becomes the administrator.
5. Give the URL to the site build: `CONSOLE_URL=https://<name>.onrender.com python3 site/build.py`, then deploy the site (the landing's buttons then lead to the sign-up page).

Cost (from Render's pricing page, to confirm on their side): a persistent disk is not available on the free plan, so the Starter plan applies (about 7 USD a month) plus about 0.25 USD per GB of disk and per month.

What this does not give you:
- No outgoing e-mail until you configure SMTP (`--smtp-host`, password in `SMTP_PASSWORD`): password reset and e-mail verification need it, and without it sign-ups are not verified.
- No payments until Stripe is configured (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`).
- No fleet hub: Render does not expose raw TCP, so remote agents cannot reach this console. Fleet features need another host (`fly.toml`, `docker-compose.yml`).
- No independent security review of the console or of the wire protocol (see Limitations): it is an early prototype, so do not store anything sensitive in it.

## Console and hub on Fly.io

`fly.toml` (repository root) runs the console and the fleet hub in one machine, with a 1 GB volume. Deployed once (14 Dec 2026, app `sparse-console`, region `fra`; `cdg` no longer exists on new accounts): `fly config validate` passes, the console answers over HTTPS and its health check passes. Tested as a client (14 Dec 2026), console and hub on Fly, agent on a Mac outside Fly through `fly proxy` (free tunnel): sign-up, app, node and client keys; the agent joined the hub; a job from the CLI and one from the console ran on it and showed in the app's usage; a second account sees nothing of the first; a revoked key was refused on a new connection but an already-connected agent kept working (fixed afterwards: the key is now checked before every request; not re-run on Fly). Not tested: a direct connection from the public internet. The free shared IPv4 accepts a connection on port 7700 and then closes it, so that needs a dedicated IPv4 (`fly ips allocate-v4`), which Fly refuses without a credit card on the account. Without a card, Fly also stops the machine after about 5 minutes (observed: `requested_stop`, the console wakes on the next web request, the hub does not). Add a card before relying on it.

1. Install `flyctl` and log in: `fly auth signup` or `fly auth login`.
2. Pick an app name (global on Fly). Put it in `fly.toml` (`app`, `--public-url`, `--hub-public`), then `fly launch --no-deploy --copy-config`.
3. `fly volumes create sparse_data --region fra --size 1`
4. `fly secrets set HUB_MASTER_KEY="$(openssl rand -hex 32)"`
5. `fly deploy --ha=false`, then `fly ips allocate-v6` and `fly ips allocate-v4 --shared` (both free; enough for the console). Without an IP the app is not reachable. For remote agents on port 7700 you need a dedicated IPv4 (`fly ips allocate-v4`, paid). Then open `https://<app>.fly.dev/#/signup`. The first account becomes admin: create yours first.

Cost: Fly bills a running machine and the volume by usage, and may ask for a card at sign-up. See fly.io/docs/about/pricing for current prices; I have not confirmed them. Port 7700 is raw TCP without TLS and, not carried by the free shared IPv4 (observed: connection accepted, then closed), so agents need a dedicated IPv4 or IPv6; a dedicated IPv4 (`fly ips allocate-v4`) costs about $2/month per Fly's own message. Do not send anything sensitive through it.
