import unittest
from optimizer.campus import CampusResult, RoomAllocation, solve_campus, validate_campus


def sample():
    return dict(
        durations={"E1": 60}, windows=[(540, 600)],
        registrations=[("A", "P1"), ("B", "P2"), ("C", "P3"), ("D", "P1")],
        enrollments=[("A", "E1"), ("B", "E1"), ("C", "E1"), ("D", "E1")],
        capacities={"R1": 2, "R2": 2},
        room_availability={"R1": [(540, 600)], "R2": [(540, 600)]},
        proctor_availability={"G1": [(540, 600)], "G2": [(540, 600)]},
        instructors={"E1": "T1"}, instructor_availability={"T1": [(540, 600)]},
    )


class CampusTests(unittest.TestCase):
    def test_split_exam_counts_people_once(self):
        data = sample()
        result = solve_campus(**data)
        self.assertEqual(result.status, "OPTIMAL")
        rooms = result.rooms["E1"]
        self.assertEqual(len(rooms), 2)
        self.assertEqual(sum(r.seats for r in rooms.values()), 3)
        self.assertEqual(len({p for r in rooms.values() for p in r.proctors}), 2)
        self.assertEqual(validate_campus(**data, result=result), [])

    def test_insufficient_capacity(self):
        data = sample()
        data["capacities"] = {"R1": 1, "R2": 1}
        result = solve_campus(**data)
        self.assertEqual(result.status, "INFEASIBLE")
        self.assertEqual(result.starts, {})
        self.assertEqual(result.rooms, {})

    def test_insufficient_proctors(self):
        data = sample()
        data["proctor_availability"].pop("G2")
        self.assertEqual(solve_campus(**data).status, "INFEASIBLE")

    def test_two_proctors_per_room(self):
        data = sample()
        data["proctor_availability"].update({"G3": [(540, 600)], "G4": [(540, 600)]})
        result = solve_campus(**data, proctors_per_room=2)
        self.assertEqual(result.status, "OPTIMAL")
        self.assertEqual(len({p for r in result.rooms["E1"].values() for p in r.proctors}), 4)

    def test_instructor_unavailable(self):
        data = sample()
        data["instructor_availability"]["T1"] = [(600, 660)]
        self.assertEqual(solve_campus(**data).status, "INFEASIBLE")

    def test_instructor_cannot_be_proctor_at_same_exam(self):
        data = sample()
        data["proctor_availability"] = {"T1": [(540, 600)], "G1": [(540, 600)]}
        self.assertEqual(solve_campus(**data).status, "INFEASIBLE")

    def two_exams(self):
        data = sample()
        data["durations"]["E2"] = 60
        data["enrollments"] = [("A", "E1"), ("B", "E2")]
        data["instructors"]["E2"] = "T1"
        return data

    def test_same_instructor_overlap(self):
        self.assertEqual(solve_campus(**self.two_exams()).status, "INFEASIBLE")

    def test_instructor_also_proctor_overlap(self):
        data = self.two_exams()
        data["instructors"]["E2"] = "T2"
        data["instructor_availability"]["T2"] = [(540, 600)]
        data["proctor_availability"] = {"T1": [(540, 600)], "G1": [(540, 600)]}
        self.assertEqual(solve_campus(**data).status, "INFEASIBLE")

    def test_double_major_across_rooms(self):
        data = self.two_exams()
        data["enrollments"] = [("A", "E1"), ("D", "E2")]
        data["instructors"]["E2"] = "T2"
        data["instructor_availability"]["T2"] = [(540, 600)]
        self.assertEqual(solve_campus(**data).status, "INFEASIBLE")

    def test_validator_detects_duplicate_proctor(self):
        data = sample()
        result = CampusResult("OPTIMAL", {"E1": 540}, {"E1": {
            "R1": RoomAllocation(2, ["G1"]), "R2": RoomAllocation(1, ["G1"])}})
        self.assertTrue(validate_campus(**data, result=result))

    def test_validator_detects_missing_seat(self):
        data = sample()
        result = CampusResult("OPTIMAL", {"E1": 540}, {"E1": {"R1": RoomAllocation(2, ["G1"])}})
        self.assertTrue(validate_campus(**data, result=result))
