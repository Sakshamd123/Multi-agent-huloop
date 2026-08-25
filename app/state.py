from typing import Literal, TypedDict


class ChangeState(TypedDict, total=False):
    change_event_id: int
    table_name: str
    op: str
    diff_json: dict

    affected_services: list[dict]
    impact_summary: str

    decision: Literal["accepted", "rejected"] | None
    decided_by: str | None

    pr_url: str | None
    pr_merged_at: str | None
    revert_note: str | None
