import unittest
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.auth import require_access
from backend.main import app, XLSX, _validated_dataset
from backend.workbook import parse_workbook
from test_workbook import workbook_bytes


class HistoryApiTests(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides[require_access] = lambda: {"username":"test","role":"admin","person_id":None}
        self.addCleanup(app.dependency_overrides.pop, require_access, None)
        self.client = TestClient(app)

    def test_template(self):
        response = self.client.get("/api/v1/datasets/template")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], XLSX)

    def test_import(self):
        identifier = uuid4()
        with patch("backend.history.save_dataset", return_value=identifier) as save:
            response = self.client.post("/api/v1/datasets/import", content=workbook_bytes(),
                                        headers={"Content-Type": XLSX})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["people"], 2)
        self.assertEqual(response.json()["registrations"], 3)
        save.assert_called_once()

    def test_invalid_not_saved(self):
        with patch("backend.history.save_dataset") as save:
            response = self.client.post("/api/v1/datasets/import", content=b"bad",
                                        headers={"Content-Type": XLSX})
        self.assertEqual(response.status_code, 422)
        save.assert_not_called()

    def test_wrong_type(self):
        self.assertEqual(self.client.post("/api/v1/datasets/import", json={}).status_code, 415)

    def test_solve_persists_result(self):
        identifier, run = uuid4(), uuid4()
        data = _validated_dataset(parse_workbook(workbook_bytes()))
        with patch("backend.history.get_dataset", return_value=data), \
             patch("backend.history.cached_run",return_value=None), \
             patch("backend.history.save_run", return_value=run) as save:
            response = self.client.post(f"/api/v1/datasets/{identifier}/solve", json={})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "OPTIMAL")
        self.assertEqual(response.json()["run_id"], str(run))
        save.assert_called_once()

    def test_not_found(self):
        with patch("backend.history.get_dataset", return_value=None):
            response = self.client.post(f"/api/v1/datasets/{uuid4()}/solve", json={})
        self.assertEqual(response.status_code, 404)

    def test_history(self):
        identifier = uuid4()
        with patch("backend.history.get_dataset", return_value={}), \
             patch("backend.history.list_runs", return_value=[]):
            self.assertEqual(self.client.get(f"/api/v1/datasets/{identifier}/runs").json(), [])

    def test_identical_settings_reuse(self):
        identifier,run=uuid4(),uuid4()
        data=_validated_dataset(parse_workbook(workbook_bytes()))
        with patch("backend.history.get_dataset",return_value=data), \
             patch("backend.history.cached_run",return_value={"run_id":run,"result":{"status":"FEASIBLE","starts":{},"rooms":{}}}), \
             patch("backend.main.solve_campus") as solve:
            response=self.client.post(f"/api/v1/datasets/{identifier}/solve",json={})
        self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()["reused"])
        self.assertEqual(response.json()["run_id"],str(run))
        solve.assert_not_called()
