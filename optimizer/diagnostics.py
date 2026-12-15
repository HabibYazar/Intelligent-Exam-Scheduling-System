"""Sound necessary-condition checks, not a complete infeasibility proof engine."""
from collections import Counter
from optimizer.resources import DAY, _fits
from optimizer.campus import _context


def diagnose(durations, windows, registrations, enrollments, capacities,
             room_availability, proctor_availability, instructors,
             instructor_availability, daily_limit=2, min_gap=60,
             proctors_per_room=1, time_limit=30.0):
    allowed, _, groups, attendees = _context(
        durations, windows, registrations, enrollments, capacities, room_availability,
        proctor_availability, instructors, instructor_availability, daily_limit,
        min_gap, proctors_per_room)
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
        valid = []
        for t in times:
            room_caps = sorted((c for r,c in capacities.items()
                                if _fits(t,d,room_availability[r])),reverse=True)
            staff = sum(p != teacher and _fits(t,d,w)
                        for p,w in proctor_availability.items())
            upper = sum(room_caps[:staff//proctors_per_room])
            best = max(best,upper)
            if upper >= len(attendees[e]):
                valid.append(t)
        viable[e] = valid
        if times and not valid:
            issues.append({"code":"INSUFFICIENT_SEATS_OR_STAFF","exam":e,
                           "required":len(attendees[e]),"upper_bound":best,
                           "message":"No permitted start has enough seats and eligible proctors."})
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
    return {"proven_infeasible":bool(issues),"issues":issues,
            "note":"Necessary-condition checks only; no issue does not prove feasibility. UNKNOWN is not INFEASIBLE."}
