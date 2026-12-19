"""Multi-room, multi-proctor campus timetable, with instructor duties."""
from collections import defaultdict
from dataclasses import dataclass, field
from math import isfinite
from time import monotonic
from optimizer.initial_plan import initial_plan
from itertools import combinations
from ortools.sat.python import cp_model
from optimizer.resources import DAY, _inputs, _availability, _fits
from optimizer.scheduler import validate_schedule
from optimizer.rule_engine import attach as attach_rules, violations as rule_violations
from backend.rule_policy import check_rules


def coexam_pairs(rules):
    return {frozenset((a,b)) for r in rules if r["enabled"] and r["kind"]=="together"
            for a,b in combinations(r["courses"],2)}


def adjacent_starts(windows):
    by_day = defaultdict(set)
    for a, _ in windows:
        by_day[a // DAY].add(a)
    return {(a,b) for starts in by_day.values() for a,b in zip(sorted(starts), sorted(starts)[1:])}


@dataclass(frozen=True)
class RoomAllocation:
    seats: int
    proctors: list[str]


@dataclass(frozen=True)
class CampusResult:
    status: str
    starts: dict[str, int] = field(default_factory=dict)
    rooms: dict[str, dict[str, RoomAllocation]] = field(default_factory=dict)
    reason: str = ""
    rule_violations: list[dict] = field(default_factory=list)


def _context(durations, windows, registrations, enrollments, capacities,
             room_availability, proctor_availability, instructors,
             instructor_availability, daily_limit, min_gap, proctors_per_room,
             daily_minutes_limit=None, prevent_adjacent=False, room_priority=None, rules=()):
    allowed, pairs, groups, attendees = _inputs(
        durations, windows, registrations, enrollments, capacities,
        room_availability, proctor_availability, daily_limit, min_gap)
    _availability(instructor_availability)
    if set(instructors) != set(durations) or any(
            not isinstance(i, str) or i not in instructor_availability
            for i in instructors.values()):
        raise ValueError("Every exam needs a known instructor")
    if type(proctors_per_room) is not int or proctors_per_room < 0:
        raise ValueError("Invalid proctor count per room")
    if daily_minutes_limit is not None and (type(daily_minutes_limit) is not int or not 1 <= daily_minutes_limit <= DAY):
        raise ValueError("Daily exam duration limit must be 1–1440 minutes or None")
    if type(prevent_adjacent) is not bool:
        raise ValueError("Invalid consecutive-period flag")
    if room_priority is not None and (
            len(room_priority) != len(capacities) or set(room_priority) != set(capacities)):
        raise ValueError("Room priority must list every active room exactly once")
    return allowed, pairs, groups, attendees


def validate_campus(durations, windows, registrations, enrollments, capacities,
                    room_availability, proctor_availability, instructors,
                    instructor_availability, result, daily_limit=2, min_gap=60,
                    proctors_per_room=1, daily_minutes_limit=None, prevent_adjacent=False, room_priority=None,
                    allow_student_overlap=False, rules=()):
    windows, registrations, enrollments = list(windows), list(registrations), list(enrollments)
    allowed, pairs, groups, attendees = _context(
        durations, windows, registrations, enrollments, capacities, room_availability,
        proctor_availability, instructors, instructor_availability, daily_limit,
        min_gap, proctors_per_room, daily_minutes_limit, prevent_adjacent, room_priority)
    errors = validate_schedule(durations, windows, registrations, enrollments, result.starts)
    if allow_student_overlap:
        errors = [e for e in errors if not e.startswith('Student conflict: ')]
    if errors:
        return errors
    if set(result.rooms) != set(durations):
        return ["Incomplete room allocations"]
    room_duties, staff_duties = defaultdict(list), defaultdict(list)
    shared_teacher = coexam_pairs(check_rules(rules,durations)) if rules else set()
    for e, t in result.starts.items():
        d = durations[e]
        if t not in allowed[e]:
            errors.append(f"Exam crosses midnight: {e}")
        teacher = instructors[e]
        if not _fits(t, d, instructor_availability[teacher]):
            errors.append(f"Instructor unavailable: {e}")
        staff_duties[teacher].append((t, t + d, e, True))
        total = 0
        for r, allocation in result.rooms[e].items():
            if type(allocation.seats) is not int or not 0 < allocation.seats <= capacities.get(r, 0):
                errors.append(f"Invalid seats: {e}/{r}")
            total += allocation.seats
            if not _fits(t, d, room_availability.get(r, [])):
                errors.append(f"Room unavailable: {e}/{r}")
            room_duties[r].append((t, t + d))
            if len(allocation.proctors) != proctors_per_room or len(set(allocation.proctors)) != proctors_per_room:
                errors.append(f"Invalid proctor count: {e}/{r}")
            for p in allocation.proctors:
                if not _fits(t, d, proctor_availability.get(p, [])):
                    errors.append(f"Proctor unavailable: {e}/{r}")
                staff_duties[p].append((t, t + d, e, False))
        if total != len(attendees[e]):
            errors.append(f"Incorrect seat total: {e}")
    if room_priority is not None:
        rank = {r:i for i,r in enumerate(room_priority)}
        for e, allocations in result.rooms.items():
            if not set(allocations) <= set(rank):
                continue
            ordered = sorted(allocations, key=rank.get)
            if any(allocations[r].seats != capacities[r] for r in ordered[:-1]):
                errors.append(f"Priority room not filled: {e}")
    for intervals in room_duties.values():
        intervals.sort()
        if any(a[1]>b[0] for a,b in zip(intervals,intervals[1:])):
            errors.append("Overlapping room duties")
    for intervals in staff_duties.values():
        for a,b in combinations(intervals,2):
            if a[0]<b[1] and b[0]<a[1]:
                # Paired language versions can share their course instructor,
                # but not a separate proctor or an unrelated teacher duty.
                if a[3] and b[3] and a[0]==b[0] and frozenset((a[2],b[2])) in shared_teacher:
                    continue
                errors.append("Overlapping staff duties")
    adjacent = adjacent_starts(windows) if prevent_adjacent else set()
    for a, b in pairs:
        x, y = result.starts[a], result.starts[b]
        if (min(x,y), max(x,y)) in adjacent:
            errors.append(f"Consecutive student exam periods: {a}/{b}")
        overlaps = x < y + durations[b] and y < x + durations[a]
        if allow_student_overlap and overlaps:
            continue  # Only actual overlap is relaxed; other student policies remain hard.
        if x // DAY == y // DAY and not (
                x + durations[a] + min_gap <= y or y + durations[b] + min_gap <= x):
            errors.append(f"Student rest gap: {a}/{b}")
    if daily_limit is not None:
        for exams in groups.values():
            counts = defaultdict(int)
            for e in exams:
                counts[result.starts[e] // DAY] += 1
            if any(n > daily_limit for n in counts.values()):
                errors.append("Daily student limit exceeded")
    if daily_minutes_limit is not None:
        for exams in groups.values():
            minutes = defaultdict(int)
            for e in exams:
                minutes[result.starts[e] // DAY] += durations[e]
            if any(n > daily_minutes_limit for n in minutes.values()):
                errors.append("Daily student exam duration limit exceeded")
    if rules:
        from optimizer.resources import _groups
        group_map, _ = _groups(registrations,enrollments)
        errors.extend(f"Zorunlu kural ihlali: {v['id']}"
                      for v in rule_violations(check_rules(rules,durations), result.starts,
                                               durations,group_map,pairs,windows)
                      if v['mode']=='hard')
    return errors


def solve_campus(durations, windows, registrations, enrollments, capacities,
                 room_availability, proctor_availability, instructors,
                 instructor_availability, daily_limit=2, min_gap=60,
                 proctors_per_room=1, time_limit=30.0, daily_minutes_limit=None, prevent_adjacent=False, room_priority=None,
                 allow_student_overlap=False, rules=()):
    if not isfinite(time_limit) or time_limit <= 0:
        raise ValueError("Invalid time limit")
    windows, registrations, enrollments = list(windows), list(registrations), list(enrollments)
    room_availability = {r: list(w) for r, w in room_availability.items()}
    proctor_availability = {p: list(w) for p, w in proctor_availability.items()}
    instructor_availability = {i: list(w) for i, w in instructor_availability.items()}
    allowed, pairs, groups, attendees = _context(
        durations, windows, registrations, enrollments, capacities, room_availability,
        proctor_availability, instructors, instructor_availability, daily_limit,
        min_gap, proctors_per_room, daily_minutes_limit, prevent_adjacent, room_priority)
    rules=check_rules(rules,durations)
    started=monotonic()
    ordered_windows=sorted(set(windows))
    fixed_periods=all(b<=c for (_,b),(c,_) in zip(ordered_windows,ordered_windows[1:]))
    adjacent = adjacent_starts(windows) if prevent_adjacent else set()
    warm=None
    if proctors_per_room==0 and fixed_periods:
        warm=initial_plan(durations,allowed,pairs,attendees,capacities,room_availability,
                          instructors,instructor_availability,daily_limit,min_gap,daily_minutes_limit,
                          adjacent,room_priority,allow_student_overlap,min(3.0,time_limit*0.20))
    model = cp_model.CpModel()
    starts, exams, day_flags, seats, used, proctors = {}, {}, {}, {}, {}, {}
    eligible_days = {}
    room_duties, staff_duties = defaultdict(list), defaultdict(list)
    teacher_duties = defaultdict(list)
    shared_teacher=coexam_pairs(rules)
    days = sorted({t // DAY for slots in allowed.values() for t in slots})
    for e, d in durations.items():
        teacher = instructors[e]
        slots = [t for t in allowed[e] if _fits(t, d, instructor_availability[teacher])]
        if not slots:
            return CampusResult("INFEASIBLE", reason=f"No instructor/exam window: {e}")
        starts[e] = start = model.NewIntVarFromDomain(cp_model.Domain.FromValues(slots), f"start_{e}")
        exams[e] = model.NewFixedSizeIntervalVar(start, d, f"exam_{e}")
        teacher_duties[teacher].append(e)
        eligible_days[e] = {t // DAY for t in slots}
        for day in sorted(eligible_days[e]):
            flag = model.NewBoolVar(f"day_{e}_{day}")
            day_flags[e, day] = flag
            values = [t for t in slots if t // DAY == day]
            if values:
                model.AddLinearExpressionInDomain(start, cp_model.Domain.FromValues(values)).OnlyEnforceIf(flag)
            else:
                model.Add(flag == 0)
        model.AddExactlyOne([day_flags[e, day] for day in sorted(eligible_days[e])])
        exam_room_flags, exam_seats = [], []
        for r, cap in capacities.items():
            valid = [t for t in slots if _fits(t, d, room_availability[r])]
            if not valid:
                continue
            flag = model.NewBoolVar(f"room_{e}_{r}")
            used[e, r] = flag
            exam_room_flags.append(flag)
            n = model.NewIntVar(0, min(cap, len(attendees[e])), f"seats_{e}_{r}")
            seats[e, r] = n
            exam_seats.append(n)
            model.Add(n >= flag)
            model.Add(n <= min(cap, len(attendees[e])) * flag)
            model.AddLinearExpressionInDomain(start, cp_model.Domain.FromValues(valid)).OnlyEnforceIf(flag)
            room_duties[r].append(model.NewOptionalFixedSizeIntervalVar(start, d, flag, f"room_interval_{e}_{r}"))
        # Proctors are interchangeable across rooms for the same exam under
        # current rules. Choose staff once per exam, then partition among rooms.
        staff = {}
        for p, availability in (proctor_availability.items() if proctors_per_room else ()):
            if p == teacher:
                continue
            times = [t for t in slots if _fits(t, d, availability)]
            if not times:
                continue
            f = model.NewBoolVar(f"proctor_{e}_{p}")
            staff[p] = f
            model.AddLinearExpressionInDomain(start, cp_model.Domain.FromValues(times)).OnlyEnforceIf(f)
            staff_duties[p].append(model.NewOptionalFixedSizeIntervalVar(start, d, f, f"staff_{e}_{p}"))
        proctors[e] = staff
        model.Add(sum(staff.values()) == proctors_per_room *
                  sum(exam_room_flags))
        if not exam_seats:
            return CampusResult("INFEASIBLE", reason=f"No eligible rooms: {e}")
        model.Add(sum(exam_seats) == len(attendees[e]))
    for duties in (room_duties, staff_duties):
        for intervals in duties.values():
            model.AddNoOverlap(intervals)
    for teacher, es in teacher_duties.items():
        for a,b in combinations(es,2):
            if frozenset((a,b)) not in shared_teacher:
                model.AddNoOverlap([exams[a],exams[b]])
                continue
            shared=model.NewBoolVar(f"coexam_teacher_{a}_{b}")
            order=model.NewBoolVar(f"coexam_teacher_order_{a}_{b}")
            model.Add(starts[a]==starts[b]).OnlyEnforceIf(shared)
            model.Add(starts[a]!=starts[b]).OnlyEnforceIf(shared.Not())
            model.Add(starts[a]+durations[a]<=starts[b]).OnlyEnforceIf([shared.Not(),order])
            model.Add(starts[b]+durations[b]<=starts[a]).OnlyEnforceIf([shared.Not(),order.Not()])
        for e in es:
            for optional in staff_duties.get(teacher,[]):
                model.AddNoOverlap([exams[e],optional])
    overlap_flags = {}
    for a, b in sorted(pairs):
        if adjacent:
            model.AddForbiddenAssignments([starts[a], starts[b]], sorted(adjacent | {(y,x) for x,y in adjacent}))
        overlap = None
        if allow_student_overlap and fixed_periods:
            overlap = model.NewBoolVar(f"overlap_{a}_{b}")
            model.Add(starts[a]==starts[b]).OnlyEnforceIf(overlap)
            model.Add(starts[a]!=starts[b]).OnlyEnforceIf(overlap.Not())
            overlap_flags[a,b]=overlap
        elif allow_student_overlap:
            before = model.NewBoolVar(f"before_{a}_{b}")
            after = model.NewBoolVar(f"after_{a}_{b}")
            overlap = model.NewBoolVar(f"overlap_{a}_{b}")
            model.Add(starts[a]+durations[a] <= starts[b]).OnlyEnforceIf(before)
            model.Add(starts[a]+durations[a] > starts[b]).OnlyEnforceIf(before.Not())
            model.Add(starts[b]+durations[b] <= starts[a]).OnlyEnforceIf(after)
            model.Add(starts[b]+durations[b] > starts[a]).OnlyEnforceIf(after.Not())
            model.AddExactlyOne(before, after, overlap)
            overlap_flags[a,b] = overlap
        elif fixed_periods:
            model.Add(starts[a]!=starts[b])
        else:
            model.AddNoOverlap([exams[a], exams[b]])
        if min_gap:
            order = model.NewBoolVar(f"order_{a}_{b}")
            for day in sorted(eligible_days[a] & eligible_days[b]):
                common = [day_flags[a, day], day_flags[b, day]]
                if overlap is not None:
                    common.append(overlap.Not())
                model.Add(starts[a] + durations[a] + min_gap <= starts[b]).OnlyEnforceIf(common + [order])
                model.Add(starts[b] + durations[b] + min_gap <= starts[a]).OnlyEnforceIf(common + [order.Not()])
    if daily_limit is not None:
        for group in sorted({tuple(sorted(g)) for g in groups.values()}):
            if len(group) > daily_limit:
                for day in days:
                    flags = [day_flags[e, day] for e in group if (e, day) in day_flags]
                    if len(flags) > daily_limit:
                        model.Add(sum(flags) <= daily_limit)
    if daily_minutes_limit is not None:
        for group in sorted({tuple(sorted(g)) for g in groups.values()}):
            for day in days:
                eligible = [e for e in group if (e, day) in day_flags]
                if sum(durations[e] for e in eligible) > daily_minutes_limit:
                    model.Add(sum(durations[e] * day_flags[e, day] for e in eligible)
                              <= daily_minutes_limit)
    peak = model.NewIntVar(0, len(durations), "peak")
    for day in days:
        model.Add(sum(day_flags[e, day] for e in durations if (e, day) in day_flags) <= peak)
    rank = {r:i for i,r in enumerate(room_priority)} if room_priority is not None else None
    soft_penalty, soft_upper = attach_rules(model,rules,starts,day_flags,allowed,
                                            groups,pairs,windows,durations)
    if allow_student_overlap:
        # Lexicographic student harm: distinct canonical people first,
        # then total person/exam-pair overlaps. Identical enrollment groups
        # share a flag, while each person's weight remains exact.
        multiplicities = defaultdict(int)
        for group in groups.values():
            if len(group)>1:
                multiplicities[tuple(sorted(group))] += 1
        affected = []
        pair_events = []
        upper = 0
        for i,(group,count) in enumerate(sorted(multiplicities.items())):
            flags = [overlap_flags[a,b] for a,b in combinations(group,2)]
            flag = model.NewBoolVar(f"affected_group_{i}")
            model.AddMaxEquality(flag,flags)
            affected.append(count*flag)
            pair_events.extend(count*v for v in flags)
            upper += count*len(flags)
        if (upper+1)*(len(groups)+1) > 2**60:
            raise ValueError("Minimum conflict objective exceeds supported size")
        # Student harm is the primary criterion in explicitly requested fallback.
        # Soft preferences remain secondary and cannot force extra overlaps.
        model.Minimize((upper+1)*sum(affected)+sum(pair_events))
    elif rank is None:
        base = (len(used) + 1) * peak + sum(used.values())
        max_base = (len(used)+1)*len(durations)+len(used)
        model.Minimize((max_base+1)*soft_penalty + base if rules else base)
    else:
        # Prefer lower-ranked seats across the campus; balance and room count
        # break ties. This is a preference, never a relaxation of hard constraints.
        preference = sum(rank[r] * n for (e,r), n in seats.items())
        base = (len(used) + len(durations) + 1) * preference + peak + sum(used.values())
        max_base = (len(used)+len(durations)+1)*sum(len(attendees[e])*(len(rank)-1) for e in durations)+len(durations)+len(used)
        if (max_base+1)*soft_upper > 2**60:
            raise ValueError("Too many soft rules for safe objective scaling")
        model.Minimize((max_base+1)*soft_penalty + base if rules else base)
    if warm:
        guess,allocation=warm
        for e,t in guess.items():
            model.AddHint(starts[e],t)
        for (e,day),flag in day_flags.items():
            model.AddHint(flag,int(guess[e]//DAY==day))
        for (e,r),flag in used.items():
            model.AddHint(flag,int(r in allocation[e]))
            model.AddHint(seats[e,r],allocation[e].get(r,0))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.001,time_limit-(monotonic()-started))
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 42
    status = solver.Solve(model)
    name = solver.StatusName(status)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        if status==cp_model.UNKNOWN and warm:
            guess,allocation=warm
            candidate=CampusResult("FEASIBLE",guess,{e:{r:RoomAllocation(n,[]) for r,n in rs.items()} for e,rs in allocation.items()})
            errors=validate_campus(durations,windows,registrations,enrollments,capacities,
                room_availability,proctor_availability,instructors,instructor_availability,
                candidate,daily_limit,min_gap,proctors_per_room,daily_minutes_limit,prevent_adjacent,
                room_priority,allow_student_overlap=allow_student_overlap,rules=rules)
            if not errors:
                return candidate
        return CampusResult(name, reason="No verified campus timetable")
    allocations = {e: {} for e in durations}
    selected = {e: iter(sorted(p for p, f in staff.items() if solver.Value(f)))
                for e, staff in proctors.items()}
    for (e, r), flag in sorted(used.items()):
        if solver.Value(flag):
            allocations[e][r] = RoomAllocation(
                solver.Value(seats[e, r]),
                [next(selected[e]) for _ in range(proctors_per_room)])
    if rank is not None:
        # Deterministically fill the higher-priority selected rooms first,
        # including for a feasible incumbent. Dropping empty rooms releases staff.
        for e, assigned in allocations.items():
            remaining = len(attendees[e])
            packed = {}
            for r in sorted(assigned, key=rank.get):
                n = min(remaining, capacities[r])
                if n:
                    packed[r] = RoomAllocation(n, assigned[r].proctors)
                remaining -= n
            allocations[e] = packed
    result = CampusResult(name, {e: solver.Value(t) for e, t in starts.items()}, allocations)
    errors = validate_campus(durations, windows, registrations, enrollments, capacities,
                             room_availability, proctor_availability, instructors,
                             instructor_availability, result, daily_limit, min_gap, proctors_per_room, daily_minutes_limit, prevent_adjacent, room_priority,
                             allow_student_overlap=allow_student_overlap,rules=rules)
    if errors:
        return CampusResult("VALIDATION_FAILED", reason="; ".join(errors))
    report=rule_violations(rules,result.starts,durations,groups,pairs,windows)
    if report:
        result=CampusResult(result.status,result.starts,result.rooms,result.reason,report)
    return result
