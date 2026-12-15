# Intelligent Exam Scheduling System (IESS)

University examination timetabling with canonical person identities across multiple program registrations. Uses OR-Tools CP-SAT.

## Run the current prototype

Requires Python 3.12.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

```python
from optimizer.scheduler import solve_schedule

result = solve_schedule(
    {"OS": 120, "QE": 90},
    [(0, 120), (120, 240)],
    [("A", "P1"), ("B", "P1")],
    [("A", "OS"), ("B", "QE")],
)
print(result)
```

Times are minutes from a shared origin. Each permitted window specifies its opening and closing time; an exam may start only at an opening and must finish within that window. A and B are synthetic student numbers belonging to the same person. Infeasible or unknown results contain no schedule.

## Status

Prototype: person-level conflict graph, CP-SAT feasibility solver, separate student-interval validator. The integrated resource solver also assigns one room and one proctor per exam, enforces capacity and availability, supports configurable student daily limits and rest gaps, and minimizes peak daily exam count. The campus solver supports multiple rooms and proctors, instructor availability, and unified staff conflicts. A local FastAPI and PostgreSQL foundation is included. UI, authenticated access, database-backed ingestion/persistence and official publication remain pending. Do not use for official publication until all institutional constraints and data completeness are verified. Never commit actual student data.

See [architecture](docs/architecture.md).

## Resource-aware example

```python
from optimizer.resources import solve_resources

result = solve_resources(
    {"OS": 60, "QE": 60}, [(540, 600), (660, 720)],
    [("A", "P1"), ("B", "P1")], [("A", "OS"), ("B", "QE")],
    {"R1": 30}, {"R1": [(540, 720)]}, {"T1": [(540, 720)]},
    daily_limit=2, min_gap=60,
)
print(result)
```

This uses synthetic IDs and minutes from midnight. Resource availability intervals must cover the entire exam.

## Local API and database

Copy .env.example to .env and replace the placeholder with a strong URL-safe password. Run:

```sh
docker compose up --build -d
```

Open http://localhost:8000/docs for Swagger, http://localhost:8000/health for the API and http://localhost:8000/health/db for database schema connectivity.

POST the synthetic data/demo_campus.json to /api/v1/schedules/solve. In PowerShell:

```powershell
Invoke-RestMethod -Uri http://localhost:8000/api/v1/schedules/solve -Method Post -ContentType 'application/json' -InFile data/demo_campus.json
```

The API solves supplied data in memory and returns room seat counts and proctors. It does not yet assign individual students to rooms or read/write scheduling data in PostgreSQL. Instructor and proctor IDs share one staff identity namespace; an instructor cannot simultaneously proctor. Each exam has one instructor and a configurable fixed number of proctors per used room. No authentication yet: use only locally with synthetic data. Database initialization scripts run on a fresh volume only.
