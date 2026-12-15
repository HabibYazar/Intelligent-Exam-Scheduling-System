import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.auth import require_access
from backend.main import app
from test_campus import sample


class ApiTests(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides[require_access] = lambda: {"username":"test","role":"admin","person_id":None}
        self.addCleanup(app.dependency_overrides.pop, require_access, None)
        self.client = TestClient(app)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_database_health(self):
        with patch("backend.main.check_database", return_value="ready"):
            self.assertEqual(self.client.get("/health/db").status_code, 200)
        with patch("backend.main.check_database", return_value="unavailable"):
            self.assertEqual(self.client.get("/health/db").status_code, 503)

    def test_valid_schedule(self):
        response = self.client.post("/api/v1/schedules/solve", json=sample())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "OPTIMAL")

    def test_unknown_identity(self):
        data = sample()
        data["enrollments"].append(("UNKNOWN", "E1"))
        self.assertEqual(self.client.post("/api/v1/schedules/solve", json=data).status_code, 422)

    def test_rejects_extra_fields(self):
        data = sample()
        data["allow_conflicts"] = True
        self.assertEqual(self.client.post("/api/v1/schedules/solve", json=data).status_code, 422)

    def test_infeasible_no_schedule(self):
        data = sample()
        data["capacities"] = {"R1": 1, "R2": 1}
        response = self.client.post("/api/v1/schedules/solve", json=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "INFEASIBLE")
        self.assertEqual(response.json()["starts"], {})
