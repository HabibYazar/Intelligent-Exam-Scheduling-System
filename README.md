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

Prototype: person-level conflict graph, CP-SAT feasibility solver, separate student-interval validator. The integrated resource solver also assigns one room and one proctor per exam, enforces capacity and availability, supports configurable student daily limits and rest gaps, and minimizes peak daily exam count. Multi-room exams, multiple proctors, instructor availability, API, UI and production data ingestion remain pending. Do not use for official publication until all institutional constraints and data completeness are verified. Never commit actual student data.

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
