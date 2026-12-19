# Intelligent Exam Scheduling System (IESS)

A local MVP candidate for university exam timetabling. The university supplies a canonical pseudonymous person ID: multiple student numbers, including double-major and minor registrations, are grouped before scheduling. OR-Tools CP-SAT enforces zero student overlaps for the supplied complete dataset and implemented constraints. No feasible timetable is published without independent validation.

**Local demonstration only; use synthetic data. Not approved for official or production deployment.** Never commit real student data.

## Quick start (Windows PowerShell)

Install Git and Docker Desktop (Compose v2), start Docker Desktop, then clone the repository. During review, check out the candidate branch:

```powershell
git clone https://github.com/HabibYazar/Intelligent-Exam-Scheduling-System.git
cd Intelligent-Exam-Scheduling-System
git switch feature/sprint-0-foundation
```

For a new local database, copy .env.example to .env and replace the placeholder with a strong URL-safe password, using letters and numbers. Keep this file private. Run:

```powershell
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8000/health/db
docker compose exec backend python -m backend.create_account admin admin
docker compose exec backend python -m backend.create_account demo-student student --person-id P01
```

Each account command prompts for a private password of at least 12 characters. No default accounts or passwords are installed. Existing accounts need not be recreated.

Open http://localhost:8080. Sign in as admin, click **Sentetik demo oluştur**, set a start date, and click **Takvim oluştur**. A verified solution can be exported or published. Sign out and sign in as demo-student to see the four exams from both registrations, with an assigned room for each exam.

Backend: http://localhost:8000. Frontend: http://localhost:8080. Both ports are bound to loopback. To stop without losing data, run `docker compose down`. Do not use `down -v` unless you explicitly intend to erase the local database.

### Upgrading an existing local database

Back up first. PostgreSQL init scripts run only on fresh volumes. Apply missing additive scripts in order while the database is running:

```powershell
foreach ($f in @('history.sql','access.sql','hardening.sql')) {
    Get-Content -Raw "database/$f" | docker compose exec -T db psql -v ON_ERROR_STOP=1 -U iess -d iess
    if ($LASTEXITCODE -ne 0) { throw "Migration failed: $f" }
}
docker compose up --build -d
```

## Features

- Person-level identity reconciliation; separate registration and unique-person counts.
- Student interval conflict graph; room capacity and availability; multiple rooms and proctors; unified instructor/proctor identity; adjustable maximum daily exam count per student across all registrations, and same-day minimum rest.
- CP-SAT minimizes peak campus daily exam count, then occupied rooms.
- XLSX import, stored dataset snapshots and solution history in PostgreSQL.
- Admin/student dashboards, dated publication, deterministic person-to-room assignment, XLSX/PDF campus timetable exports.
- Server-side roles, salted password hashes, expiring bearer sessions, local login limits, metadata-only audit records and inactive dataset deletion.
- Diagnostic necessary-condition checks; OPTIMAL/FEASIBLE are distinct from INFEASIBLE/UNKNOWN.

## Input and API

Download the seven-sheet XLSX template from the authenticated admin dashboard. Use text IDs (preserve leading zeros), integer capacities/durations and minute offsets from the first local midnight; exam starts occur only at permitted window openings. Upload maximum 5 MiB. The source institution must reconcile every registration to a canonical person ID and ensure all exams/enrollments are present. The app cannot infer omissions from the workbook alone.

See [architecture](docs/architecture.md) and [API guide](docs/api.md). The API is authenticated except login and health endpoints. Student scope derives from the authenticated session. A publication replaces the entire campus's active timetable; do not publish isolated departments.

## Development and testing

Python 3.12:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Database integration tests require a disposable PostgreSQL database specified by IESS_TEST_DATABASE; never point this variable at an existing or production database. Frontend development (Node 22, local backend running):

```sh
cd frontend
npm install
npm test
npm run dev
```

GitHub Actions checks backend, frontend build, benchmark reports and Docker/Chromium browser integration. Frontend dependency lockfile and fully pinned transitive dependencies remain pending.

## Benchmarks

```sh
python -m benchmarks.run --size small --mode solve --time-limit 60 --require-feasible
python -m benchmarks.run --size large --mode solve --time-limit 60 --require-feasible
python -m benchmarks.run --size stress --mode witness
```

Controlled synthetic cohorts: 500/60, 2,500/200, 10,000/600 and 50,000/2,000 people/exams; 5% multi-registration people. Default instructor availability is restricted to one day with two slots. Witness mode checks a constructed schedule, **not solver speed**. Solve mode measures end-to-end solver and validation time, CPU seconds, and peak process RSS on Linux/macOS. UNKNOWN is not an infeasibility proof. The solver time limit excludes model construction time. CI requires independently verified solutions for small, medium and large cases, and validates witnesses at all four sizes. Results are not production performance guarantees.

## Release readiness

See [MVP checklist](docs/mvp-checklist.md). Production needs institutional source-data reconciliation, full constraint acceptance, TLS/SSO, deployment resource limits, a scalable login policy, retention/backup and individual erasure procedures, independent security review, and performance tests using representative data. Audit logs are not tamper-proof. One instructor is modeled per exam, homogeneous proctor eligibility per room, no special accommodations or physical seat numbers. PDF Unicode coverage and visual layout need further review. No official timetable should be issued from this prototype without institutional approval.

### Calendar policy editor
Select start/end dates (up to 90 days), active weekdays and individual date exclusions, daily time range, and 1–24 non-overlapping periods. The default four periods are 10:10–12:00, 12:10–14:00, 14:10–16:00 and 16:10–18:00. The daily count is typed directly; blank means unlimited. Optional consecutive-period blocking replaces the rest-gap slider in the admin UI. Imported room/staff availability offsets remain binding relative to the selected start date; extend the source data if necessary. New synthetic demos support 90 days; create a new demo after upgrading. Old saved runs remain compatible.

### Room management
Edit the active dataset's rooms in the admin panel, enter arbitrary room names and capacities, add/remove and move up/down. An earlier room is preferred, subject to hard constraints. The model minimizes seat-rank cost before its secondary objective and fills allocated rooms in order; FEASIBLE may not be globally optimal. The ordered list is persisted with each solve and restored when opening history. Source workbooks remain immutable; existing room availability can be retained or explicitly overridden. New rooms are available in selected windows. No separate institutional master-room registry yet.

### School Excel column mapping
Choose an XLSX workbook and click Veriyi aktar. The standard seven-sheet format still imports unchanged; other workbooks can select a single worksheet with column headers on row 1 and one student-course enrollment per row. Turkish/English aliases suggest mappings; confirm four required text identifiers (student number, canonical person ID, unique exam/course code, canonical instructor ID). Optional course name, program and integer duration columns; otherwise choose default duration. Enter actual proctor IDs; use the same canonical staff ID across roles. Names are never used to infer identity. Numeric IDs are rejected to preserve leading zeros. Duplicate enrollment rows are deduplicated, inconsistent identity/course mappings rejected. Imported teachers/proctors are provisionally available for the entire 90-day horizon; real availability is not inferred. Configure the room list and dated periods in the UI before solving. Course names are displayed in the timetable; program labels are stored as a distinct list. Separate-sheet relational joins are not automatic; use the existing seven-sheet format or flatten enrollment exports first.

### Interactive timetable
The timetable shows all permitted periods in weekly pages and daily agenda view, compact department-colored cards, search and color filters, and a course inspector. Colors are browser-local per dataset. Manual mode supports drag/drop and a keyboard-accessible target-period selector; server validates full enrollment identity conflicts, room/staff overlap and all existing hard constraints. Original room/proctor allocations are retained during moves; conflicting drafts can be saved as new immutable DRAFT runs but cannot be published or exported. Valid manual edits are saved as FEASIBLE runs. Automatic solve reuses the earliest successful automatic run for the same stored dataset ID and exact configuration, excluding manual drafts; unsolved runs may be retried. Seed is fixed; time-limited solves without a cached result may vary. No schema migration required.

Reopening a dataset restores the latest saved run configuration (including manually entered rooms, room order, dates and limits) and its timetable. Datasets without a saved run start with their imported rooms and default planning settings. Unsaved setup changes are not persisted until a run is saved. Planning shows the selected dataset and room count and explains missing prerequisites.

Planning also has a dataset selector, remembers the last selected dataset and stores per-dataset unsaved configuration (including custom rooms) in browser local storage. Saved run configuration remains the fallback on another browser. Explicit room-list copy from another dataset copies names, capacity and priority, not staff or source availability windows. Newly imported flat data without a room policy still requires a real room list; no fictional classrooms are silently added.

The planner can edit proctor IDs after import. Existing availability is retained by default; new IDs are available in selected exam windows. Use actual unique staff IDs; teachers and proctors sharing an identity cannot perform simultaneous duties. The proctor override is saved with the planning configuration and reapplied for publication and diagnostics. Infeasibility diagnostics distinguish physical room seats from seats supportable by eligible proctors at the best candidate slot. No extra staff are invented automatically.

Sessions survive reloads within the same browser tab: the bearer token is stored in sessionStorage, never the password, and `/auth/me` revalidates it before rendering the role-specific workspace. Invalid or expired tokens (401) clear the session; temporary network errors allow retry without discarding a potentially valid token. Logout removes the local token and requests server revocation. The backend's existing eight-hour expiration is unchanged. Closing the tab normally clears sessionStorage. This remains a local prototype; a deployed production service should use HTTPS, an appropriate HttpOnly cookie-based session architecture and a security review.

The timetable also offers a room-first daily grid. Room columns use the effective capacity and priority of the saved run (not subsequently edited planning settings), including unused rooms. Each allocation shows the exam code, room-specific seats and occupancy bar, with shared course colors. Day selection covers all active dates and red draft conflict highlighting is retained. Room view is for inspection, not manual room reassignment; time edits remain available in the course inspector and weekly/agenda views.

### Publication-ready PDF
PDF download follows the selected schedule view (or the PDF view selector). All active dates are exported, one vector table and one page per day, including empty periods and rooms. Weekly view is adapted to a daily period-card grid, agenda uses a daily list, room view uses the saved room priority/capacity and room-specific allocations. Embedded Unicode fonts preserve Turkish characters. Page dimensions expand to fit long tables without rasterization or splitting, up to the PDF page-size limit. Browser course color overrides are sent in the PDF request. Public timetable output excludes personal IDs and staff identifiers; XLSX is unchanged. Invalid or unsaved drafts cannot be exported.

### Minimum-conflict fallback
The planner defaults to optional minimum-conflict fallback. Strict CP-SAT is always attempted first; only proven INFEASIBLE triggers the second stage within the remaining configured solve budget. UNKNOWN does not trigger relaxation. The second stage relaxes simultaneous student overlaps only (legacy rest gap is waived for overlapping pairs); daily limits, consecutive periods, capacity, staff and room availability remain mandatory. Its lexicographic objective minimizes distinct affected canonical people, then total person/exam-pair overlap events. If the fallback is OPTIMAL, the minimum is proven and its draft can be reused; FEASIBLE is labeled best found, not guaranteed minimum, and can be retried. Room allocations remain validated; global room rank is not optimized in the fallback stage, but selected rooms are packed in priority order. Drafts are shown in red and cannot be published or publicly exported until fixed. API clients opt in using minimum_conflict_fallback=true; existing clients remain strict.

### Proctors outside planning scope
New admin-planner solves always send `proctors_per_room=0`: no proctor identity list, assignment, availability or headcount restricts scheduling. Allocations contain empty proctor lists, displayed as unassigned, not invented personnel. The school assigns proctors separately. Instructor availability and simultaneous instructor duties, room capacity and availability, student policies and publication checks remain enforced. Mapped Excel imports need no proctor IDs. Legacy saved runs and API requests with positive `proctors_per_room` retain original validation behavior. Diagnostics calculate the physical room capacity without proctor truncation when the count is zero.

### Bounded alternative search (updated)
When fallback is enabled, the strict search receives 40% of the requested budget, then a relaxed student-overlap search receives the remaining wall-clock budget if strict returns INFEASIBLE or UNKNOWN. UNKNOWN alone is never a proof. An optimal positive relaxed objective proves zero overlap impossible; a feasible positive result after UNKNOWN is explicitly unproven. A zero-overlap result is accepted only after strict validation. For non-overlapping periods, student overlap is represented by start equality rather than interval disjunctions. With no assigned proctors, a bounded constructive heuristic supplies room/time hints and an independently validated feasible incumbent if CP-SAT times out. Other hard constraints remain unchanged. The total budget is best-effort; model construction/validation overhead can add latency.

### Configurable constraint policies
Admin's planning page now allows individually enabled *hard* or *soft* rules. Select fixed exam dates/periods, paired exams, blocked course dates/times, heavy-exam blank-day gaps, daily exam count, consecutive periods, late-session day limits, and optional compact/early session objectives. Soft violations are visible in the schedule, not silently dropped. Full definitions and intentionally unsupported institutional requirements: [docs/constraints.md](docs/constraints.md).
