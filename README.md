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

Prototype: person-level conflict graph, CP-SAT feasibility solver, separate student-interval validator. The integrated resource solver also assigns one room and one proctor per exam, enforces capacity and availability, supports configurable student daily limits and rest gaps, and minimizes peak daily exam count. The campus solver supports multiple rooms and proctors, instructor availability, and unified staff conflicts. A local FastAPI and PostgreSQL foundation is included. Excel ingestion and database-backed dataset/run history are implemented; UI, authenticated access and official publication remain pending. Do not use for official publication until all institutional constraints and data completeness are verified. Never commit actual student data.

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

The API solves supplied data in memory and returns room seat counts and proctors. It does not yet assign individual students to rooms. The dataset endpoints below persist scheduling data in PostgreSQL. Instructor and proctor IDs share one staff identity namespace; an instructor cannot simultaneously proctor. Each exam has one instructor and a configurable fixed number of proctors per used room. No authentication yet: use only locally with synthetic data. Database initialization scripts run on a fresh volume only.

## Excel import and scheduling history

Download the blank template from /api/v1/datasets/template. Complete all seven sheets, keeping ID cells as text (including leading zeros). Person IDs must be issued and reconciled by the institution; never guess identity by name or registration number. Minutes use a shared local-midnight origin. Only XLSX is accepted; maximum upload 5 MiB. Send the raw file:

```powershell
$dataset = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/v1/datasets/import -ContentType 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' -InFile 'input.xlsx'
$id = $dataset.dataset_id
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/datasets/$id/conflicts"
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/datasets/$id/solve" -ContentType 'application/json' -Body '{"daily_limit":2,"min_gap":60}'
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/datasets/$id/runs"
```

Results (including infeasible attempts) are recorded against an immutable JSONB input snapshot. Conflict report shows shared-person counts, not personal identities; these are potential conflicts, not actual overlaps in a solved schedule. Infeasible results are generic except for early checks; detailed constraint diagnosis is pending. For an existing local database volume, apply the additive migration without deleting data:

```powershell
Get-Content -Raw database/history.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U iess -d iess
```

Local prototype only. No authentication or deletion/retention controls yet; use synthetic data only.

## Web dashboard (Sprint 5)

After configuring .env, run docker compose up --build -d and visit http://localhost:8080. The frontend proxies API calls to the backend inside Compose. Use "Sentetik demo oluştur" to create an example dataset, then "Takvim oluştur". Upload XLSX or reopen stored datasets and runs. The calendar shows relative days, room seat counts and proctor IDs; no actual dates or per-student room assignments yet.

For local frontend development with the API already running on port 8000:

```sh
cd frontend
npm install
npm test
npm run dev
```

The Vite dev server uses a local API proxy. CI checks TypeScript and the production bundle. The initial frontend dependency lockfile is not yet committed. This prototype is not authenticated; keep both services bound to localhost and use only synthetic data.

## Accounts and publication (Sprint 6)

On an existing volume, apply the additive schema before starting the updated app:

```powershell
Get-Content -Raw database/access.sql | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U iess -d iess
```

Rebuild, then provision accounts interactively (no preset passwords):

```powershell
docker compose up --build -d
docker compose exec backend python -m backend.create_account admin admin
docker compose exec backend python -m backend.create_account demo-student student --person-id P01
```

Sign in at http://localhost:8080. Admin: create synthetic demo, set start date, solve, export or publish. Student: sign in as demo-student to see the four demo exams and assigned rooms from both registrations. A publish replaces the active campus-wide timetable; do not publish separate department subsets. Dates are interpreted as local calendar dates, with minute offsets from the start date. The XLSX/PDF export is a campus timetable, not a per-student roster. PDF uses basic built-in fonts; Unicode coverage and visual rendering require verification.

All API data endpoints now require bearer authentication. Passwords are salted and hashed; sessions expire after eight hours and are revoked on logout. Browser tokens are held in memory only. Prior unauthenticated setup instructions above are superseded. Local demonstration only: no TLS, SSO, login throttling, audit trail, account recovery, password reset, retention policy or production deployment review yet. Only synthetic datasets should be used.

## Performance and diagnostics (Sprint 7)

Reproducible synthetic cohorts with cross-cohort double-major enrollment; seed defaults to 42. Small: 500 people / 60 exams; medium: 2,500 / 200; large: 10,000 / 600; stress: 50,000 / 2,000.

```sh
python -m benchmarks.run --size small --mode solve --time-limit 30
python -m benchmarks.run --size stress --mode witness
python -m benchmarks.run --size medium --mode solve --broad --time-limit 60
```

Witness mode validates a known constructed schedule; it is NOT a solver benchmark. Solve mode measures actual CP-SAT end-to-end elapsed and CPU seconds, including model construction/validation, plus process peak RSS on Linux/macOS (null on Windows) and independent verification time. Room utilization is occupied seats divided by capacity of assigned rooms. The default generator limits each instructor to one day with two slots; broad mode removes this restriction. It uses structured cohorts and uniform room capacity, not a measured university distribution. Solver timeout does not cap Python model-building time; UNKNOWN must not be interpreted as impossible. CI uploads four witness reports and two actual solver reports; large/stress solve is opt-in. No performance guarantees follow from these synthetic workloads.

The admin diagnostic endpoint /api/v1/runs/{id}/diagnostics checks instructor windows, a per-exam optimistic room/proctor capacity bound and a per-person daily-limit bound. These are necessary-condition checks, not exhaustive conflict diagnosis. The UI distinguishes UNKNOWN from proven infeasibility. The proctor model uses exam-level assignment and partitions selected staff across rooms, equivalent to the old room-level variables only while proctors have no room-specific qualifications.

## Security hardening and browser testing (Sprint 8)

Existing databases must apply database/hardening.sql (after history.sql and access.sql), using the same additive psql method documented above. Login attempts are limited to eight per case-insensitive username and 120 globally per 15-minute window; all attempts count. This local shared limit can deny service under load; production needs infrastructure-level rate limits and SSO. Admin mutation audit records contain actor, action, timestamp and target ID, not passwords or enrollment rows. Dataset deletion removes an inactive snapshot and its run history in one transaction; active publication is protected. This is manual dataset-level deletion, not a complete individual erasure or backup retention workflow. A university must define retention, backups, access and deletion policies before processing real data.

CI now builds a fresh Compose stack and runs a Chromium browser flow for admin login, demo generation, solve, publication, PDF/XLSX downloads, audit and student access across both registrations. Test accounts are created only in the disposable CI database. No real data should be used until production review.
