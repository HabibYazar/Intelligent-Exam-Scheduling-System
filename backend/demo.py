"""Entirely synthetic demo with a student enrolled under two numbers."""
def demo_payload():
    exams = ["CENG301", "CENG315", "IE325", "IE333", "MATH206", "ENG301"]
    windows = [(d * 1440 + t, d * 1440 + t + 120)
               for d in range(3) for t in (540, 780)]
    availability = [(d * 1440 + 540, d * 1440 + 900) for d in range(3)]
    registrations = [("SE001", "P01"), ("IE001", "P01")] + [
        (f"S{i:03}", f"P{i:02}") for i in range(2, 13)]
    enrollments = [("SE001", "CENG301"), ("SE001", "CENG315"),
                   ("IE001", "IE325"), ("IE001", "IE333")]
    for i in range(2, 13):
        for offset in (0, 2, 4):
            enrollments.append((f"S{i:03}", exams[(i + offset) % len(exams)]))
    return dict(durations={e: 90 for e in exams}, windows=windows,
                registrations=registrations, enrollments=enrollments,
                capacities={"A101": 4, "A102": 6, "B201": 12},
                room_availability={r: availability for r in ("A101", "A102", "B201")},
                proctor_availability={f"G{i}": availability for i in range(1, 5)},
                instructors={e: f"T{i}" for i, e in enumerate(exams, 1)},
                instructor_availability={f"T{i}": availability for i in range(1, 7)})
