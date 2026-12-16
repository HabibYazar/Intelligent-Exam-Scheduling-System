import unittest
from dataclasses import asdict
from backend.main import RunConfiguration, CampusRequest
from backend.calendar_policy import effective_data
from backend.publication import verify_run
from backend.draft import check_draft
from optimizer.campus import solve_campus, validate_campus
from optimizer.diagnostics import diagnose
from test_room_policy import data
from test_mapped_workbook import excel,opts
from backend.mapped_workbook import mapped_payload

class UnassignedProctorTests(unittest.TestCase):
    def test_no_staff_needed_for_multiple_rooms(self):
        d=data(12)
        d["proctor_availability"]={}
        config={"start_date":"2027-01-04","proctors_per_room":0}
        d2=effective_data(d,config)
        result=solve_campus(**d2)
        self.assertEqual(result.status,"OPTIMAL")
        self.assertEqual(len(result.rooms["E"]),2)
        self.assertEqual(sum(a.seats for a in result.rooms["E"].values()),12)
        self.assertTrue(all(a.proctors==[] for a in result.rooms["E"].values()))
        self.assertEqual(validate_campus(**d2,result=result),[])
        raw=asdict(result)
        verify_run(d,{"configuration":config,"status":raw["status"],"result":raw})
        self.assertTrue(check_draft(d2,raw,raw["starts"])["valid"])
        self.assertFalse(diagnose(**d2)["proven_infeasible"])

    def test_capacity_still_hard(self):
        d=data(16)
        d["proctor_availability"]={}
        d["proctors_per_room"]=0
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")
        issue=diagnose(**d)["issues"][0]
        self.assertEqual(issue["upper_bound"],15)
        self.assertEqual(issue["proctors_per_room"],0)

    def test_teacher_still_hard(self):
        d=data(12)
        d["proctors_per_room"]=0
        d["instructor_availability"]["T"]=[]
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")

    def test_legacy_staff_policy_still_supported(self):
        d=data(12)
        d["proctor_availability"]={}
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")

    def test_import_without_proctors(self):
        d,_=mapped_payload(excel(),opts(proctor_ids=[]))
        self.assertEqual(d["proctor_availability"],{})
        self.assertEqual(RunConfiguration(proctors_per_room=0).proctors_per_room,0)
        self.assertEqual(CampusRequest.model_validate({**d,"proctors_per_room":0}).proctors_per_room,0)
