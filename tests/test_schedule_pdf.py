import unittest
import re
from dataclasses import asdict
from backend.demo import demo_payload
from backend.calendar_policy import effective_data
from backend.schedule_pdf import schedule_pdf, exam_color, make_rows, daily_table
from optimizer.campus import solve_campus


class SchedulePdfTests(unittest.TestCase):
    def setUp(self):
        self.payload=demo_payload()
        self.config={"start_date":"2027-01-04",
                     "calendar":{"end_date":"2027-01-08","weekdays":[0,1,2,3,4],
                                 "periods":[[610,720],[730,840],[850,960],[970,1080]]},
                     "room_policy":{"rooms":[{"room_id":"Özel Salon","capacity":100},
                                            {"room_id":"Boş Salon","capacity":40}]}}
        self.data=effective_data(self.payload,self.config)
        self.run={"configuration":self.config,"result":asdict(solve_campus(**self.data))}
        self.run["status"]=self.run["result"]["status"]
        self.assertIn(self.run["status"],("OPTIMAL","FEASIBLE"))

    def test_three_vector_exports_one_page_per_active_day(self):
        for view in ("week","agenda","room"):
            with self.subTest(view=view):
                pdf=schedule_pdf(self.payload,self.run,view,{"CENG301":"pink"})
                self.assertTrue(pdf.startswith(b"%PDF"))
                self.assertEqual(len(re.findall(rb"/Type\s*/Page\b",pdf)),5)
                self.assertIn(b"/FontFile2",pdf)
                self.assertNotIn(b"/Subtype /Image",pdf)

    def test_effective_room_capacity_and_color(self):
        self.assertEqual(exam_color("CENG301",{"CENG301":"pink"}),"pink")
        self.assertEqual(exam_color("IE325",{}),"green")
        self.assertEqual(self.data["room_priority"],["Özel Salon","Boş Salon"])
        rows=make_rows(self.payload,self.run,self.data)
        self.assertTrue(all(r["students"]==sum(a["seats"] for a in r["rooms"].values())
                            for group in rows.values() for r in group))
        table,width=daily_table("room",self.data["windows"][:4],rows,
                               self.data["room_priority"],self.data["capacities"],{})
        self.assertEqual(table._ncols,3)
        self.assertEqual(table._nrows,5)
        self.assertGreater(width,200)
