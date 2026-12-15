import unittest
from optimizer.resources import ResourceResult, solve_resources, validate_resources


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.d = {"OS": 60, "QE": 60}
        self.w = [(0, 60), (120, 180)]
        self.reg = [("A", "P1"), ("B", "P1")]
        self.enr = [("A", "OS"), ("B", "QE")]
        self.cap = {"R1": 1}
        self.ra = {"R1": [(0, 180)]}
        self.pa = {"T1": [(0, 180)]}

    def args(self):
        return self.d, self.w, self.reg, self.enr, self.cap, self.ra, self.pa

    def test_double_major_resources(self):
        result = solve_resources(*self.args())
        self.assertIn(result.status, {"OPTIMAL", "FEASIBLE"})
        self.assertEqual(validate_resources(*self.args(), result), [])
        self.assertEqual(abs(result.starts["OS"] - result.starts["QE"]), 120)

    def test_capacity_counts_distinct_people(self):
        self.d = {"OS": 60}
        self.enr = [("A", "OS"), ("B", "OS")]
        self.assertEqual(solve_resources(*self.args()).status, "OPTIMAL")
        self.reg = [("A", "P1"), ("B", "P2")]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")

    def test_room_overlap(self):
        self.reg = [("A", "P1"), ("B", "P2")]
        self.w = [(0, 60)]
        self.pa["T2"] = [(0, 60)]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")

    def test_proctor_overlap(self):
        self.reg = [("A", "P1"), ("B", "P2")]
        self.w = [(0, 60)]
        self.cap["R2"] = 1
        self.ra["R2"] = [(0, 60)]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")

    def test_independent_parallel_exams(self):
        self.reg = [("A", "P1"), ("B", "P2")]
        self.w = [(0, 60)]
        self.cap["R2"] = 1
        self.ra["R2"] = [(0, 60)]
        self.pa["T2"] = [(0, 60)]
        result = solve_resources(*self.args())
        self.assertEqual(result.starts, {"OS": 0, "QE": 0})
        self.assertNotEqual(result.rooms["OS"], result.rooms["QE"])
        self.assertNotEqual(result.proctors["OS"], result.proctors["QE"])

    def test_availability(self):
        self.ra["R1"] = [(0, 59)]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")
        self.ra["R1"] = [(0, 180)]
        self.pa["T1"] = [(0, 59)]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")

    def test_daily_limit_and_relaxation(self):
        self.assertEqual(solve_resources(*self.args(), daily_limit=1).status, "INFEASIBLE")
        self.assertEqual(solve_resources(*self.args(), daily_limit=None).status, "OPTIMAL")

    def test_gap_and_relaxation(self):
        self.w = [(0, 60), (60, 120)]
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")
        self.assertEqual(solve_resources(*self.args(), min_gap=0).status, "OPTIMAL")

    def test_peak_objective(self):
        self.w.append((1440, 1500))
        self.ra["R1"].append((1440, 1500))
        self.pa["T1"].append((1440, 1500))
        result = solve_resources(*self.args())
        self.assertEqual(result.status, "OPTIMAL")
        self.assertNotEqual(result.starts["OS"] // 1440, result.starts["QE"] // 1440)

    def test_validator_rejects_invalid_assignments(self):
        result = ResourceResult("OPTIMAL", {"OS": 0, "QE": 120},
                                {"OS": "BAD", "QE": "R1"},
                                {"OS": "T1", "QE": "T1"})
        self.assertTrue(validate_resources(*self.args(), result))

    def test_validator_rejects_resource_overlap(self):
        self.reg = [("A", "P1"), ("B", "P2")]
        result = ResourceResult("OPTIMAL", {"OS": 0, "QE": 0},
                                {"OS": "R1", "QE": "R1"},
                                {"OS": "T1", "QE": "T1"})
        self.assertTrue(validate_resources(*self.args(), result))

    def test_missing_attendance_rejected(self):
        self.enr = [("A", "OS")]
        with self.assertRaises(ValueError):
            solve_resources(*self.args())

    def test_no_cross_midnight(self):
        self.d = {"OS": 60}
        self.enr = [("A", "OS")]
        self.w = [(1410, 1470)]
        self.ra["R1"] = self.w
        self.pa["T1"] = self.w
        self.assertEqual(solve_resources(*self.args()).status, "INFEASIBLE")
