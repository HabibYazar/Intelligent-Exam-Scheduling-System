"""Sound necessary-condition checks, not a complete infeasibility proof engine."""
from collections import Counter
from optimizer.resources import DAY, _fits
from optimizer.campus import _context


def diagnose(durations, windows, registrations, enrollments, capacities,
             room_availability, proctor_availability, instructors,
             instructor_availability, daily_limit=2, min_gap=60,
             proctors_per_room=1, time_limit=30.0, daily_minutes_limit=None, prevent_adjacent=False, room_priority=None, rules=()):
    allowed, _, groups, attendees = _context(
        durations, windows, registrations, enrollments, capacities, room_availability,
        proctor_availability, instructors, instructor_availability, daily_limit,
        min_gap, proctors_per_room, daily_minutes_limit, prevent_adjacent, room_priority)
    issues = []
    viable = {}
    for e, slots in allowed.items():
        d = durations[e]
        teacher = instructors[e]
        times = [t for t in slots if _fits(t, d, instructor_availability[teacher])]
        if not times:
            issues.append({"code":"NO_INSTRUCTOR_WINDOW","exam":e,
                           "message":"No exam window fits instructor availability."})
        best = 0
        best_resources = (0,0,0)
        valid = []
        for t in times:
            room_caps = sorted((c for r,c in capacities.items()
                                if _fits(t,d,room_availability[r])),reverse=True)
            staff = sum(p != teacher and _fits(t,d,w)
                        for p,w in proctor_availability.items())
            upper = sum(room_caps[:staff//proctors_per_room]) if proctors_per_room else sum(room_caps)
            resources=(len(room_caps),sum(room_caps),staff)
            if (upper,resources) >= (best,best_resources):
                best,best_resources=upper,resources
            if upper >= len(attendees[e]):
                valid.append(t)
        viable[e] = valid
        if times and not valid:
            issues.append({"code":"INSUFFICIENT_SEATS_OR_STAFF","exam":e,
                           "required":len(attendees[e]),"upper_bound":best,
                           "available_rooms":best_resources[0],"available_room_seats":best_resources[1],
                           "eligible_proctors":best_resources[2],"proctors_per_room":proctors_per_room,
                           "message":("No permitted start has enough seats and eligible proctors." if proctors_per_room else "No permitted start has enough room seats.")})
    impossible_groups = Counter()
    if daily_limit is not None:
        for exams in groups.values():
            days = {t//DAY for e in exams for t in viable[e]}
            if all(viable[e] for e in exams) and len(exams)>daily_limit*len(days):
                impossible_groups[(len(exams),len(days))] += 1
        for (count,days),people in sorted(impossible_groups.items()):
            issues.append({"code":"DAILY_LIMIT","people":people,"exams":count,
                           "available_days":days,"daily_limit":daily_limit,
                           "message":"Some students have more exams than their available days can accommodate."})
    if daily_minutes_limit is not None:
        for e, duration in sorted(durations.items()):
            if duration > daily_minutes_limit:
                issues.append({"code":"EXAM_EXCEEDS_DAILY_DURATION","exam":e,
                               "required_minutes":duration,"daily_minutes_limit":daily_minutes_limit,
                               "message":"A single exam exceeds the daily duration limit."})
        overloaded = Counter()
        for exams in groups.values():
            days = {t//DAY for e in exams for t in viable[e]}
            required = sum(durations[e] for e in exams)
            if all(viable[e] for e in exams) and required > daily_minutes_limit*len(days):
                overloaded[(required,len(days))] += 1
        for (required,days),people in sorted(overloaded.items()):
            issues.append({"code":"DAILY_DURATION_LIMIT","people":people,
                           "required_minutes":required,"available_days":days,
                           "daily_minutes_limit":daily_minutes_limit,
                           "message":"Total required exam minutes exceed available daily time budgets."})
    return {"proven_infeasible":bool(issues),"issues":issues,
            "note":"Necessary-condition checks only; no issue does not prove feasibility. UNKNOWN is not INFEASIBLE."}
