import unittest
from dataclasses import asdict
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.main import app, _validated_dataset
from backend.publication import verify_run
from optimizer.campus import solve_campus, validate_campus
from optimizer.diagnostics import diagnose


def fixture(two_days=False):
    windows=[(540,660),(780,900)]
    if two_days:
        windows.append((1980,2100))
    return dict(durations={"OS":120,"QE":90},windows=windows,
                registrations=[("SE1","P1"),("IE1","P1")],
                enrollments=[("SE1","OS"),("IE1","QE")],
                capacities={"R1":10},room_availability={"R1":windows},
                instructors={"OS":"T1","QE":"T2"},
                instructor_availability={"T1":windows,"T2":windows},
                proctor_availability={"G1":windows},min_gap=60)


class DailyCountTests(unittest.TestCase):
    def test_two_registrations_one_person_one_exam_limit(self):
        result=solve_campus(**fixture(),daily_limit=1)
        self.assertEqual(result.status,"INFEASIBLE")
        self.assertEqual(result.starts,{})

    def test_two_days_enforces_one_exam_each_day(self):
        data=fixture(True)
        result=solve_campus(**data,daily_limit=1)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertNotEqual(result.starts["OS"]//1440,result.starts["QE"]//1440)
        self.assertEqual(validate_campus(**data,result=result,daily_limit=1),[])

    def test_two_exams_allowed_regardless_of_total_minutes(self):
        data=fixture()
        result=solve_campus(**data,daily_limit=2)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertEqual(validate_campus(**data,result=result,daily_limit=2),[])

    def test_duplicate_exam_across_registrations_counted_once(self):
        data=fixture()
        data["enrollments"].append(("IE1","OS"))
        self.assertIn(solve_campus(**data,daily_limit=2).status,("OPTIMAL","FEASIBLE"))

    def test_publication_rechecks_count(self):
        data=fixture()
        result=asdict(solve_campus(**data,daily_limit=2))
        run={"status":result["status"],"result":result,
             "configuration":{"start_date":"2027-01-04","daily_limit":1}}
        with self.assertRaisesRegex(ValueError,"Daily student limit"):
            verify_run(data,run)

    def test_count_diagnostics(self):
        report=diagnose(**fixture(),daily_limit=1)
        self.assertTrue(report["proven_infeasible"])
        self.assertIn("DAILY_LIMIT",{i["code"] for i in report["issues"]})

    def test_api_persists_count(self):
        identifier,run_id=uuid4(),uuid4()
        admin={"username":"a","role":"admin","person_id":None}
        with patch("backend.auth.get_account",return_value=admin),patch("backend.history.get_dataset",return_value=_validated_dataset(fixture())),patch("backend.history.cached_run",return_value=None),patch("backend.history.save_run",return_value=run_id) as save:
            response=TestClient(app).post(f"/api/v1/datasets/{identifier}/solve",
                 headers={"Authorization":"Bearer test-token"},json={"daily_limit":1,"daily_minutes_limit":None})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["status"],"INFEASIBLE")
        self.assertEqual(save.call_args.args[1]["daily_limit"],1)
