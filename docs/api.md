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
