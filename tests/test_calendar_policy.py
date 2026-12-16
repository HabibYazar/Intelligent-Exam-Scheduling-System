import unittest
from dataclasses import asdict
from backend.calendar_policy import calendar_windows, effective_data
from backend.demo import demo_payload
from backend.publication import verify_run
from optimizer.campus import solve_campus, validate_campus
from test_daily_count import fixture


def policy():
    return dict(end_date="2026-06-15", weekdays=[0,1,2,3,4], excluded_dates=["2026-06-10"],
                day_start=610, day_end=1080, periods=[(610,720),(730,840),(850,960),(970,1080)])


class CalendarPolicyTests(unittest.TestCase):
    def test_dates_periods_and_weekend(self):
        windows=calendar_windows("2026-06-08",policy())
        self.assertEqual(len(windows),20)
        self.assertEqual(windows[:4],[(610,720),(730,840),(850,960),(970,1080)])
        self.assertEqual({a//1440 for a,b in windows},{0,1,3,4,7})

    def test_bad_periods(self):
        for periods in ([(610,850),(730,840)],[(600,720)],[(720,610)],[]):
            with self.subTest(periods=periods),self.assertRaises(ValueError):
                calendar_windows("2026-06-08",{**policy(),"periods":periods})

    def test_no_days(self):
        with self.assertRaises(ValueError):
            calendar_windows("2026-06-08",{**policy(),"end_date":"2026-06-08","weekdays":[6]})

    def test_date_range_rejected(self):
        with self.assertRaises(ValueError):
            calendar_windows("2026-06-08",{**policy(),"end_date":"2026-12-31"})

    def test_consecutive_blocked_across_registrations(self):
        data=fixture()
        data["min_gap"]=0
        self.assertEqual(solve_campus(**data,prevent_adjacent=True).status,"INFEASIBLE")
        result=solve_campus(**data)
        self.assertTrue(any("Consecutive" in e for e in validate_campus(**data,result=result,prevent_adjacent=True)))

    def test_nonconsecutive_allowed(self):
        data=fixture()
        data["min_gap"]=0
        data["windows"]=[(540,660),(780,900),(1000,1120)]
        data["room_availability"]={"R1":data["windows"]}
        data["instructor_availability"]={t:data["windows"] for t in ("T1","T2")}
        data["proctor_availability"]={"G1":data["windows"]}
        result=solve_campus(**data,prevent_adjacent=True)
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertEqual(set(result.starts.values()),{540,1000})

    def test_saved_policy_and_publication(self):
        payload=demo_payload()
        config={"start_date":"2026-06-08","calendar":policy(),"prevent_adjacent":True,"daily_limit":2}
        data=effective_data(payload,config)
        result=asdict(solve_campus(**data))
        self.assertIn(result["status"],("OPTIMAL","FEASIBLE"))
        self.assertTrue(set(result["starts"].values())<={a for a,b in data["windows"]})
        run={"status":result["status"],"result":result,"configuration":config}
        verify_run(payload,run)
        with self.assertRaises(ValueError):
            verify_run(payload,{**run,"configuration":{**config,"calendar":{**policy(),"periods":[(620,720)]}}})
