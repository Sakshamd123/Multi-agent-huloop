"""
The core LangGraph: analyze -> notify -> [pause for a human decision] ->
merge PR (accept) | revert (reject).

The pause is a real `interrupt()`. When this graph hits `wait_for_decision`,
execution stops and the run's state is checkpointed to Postgres via
PostgresSaver -- the process can restart, the VM can reboot, and the run
resumes exactly where it left off once `/decision/{token}` calls
`graph.invoke(Command(resume=...), config)` with the same thread_id.
"""

from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from app.agents.impact_analysis import analyze_impact
from app.agents.notifier import notify_developer
from app.agents.pr_agent import open_and_merge_pr
from app.agents.revert_agent import revert_change
from app.db.clients import get_checkpointer
from app.db.persist import save_decision, save_impact_report, save_pr_status, set_status
from app.state import ChangeState


def node_analyze(state: ChangeState) -> dict:
    set_status(state["change_event_id"], "analyzing")
    update = analyze_impact(state)
    save_impact_report({**state, **update})
    return update


def node_notify(state: ChangeState) -> dict:
    thread_id = str(state["change_event_id"])
    notify_developer(state, thread_id)
    set_status(state["change_event_id"], "awaiting_decision")
    return {}


def node_wait_for_decision(state: ChangeState) -> dict:
    decision_payload = interrupt({
        "message": "Waiting for developer accept/reject via emailed link",
        "change_event_id": state["change_event_id"],
    })
    update = {
        "decision": decision_payload["decision"],
        "decided_by": decision_payload.get("decided_by"),
    }
    save_decision({**state, **update})
    set_status(state["change_event_id"], update["decision"])
    return update


def route_on_decision(state: ChangeState) -> str:
    return "merge_pr" if state["decision"] == "accepted" else "revert"


def node_merge_pr(state: ChangeState) -> dict:
    update = open_and_merge_pr(state)
    save_pr_status({**state, **update})
    set_status(state["change_event_id"], "merged")
    return update


def node_revert(state: ChangeState) -> dict:
    update = revert_change(state)
    set_status(state["change_event_id"], "reverted")
    return update


def build_graph():
    graph = StateGraph(ChangeState)

    graph.add_node("analyze", node_analyze)
    graph.add_node("notify", node_notify)
    graph.add_node("wait_for_decision", node_wait_for_decision)
    graph.add_node("merge_pr", node_merge_pr)
    graph.add_node("revert", node_revert)

    graph.set_entry_point("analyze")
    graph.add_edge("analyze", "notify")
    graph.add_edge("notify", "wait_for_decision")
    graph.add_conditional_edges(
        "wait_for_decision", route_on_decision, {"merge_pr": "merge_pr", "revert": "revert"}
    )
    graph.add_edge("merge_pr", END)
    graph.add_edge("revert", END)

    return graph.compile(checkpointer=get_checkpointer())


def start_run(change_event: dict) -> None:
    """Kick off a new graph run for a freshly captured change_events row."""
    app = build_graph()
    thread_id = str(change_event["change_event_id"])
    config = {"configurable": {"thread_id": thread_id}}
    app.invoke(change_event, config=config)


def resume_run(thread_id: str, decision: str, decided_by: str | None) -> None:
    """Called from the /decision/{token} webhook to resume a paused run."""
    app = build_graph()
    config = {"configurable": {"thread_id": thread_id}}
    app.invoke(Command(resume={"decision": decision, "decided_by": decided_by}), config=config)
