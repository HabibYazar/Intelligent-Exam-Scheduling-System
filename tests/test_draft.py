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

    def test_draft_api_preview_and_save(self):
        from fastapi.testclient import TestClient
        from backend.main import app
        from backend.auth import require_access
        from unittest.mock import patch
        from uuid import uuid4
        run,dataset,saved=uuid4(),uuid4(),uuid4()
        row={"dataset_id":dataset,"status":self.original["status"],"configuration":{"start_date":"2027-01-04"},"result":self.original}
        starts=dict(self.original["starts"])
        starts["IE325"]=starts["CENG301"]
        app.dependency_overrides[require_access]=lambda:{"username":"test","role":"admin"}
        self.addCleanup(app.dependency_overrides.pop,require_access,None)
        client=TestClient(app)
        with patch("backend.history.get_run",return_value=row),patch("backend.history.get_dataset",return_value=self.data),patch("backend.history.save_run",return_value=saved) as save:
            response=client.get(f"/api/v1/runs/{run}/editor")
            self.assertEqual(response.status_code,200,response.text)
            self.assertTrue(response.json()["windows"])
            self.assertEqual(response.json()["capacities"],self.data["capacities"])
            self.assertEqual(response.json()["room_order"],sorted(self.data["capacities"]))
            response=client.post(f"/api/v1/runs/{run}/draft",json={"starts":starts})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["status"],"DRAFT")
            save.assert_not_called()
            response=client.post(f"/api/v1/runs/{run}/draft",json={"starts":starts,"save":True})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["run_id"],str(saved))
            self.assertEqual(save.call_args.args[2]["status"],"DRAFT")
