from app.db.clients import get_supabase
from app.state import ChangeState


def set_status(change_event_id: int, status: str) -> None:
    get_supabase().table("change_events").update({"status": status}).eq(
        "id", change_event_id
    ).execute()


def save_impact_report(state: ChangeState) -> None:
    get_supabase().table("impact_reports").insert({
        "change_event_id": state["change_event_id"],
        "affected_services": state["affected_services"],
        "summary_text": state["impact_summary"],
    }).execute()


def save_decision(state: ChangeState) -> None:
    get_supabase().table("decisions").insert({
        "change_event_id": state["change_event_id"],
        "decision": state["decision"],
        "decided_by": state.get("decided_by"),
    }).execute()


def save_pr_status(state: ChangeState) -> None:
    get_supabase().table("pr_status").insert({
        "change_event_id": state["change_event_id"],
        "repo": state["pr_url"].split("/pull/")[0].split("github.com/")[-1] if state.get("pr_url") else None,
        "pr_number": int(state["pr_url"].rsplit("/", 1)[-1]) if state.get("pr_url") else None,
        "merged_at": state.get("pr_merged_at"),
    }).execute()
