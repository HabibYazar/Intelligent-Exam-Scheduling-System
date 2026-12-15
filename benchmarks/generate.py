"""Reproducible structured synthetic campus, including cross-cohort double majors."""
from collections import Counter, defaultdict
from random import Random
from optimizer.campus import CampusResult, RoomAllocation

SIZES = {"small":(500,25,60), "medium":(2500,125,200),
         "large":(10000,500,600), "stress":(50000,2500,2000)}


def generate(people, double_majors, exam_count, seed=42, broad=False):
    if not 1 <= exam_count <= people or not 0 <= double_majors <= people:
        raise ValueError("Invalid benchmark dimensions")
    rng = Random(seed)
    exams = [f"E{i:05}" for i in range(exam_count)]
    cohorts = [exams[i:i+6] for i in range(0,exam_count,6)]
    # Two slots a day, sufficient same-day rest, fifteen days.
    slots = [d*1440+t for d in range(15) for t in (540,780)]
    starts = {e:slots[i%len(slots)] for i,e in enumerate(exams)}
    registrations, enrollments = [], []
    attendees = defaultdict(set)
    double_ids = set(rng.sample(range(people),double_majors))
    for i in range(people):
        person, number = f"P{i:06}", f"S{i:06}"
        group = cohorts[i%len(cohorts)]
        registrations.append((number,person))
        for e in group:
            enrollments.append((number,e))
            attendees[e].add(person)
        if i in double_ids:
            second = f"D{i:06}"
            registrations.append((second,person))
            occupied = {starts[e] for e in group}
            candidates = [e for e in exams if starts[e] not in occupied]
            if candidates:
                chosen = rng.choice(candidates)
                enrollments.append((second,chosen))
                attendees[chosen].add(person)
            else:
                # Small degenerate fixtures can still exercise deduplication.
                enrollments.append((second,group[0]))
    counts = Counter(starts.values())
    room_count = max(counts.values()) + 1
    capacity = max(map(len,attendees.values())) + 10
    rooms = {f"R{i:03}":capacity for i in range(room_count)}
    proctors = [f"G{i:03}" for i in range(room_count)]
    windows = [(t,t+120) for t in slots]
    full = [(d*1440+540,d*1440+900) for d in range(15)]
    instructors = {e:f"T{i:05}" for i,e in enumerate(exams)}
    instructor_availability = {
        instructors[e]:full if broad else [full[starts[e]//1440]] for e in exams}
    payload = dict(durations={e:90 for e in exams},windows=windows,
                   registrations=registrations,enrollments=enrollments,
                   capacities=rooms,room_availability={r:full for r in rooms},
                   proctor_availability={p:full for p in proctors},
                   instructors=instructors,instructor_availability=instructor_availability)
    used = Counter()
    allocations = {}
    for e,t in starts.items():
        i = used[t]
        used[t] += 1
        allocations[e] = {list(rooms)[i]:RoomAllocation(len(attendees[e]),[proctors[i]])}
    return payload,CampusResult("FEASIBLE",starts,allocations)
