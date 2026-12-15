import unittest
from copy import deepcopy
from benchmarks.generate import generate
from benchmarks.run import metrics
from optimizer.diagnostics import diagnose
from optimizer.campus import solve_campus
from backend.demo import demo_payload


class BenchmarkTests(unittest.TestCase):
    def test_deterministic_witness_and_double_majors(self):
        a,w=generate(100,5,24,seed=42)
        b,v=generate(100,5,24,seed=42)
        self.assertEqual(a,b)
        self.assertEqual(w,v)
        self.assertEqual(len(a["registrations"]),105)
        self.assertTrue(metrics(a,w)["validated"])
        self.assertEqual(metrics(a,w)["student_overlap_count"],0)

    def test_small_solver(self):
        data,_=generate(20,2,6)
        r=solve_campus(**data,time_limit=10)
        self.assertIn(r.status,("OPTIMAL","FEASIBLE"))
        self.assertTrue(metrics(data,r)["validated"])

    def test_instructor_window(self):
        data=demo_payload()
        data["instructor_availability"][data["instructors"]["CENG301"]]=[]
        report=diagnose(**data)
        self.assertTrue(report["proven_infeasible"])
        self.assertIn("NO_INSTRUCTOR_WINDOW",{i["code"] for i in report["issues"]})

    def test_capacity_and_staff(self):
        data=demo_payload()
        data["proctor_availability"]={}
        report=diagnose(**data)
        self.assertTrue(report["proven_infeasible"])
        self.assertIn("INSUFFICIENT_SEATS_OR_STAFF",{i["code"] for i in report["issues"]})

    def test_daily_limit(self):
        data=demo_payload()
        self.assertTrue(any(i["code"]=="DAILY_LIMIT" for i in diagnose(**data,daily_limit=1)["issues"]))

    def test_feasible_precheck(self):
        data=demo_payload()
        self.assertFalse(diagnose(**data)["proven_infeasible"])
