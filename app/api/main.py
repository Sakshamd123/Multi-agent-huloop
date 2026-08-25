"""
FastAPI app: polls change_events for newly captured rows and kicks off a
graph run per row, and exposes the /decision/{token} webhook that resumes a
paused (interrupted) run when the developer clicks Accept/Reject in the
email.

Polling (not a Supabase Realtime subscription) on purpose for this MVP --
Realtime is a drop-in upgrade later (swap `poll_loop` for a channel
subscription) but polling every few seconds is simpler to reason about and
plenty fast for a portfolio demo.
"""

import asyncio
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from app.db.clients import get_supabase
from app.graph import resume_run, start_run
from app.security import verify_decision_token
from scripts.simulate_change import apply_random_change

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("db-change-agent")

_executor = ThreadPoolExecutor(max_workers=4)
POLL_INTERVAL_SECONDS = 5


async def poll_loop():
    loop = asyncio.get_event_loop()
    while True:
        try:
            supabase = get_supabase()
            rows = (
                supabase.table("change_events")
                .select("*")
                .eq("status", "pending")
                .limit(10)
                .execute()
                .data
            )
            for row in rows:
                supabase.table("change_events").update({"status": "queued"}).eq(
                    "id", row["id"]
                ).execute()
                change_event = {
                    "change_event_id": row["id"],
                    "table_name": row["table_name"],
                    "op": row["op"],
                    "diff_json": row["diff_json"],
                }
                log.info("starting graph run for change_event_id=%s", row["id"])
                loop.run_in_executor(_executor, start_run, change_event)
        except Exception:
            log.exception("poll_loop iteration failed")

        await asyncio.sleep(POLL_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(poll_loop())
    yield
    task.cancel()


app = FastAPI(title="db-change-agent", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/admin/simulate")
def trigger_simulated_change(secret: str):
    """
    Applies one random schema-integrity change to the demo DB. Meant to be
    hit by a free external scheduler (e.g. cron-job.org) every few hours so
    the deployed demo keeps showing fresh activity -- Render's free tier
    has no built-in cron, so this replaces the systemd timer used in the
    Oracle VM deployment path.
    """
    if secret != os.environ.get("ADMIN_SECRET"):
        raise HTTPException(status_code=403, detail="invalid secret")
    applied = apply_random_change()
    return {"applied": applied}


@app.get("/decision/{token}", response_class=HTMLResponse)
def decide(token: str):
    try:
        payload = verify_decision_token(token)
    except ValueError as e:
        return HTMLResponse(f"<h2>Invalid or expired link: {e}</h2>", status_code=400)

    resume_run(payload["thread_id"], payload["decision"], decided_by=None)

    verb = "accepted" if payload["decision"] == "accepted" else "rejected"
    return HTMLResponse(f"""
        <h2>Change {verb}.</h2>
        <p>Thread {payload['thread_id']} has been {verb}. You can close this tab.</p>
    """)
