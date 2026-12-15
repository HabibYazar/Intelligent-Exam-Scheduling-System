import unittest
from dataclasses import asdict
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.main import app, _validated_dataset
from backend import auth, publication, exports
from backend.demo import demo_payload
from optimizer.campus import solve_campus


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.headers = {"Authorization":"Bearer test-token"}
        self.student = {"username":"s","role":"student","person_id":"P01"}
        self.admin = {"username":"a","role":"admin","person_id":None}

    def test_password_hash(self):
        encoded = auth.password_hash("secret password")
        self.assertTrue(auth.verify_password("secret password",encoded))
        self.assertFalse(auth.verify_password("wrong",encoded))
        self.assertNotEqual(encoded,auth.password_hash("secret password"))

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get("/api/v1/datasets").status_code,401)

    def test_expired_session(self):
        with patch("backend.auth.get_account",return_value=None):
            self.assertEqual(self.client.get("/api/v1/datasets",headers=self.headers).status_code,401)

    def test_student_cannot_read_admin_data_or_publish(self):
        with patch("backend.auth.get_account",return_value=self.student):
            self.assertEqual(self.client.get("/api/v1/datasets",headers=self.headers).status_code,403)
            self.assertEqual(self.client.post(f"/api/v1/runs/{uuid4()}/publish",headers=self.headers).status_code,403)

    def test_student_identity_from_session(self):
        with patch("backend.auth.get_account",return_value=self.student), \
             patch("backend.publication.published_for_student",return_value=[]) as personal:
            response=self.client.get("/api/v1/student/schedules?person_id=P99",headers=self.headers)
        self.assertEqual(response.status_code,200)
        personal.assert_called_once_with("P01")

    def test_invalid_login(self):
        with patch("backend.auth.login",return_value=None):
            self.assertEqual(self.client.post("/api/v1/auth/login",json={"username":"a","password":"wrong"}).status_code,401)

    def test_admin_can_list(self):
        with patch("backend.auth.get_account",return_value=self.admin), \
             patch("backend.history.list_datasets",return_value=[]):
            self.assertEqual(self.client.get("/api/v1/datasets",headers=self.headers).status_code,200)


class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload=_validated_dataset(demo_payload())
        result=asdict(solve_campus(**cls.payload))
        cls.saved_run={"status":result["status"],"result":result,
                 "configuration":{"start_date":"2027-01-04","daily_limit":2,"min_gap":60,
                                  "proctors_per_room":1,"time_limit":30},
                 "dataset_id":uuid4()}

    def test_double_major_personal_schedule(self):
        publication.verify_run(self.payload,self.saved_run)
        rows=publication.schedule_rows(self.payload,self.saved_run,"P01")
        self.assertEqual({r["exam"] for r in rows},{"CENG301","CENG315","IE325","IE333"})
        self.assertTrue(all(r["date"]>="2027-01-04" and "," not in r["room"] for r in rows))

    def test_unknown_person_no_exams(self):
        self.assertEqual(publication.schedule_rows(self.payload,self.saved_run,"UNKNOWN"),[])

    def test_no_date_cannot_publish(self):
        with self.assertRaises(ValueError):
            publication.verify_run(self.payload,{**self.saved_run,"configuration":{}})

    def test_failed_run_cannot_publish(self):
        with self.assertRaises(ValueError):
            publication.verify_run(self.payload,{**self.saved_run,"status":"INFEASIBLE"})

    def test_export_file_signatures(self):
        rows=publication.schedule_rows(self.payload,self.saved_run)
        self.assertTrue(exports.xlsx_bytes(rows).startswith(b"PK"))
        self.assertTrue(exports.pdf_bytes(rows).startswith(b"%PDF"))
