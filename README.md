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

Prototype: person-level conflict graph, CP-SAT feasibility solver, separate student-interval validator. Room capacity, proctor scheduling, soft objectives, API, UI and production data ingestion are not yet implemented. Do not use for official publication until all institutional constraints and data completeness are verified. Never commit actual student data.

See [architecture](docs/architecture.md).
