import unittest
from optimizer.scheduler import solve_schedule, validate_schedule


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.durations = {"OS": 120, "QE": 90}
        self.registrations = [("A", "P1"), ("B", "P1")]
        self.enrollments = [("A", "OS"), ("B", "QE")]

    def solve(self, windows):
        return solve_schedule(self.durations, windows, self.registrations, self.enrollments)

    def test_double_major_feasible(self):
        windows = [(0, 120), (120, 240)]
        result = self.solve(windows)
        self.assertIn(result.status, {"OPTIMAL", "FEASIBLE"})
        self.assertEqual(validate_schedule(self.durations, windows, self.registrations,
                                          self.enrollments, result.starts), [])
        self.assertNotEqual(result.starts["OS"], result.starts["QE"])

    def test_different_start_but_overlap_is_infeasible(self):
        self.assertEqual(self.solve([(0, 120), (60, 150)]).status, "INFEASIBLE")

    def test_one_window_infeasible(self):
        result = self.solve([(0, 120)])
        self.assertEqual(result.status, "INFEASIBLE")
        self.assertEqual(result.starts, {})

    def test_exam_too_long(self):
        self.assertEqual(self.solve([(0, 60)]).status, "INFEASIBLE")

    def test_independent_students_can_share_slot(self):
        result = solve_schedule(self.durations, [(0, 120)], [("A", "P1"), ("B", "P2")],
                                self.enrollments)
        self.assertEqual(result.starts, {"OS": 0, "QE": 0})

    def test_validator_rejects_overlap(self):
        errors = validate_schedule(self.durations, [(0, 120), (60, 150)],
                                   self.registrations, self.enrollments, {"OS": 0, "QE": 60})
        self.assertTrue(errors)

    def test_validator_rejects_missing_exam(self):
        self.assertTrue(validate_schedule(self.durations, [(0, 120)], self.registrations,
                                         self.enrollments, {"OS": 0}))

    def test_unknown_exam(self):
        with self.assertRaises(ValueError):
            solve_schedule(self.durations, [(0, 120)], self.registrations, [("A", "UNKNOWN")])

    def test_unmapped_student(self):
        with self.assertRaises(ValueError):
            solve_schedule(self.durations, [(0, 120)], [], self.enrollments)
