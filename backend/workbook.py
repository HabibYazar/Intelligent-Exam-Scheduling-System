"""Strict XLSX import/export template; no formula evaluation or identity guessing."""
from collections import defaultdict
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError
from defusedxml.common import DefusedXmlException
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException

SHEETS = {
    "Registrations": ("student_number", "person_id"),
    "Enrollments": ("student_number", "exam_id"),
    "Exams": ("exam_id", "duration_minutes", "instructor_id"),
    "Rooms": ("room_id", "capacity"),
    "ExamWindows": ("start_minute", "end_minute"),
    "RoomAvailability": ("room_id", "start_minute", "end_minute"),
    "StaffAvailability": ("staff_id", "role", "start_minute", "end_minute"),
}
MAX_BYTES = 5 * 1024 * 1024
MAX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_ROWS = 100000


def template_bytes():
    wb = Workbook()
    wb.remove(wb.active)
    for name, headers in SHEETS.items():
        ws = wb.create_sheet(name)
        ws.append(headers)
        ws.freeze_panes = "A2"
        for column in ws.columns:
            ws.column_dimensions[column[0].column_letter].width = 23
    # IDs must be entered as text to preserve leading zeros.
    for name, columns in {"Registrations": "AB", "Enrollments": "AB", "Exams": "AC",
                          "Rooms": "A", "RoomAvailability": "A", "StaffAvailability": "AB"}.items():
        for col in columns:
            wb[name].column_dimensions[col].number_format = "@"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_workbook(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Workbook must be between 1 byte and 5 MiB")
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist()) > MAX_UNCOMPRESSED:
                raise ValueError("Expanded workbook exceeds size limit")
            if len(archive.infolist()) > 2000:
                raise ValueError("Too many workbook entries")
        wb = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except (BadZipFile, InvalidFileException, KeyError, OSError, TypeError, ParseError, DefusedXmlException) as exc:
        raise ValueError("Invalid XLSX workbook") from exc
    try:
        if set(wb.sheetnames) != set(SHEETS):
            raise ValueError("Workbook must contain exactly the seven template sheets")
        rows = {}
        count = 0
        for name, headers in SHEETS.items():
            ws = wb[name]
            ws.reset_dimensions()
            iterator = ws.iter_rows()
            first = next(iterator, ())
            if tuple(cell.value for cell in first) != headers:
                raise ValueError(f"{name}: incorrect headers")
            rows[name] = []
            for index, cells in enumerate(iterator, 2):
                count += 1
                if count > MAX_ROWS:
                    raise ValueError("Workbook row limit exceeded")
                values = tuple(cell.value for cell in cells)
                if all(v is None for v in values):
                    continue
                if len(values) != len(headers) or any(v is None for v in values):
                    raise ValueError(f"{name}:{index}: incomplete row")
                if any(cell.data_type in ("f", "e") for cell in cells):
                    raise ValueError(f"{name}:{index}: formulas/errors are not allowed")
                rows[name].append(values)
        def identifier(value):
            if not isinstance(value, str) or not value or value != value.strip():
                raise ValueError("IDs must be nonempty text without surrounding whitespace")
            return value
        def integer(value):
            if type(value) is not int:
                raise ValueError("Minutes, capacity and duration must be integers")
            return value
        def unique(mapping, key, value, label):
            if key in mapping:
                raise ValueError(f"Duplicate {label}: {key}")
            mapping[key] = value
        registrations = {}
        for number, person in rows["Registrations"]:
            unique(registrations, identifier(number), identifier(person), "registration")
        enrollments = [(identifier(n), identifier(e)) for n, e in rows["Enrollments"]]
        if len(set(enrollments)) != len(enrollments):
            raise ValueError("Duplicate enrollment")
        durations, instructors, capacities = {}, {}, {}
        for e, d, i in rows["Exams"]:
            e = identifier(e)
            unique(durations, e, integer(d), "exam")
            instructors[e] = identifier(i)
        for r, c in rows["Rooms"]:
            unique(capacities, identifier(r), integer(c), "room")
        windows = [(integer(a), integer(b)) for a, b in rows["ExamWindows"]]
        room_availability = defaultdict(list)
        for r, a, b in rows["RoomAvailability"]:
            room_availability[identifier(r)].append((integer(a), integer(b)))
        staff = {"instructor": defaultdict(list), "proctor": defaultdict(list)}
        for p, role, a, b in rows["StaffAvailability"]:
            if role not in staff:
                raise ValueError("Staff role must be instructor or proctor")
            staff[role][identifier(p)].append((integer(a), integer(b)))
        return dict(durations=durations, windows=windows,
                    registrations=list(registrations.items()), enrollments=enrollments,
                    capacities=capacities, room_availability=dict(room_availability),
                    proctor_availability=dict(staff["proctor"]), instructors=instructors,
                    instructor_availability=dict(staff["instructor"]))
    except (ParseError, DefusedXmlException, TypeError, KeyError, IndexError) as exc:
        raise ValueError("Invalid worksheet content") from exc
    finally:
        wb.close()
