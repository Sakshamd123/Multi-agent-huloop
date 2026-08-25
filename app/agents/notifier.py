import os

import resend

from app.security import make_decision_token
from app.state import ChangeState


def notify_developer(state: ChangeState, thread_id: str) -> dict:
    resend.api_key = os.environ["RESEND_API_KEY"]
    base_url = os.environ["PUBLIC_BASE_URL"]

    accept_token = make_decision_token(thread_id, "accepted")
    reject_token = make_decision_token(thread_id, "rejected")
    accept_url = f"{base_url}/decision/{accept_token}"
    reject_url = f"{base_url}/decision/{reject_token}"

    services_html = "".join(
        f"<li><b>{s['service']}</b> — {s['function']} ({s['file']}:{s['line']}) "
        f"touches columns: {', '.join(s['columns'])}</li>"
        for s in state["affected_services"]
    )

    html = f"""
    <h2>Schema/data change on <code>{state['table_name']}</code></h2>
    <p>{state['impact_summary']}</p>
    <h3>Affected call sites</h3>
    <ul>{services_html or '<li>None found</li>'}</ul>
    <p>
      <a href="{accept_url}" style="padding:8px 16px;background:#16a34a;color:white;
         text-decoration:none;border-radius:4px;">Accept change</a>
      &nbsp;
      <a href="{reject_url}" style="padding:8px 16px;background:#dc2626;color:white;
         text-decoration:none;border-radius:4px;">Reject &amp; revert</a>
    </p>
    """

    resend.Emails.send({
        "from": os.environ["NOTIFY_FROM_EMAIL"],
        "to": os.environ["DEVELOPER_EMAIL"],
        "subject": f"[Change Impact] {state['op']} on {state['table_name']} needs review",
        "html": html,
    })

    return {}
