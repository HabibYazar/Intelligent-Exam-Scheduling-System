"""First-stage exam timetable: student conflicts and permitted exam windows."""
from dataclasses import dataclass
from math import isfinite
from ortools.sat.python import cp_model
from optimizer.conflicts import conflict_pairs


@dataclass(frozen=True)
class ScheduleResult:
    status: str
    starts: dict[str, int]
    reason: str = ""


def _prepare(durations, windows, registrations, enrollments):
    if not durations or any(not isinstance(e, str) or not e or
                            type(d) is not int or not 0 < d <= 10**9
                            for e, d in durations.items()):
        raise ValueError("Invalid exam IDs or durations")
    windows = list(windows)
    if any(type(a) is not int or type(b) is not int or
           not 0 <= a < b <= 10**9 for a, b in windows):
        raise ValueError("Invalid exam window")
    registrations, enrollments = list(registrations), list(enrollments)
    pairs = conflict_pairs(registrations, enrollments)
    if any(exam not in durations for _, exam in enrollments):
        raise ValueError("Unknown exam in enrollment")
    allowed = {e: sorted({a for a, b in windows if a + d <= b})
               for e, d in durations.items()}
    return allowed, pairs


def validate_schedule(durations, windows, registrations, enrollments, starts):
    """Independent interval check; return errors, never silently accept gaps."""
    allowed, pairs = _prepare(durations, windows, registrations, enrollments)
    if set(starts) != set(durations):
        return ["Schedule must contain exactly the requested exams"]
    errors = [f"Invalid start: {e}" for e, t in starts.items()
              if type(t) is not int or t not in allowed[e]]
    if errors:
        return errors
    for a, b in sorted(pairs):
        if starts[a] < starts[b] + durations[b] and starts[b] < starts[a] + durations[a]:
            errors.append(f"Student conflict: {a}, {b}")
    return errors


def solve_schedule(durations, windows, registrations, enrollments, time_limit=10.0):
    """Minutes from a common origin; start only at supplied window openings."""
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("Invalid time limit")
    windows, registrations, enrollments = list(windows), list(registrations), list(enrollments)
    allowed, pairs = _prepare(durations, windows, registrations, enrollments)
    missing = sorted(e for e, slots in allowed.items() if not slots)
    if missing:
        return ScheduleResult("INFEASIBLE", {}, "No fitting window: " + ", ".join(missing))
    model = cp_model.CpModel()
    starts, intervals = {}, {}
    for e in sorted(durations):
        starts[e] = model.NewIntVarFromDomain(cp_model.Domain.FromValues(allowed[e]), f"start_{e}")
        intervals[e] = model.NewFixedSizeIntervalVar(starts[e], durations[e], f"exam_{e}")
    for a, b in sorted(pairs):
        model.AddNoOverlap([intervals[a], intervals[b]])
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    name = solver.StatusName(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return ScheduleResult(name, {}, "No verified timetable returned")
    result = {e: solver.Value(t) for e, t in starts.items()}
    errors = validate_schedule(durations, windows, registrations, enrollments, result)
    if errors:
        return ScheduleResult("VALIDATION_FAILED", {}, "; ".join(errors))
    return ScheduleResult(name, result)
