"""Import applications from a CSV: .venv\\Scripts\\python import_csv.py path\\to\\file.csv

Each row goes through the add_application MCP tool, so it gets the same validation and an audit entry.
Columns (header row required): company, role, link, status, applied_date, contacts, next_followup_date, notes.
company and role are required; empty cells are left out. Unknown columns stop the import.
"""

import asyncio
import csv
import json
import sys

from mcp import Client

import server

COLUMNS = {"company", "role", "link", "status", "applied_date", "contacts", "next_followup_date", "notes"}


async def import_csv(path: str) -> tuple[int, list[str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:  # utf-8-sig: Excel adds a BOM
        reader = csv.DictReader(f)
        headers = {h.strip().lower() for h in reader.fieldnames or []}
        if unknown := headers - COLUMNS:
            raise SystemExit(f"Unknown columns: {sorted(unknown)}. Allowed: {sorted(COLUMNS)}")
        if missing := {"company", "role"} - headers:
            raise SystemExit(f"Missing required columns: {sorted(missing)}")
        rows = [{k.strip().lower(): (v or "").strip() for k, v in r.items() if k} for r in reader]

    added, skipped = 0, []
    async with Client(server.mcp) as c:
        for line, row in enumerate(rows, start=2):  # line 1 is the header
            args = {k: v for k, v in row.items() if v}
            if "status" in args:
                args["status"] = args["status"].lower()
            r = await c.call_tool("add_application", args)
            if r.is_error:
                reason = " | ".join(s.strip() for s in r.content[0].text.splitlines()[1:]
                                    if s.strip() and "errors.pydantic.dev" not in s)
                skipped.append(f"line {line}: {reason or r.content[0].text}")
            else:
                added += 1
    return added, skipped


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    added, skipped = asyncio.run(import_csv(sys.argv[1]))
    print(json.dumps({"added": added, "skipped": skipped}, indent=2))
