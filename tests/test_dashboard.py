import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.auth import require_access
from backend.main import app, _validated_dataset
from backend.demo import demo_payload
from optimizer.campus import solve_campus


class DashboardTests(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides[require_access] = lambda: {"username":"test","role":"admin","person_id":None}
        self.addCleanup(app.dependency_overrides.pop, require_access, None)
        self.client = TestClient(app)

    def test_demo_is_solvable(self):
        data = _validated_dataset(demo_payload())
        result = solve_campus(**data)
        self.assertIn(result.status, ("OPTIMAL", "FEASIBLE"))
        self.assertEqual(len(result.starts), 6)
        for a in ("CENG301", "CENG315", "IE325", "IE333"):
            for b in ("CENG301", "CENG315", "IE325", "IE333"):
                if a != b:
                    self.assertGreaterEqual(abs(result.starts[a] - result.starts[b]), 90)

    def test_demo_endpoint(self):
        identifier = uuid4()
        with patch("backend.history.save_dataset", return_value=identifier):
            response = TestClient(app).post("/api/v1/datasets/demo")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["people"], 12)
        self.assertEqual(response.json()["registrations"], 13)
        self.assertEqual(response.json()["multi_registration_people"], 1)

    def test_dataset_list(self):
        identifier = uuid4()
        row = {"dataset_id": identifier, "created_at": None, "payload": demo_payload()}
        with patch("backend.history.list_datasets", return_value=[row]):
            response = TestClient(app).get("/api/v1/datasets")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["dataset_id"], str(identifier))
        self.assertNotIn("enrollments", response.json()[0])
        self.assertNotIn("person_id", response.json()[0])
