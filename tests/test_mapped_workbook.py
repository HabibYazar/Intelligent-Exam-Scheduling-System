import unittest
from io import BytesIO
from openpyxl import Workbook
from backend.mapped_workbook import inspect_workbook,mapped_payload,MappingOptions
from backend.workbook import template_bytes
from backend.main import _validated_dataset
from backend.calendar_policy import effective_data
from optimizer.campus import solve_campus


def excel(rows=None):
    wb=Workbook()
    ws=wb.active
    ws.title="Okul"
    ws.append(["Öğrenci No","Kişi ID","Ders Kodu","Hoca Kodu","Ders Adı","Bölüm"])
    for row in rows or [("001","P1","OS","T1","Operating Systems","SE"),("002","P1","QE","T2","Quality","IE")]:
        ws.append(row)
    out=BytesIO()
    wb.save(out)
    return out.getvalue()


def opts(**kw):
    return MappingOptions(**{"sheet":"Okul","mapping":{"student_number":0,"person_id":1,"exam_id":2,"instructor_id":3,"course_name":4,"program":5},"default_duration":90,"proctor_ids":["G1"],"confirm_identity":True,**kw})


class MappedWorkbookTests(unittest.TestCase):
    def test_aliases_and_legacy(self):
        result=inspect_workbook(excel())
        self.assertEqual(result["sheets"][0]["suggestions"],opts().mapping)
        self.assertTrue(inspect_workbook(template_bytes())["legacy"])

    def test_double_major(self):
        data,meta=mapped_payload(excel(),opts())
        self.assertEqual(dict(data["registrations"]),{"001":"P1","002":"P1"})
        self.assertEqual(data["capacities"],{})
        self.assertEqual(meta["course_names"]["OS"],"Operating Systems")
        _validated_dataset(data)

    def test_confirm_required(self):
        with self.assertRaises(ValueError):
            mapped_payload(excel(),opts(confirm_identity=False))

    def test_ambiguous_identity(self):
        with self.assertRaises(ValueError):
            mapped_payload(excel([("001","P1","OS","T1","OS","SE"),("001","P2","QE","T2","QE","IE")]),opts())

    def test_numeric_identity_and_formula_rejected(self):
        for value in (1,"=1+1"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                mapped_payload(excel([(value,"P1","OS","T1","OS","SE")]),opts())

    def test_requires_room_and_calendar_and_solves(self):
        data,meta=mapped_payload(excel(),opts())
        data={**_validated_dataset(data),**meta}
        with self.assertRaises(ValueError):
            effective_data(data,{})
        config={"start_date":"2027-01-04","calendar":{"end_date":"2027-01-04","weekdays":[0],"day_start":610,"day_end":960,"periods":[[610,720],[730,840],[850,960]]},"room_policy":{"rooms":[{"room_id":"R","capacity":20}]},"daily_limit":2}
        result=solve_campus(**effective_data(data,config))
        self.assertIn(result.status,("OPTIMAL","FEASIBLE"))
        self.assertNotEqual(result.starts["OS"],result.starts["QE"])

    def test_ambiguous_alias_not_suggested(self):
        from backend.mapped_workbook import suggestions
        self.assertNotIn("person_id",suggestions([{"index":0,"label":"Kişi ID"},{"index":1,"label":"Person ID"}]))

    def test_inspection_and_import_endpoint(self):
        from fastapi.testclient import TestClient
        from backend.main import app, XLSX
        from backend.auth import require_access
        from unittest.mock import patch
        from uuid import uuid4
        import json
        app.dependency_overrides[require_access]=lambda: {"username":"test","role":"admin","person_id":None}
        self.addCleanup(app.dependency_overrides.pop,require_access,None)
        client=TestClient(app)
        raw=excel()
        preview=client.post("/api/v1/datasets/inspect",content=raw,headers={"Content-Type":XLSX})
        self.assertEqual(preview.status_code,200)
        self.assertFalse(preview.json()["legacy"])
        meta=json.dumps(opts().model_dump()).encode()
        with patch("backend.history.save_dataset",return_value=uuid4()) as save:
            response=client.post("/api/v1/datasets/mapped-import",content=len(meta).to_bytes(4,"big")+meta+raw,headers={"Content-Type":"application/octet-stream"})
        self.assertEqual(response.status_code,201,response.text)
        self.assertEqual(response.json()["people"],1)
        self.assertEqual(response.json()["multi_registration_people"],1)
        self.assertTrue(response.json()["mapped_import"])
        self.assertEqual(save.call_args.args[0]["course_names"]["OS"],"Operating Systems")
