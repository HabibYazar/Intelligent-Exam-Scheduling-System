"""Server-side manual timetable validation; preserve original room assignments."""
from collections import defaultdict
from itertools import combinations
from optimizer.campus import CampusResult, RoomAllocation, validate_campus, adjacent_starts
from optimizer.resources import _fits
from optimizer.conflicts import conflict_pairs
from optimizer.rule_engine import violations as rule_violations


def check_draft(data, original, starts):
    if set(starts)!=set(data["durations"]):
        raise ValueError("Her ders için tam olarak bir sınav zamanı gerekli.")
    allowed={a for a,b in data["windows"]}
    if any(type(t) is not int or t not in allowed for t in starts.values()):
        raise ValueError("Yalnızca tanımlı sınav periyotlarına taşıyabilirsiniz.")
    d=data["durations"]
    rooms=original["rooms"]
    result=CampusResult("FEASIBLE",starts,
        {e:{r:RoomAllocation(**a) for r,a in rs.items()} for e,rs in rooms.items()})
    validation=validate_campus(**{k:v for k,v in data.items() if k!="time_limit"},result=result)
    identity=dict(data["registrations"])
    students=defaultdict(set)
    for number,e in data["enrollments"]:
        students[identity[number]].add(e)
    affected=set()
    overlap_people=set()
    pair_counts=defaultdict(int)
    daily_people=set()
    daily_exams=set()
    adjacent_people=set()
    adjacent_exams=set()
    adjacent=adjacent_starts(data["windows"]) if data.get("prevent_adjacent") else set()
    def overlap(a,b):
        return starts[a]<starts[b]+d[b] and starts[b]<starts[a]+d[a]
    for person,exams in students.items():
        by_day=defaultdict(list)
        for e in exams:
            by_day[starts[e]//1440].append(e)
        for same in by_day.values():
            if data.get("daily_limit") is not None and len(same)>data["daily_limit"]:
                daily_people.add(person)
                daily_exams.update(same)
        for a,b in combinations(sorted(exams),2):
            if overlap(a,b):
                overlap_people.add(person)
                pair_counts[a,b]+=1
                affected.update((a,b))
            if (min(starts[a],starts[b]),max(starts[a],starts[b])) in adjacent:
                adjacent_people.add(person)
                adjacent_exams.update((a,b))
    issues=[]
    for (a,b),count in sorted(pair_counts.items(),key=lambda item:(-item[1],item[0])):
        issues.append({"kind":"student","message":f"{a} / {b}: {count} ortak öğrenci çakışıyor.","exams":[a,b],"students":count})
    if daily_people:
        affected.update(daily_exams)
        issues.append({"kind":"daily","message":f"{len(daily_people)} öğrenci günlük sınırı aşıyor.","exams":sorted(daily_exams),"students":len(daily_people)})
    if adjacent_people:
        affected.update(adjacent_exams)
        issues.append({"kind":"adjacent","message":f"{len(adjacent_people)} öğrencinin art arda sınavı var.","exams":sorted(adjacent_exams),"students":len(adjacent_people)})
    room_duties, staff_duties=defaultdict(list),defaultdict(list)
    for e,t in starts.items():
        teacher=data["instructors"][e]
        staff_duties[teacher].append(e)
        if not _fits(t,d[e],data["instructor_availability"][teacher]):
            issues.append({"kind":"staff","message":f"{e}: öğretim elemanı müsait değil.","exams":[e]})
            affected.add(e)
        if not any(a==t and t+d[e]<=b for a,b in data["windows"]):
            issues.append({"kind":"period","message":f"{e}: sınav seçilen periyoda sığmıyor.","exams":[e]})
            affected.add(e)
        for room,allocation in rooms[e].items():
            room_duties[room].append(e)
            if not _fits(t,d[e],data["room_availability"].get(room,[])):
                affected.add(e)
                issues.append({"kind":"room","message":f"{e}: {room} salonu müsait değil.","exams":[e]})
            for staff in allocation["proctors"]:
                staff_duties[staff].append(e)
                if not _fits(t,d[e],data["proctor_availability"].get(staff,[])):
                    affected.add(e)
                    issues.append({"kind":"staff","message":f"{e}: {staff} gözetmeni müsait değil.","exams":[e]})
    for kind,duties in (("room",room_duties),("staff",staff_duties)):
        for resource,exams in duties.items():
            for a,b in combinations(sorted(set(exams)),2):
                if overlap(a,b):
                    affected.update((a,b))
                    issues.append({"kind":kind,"message":f"{resource}: {a} / {b} aynı anda kullanılıyor.","exams":[a,b]})
    # Independent validator is authoritative, including legacy gap/duration and capacity.
    if validation and not issues:
        issues=[{"kind":"constraint","message":x,"exams":[]} for x in sorted(set(validation))]
    policy_issues=rule_violations(data.get("rules",[]),starts,d,students,
                                  conflict_pairs(data["registrations"],data["enrollments"]),data["windows"])
    return {"status":"DRAFT" if validation else "FEASIBLE","starts":starts,"rooms":rooms,"rule_violations":policy_issues,
            "reason":"; ".join(sorted(set(validation))) if validation else "",
            "manual":True,"issues":issues,"conflicting_exams":sorted(affected),
            "conflicting_students":len(overlap_people),"valid":not validation}
