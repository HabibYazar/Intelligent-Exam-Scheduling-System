import unittest
from dataclasses import asdict
from backend.calendar_policy import effective_data
from backend.publication import verify_run
from optimizer.campus import solve_campus
from optimizer.diagnostics import diagnose
from test_room_policy import data


class ProctorPolicyTests(unittest.TestCase):
    def test_one_proctor_limits_multiple_rooms(self):
        original=data(12)
        config={"proctor_policy":{"ids":["G1"]}}
        effective=effective_data(original,config)
        self.assertEqual(solve_campus(**effective).status,"INFEASIBLE")
        issue=diagnose(**effective)["issues"][0]
        self.assertEqual(issue["upper_bound"],10)
        self.assertEqual(issue["available_room_seats"],15)
        self.assertEqual(issue["eligible_proctors"],1)
        self.assertEqual(issue["available_rooms"],2)

    def test_two_proctors_enable_same_exam_in_two_rooms(self):
        original=data(12)
        config={"start_date":"2027-01-04","proctor_policy":{"ids":["G1","NEW"]}}
        effective=effective_data(original,config)
        result=asdict(solve_campus(**effective))
        self.assertEqual(result["status"],"OPTIMAL")
        self.assertEqual(len(result["rooms"]["E"]),2)
        self.assertEqual(sum(x["seats"] for x in result["rooms"]["E"].values()),12)
        verify_run(original,{"status":result["status"],"result":result,"configuration":config})

    def test_invalid_proctor_list(self):
        for ids in ([],["G1","G1"],[" "]):
            with self.subTest(ids=ids),self.assertRaises(ValueError):
                effective_data(data(),{"proctor_policy":{"ids":ids}})

    def test_instructor_cannot_also_proctor_own_exam(self):
        d=effective_data(data(12),{"proctor_policy":{"ids":["T","G1"]}})
        self.assertEqual(diagnose(**d)["issues"][0]["eligible_proctors"],1)
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")

    def test_preserve_availability_by_default(self):
        original=data(12)
        original["proctor_availability"]["G2"]=[]
        d=effective_data(original,{"proctor_policy":{"ids":["G1","G2"]}})
        self.assertEqual(solve_campus(**d).status,"INFEASIBLE")
        d=effective_data(original,{"proctor_policy":{"ids":["G1","G2"],"respect_availability":False}})
        self.assertEqual(solve_campus(**d).status,"OPTIMAL")
