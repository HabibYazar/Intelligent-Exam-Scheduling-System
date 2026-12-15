# Architecture

The canonical person ID is issued by the university. Student numbers identify program registrations, not people. All enrollments are merged by person ID before constructing exam conflict edges. Missing or ambiguous mappings block scheduling. No national IDs or real student data belong in this repository.

Planned stack: FastAPI, PostgreSQL, React/TypeScript, OR-Tools CP-SAT, Docker.

Hard constraints: no overlapping exam intervals for any person, no room or invigilator overlap, room capacity, availability. Infeasible or unknown solver results must not be published as valid schedules. An independent validator must check all hard constraints before publication.

Current scope: identity mapping, conflict graph, first-stage CP-SAT feasibility solver and separate interval validator. Exam starts are restricted to the openings of permitted windows; times are integer minutes from one common origin. The first-stage solver does not assign resources; the integrated solver below does. Full institutional publication validation remains pending. Install requirements.txt before running python -m unittest discover -s tests.

## Integrated resource solver

`optimizer.resources.solve_resources` assigns one room and one proctor per exam. Room capacity counts unique people, not registrations. Both resources require explicit availability and cannot host overlapping exams. Default student limits: two exams per day and 60 minutes of rest between same-day exams, configurable (None and zero disable them). The objective minimizes peak institutional daily exam count, not individual student stress directly. Times are integer minutes from local midnight on the first scheduling day; no exam crosses midnight. A separate validator checks all implemented constraints. Multi-room exams, multiple proctors per exam, instructor availability, and production data completeness verification remain future work.

## Campus solver and service

The legacy single-room solver remains available. Campus solver allocates integer seat counts across rooms, with a fixed configurable proctor count per occupied room. All rooms for one exam share a start and duration. Staff IDs unify instructor and proctor duties; one instructor is required per exam and is a separate duty from room proctoring. First minimize peak institutional daily exam count, then total occupied rooms. A separate validator checks seat totals, capacity, interval conflicts, availability and student limits. No per-person seating assignment yet.

FastAPI is a synchronous local prototype, solving request payloads in memory. PostgreSQL schema and readiness check are connected via Docker Compose; no database import or schedule persistence yet. Authentication, resource quotas, migrations, complete data reconciliation and performance testing are required before production. No actual student data belongs in Git.

## Dataset ingestion and run history

Seven-sheet XLSX template with strict headers, text IDs, integer times, bounded input size, no formulas, explicit identity mappings and referential validation. Imported datasets are immutable JSONB snapshots; runs record configuration, solver status, result and timestamp. Normalized tables are not yet populated by this import path. The conflict summary exposes aggregate counts. Generic infeasibility does not identify a minimal conflicting constraint set. Identity completeness depends on source data reconciliation, which cannot be verified from the workbook alone. Authentication and retention controls are still required.

## Web dashboard

React/TypeScript client with same-origin Nginx API proxy, local Vite proxy and a synthetic demo creation endpoint. Dataset listing returns aggregate unique-person and registration counts, exam durations and instructor IDs; it does not return enrollment rows. Calendar uses relative days and actual minute-based results; invalid/unknown/infeasible results never render a calendar. UI provides daily limit, rest gap, proctor count and solve timeout controls, plus persisted run selection. Browser end-to-end tests, actual calendar dates, exports, authentication and a dependency lockfile remain pending.

## Roles and publication

Authentication defaults to deny, with only health and login public. Roles are enforced server-side; student identity is taken from the session, not a supplied query parameter. One active campus-wide publication replaces previous publications transactionally. The publication validator rechecks the saved run against its dataset and settings. Seat counts are expanded into deterministic person-to-room assignments by sorted canonical ID; physical seat numbers and accommodations are not modeled. Actual dates derive from the run start date and relative minutes. XLSX exports force text cells to prevent formula injection. PDF uses basic fonts. No production security certification, source completeness guarantee or detailed infeasibility explanations.

## Scale and diagnostics

Proctor assignments are factored by exam, rather than exam × room × proctor, and distributed among occupied rooms after solving. This is equivalent under current homogeneous room/proctor eligibility assumptions. Daily limit constraints are deduplicated by identical exam sets; day flags are restricted to instructor-feasible days. Independent validation remains mandatory. Diagnostic checks report sound necessary-condition failures but do not compute an unsatisfiable core. Benchmark mode explicitly distinguishes validating a generated witness from solving an optimization model. Stress data is synthetic and only witness validation runs automatically at that scale.

## Hardening

Database-backed fixed-window login limits, default-deny roles, no-store API responses and same-origin frontend CSP. Dataset creation, run creation, publication and inactive dataset deletion record audit metadata transactionally. Active publication deletion is rejected. Audit records are not tamper-proof against database administrators; no complete retention or individual erasure policy. Production requires TLS, SSO, rate-limit policy, constrained solver resources, backup controls and institutional privacy review.

## Daily exam duration constraint

Optional daily_minutes_limit (1–1440 minutes, null means disabled). For each unique person and calendar day, sum the durations of distinct exams assigned to that day. This weighted constraint is independent of the exam count and rest gap, applies across all registration numbers, and is checked again before publication. Saved configuration preserves the selected limit. Historical configurations without the field retain unlimited duration. Diagnostics identify individual exams exceeding the limit and necessary total-minute/day budget failures.

## Campus daily exam count policy

The administrator selects the maximum number of distinct exams per person per day (1–10 or unlimited). Exam slots are fixed by input windows. The student grouping combines double-major registrations before counting; duplicate registrations for the same exam count once. Daily exam count is enforced by CP-SAT and independently validated before publication. The optional daily-minute field is retained only as backend compatibility; the current admin UI does not offer it and submits null for new solutions. Previously saved runs retain their original constraints.
