# Deployment checklist

Everything below needs an account/credential only you can provide. The code
is ready to run the moment these are filled into `.env`.

## 1. Supabase (DB + state)

1. Create a free project at supabase.com.
2. In the SQL editor, run in order:
   - `../../demo-microservices/shared-schema/schema.sql`
   - `../sql/schema.sql`
3. Copy `Project URL`, `anon` key, `service_role` key, and the Postgres
   connection string (Settings → Database → Connection string, use the
   **pooler** URI) into `.env`.
4. (Optional, real CDC upgrade) Settings → Realtime → enable replication on
   `change_events`.

## 2. GitHub (PR automation target)

1. Create a repo, push `demo-microservices` there.
2. Create a fine-grained PAT scoped to just that repo with Contents (R/W)
   and Pull requests (R/W) permissions.
3. Set `GITHUB_TOKEN` and `GITHUB_REPO=your-username/demo-microservices` in
   `.env`.

## 3. Resend (email notifications)

1. Sign up at resend.com (free tier), verify a sending domain or use their
   sandbox sender for testing.
2. Set `RESEND_API_KEY`, `NOTIFY_FROM_EMAIL`, `DEVELOPER_EMAIL`.

## 4. LLM provider

Default is Groq (free tier). Get a key at console.groq.com, set
`GROQ_API_KEY`. `LLM_PROVIDER` env var swaps to `openai`/`anthropic` if you
want a stronger model for a live demo.

## 5. Backend hosting -- Oracle Cloud Always Free ARM VM

1. Create an Oracle Cloud account, launch an "Always Free" Ampere A1 VM
   (Ubuntu 22.04).
2. Install Docker: `curl -fsSL https://get.docker.com | sh`
3. `git clone` this repo to `/opt/db-change-agent`, fill in `.env`.
4. `docker build -t db-change-agent:latest .`
5. Copy `deploy/db-change-agent.service`,
   `deploy/simulate-change.service`, `deploy/simulate-change.timer` into
   `/etc/systemd/system/`, then:
   ```
   systemctl daemon-reload
   systemctl enable --now db-change-agent
   systemctl enable --now simulate-change.timer
   ```
6. Open port 8000 in the VM's security list/NSG (or put nginx + a real
   domain + TLS in front of it -- recommended before sharing the link
   publicly).

## 6. Dashboard -- Cloudflare Pages

1. `cd dashboard && npm install && npm run build` (static export to `out/`).
2. Create a Cloudflare Pages project, connect the repo (build command
   `npm run build`, output directory `out`), set the two
   `NEXT_PUBLIC_SUPABASE_*` env vars in the Pages project settings.
3. Set `PUBLIC_BASE_URL` in the backend's `.env` to wherever the backend
   ends up reachable (VM IP/domain), and update any hardcoded links if you
   later add auth.
