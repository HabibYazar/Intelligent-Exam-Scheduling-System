import unittest
from io import BytesIO
from openpyxl import load_workbook
from backend.workbook import template_bytes, parse_workbook
from backend.main import _validated_dataset


def workbook_bytes(change=None):
    wb = load_workbook(BytesIO(template_bytes()))
    rows = {
        "Registrations": [("001", "P1"), ("002", "P1"), ("003", "P2")],
        "Enrollments": [("001", "OS"), ("002", "QE"), ("003", "OS")],
        "Exams": [("OS", 60, "T1"), ("QE", 60, "T2")],
        "Rooms": [("R1", 2)],
        "ExamWindows": [(540, 600), (660, 720)],
        "RoomAvailability": [("R1", 540, 720)],
        "StaffAvailability": [("T1", "instructor", 540, 720),
                              ("T2", "instructor", 540, 720),
                              ("G1", "proctor", 540, 720)],
    }
    for name, values in rows.items():
        for row in values:
            wb[name].append(row)
    if change:
        change(wb)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


class WorkbookTests(unittest.TestCase):
    def test_preserves_text_id_and_double_major(self):
        data = _validated_dataset(parse_workbook(workbook_bytes()))
        self.assertEqual(dict(data["registrations"])["001"], "P1")
        self.assertEqual(dict(data["registrations"])["002"], "P1")

    def test_missing_identity(self):
        raw = workbook_bytes(lambda wb: wb["Registrations"].delete_rows(3))
        with self.assertRaises(ValueError):
            _validated_dataset(parse_workbook(raw))

    def test_numeric_id_rejected(self):
        raw = workbook_bytes(lambda wb: setattr(wb["Registrations"]["A2"], "value", 1))
        with self.assertRaises(ValueError):
            parse_workbook(raw)

    def test_duplicate_registration(self):
        raw = workbook_bytes(lambda wb: wb["Registrations"].append(("001", "OTHER")))
        with self.assertRaises(ValueError):
            parse_workbook(raw)

    def test_formula_rejected(self):
        raw = workbook_bytes(lambda wb: setattr(wb["Rooms"]["B2"], "value", "=1+1"))
        with self.assertRaises(ValueError):
            parse_workbook(raw)

    def test_missing_sheet(self):
        raw = workbook_bytes(lambda wb: wb.remove(wb["Exams"]))
        with self.assertRaises(ValueError):
            parse_workbook(raw)

    def test_bad_zip(self):
        with self.assertRaises(ValueError):
            parse_workbook(b"not a workbook")

    def test_unknown_exam(self):
        raw = workbook_bytes(lambda wb: wb["Enrollments"].append(("001", "BAD")))
        with self.assertRaises(ValueError):
            _validated_dataset(parse_workbook(raw))
