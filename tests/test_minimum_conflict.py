import unittest
from dataclasses import asdict
from unittest.mock import Mock, patch
from uuid import uuid4
from fastapi.testclient import TestClient
from backend.auth import require_access
from backend.main import app,_validated_dataset
from backend.fallback import solve_with_fallback
from backend.publication import verify_run
from optimizer.campus import solve_campus, validate_campus, CampusResult


def fixture():
    windows=[(610,720),(730,840)]
    # Three exams form a triangle: two slots force at least one conflicting
    # pair. AB shares 1 person (two school numbers); AC and BC share 2.
    regs=[("a","P1"),("b","P1"),("c","P2"),("d","P3"),("e","P4"),("f","P5")]
    enroll=[("a","A"),("b","B"),("c","A"),("c","C"),("d","A"),("d","C"),
            ("e","B"),("e","C"),("f","B"),("f","C")]
    return dict(durations={e:90 for e in "ABC"},windows=windows,
        registrations=regs,enrollments=enroll,capacities={"R1":10,"R2":10},
        room_availability={r:windows for r in ("R1","R2")},
        instructors={e:"T"+e for e in "ABC"},
        instructor_availability={"T"+e:windows for e in "ABC"},
        proctor_availability={g:windows for g in ("G1","G2")},
        min_gap=0,daily_limit=2,time_limit=10)


class MinimumConflictTests(unittest.TestCase):
    def test_proven_minimum_and_publication_block(self):
        d=fixture()
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")
        raw=solve_with_fallback(d,True,solve_campus)
        self.assertEqual(raw["status"],"DRAFT")
        self.assertTrue(raw["minimum_proven"])
        self.assertEqual(raw["conflicting_students"],1)
        self.assertEqual(raw["student_pair_conflicts"],1)
        self.assertEqual(raw["starts"]["A"],raw["starts"]["B"])
        self.assertNotEqual(raw["starts"]["A"],raw["starts"]["C"])
        with self.assertRaises(ValueError):
            verify_run(d,{"status":"DRAFT","result":raw,"configuration":{"start_date":"2027-01-04"}})

    def test_resources_not_relaxed(self):
        d=fixture()
        d["proctor_availability"].pop("G2")
        raw=solve_with_fallback(d,True,solve_campus)
        self.assertEqual(raw["status"],"INFEASIBLE")
        self.assertEqual(raw["fallback_status"],"INFEASIBLE")

    def test_unknown_reserves_time_for_fallback(self):
        solve=Mock(return_value=CampusResult("UNKNOWN"))
        raw=solve_with_fallback(fixture(),True,solve)
        self.assertEqual(raw["status"],"UNKNOWN")
        self.assertEqual(raw["fallback_status"],"UNKNOWN")
        self.assertEqual(solve.call_count,2)
        self.assertEqual(solve.call_args_list[0].kwargs["time_limit"],4)
        self.assertTrue(solve.call_args_list[1].kwargs["allow_student_overlap"])

    def test_unknown_then_feasible_draft_is_not_proof(self):
        d=fixture()
        alternate=solve_campus(**d,allow_student_overlap=True)
        alternate=CampusResult("FEASIBLE",alternate.starts,alternate.rooms)
        solve=Mock(side_effect=[CampusResult("UNKNOWN"),alternate])
        raw=solve_with_fallback(d,True,solve)
        self.assertEqual(raw["status"],"DRAFT")
        self.assertFalse(raw["minimum_proven"])
        self.assertEqual(raw["strict_status"],"UNKNOWN")

    def test_unknown_then_zero_conflict_is_valid(self):
        d=fixture()
        d["windows"].append((850,960))
        for key in ("room_availability","instructor_availability","proctor_availability"):
            d[key]={k:d["windows"] for k in d[key]}
        alternate=solve_campus(**d)
        raw=solve_with_fallback(d,True,Mock(side_effect=[CampusResult("UNKNOWN"),alternate]))
        self.assertEqual(raw["status"],"FEASIBLE")
        self.assertNotIn("minimum_conflict",raw)

    def test_constructive_hint_without_proctors(self):
        from optimizer.initial_plan import initial_plan
        from optimizer.campus import _context, RoomAllocation
        d=fixture()
        d["proctors_per_room"]=0
        d["windows"].append((850,960))
        for key in ("room_availability","instructor_availability"):
            d[key]={k:d["windows"] for k in d[key]}
        allowed,pairs,groups,attendees=_context(**{k:v for k,v in d.items() if k!="time_limit"})
        warm=initial_plan(d["durations"],allowed,pairs,attendees,d["capacities"],
            d["room_availability"],d["instructors"],d["instructor_availability"],2,0,None,set(),None,False,1)
        self.assertIsNotNone(warm)
        starts,rooms=warm
        candidate=CampusResult("FEASIBLE",starts,{e:{r:RoomAllocation(n,[]) for r,n in rs.items()} for e,rs in rooms.items()})
        self.assertEqual(validate_campus(**{k:v for k,v in d.items() if k!="time_limit"},result=candidate),[])

    def test_strict_success_not_replaced(self):
        d=fixture()
        d["windows"].append((850,960))
        for key in ("room_availability","instructor_availability","proctor_availability"):
            d[key]={k:d["windows"] for k in d[key]}
        raw=solve_with_fallback(d,True,solve_campus)
        self.assertIn(raw["status"],("OPTIMAL","FEASIBLE"))
        self.assertNotIn("minimum_conflict",raw)

    def test_api_persists_draft_and_refuses_publish(self):
        dataset,run=uuid4(),uuid4()
        app.dependency_overrides[require_access]=lambda:{"username":"a","role":"admin"}
        self.addCleanup(app.dependency_overrides.pop,require_access,None)
        client=TestClient(app)
        d=_validated_dataset(fixture())
        with patch("backend.history.get_dataset",return_value=d),patch("backend.history.cached_run",return_value=None),patch("backend.history.save_run",return_value=run) as save:
            response=client.post(f"/api/v1/datasets/{dataset}/solve",json={"minimum_conflict_fallback":True,"min_gap":0,"time_limit":10})
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["conflicting_students"],1)
            self.assertTrue(save.call_args.args[1]["minimum_conflict_fallback"])
            self.assertEqual(save.call_args.args[2]["status"],"DRAFT")
            row={"dataset_id":dataset,"configuration":save.call_args.args[1],"status":"DRAFT","result":save.call_args.args[2]}
            with patch("backend.history.get_run",return_value=row):
                self.assertEqual(client.post(f"/api/v1/runs/{run}/publish").status_code,409)
