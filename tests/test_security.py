import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.main import app
from backend.security import LoginLimited


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.headers = {"Authorization":"Bearer test-token"}
        self.admin = {"role":"admin","username":"a","person_id":None}
        self.student = {"role":"student","username":"s","person_id":"P1"}

    def test_login_limited(self):
        with patch("backend.auth.login",side_effect=LoginLimited):
            r=self.client.post("/api/v1/auth/login",json={"username":"a","password":"wrong"})
        self.assertEqual(r.status_code,429)
        self.assertEqual(r.headers["retry-after"],"900")

    def test_no_cache(self):
        r=self.client.get("/api/v1/datasets")
        self.assertEqual(r.headers["cache-control"],"no-store")

    def test_student_forbidden(self):
        with patch("backend.auth.get_account",return_value=self.student):
            self.assertEqual(self.client.get("/api/v1/admin/audit",headers=self.headers).status_code,403)
            self.assertEqual(self.client.delete(f"/api/v1/datasets/{uuid4()}",headers=self.headers).status_code,403)

    def test_active_delete_refused(self):
        with patch("backend.auth.get_account",return_value=self.admin), patch("backend.security.delete_inactive_dataset",return_value="published"):
            self.assertEqual(self.client.delete(f"/api/v1/datasets/{uuid4()}",headers=self.headers).status_code,409)

    def test_delete_actor_from_session(self):
        identifier=uuid4()
        with patch("backend.auth.get_account",return_value=self.admin), patch("backend.security.delete_inactive_dataset",return_value="deleted") as delete:
            self.assertEqual(self.client.delete(f"/api/v1/datasets/{identifier}",headers=self.headers).status_code,200)
        delete.assert_called_once_with(identifier,"a")

    def test_audit_admin(self):
        with patch("backend.auth.get_account",return_value=self.admin), patch("backend.security.recent_events",return_value=[]):
            self.assertEqual(self.client.get("/api/v1/admin/audit",headers=self.headers).json(),[])
