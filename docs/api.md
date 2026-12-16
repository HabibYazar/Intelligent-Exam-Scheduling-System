# API quick reference

Base: http://localhost:8000/api/v1. Use Authorization: Bearer TOKEN on protected routes. Login returns the token; it is held in memory in the web UI. Do not write tokens to Git, logs or shell history.

| Method | Path | Role |
|---|---|---|
| POST | /auth/login | Public |
| GET | /auth/me | Authenticated |
| POST | /auth/logout | Authenticated |
| GET | /datasets | Admin |
| POST | /datasets/demo | Admin |
| GET | /datasets/template | Admin |
| POST | /datasets/import | Admin, raw XLSX |
| GET | /datasets/{id}/conflicts | Admin |
| POST | /datasets/{id}/solve | Admin |
| GET | /datasets/{id}/runs | Admin |
| GET | /runs/{id} | Admin |
| GET | /runs/{id}/diagnostics | Admin |
| POST | /runs/{id}/publish | Admin |
| GET | /runs/{id}/export/pdf | Admin |
| GET | /runs/{id}/export/xlsx | Admin |
| GET | /student/schedules | Student, own identity |
| GET | /admin/audit | Admin |
| DELETE | /datasets/{id} | Admin, inactive only |
| POST | /schedules/solve | Admin, direct solver |

Login JSON: username and password. Solve configuration: start_date (ISO date or null), daily_limit (positive integer or null, distinct exams per canonical person per calendar day), min_gap (0–1440 minutes), proctors_per_room (1–20), time_limit (0–60 seconds, exclusive lower bound). A valid date is required for export and publication. The raw XLSX upload content type is application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.

Public GET /health and /health/db are outside /api/v1. API returns 401 for missing/expired authentication, 403 for wrong role, 409 for publication/deletion conflicts, 422 for invalid inputs, 429 for login limit, 503 for unavailable database. Solver status is returned in the result body, including infeasible and unknown outcomes.

The admin UI always submits a null daily_minutes_limit; the optional legacy duration field is retained for compatibility with saved runs and older API clients. The campus policy selector uses exam counts, not summed minutes.

Calendar policy: optional calendar on dataset solve with end_date, weekdays (Monday=0), excluded_dates, day_start/day_end minute offsets and periods pairs. Requires start_date. Overrides source exam windows, not resource availability. prevent_adjacent blocks consecutive period starts on the same day for any shared person. The policy is persisted and independently reapplied for diagnostics and publication. Legacy configurations without calendar continue using source windows and original gap settings.

Optional `room_policy` in RunConfiguration: `rooms` ordered list of `{room_id,capacity}` and `respect_availability` (default true). Overrides capacity and active room list. New rooms use selected windows; existing rooms retain supplied availability if enabled. `room_priority` is derived from the order. Prioritized solve minimizes total seat rank before a secondary peak/room-count cost, and fills selected rooms in order. Hard feasibility dominates preference; a time-limited FEASIBLE incumbent is not proof of optimal global priority. Publication revalidates saved policy and uses saved order for assigning students. Without room policy, legacy inputs/behavior are preserved.
