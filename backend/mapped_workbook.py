"""Explicitly confirmed flat enrollment spreadsheet mapping. No identity inference."""
import unicodedata
import re
from io import BytesIO
from zipfile import ZipFile
from openpyxl import load_workbook
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from backend.workbook import SHEETS, MAX_BYTES, MAX_ROWS, MAX_UNCOMPRESSED

MAX_COLS = 256
REQUIRED = ("student_number", "person_id", "exam_id", "instructor_id")
OPTIONAL = ("duration_minutes", "course_name", "program")
ALIASES = {
    "student_number": ("student_number", "student no", "student id", "öğrenci no", "öğrenci numarası", "okul numarası", "okul no"),
    "person_id": ("person_id", "person id", "kişi id", "kişi kimliği", "benzersiz kişi kimliği", "ortak kişi kodu", "canonical person id"),
    "exam_id": ("exam_id", "course code", "exam code", "ders kodu", "sınav kodu"),
    "instructor_id": ("instructor_id", "instructor id", "teacher id", "personel no", "öğretim elemanı id", "hoca kodu", "akademisyen kodu", "sicil no"),
    "duration_minutes": ("duration_minutes", "duration", "sınav süresi", "süre dakika"),
    "course_name": ("course name", "ders adı", "ders ismi"),
    "program": ("program", "department", "bölüm", "program adı"),
}


def normalize(value):
    s = unicodedata.normalize("NFKD", str(value).casefold().replace("ı", "i"))
    return re.sub(r"[^a-z0-9]", "", s)


def open_safe(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Excel dosyası 1 bayt–5 MiB olmalıdır.")
    try:
        with ZipFile(BytesIO(raw)) as z:
            if len(z.infolist()) > 2000 or sum(i.file_size for i in z.infolist()) > MAX_UNCOMPRESSED:
                raise ValueError("Excel dosyası açılmış boyut sınırını aşıyor.")
        return load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Geçersiz XLSX dosyası.") from exc


def headings(ws):
    ws.reset_dimensions()
    cells = next(ws.iter_rows(min_row=1, max_row=1, max_col=MAX_COLS+1), ())
    if len(cells) > MAX_COLS and cells[MAX_COLS].value is not None:
        raise ValueError("En fazla 256 sütun desteklenir.")
    result = []
    for i, c in enumerate(cells[:MAX_COLS]):
        if c.value is not None:
            if c.data_type in ("f","e") or not isinstance(c.value,str):
                raise ValueError("İlk satırdaki başlıklar metin olmalıdır.")
            result.append({"index":i,"label":c.value[:200]})
    return result


def suggestions(headers):
    result = {}
    for field, aliases in ALIASES.items():
        keys = {normalize(a) for a in aliases}
        matches = [c["index"] for c in headers if normalize(c["label"]) in keys]
        if len(matches) == 1:
            result[field] = matches[0]
    return result


def inspect_workbook(raw):
    wb = open_safe(raw)
    try:
        if len(wb.sheetnames) > 40:
            raise ValueError("En fazla 40 Excel sayfası desteklenir.")
        if set(wb.sheetnames) == set(SHEETS):
            return {"legacy":True,"sheets":[]}
        sheets = []
        for ws in wb.worksheets:
            headers = headings(ws)
            if headers:
                sheets.append({"name":ws.title,"headers":headers,"suggestions":suggestions(headers)})
        if not sheets:
            raise ValueError("İlk satırda sütun başlığı bulunamadı.")
        return {"legacy":False,"sheets":sheets}
    finally:
        wb.close()


class MappingOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sheet: str = Field(min_length=1, max_length=31)
    mapping: dict[str, Annotated[int, Field(strict=True, ge=0, lt=MAX_COLS)]]
    default_duration: Annotated[int, Field(strict=True, ge=1, le=1440)] = 90
    proctor_ids: list[str] = Field(default_factory=list, max_length=500)
    confirm_identity: bool


def mapped_payload(raw, opts):
    if not opts.confirm_identity:
        raise ValueError("Kişi kimliği eşleştirmesi onaylanmalıdır.")
    mapping = opts.mapping
    if not set(REQUIRED) <= set(mapping) or not set(mapping) <= set(REQUIRED + OPTIONAL):
        raise ValueError("Dört zorunlu alanı eşleştirin.")
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Aynı sütun birden fazla alana eşleştirilemez.")
    def ident(value, row, field):
        if not isinstance(value,str) or not value.strip() or value.strip()!=value or len(value)>200:
            raise ValueError(f"Satır {row}: {field} boş, sayısal veya geçersiz; kimlikler Excel'de metin olmalı.")
        return value
    proctors = [ident(p,0,"gözetmen kodu") for p in opts.proctor_ids]
    if len(set(proctors)) != len(proctors):
        raise ValueError("Gözetmen kodları tekrarlanamaz.")
    wb = open_safe(raw)
    regs, durations, instructors, names, programs, enrollments = {}, {}, {}, {}, set(), set()
    try:
        if opts.sheet not in wb.sheetnames:
            raise ValueError("Seçilen sayfa bulunamadı.")
        ws = wb[opts.sheet]
        available = {c["index"] for c in headings(ws)}
        if not set(mapping.values()) <= available:
            raise ValueError("Seçilen sütun bulunamadı.")
        ws.reset_dimensions()
        for n, row in enumerate(ws.iter_rows(min_row=2,max_col=max(mapping.values())+1),2):
            if n-1 > MAX_ROWS:
                raise ValueError("Satır sınırı aşıldı.")
            cells = {k:row[i] for k,i in mapping.items()}
            if all(c.value is None for c in cells.values()):
                continue
            if any(c.data_type in ("f","e") for c in cells.values()):
                raise ValueError(f"Satır {n}: eşleştirilen hücrelerde formül/hata olamaz.")
            student, person, exam, teacher = (ident(cells[k].value,n,k) for k in REQUIRED)
            duration = cells["duration_minutes"].value if "duration_minutes" in cells else opts.default_duration
            if type(duration) is not int or not 1 <= duration <= 1440:
                raise ValueError(f"Satır {n}: sınav süresi pozitif tam sayı olmalı.")
            if student in regs and regs[student]!=person:
                raise ValueError(f"Satır {n}: okul numarası farklı kişi kimliklerine bağlanmış.")
            if exam in instructors and (instructors[exam]!=teacher or durations[exam]!=duration):
                raise ValueError(f"Satır {n}: aynı ders kodu için farklı hoca/süre; ayrı sınav kimliği kullanın.")
            regs[student]=person
            instructors[exam]=teacher
            durations[exam]=duration
            enrollments.add((student,exam))
            if "course_name" in cells and cells["course_name"].value is not None:
                name=ident(cells["course_name"].value,n,"ders adı")
                if exam in names and names[exam]!=name:
                    raise ValueError(f"Satır {n}: aynı ders kodunun adı farklı.")
                names[exam]=name
            if "program" in cells and cells["program"].value is not None:
                programs.add(ident(cells["program"].value,n,"program"))
    finally:
        wb.close()
    if not enrollments:
        raise ValueError("Ders kaydı bulunamadı.")
    # No fabricated classroom or constrained instructor availability.
    # All resources are available in the selected 90-day calendar; the
    # administrator supplies actual rooms via the room policy before solving.
    windows=[(d*1440+a,d*1440+b) for d in range(90) for a,b in ((610,720),(730,840),(850,960),(970,1080))]
    available=[(0,90*1440)]
    data=dict(durations=durations,windows=windows,registrations=list(regs.items()),
              enrollments=sorted(enrollments),capacities={},room_availability={},
              instructors=instructors,instructor_availability={t:available for t in set(instructors.values())},
              proctor_availability={p:available for p in proctors})
    return data, {"course_names":names,"programs":sorted(programs),"mapped_import":True}
