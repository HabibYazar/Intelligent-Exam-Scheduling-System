"""Integrated single-room/single-proctor timetable (minutes from local midnight)."""
from collections import defaultdict
from dataclasses import dataclass, field
from math import isfinite
from ortools.sat.python import cp_model
from optimizer.scheduler import _prepare, validate_schedule

DAY = 1440


@dataclass(frozen=True)
class ResourceResult:
    status: str
    starts: dict[str, int] = field(default_factory=dict)
    rooms: dict[str, str] = field(default_factory=dict)
    proctors: dict[str, str] = field(default_factory=dict)
    reason: str = ""


def _groups(registrations, enrollments):
    identity = dict(registrations)
    groups = defaultdict(set)
    attendees = defaultdict(set)
    for number, exam in enrollments:
        person = identity[number]
        groups[person].add(exam)
        attendees[exam].add(person)
    return groups, attendees


def _availability(mapping):
    for resource, windows in mapping.items():
        if not isinstance(resource, str) or not resource:
            raise ValueError("Invalid resource ID")
        if any(type(a) is not int or type(b) is not int or
               not 0 <= a < b <= 10**9 for a, b in windows):
            raise ValueError("Invalid resource availability")


def _fits(t, d, windows):
    return any(a <= t and t + d <= b for a, b in windows)


def _inputs(durations, windows, registrations, enrollments, capacities,
            room_availability, proctor_availability, daily_limit, min_gap):
    allowed, pairs = _prepare(durations, windows, registrations, enrollments)
    if daily_limit is not None and (type(daily_limit) is not int or daily_limit < 1):
        raise ValueError("Invalid daily limit")
    if type(min_gap) is not int or not 0 <= min_gap <= DAY:
        raise ValueError("Invalid minimum gap")
    if set(capacities) != set(room_availability) or any(
            type(c) is not int or c <= 0 for c in capacities.values()):
        raise ValueError("Each room needs positive capacity and explicit availability")
    _availability(room_availability)
    _availability(proctor_availability)
    groups, attendees = _groups(registrations, enrollments)
    if set(attendees) != set(durations):
        raise ValueError("Every exam must have at least one known attendee")
    allowed = {e: [t for t in slots if t // DAY == (t + durations[e] - 1) // DAY]
               for e, slots in allowed.items()}
    return allowed, pairs, groups, attendees


def validate_resources(durations, windows, registrations, enrollments, capacities,
                       room_availability, proctor_availability, result,
                       daily_limit=2, min_gap=60):
    windows, registrations, enrollments = list(windows), list(registrations), list(enrollments)
    allowed, pairs, groups, attendees = _inputs(
        durations, windows, registrations, enrollments, capacities,
        room_availability, proctor_availability, daily_limit, min_gap)
    starts, rooms, proctors = result.starts, result.rooms, result.proctors
    errors = validate_schedule(durations, windows, registrations, enrollments, starts)
    if errors:
        return errors
    if set(rooms) != set(durations) or set(proctors) != set(durations):
        return ["Incomplete resource assignments"]
    for e, t in starts.items():
        room, proctor = rooms[e], proctors[e]
        if t not in allowed[e]:
            errors.append(f"Exam crosses midnight: {e}")
        if room not in capacities or capacities[room] < len(attendees[e]):
            errors.append(f"Room capacity: {e}")
        if not _fits(t, durations[e], room_availability.get(room, [])):
            errors.append(f"Room availability: {e}")
        if not _fits(t, durations[e], proctor_availability.get(proctor, [])):
            errors.append(f"Proctor availability: {e}")
    for assignments in (rooms, proctors):
        by_resource = defaultdict(list)
        for e, resource in assignments.items():
            by_resource[resource].append(e)
        for exams in by_resource.values():
            exams.sort(key=starts.get)
            for a, b in zip(exams, exams[1:]):
                if starts[a] + durations[a] > starts[b]:
                    errors.append(f"Resource overlap: {a}, {b}")
    for a, b in pairs:
        if starts[a] // DAY == starts[b] // DAY:
            if not (starts[a] + durations[a] + min_gap <= starts[b] or
                    starts[b] + durations[b] + min_gap <= starts[a]):
                errors.append(f"Insufficient student gap: {a}, {b}")
    if daily_limit is not None:
        for exams in groups.values():
            counts = defaultdict(int)
            for e in exams:
                counts[starts[e] // DAY] += 1
            if any(c > daily_limit for c in counts.values()):
                errors.append("Daily student exam limit exceeded")
    return errors


def solve_resources(durations, windows, registrations, enrollments, capacities,
                    room_availability, proctor_availability,
                    daily_limit=2, min_gap=60, time_limit=30.0):
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("Invalid time limit")
    windows, registrations, enrollments = list(windows), list(registrations), list(enrollments)
    room_availability = {r: list(w) for r, w in room_availability.items()}
    proctor_availability = {p: list(w) for p, w in proctor_availability.items()}
    allowed, pairs, groups, attendees = _inputs(
        durations, windows, registrations, enrollments, capacities,
        room_availability, proctor_availability, daily_limit, min_gap)
    model = cp_model.CpModel()
    starts, intervals, day_vars, choices = {}, {}, {}, {}
    room_intervals, proctor_intervals = defaultdict(list), defaultdict(list)
    days = sorted({t // DAY for slots in allowed.values() for t in slots})
    for e, d in durations.items():
        slots = allowed[e]
        if not slots:
            return ResourceResult("INFEASIBLE", reason=f"No fitting window: {e}")
        starts[e] = model.NewIntVarFromDomain(cp_model.Domain.FromValues(slots), f"start_{e}")
        intervals[e] = model.NewFixedSizeIntervalVar(starts[e], d, f"exam_{e}")
        day_vars[e] = {}
        for day in days:
            flag = model.NewBoolVar(f"day_{e}_{day}")
            domain = [t for t in slots if t // DAY == day]
            if domain:
                model.AddLinearExpressionInDomain(starts[e], cp_model.Domain.FromValues(domain)).OnlyEnforceIf(flag)
            else:
                model.Add(flag == 0)
            day_vars[e][day] = flag
        model.AddExactlyOne(list(day_vars[e].values()))
        for kind, availability, buckets in (
                ("room", room_availability, room_intervals),
                ("proctor", proctor_availability, proctor_intervals)):
            flags = {}
            for resource, available in availability.items():
                if kind == "room" and capacities[resource] < len(attendees[e]):
                    continue
                valid = [t for t in slots if _fits(t, d, available)]
                if not valid:
                    continue
                flag = model.NewBoolVar(f"{kind}_{e}_{resource}")
                model.AddLinearExpressionInDomain(starts[e], cp_model.Domain.FromValues(valid)).OnlyEnforceIf(flag)
                buckets[resource].append(model.NewOptionalFixedSizeIntervalVar(starts[e], d, flag, f"{kind}_interval_{e}_{resource}"))
                flags[resource] = flag
            if not flags:
                return ResourceResult("INFEASIBLE", reason=f"No eligible {kind}: {e}")
            model.AddExactlyOne(list(flags.values()))
            choices[e, kind] = flags
    for bucket in (room_intervals, proctor_intervals):
        for resource_intervals in bucket.values():
            model.AddNoOverlap(resource_intervals)
    for a, b in sorted(pairs):
        model.AddNoOverlap([intervals[a], intervals[b]])
        if min_gap:
            order = model.NewBoolVar(f"order_{a}_{b}")
            for day in set(t // DAY for t in allowed[a]) & set(t // DAY for t in allowed[b]):
                common = [day_vars[a][day], day_vars[b][day]]
                model.Add(starts[a] + durations[a] + min_gap <= starts[b]).OnlyEnforceIf(common + [order])
                model.Add(starts[b] + durations[b] + min_gap <= starts[a]).OnlyEnforceIf(common + [order.Not()])
    for exams in groups.values():
        if daily_limit is not None and len(exams) > daily_limit:
            for day in days:
                model.Add(sum(day_vars[e][day] for e in exams) <= daily_limit)
    # Reduce peak institutional exam load across available days.
    peak = model.NewIntVar(0, len(durations), "peak_daily_exams")
    for day in days:
        model.Add(sum(day_vars[e][day] for e in durations) <= peak)
    model.Minimize(peak)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = 1
    status = solver.Solve(model)
    name = solver.StatusName(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return ResourceResult(name, reason="No verified resource timetable returned")
    result = ResourceResult(
        name, {e: solver.Value(t) for e, t in starts.items()},
        {e: next(r for r, f in choices[e, "room"].items() if solver.Value(f)) for e in durations},
        {e: next(p for p, f in choices[e, "proctor"].items() if solver.Value(f)) for e in durations})
    errors = validate_resources(durations, windows, registrations, enrollments, capacities,
                                room_availability, proctor_availability, result, daily_limit, min_gap)
    if errors:
        return ResourceResult("VALIDATION_FAILED", reason="; ".join(errors))
    return result
