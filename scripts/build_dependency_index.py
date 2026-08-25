"""
Static dependency analyzer for the Impact Analysis Agent.

Walks the demo-microservices repo, finds SQL query strings inside each
service's db.py, and records which (table, column) pairs each function
touches. Output is cached to dependency_index.json and re-read at agent
runtime -- rebuilding it is cheap (regex over a handful of files) so it can
also just be re-run on demand rather than kept perfectly live.

This is intentionally a lightweight regex-based pass, not a full SQL parser:
the demo-microservices codebase is small and controlled, so it's enough to
give the Impact Analysis Agent real (non-hallucinated) dependency data.

Usage:
    python scripts/build_dependency_index.py /path/to/demo-microservices
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.db.schema_reference import SCHEMA

TABLE_REF_RE = re.compile(r"\b(?:FROM|UPDATE|INTO|JOIN)\s+(\w+)", re.IGNORECASE)
FUNC_DEF_RE = re.compile(r"^def\s+(\w+)\s*\(", re.MULTILINE)
QUERY_BLOCK_RE = re.compile(r'(\w+)\s*=\s*(?:"""(.*?)"""|\'(.*?)\')', re.DOTALL)


def find_enclosing_function(source: str, char_index: int) -> str:
    """Best-effort: last `def name(` before this position in the file."""
    name = "module_level"
    for match in FUNC_DEF_RE.finditer(source):
        if match.start() > char_index:
            break
        name = match.group(1)
    return name


def line_number(source: str, char_index: int) -> int:
    return source.count("\n", 0, char_index) + 1


def analyze_file(path: Path) -> list[dict]:
    source = path.read_text()
    hits = []

    for qmatch in QUERY_BLOCK_RE.finditer(source):
        sql_text = qmatch.group(2) or qmatch.group(3) or ""
        if not sql_text.strip():
            continue

        tables_in_query = {t.lower() for t in TABLE_REF_RE.findall(sql_text)}
        tables_in_query &= SCHEMA.keys()
        if not tables_in_query:
            continue

        func_name = find_enclosing_function(source, qmatch.start())
        line = line_number(source, qmatch.start())

        for table in tables_in_query:
            columns_touched = [
                col for col in SCHEMA[table]
                if re.search(rf"\b{re.escape(col)}\b", sql_text)
            ]
            hits.append({
                "file": str(path),
                "function": func_name,
                "line": line,
                "table": table,
                "columns": columns_touched,
            })

    return hits


def build_index(repo_root: Path) -> dict:
    index: dict[str, dict[str, list]] = {}

    for db_file in repo_root.glob("*/db.py"):
        service_name = db_file.parent.name
        for hit in analyze_file(db_file):
            table = hit["table"]
            index.setdefault(table, {}).setdefault("columns", {})
            for col in hit["columns"] or ["*"]:
                index[table]["columns"].setdefault(col, [])
                index[table]["columns"][col].append({
                    "service": service_name,
                    "file": str(db_file.relative_to(repo_root)),
                    "function": hit["function"],
                    "line": hit["line"],
                })

    return index


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python build_dependency_index.py /path/to/demo-microservices")
        sys.exit(1)

    repo_root = Path(sys.argv[1]).resolve()
    index = build_index(repo_root)

    out_path = Path(__file__).resolve().parents[1] / "app" / "db" / "dependency_index.json"
    out_path.write_text(json.dumps(index, indent=2))
    print(f"wrote {out_path} ({sum(len(v['columns']) for v in index.values())} column entries)")
