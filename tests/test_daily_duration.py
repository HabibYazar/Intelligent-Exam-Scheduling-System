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
                proctor_availability={"G1":windows},daily_limit=2,min_gap=60)


class DailyDurationTests(unittest.TestCase):
    def test_cross_registration_total_exceeds_limit(self):
        result=solve_campus(**fixture(),daily_minutes_limit=180)
        self.assertEqual(result.status,"INFEASIBLE")
        self.assertEqual(result.starts,{})

    def test_separate_days(self):
        data=fixture(True)
        result=solve_campus(**data,daily_minutes_limit=180)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertNotEqual(result.starts["OS"]//1440,result.starts["QE"]//1440)
        self.assertEqual(validate_campus(**data,result=result,daily_minutes_limit=180),[])

    def test_exact_boundary_and_rest_excluded(self):
        data=fixture()
        result=solve_campus(**data,daily_minutes_limit=210)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertEqual(validate_campus(**data,result=result,daily_minutes_limit=210),[])

    def test_unlimited_and_independent_validator(self):
        data=fixture()
        result=solve_campus(**data)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertIn("Daily student exam duration limit exceeded",
                      validate_campus(**data,result=result,daily_minutes_limit=180))

    def test_same_exam_duplicate_registration_counted_once(self):
        data=fixture()
        data["enrollments"].append(("IE1","OS"))
        self.assertIn(solve_campus(**data,daily_minutes_limit=210).status,("OPTIMAL","FEASIBLE"))

    def test_duration_only_independent_of_count(self):
        data=fixture()
        data["daily_limit"]=None
        self.assertEqual(solve_campus(**data,daily_minutes_limit=180).status,"INFEASIBLE")

    def test_invalid_limit(self):
        for value in (0,-1,1441,True,2.5):
            with self.subTest(value=value),self.assertRaises(ValueError):
                solve_campus(**fixture(),daily_minutes_limit=value)

    def test_diagnostics(self):
        report=diagnose(**fixture(),daily_minutes_limit=100)
        self.assertTrue(report["proven_infeasible"])
        self.assertTrue({"EXAM_EXCEEDS_DAILY_DURATION","DAILY_DURATION_LIMIT"} <=
                        {i["code"] for i in report["issues"]})

    def test_publication_revalidates_saved_duration(self):
        data=fixture()
        result=asdict(solve_campus(**data))
        run={"status":result["status"],"result":result,
             "configuration":{"start_date":"2027-01-04","daily_minutes_limit":180}}
        with self.assertRaisesRegex(ValueError,"Daily student exam duration"):
            verify_run(data,run)

    def test_api_persists_limit_and_enforces_it(self):
        identifier,run_id=uuid4(),uuid4()
        admin={"username":"a","role":"admin","person_id":None}
        with patch("backend.auth.get_account",return_value=admin),patch("backend.history.get_dataset",return_value=_validated_dataset(fixture())),patch("backend.history.cached_run",return_value=None),patch("backend.history.save_run",return_value=run_id) as save:
            response=TestClient(app).post(f"/api/v1/datasets/{identifier}/solve",
                 headers={"Authorization":"Bearer test-token"},json={"daily_minutes_limit":180})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["status"],"INFEASIBLE")
        self.assertEqual(save.call_args.args[1]["daily_minutes_limit"],180)
