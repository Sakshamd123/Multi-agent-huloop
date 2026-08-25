# db-change-agent

Multi-agent (LangGraph) system that watches a demo Postgres/Supabase database
for DML/DDL changes, analyzes the downstream impact on a small set of
dependent microservices, emails the responsible developer an Accept/Reject
decision, and branches execution on that decision: opens & merges a PR on
accept, generates and applies a rollback on reject.

The human-in-the-loop step is a real `LangGraph interrupt()`, checkpointed to
Postgres — the agent run genuinely pauses and can resume after a restart, not
an in-process "wait for input" loop.

## Companion repo

`demo-microservices` — 3 toy services (orders, refunds, inventory) sharing one
Postgres schema with deliberate cross-service column dependencies. Exists so
the Impact Analysis Agent has real SQL to statically analyze, and so the PR
Agent has a real repo to open PRs against.

## Status

All code is written; only account/credential setup (Supabase, GitHub PAT,
Resend, Oracle VM) remains — see `deploy/DEPLOY.md`.

- [x] Schema + demo services + change-capture triggers
- [x] LangGraph agent graph core (impact analysis, notifier)
- [x] Human-in-the-loop gate (`interrupt()`/`Command(resume=...)`, Postgres-checkpointed) + PR/revert agents
- [x] Dashboard (Next.js, static export for Cloudflare Pages)
- [x] Deployment config (Dockerfile, systemd units, `deploy/DEPLOY.md`)
- [ ] You: provision Supabase/GitHub/Resend/Groq/Oracle accounts and fill `.env`
- [ ] End-to-end test run once credentials are in place

## Layout

```
app/
  agents/     LangGraph node implementations
  db/         Supabase/Postgres client + checkpointer setup
  api/        FastAPI routes (webhook resume endpoint, health)
sql/
  schema.sql  change_events / impact_reports / decisions / pr_status +
              DML/DDL capture triggers
scripts/      simulated-change generator (for the always-on demo)
dashboard/    Next.js timeline UI (Cloudflare Pages)
```

## Setup (once Supabase project exists)

1. Create a Supabase project, run `sql/schema.sql` against it (SQL editor),
   after first applying the shared schema from `demo-microservices/shared-schema/schema.sql`.
2. Copy `.env.example` to `.env` and fill in Supabase, LLM, Resend and GitHub
   credentials.
3. `pip install -r requirements.txt`
4. `uvicorn app.api.main:app --reload`
