"""
Impact Analysis Agent.

Deliberately keeps the *dependency claim* non-LLM: which services are
affected comes straight from the static dependency_index.json built by
scripts/build_dependency_index.py, so it can't be hallucinated. The LLM's
only job is turning that structured hit-list into a plain-English summary
for the email -- a narrow, low-risk use of the model.
"""

import json
import re
from pathlib import Path

from app.llm import generate_text
from app.state import ChangeState

_INDEX_PATH = Path(__file__).resolve().parents[1] / "db" / "dependency_index.json"

# Patterns that name a specific column in an ALTER TABLE statement -- when
# one matches, only that column's dependents need to be flagged. Anything
# else (CREATE TABLE, DROP TABLE, a multi-column constraint, ADD COLUMN
# which is non-breaking for existing readers) falls back to "whole table",
# since a false negative here is worse than an over-broad email.
_COLUMN_DDL_PATTERNS = [
    re.compile(r"DROP\s+COLUMN\s+(?:IF\s+EXISTS\s+)?(\w+)", re.IGNORECASE),
    re.compile(r"ALTER\s+COLUMN\s+(\w+)", re.IGNORECASE),
    re.compile(r"RENAME\s+COLUMN\s+(\w+)", re.IGNORECASE),
]


def _load_index() -> dict:
    if not _INDEX_PATH.exists():
        return {}
    return json.loads(_INDEX_PATH.read_text())


def _changed_columns(diff_json: dict) -> list[str] | None:
    """Returns None to mean 'whole table' (unqualified DDL, or no match)."""
    sql_text = diff_json.get("sql_text", "")
    for pattern in _COLUMN_DDL_PATTERNS:
        match = pattern.search(sql_text)
        if match:
            return [match.group(1)]
    return None


def analyze_impact(state: ChangeState) -> dict:
    index = _load_index()
    table = state["table_name"].removeprefix("public.")
    columns = _changed_columns(state["diff_json"])

    table_entry = index.get(table, {}).get("columns", {})
    if columns is None:
        relevant_cols = table_entry.keys()
    else:
        relevant_cols = [c for c in columns if c in table_entry]

    affected: dict[str, dict] = {}
    for col in relevant_cols:
        for hit in table_entry.get(col, []):
            key = (hit["service"], hit["function"])
            entry = affected.setdefault(key, {
                "service": hit["service"],
                "file": hit["file"],
                "function": hit["function"],
                "line": hit["line"],
                "columns": [],
            })
            if col not in entry["columns"]:
                entry["columns"].append(col)

    affected_services = list(affected.values())

    if not affected_services:
        summary = (
            f"A {state['op']} on `{table}` was detected, but no known service "
            f"code references the affected column(s). No downstream impact found "
            f"by static analysis."
        )
        return {"affected_services": [], "impact_summary": summary}

    system = (
        "You write short, precise incident-impact summaries for developers. "
        "Be concrete about which services and functions are affected and why. "
        "No fluff, no hedging, 4-6 sentences max."
    )
    user = (
        f"A {state['op']} occurred on table `{table}`.\n"
        f"Diff: {json.dumps(state['diff_json'])}\n\n"
        f"Static analysis found these dependent service call sites:\n"
        f"{json.dumps(affected_services, indent=2)}\n\n"
        f"Write the impact summary for the email that will ask a developer to "
        f"accept or reject this change."
    )
    summary = generate_text(system, user)

    return {"affected_services": affected_services, "impact_summary": summary}
