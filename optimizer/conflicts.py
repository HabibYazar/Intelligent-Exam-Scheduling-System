from collections import defaultdict
from itertools import combinations


def conflict_pairs(registrations, enrollments):
    """Map (student_number, person_id) and (student_number, exam_id) rows."""
    identities = {}
    for number, person in registrations:
        if not number or not person:
            raise ValueError("Missing identity")
        if number in identities and identities[number] != person:
            raise ValueError("Ambiguous student number")
        identities[number] = person
    exams = defaultdict(set)
    for number, exam in enrollments:
        if number not in identities or not exam:
            raise ValueError("Unmapped enrollment or missing exam")
        exams[identities[number]].add(exam)
    return {pair for group in exams.values()
            for pair in combinations(sorted(group), 2)}
