"""Reset data/demo.db and fill it with made-up applications, dated relative to today.

    .venv\\Scripts\\python demo_seed.py

Never touches data/jobs.db (your real tracker). Rows go through the MCP tools, so they are validated and audited.
"""

import asyncio
import os
from datetime import timedelta

os.environ["JOBTRACKER_DB"] = "demo.db"  # must be set before importing server

from mcp import Client  # noqa: E402

import server  # noqa: E402


def day(n: int) -> str:
    return (server.datetime.now(server.IST).date() + timedelta(days=n)).isoformat()


# Fictional companies only.
APPS = [
    dict(company="Northwind Labs", role="Backend Engineer", status="applied", applied_date=day(-6),
         next_followup_date=day(1), link="https://example.com/jobs/northwind"),
    dict(company="Bluefin Analytics", role="Data Engineer", status="screening", applied_date=day(-12),
         next_followup_date=day(-1), contacts="Recruiter: A. Sample"),
    dict(company="Orbit Robotics", role="Python Developer", status="interview", applied_date=day(-15),
         next_followup_date=day(4), notes="Technical round booked"),
    dict(company="Maple Cloud", role="Platform Engineer", status="saved"),
    dict(company="Quartz Finance", role="Software Engineer", status="rejected", applied_date=day(-30)),
    dict(company="Tidewater Health", role="API Developer", status="applied", applied_date=day(-3),
         next_followup_date=day(10)),
]


async def main() -> None:
    assert server.DB_PATH.name == "demo.db"
    for suffix in ("", "-journal", "-wal", "-shm"):
        server.DB_PATH.with_name(server.DB_PATH.name + suffix).unlink(missing_ok=True)
    async with Client(server.mcp) as c:
        for a in APPS:
            r = await c.call_tool("add_application", a)
            assert not r.is_error, r.content[0].text
    print(f"Seeded {len(APPS)} demo applications into {server.DB_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
