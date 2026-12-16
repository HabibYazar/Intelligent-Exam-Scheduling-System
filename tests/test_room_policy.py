import unittest
from dataclasses import asdict
from backend.calendar_policy import effective_data
from backend.publication import verify_run, schedule_rows
from optimizer.campus import solve_campus, validate_campus


def data(n=7):
    windows=[(610,720)]
    return dict(durations={"E":90},windows=windows,
                registrations=[(str(i),str(i)) for i in range(n)],
                enrollments=[(str(i),"E") for i in range(n)],
                capacities={"A":5,"B":10},room_availability={"A":windows,"B":windows},
                proctor_availability={"G1":windows,"G2":windows},
                instructors={"E":"T"},instructor_availability={"T":windows})


class RoomPolicyTests(unittest.TestCase):
    def test_first_room_filled_before_later(self):
        d=data()
        r=solve_campus(**d,room_priority=["A","B"])
        self.assertEqual(r.status,"OPTIMAL")
        self.assertEqual({k:v.seats for k,v in r.rooms["E"].items()},{"A":5,"B":2})
        self.assertEqual(validate_campus(**d,result=r,room_priority=["A","B"]),[])

    def test_reordering_changes_allocation(self):
        r=solve_campus(**data(),room_priority=["B","A"])
        self.assertEqual({k:v.seats for k,v in r.rooms["E"].items()},{"B":7})

    def test_unavailable_high_priority(self):
        d=data()
        d["room_availability"]["A"]=[]
        r=solve_campus(**d,room_priority=["A","B"])
        self.assertEqual({k:v.seats for k,v in r.rooms["E"].items()},{"B":7})

    def test_new_room_and_saved_publication(self):
        original=data()
        config={"start_date":"2027-01-04","room_policy":{"rooms":[{"room_id":"New","capacity":5},{"room_id":"B","capacity":10}],"respect_availability":True}}
        d=effective_data(original,config)
        result=asdict(solve_campus(**d))
        self.assertEqual(result["rooms"]["E"]["New"]["seats"],5)
        self.assertNotIn("A",result["rooms"]["E"])
        run={"status":result["status"],"result":result,"configuration":config}
        verify_run(original,run)
        self.assertEqual(schedule_rows(original,run,"0")[0]["room"],"New")

    def test_invalid_priority(self):
        with self.assertRaises(ValueError):
            solve_campus(**data(),room_priority=["A","A"])

    def test_duplicate_and_invalid_room_entries(self):
        for rooms in ([{"room_id":"A","capacity":1},{"room_id":"A","capacity":2}],
                      [{"room_id":"X","capacity":0}],[]):
            with self.subTest(rooms=rooms),self.assertRaises(ValueError):
                effective_data(data(),{"room_policy":{"rooms":rooms}})

    def test_availability_override(self):
        d=data()
        d["room_availability"]["A"]=[]
        config={"room_policy":{"rooms":[{"room_id":"A","capacity":10}],"respect_availability":False}}
        self.assertEqual(solve_campus(**effective_data(d,config)).status,"OPTIMAL")
