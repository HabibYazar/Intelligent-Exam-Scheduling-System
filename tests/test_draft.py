import unittest
from dataclasses import asdict
from backend.demo import demo_payload
from backend.main import _validated_dataset
from backend.draft import check_draft
from optimizer.campus import solve_campus
from backend.publication import verify_run

class DraftTests(unittest.TestCase):
    def setUp(self):
        self.data=_validated_dataset(demo_payload())
        self.original=asdict(solve_campus(**self.data))
        self.assertIn(self.original["status"],("OPTIMAL","FEASIBLE"))

    def test_unchanged_valid(self):
        self.assertTrue(check_draft(self.data,self.original,self.original["starts"])["valid"])

    def test_shared_person_and_publication_block(self):
        starts=dict(self.original["starts"])
        starts["IE325"]=starts["CENG301"]
        result=check_draft(self.data,self.original,starts)
        self.assertEqual(result["status"],"DRAFT")
        self.assertGreaterEqual(result["conflicting_students"],1)
        self.assertIn("IE325",result["conflicting_exams"])
        self.assertTrue(any(i["kind"]=="student" for i in result["issues"]))
        with self.assertRaises(ValueError):
            verify_run(self.data,{"status":"DRAFT","result":result,"configuration":{"start_date":"2027-01-04"}})

    def test_unknown_slot(self):
        starts=dict(self.original["starts"]);starts["IE325"]=1
        with self.assertRaises(ValueError):
            check_draft(self.data,self.original,starts)
