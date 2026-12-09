# mcp-jobtracker

An MCP server that connects Claude to my job-application tracker. From a normal chat, Claude can read **and update** it:

> "I got an interview with Orbit Robotics on Tuesday." → the status changes to `interview`, the date is recorded, and the change is logged.

Built with Python, the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) (`MCPServer`), SQLite and pydantic. 67 pytest tests.

![Demo: Claude Desktop reads the pipeline, adds an application, records an interview and lists follow-ups due](docs/demo.gif)

*Claude Desktop with fictional demo data (1.5× speed).*

## How it works

```mermaid
flowchart LR
    U[Me] -->|chat| C[Claude]
    C --> H["MCP client<br/>(Claude Desktop / Claude Code)"]
    H -->|"stdio, JSON-RPC"| S["mcp-jobtracker<br/>server.py"]
    S -->|"parameterized SQL"| D[("SQLite<br/>data/jobs.db")]
    S -.->|"every write"| A[("audit_log")]
```

## Tools, resource and prompt

| Name | Type | What it does |
|---|---|---|
| `search_applications` | read-only | Find applications by text (company, role, notes) and/or status |
| `get_application` | read-only | One application with its full status history |
| `list_followups_due` | read-only | Open applications with a follow-up due by a date (default: next 7 days), overdue included |
| `add_application` | write | Add an application; returns the new record |
| `update_status` | write | Change status, with an optional event date (e.g. interview day), follow-up date and note; returns before/after |
| `update_application` | write | Edit company, role, link or contacts (not status); returns before/after |
| `add_note` | write | Add a dated note, optionally set the next follow-up; returns before/after |
| `delete_application` | destructive | Two steps: preview plus a confirm token, then delete with the token |
| `jobs://pipeline/summary` | resource | Count of applications by status |
| `weekly_review` | prompt | "Weekly job-search review": tells Claude which tools to call and what to summarize |

Every tool carries MCP annotations (`readOnlyHint`, `destructiveHint`, `openWorldHint`), so clients can ask before writes and warn before deletes.

Statuses: saved, applied, screening, interview, offer, accepted, rejected, withdrawn, ghosted. Dates are ISO `YYYY-MM-DD`; "today" uses Asia/Kolkata time.

## Security

| Threat | How it is handled |
|---|---|
| **SQL injection** | Only parameterized queries. The column names in UPDATE statements are fixed in code, never taken from input. Tests store injection strings and read them back unchanged, and check that the tables survive. |
| **Bad or oversized input** | pydantic validates every argument: length caps, a status enum, strict ISO dates (`2026-02-30` is rejected), and http(s)-only ASCII links. |
| **Prompt injection through stored data** (a note saying "ignore previous instructions…") | Results are structured JSON fields; stored text is never spliced into tool prose. The weekly prompt tells Claude that tracker text is data. Invisible characters used to hide instructions (control, bidi, zero-width, Unicode tag chars U+E0000–E007F) are stripped on input. *This lowers the risk; it cannot remove it.* |
| **Tool poisoning** (hidden instructions in tool descriptions) | Descriptions are short and plain. A test checks that each is under 250 printable ASCII characters. |
| **Accidental or unwanted deletes** | Deleting takes two steps: the preview returns a short-lived (5 min), single-use token bound to that application id. The real safeguard is that the user sees the preview and the client's approval prompt. |
| **No trail of changes** | Every write adds an `audit_log` row (timestamp, tool, arguments) in the same transaction as the change. |
| **File system access** | No shell, no file tools. The database path is fixed to `data/`. The optional `JOBTRACKER_DB` setting accepts only a bare file name like `demo.db`, so `..\x.db` and `C:/x.db` are rejected. The CSV importer is a script you run yourself, not an MCP tool, so the model cannot read arbitrary files. |
| **Corrupting the stdio protocol** | Nothing prints to stdout; logs go to stderr. |

## Setup

Requires Python 3.11+ (built on 3.13), Windows paths shown.

```
git clone <this repo> C:\atticus\mcp-jobtracker
cd C:\atticus\mcp-jobtracker
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
```

**Claude Code** (project scope, already in `.mcp.json`):
```
claude mcp add --scope project jobtracker -- C:/atticus/mcp-jobtracker/.venv/Scripts/python.exe C:/atticus/mcp-jobtracker/server.py
```

**Claude Desktop**: add this to `claude_desktop_config.json` (Settings → Developer → Edit Config), then fully quit and reopen:
```json
{
  "mcpServers": {
    "jobtracker": {
      "command": "C:/atticus/mcp-jobtracker/.venv/Scripts/python.exe",
      "args": ["C:/atticus/mcp-jobtracker/server.py"]
    }
  }
}
```

**Import an existing tracker** from CSV (columns: company, role, link, status, applied_date, contacts, next_followup_date, notes):
```
.venv\Scripts\python import_csv.py my_jobs.csv
```

**Demo data**: `.venv\Scripts\python demo_seed.py` fills `data\demo.db` with fictional companies. Run with `JOBTRACKER_DB=demo.db` to use it. See SETUP.md for the demo script.

## Project layout

```
server.py         MCP server: tools, resource, prompt, validation, audit log
import_csv.py     CSV importer (runs each row through add_application)
demo_seed.py      Resets data/demo.db with fictional data
tests/            pytest suite (67 tests, all through a real MCP client)
samples/          Fake CSV for the importer
```
