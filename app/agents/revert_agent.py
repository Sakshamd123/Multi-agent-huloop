"""
Revert Agent -- runs only after a human Reject decision on a DDL/integrity
change. Auto-revert is deliberately NOT attempted: blindly reversing a
schema change (e.g. re-adding a dropped column loses no data back, but a
reverse ALTER COLUMN TYPE can be lossy or ambiguous) is exactly the kind of
destructive automated action this project's own philosophy argues against.
Instead this agent produces a clear, actionable note and leaves the actual
revert to the developer.
"""

from app.state import ChangeState


def revert_change(state: ChangeState) -> dict:
    table = state["table_name"]
    sql_text = state["diff_json"].get("sql_text", "")

    note = (
        f"Rejected schema change on {table}: `{sql_text.strip()}`. "
        f"Auto-revert is not attempted for DDL -- apply the inverse ALTER "
        f"TABLE manually and re-run the pipeline to confirm the impact "
        f"clears."
    )
    return {"revert_note": note}
