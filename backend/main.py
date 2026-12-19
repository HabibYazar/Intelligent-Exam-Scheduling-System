"""Authenticated local prototype API; not hardened for public deployment."""
from dataclasses import asdict
from typing import Annotated, Literal
from fastapi import FastAPI, HTTPException, Depends
from backend.auth import require_access
from datetime import date
from pydantic import BaseModel, ConfigDict, Field
from optimizer.campus import solve_campus
from backend.db import check_database
from backend.calendar_policy import CalendarPolicy, RoomPolicy, ProctorPolicy, effective_data
from backend.rule_policy import SchedulingRule

app = FastAPI(title="IESS", version="1.0.0-mvp", dependencies=[Depends(require_access)])
Positive = Annotated[int, Field(strict=True, gt=0, le=10**9)]
Minute = Annotated[int, Field(strict=True, ge=0, le=10**9)]
Window = tuple[Minute, Minute]


class CampusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    durations: dict[str, Positive]
    windows: list[Window]
    registrations: list[tuple[str, str]]
    enrollments: list[tuple[str, str]]
    capacities: dict[str, Positive]
    room_priority: list[str] | None = None
    room_availability: dict[str, list[Window]]
    proctor_availability: dict[str, list[Window]]
    instructors: dict[str, str]
    instructor_availability: dict[str, list[Window]]
    rules: list[SchedulingRule] = Field(default_factory=list, max_length=100)
    daily_limit: Positive | None = 2
    prevent_adjacent: bool = False
    daily_minutes_limit: Annotated[int, Field(strict=True, ge=1, le=1440)] | None = None
    min_gap: Annotated[int, Field(strict=True, ge=0, le=1440)] = 60
    proctors_per_room: Annotated[int, Field(strict=True, ge=0, le=20)] = 1
    time_limit: Annotated[float, Field(gt=0, le=60)] = 30


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/schedules/solve")
def solve(request: CampusRequest):
    try:
        result = solve_campus(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return asdict(result)

@app.get("/health/db")
def database_health():
    status = check_database()
    if status != "ready":
        raise HTTPException(status_code=503, detail=status)
    return {"status": status}


from uuid import UUID
from fastapi import Request, Response
from pydantic import ValidationError
import psycopg
from backend import history
from backend.workbook import parse_workbook, template_bytes, MAX_BYTES
from optimizer.campus import _context
from backend.mapped_workbook import inspect_workbook, mapped_payload, MappingOptions

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class RunConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules: list[SchedulingRule] | None = Field(default=None, max_length=100)
    minimum_conflict_fallback: bool = False
    start_date: date | None = None
    calendar: CalendarPolicy | None = None
    room_policy: RoomPolicy | None = None
    proctor_policy: ProctorPolicy | None = None
    daily_limit: Positive | None = 2
    prevent_adjacent: bool = False
    daily_minutes_limit: Annotated[int, Field(strict=True, ge=1, le=1440)] | None = None
    min_gap: Annotated[int, Field(strict=True, ge=0, le=1440)] = 60
    proctors_per_room: Annotated[int, Field(strict=True, ge=0, le=20)] = 1
    time_limit: Annotated[float, Field(gt=0, le=60)] = 30


def _db(function, *args):
    try:
        return function(*args)
    except (psycopg.Error, RuntimeError) as exc:
        raise HTTPException(503, "Database unavailable or schema not initialized") from exc


def _validated_dataset(payload):
    data = CampusRequest.model_validate(payload).model_dump()
    _context(**{k: v for k, v in data.items() if k != "time_limit"})
    if not data["windows"]:
        raise ValueError("At least one exam window is required")
    return data


@app.get("/api/v1/datasets/template")
def download_template():
    return Response(template_bytes(), media_type=XLSX,
                    headers={"Content-Disposition": "attachment; filename=iess-template.xlsx"})


@app.post("/api/v1/datasets/import", status_code=201)
async def import_dataset(request: Request, account=Depends(require_access)):
    from starlette.concurrency import run_in_threadpool
    if request.headers.get("content-type", "").split(";")[0] != XLSX:
        raise HTTPException(415, "Send a raw XLSX workbook")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Workbook exceeds 5 MiB")
        raw.extend(chunk)
    def process():
        try:
            data = _validated_dataset(parse_workbook(bytes(raw)))
        except (ValidationError, ValueError) as exc:
            raise HTTPException(422, str(exc)) from exc
        identifier = _db(history.save_dataset, data, account['username'])
        return _dataset_summary(identifier, data)
    return await run_in_threadpool(process)


async def bounded_body(request, limit):
    raw=bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>limit:
            raise HTTPException(413,"Dosya boyut sınırını aşıyor.")
        raw.extend(chunk)
    return bytes(raw)


@app.post("/api/v1/datasets/inspect")
async def inspect_excel(request: Request):
    from starlette.concurrency import run_in_threadpool
    if request.headers.get("content-type","").split(";")[0]!=XLSX:
        raise HTTPException(415,"XLSX dosyası gerekli.")
    raw=await bounded_body(request,MAX_BYTES)
    try:
        return await run_in_threadpool(inspect_workbook,raw)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/api/v1/datasets/mapped-import",status_code=201)
async def mapped_import(request: Request, account=Depends(require_access)):
    from starlette.concurrency import run_in_threadpool
    import json
    if request.headers.get("content-type","").split(";")[0]!="application/octet-stream":
        raise HTTPException(415,"Mapped workbook payload required.")
    raw=await bounded_body(request,MAX_BYTES+65540)
    def process():
        try:
            size=int.from_bytes(raw[:4],"big")
            if not 0<size<=65536 or len(raw)<=4+size:
                raise ValueError("Geçersiz eşleştirme paketi.")
            options=MappingOptions.model_validate(json.loads(raw[4:4+size]))
            payload,meta=mapped_payload(raw[4+size:],options)
            data={**_validated_dataset(payload),**meta}
        except (ValueError,ValidationError) as exc:
            raise HTTPException(422,str(exc)) from exc
        identifier=_db(history.save_dataset,data,account["username"])
        return _dataset_summary(identifier,data)
    return await run_in_threadpool(process)


@app.post("/api/v1/datasets/{dataset_id}/solve")
def solve_dataset(dataset_id: UUID, configuration: RunConfiguration, account=Depends(require_access)):
    payload = _db(history.get_dataset, dataset_id)
    if payload is None:
        raise HTTPException(404, "Dataset not found")
    try:
        options = configuration.model_dump(mode='json')
        if not options['minimum_conflict_fallback']:
            options.pop('minimum_conflict_fallback')
        if options.get('proctor_policy') is None or options['proctors_per_room']==0:
            options.pop('proctor_policy',None)
        data = CampusRequest.model_validate(effective_data(payload, options))
        cached = _db(history.cached_run,dataset_id,options)
        if cached:
            return {**cached['result'],'run_id':cached['run_id'],'reused':True}
        from backend.fallback import solve_with_fallback
        result = solve_with_fallback(data.model_dump(), configuration.minimum_conflict_fallback, solve_campus)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    run_id = _db(history.save_run, dataset_id, options, result, account['username'])
    return {"run_id": run_id, **result}


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    starts: dict[str, Minute]
    save: bool = False


def _editor_context(run_id):
    row = _db(history.get_run,run_id)
    if row is None:
        raise HTTPException(404,"Run not found")
    if row["status"] not in ("OPTIMAL","FEASIBLE","DRAFT"):
        raise HTTPException(409,"Düzenlenebilir takvim bulunamadı.")
    payload = _db(history.get_dataset,row["dataset_id"])
    if payload is None:
        raise HTTPException(404,"Dataset not found")
    try:
        data = CampusRequest.model_validate(effective_data(payload,row["configuration"])).model_dump()
    except (ValueError,ValidationError) as exc:
        raise HTTPException(422,str(exc)) from exc
    return row,data


@app.get("/api/v1/runs/{run_id}/editor")
def editor_slots(run_id:UUID):
    row,data = _editor_context(run_id)
    return {"windows":data["windows"],"capacities":data["capacities"],
            "room_order":data.get("room_priority") or sorted(data["capacities"])}


@app.post("/api/v1/runs/{run_id}/draft")
def edit_draft(run_id:UUID, request:DraftRequest, account=Depends(require_access)):
    from backend.draft import check_draft
    row,data = _editor_context(run_id)
    try:
        result = check_draft(data,row["result"],request.starts)
    except (ValueError,KeyError,TypeError) as exc:
        raise HTTPException(422,str(exc)) from exc
    if request.save:
        identifier=_db(history.save_run,row["dataset_id"],row["configuration"],result,account["username"])
        return {**result,"run_id":identifier}
    return result


@app.get("/api/v1/datasets/{dataset_id}/runs")
def dataset_runs(dataset_id: UUID, limit: Annotated[int, Field(ge=1, le=100)] = 50):
    if _db(history.get_dataset, dataset_id) is None:
        raise HTTPException(404, "Dataset not found")
    return _db(history.list_runs, dataset_id, limit)


@app.get("/api/v1/runs/{run_id}")
def run_detail(run_id: UUID):
    row = _db(history.get_run, run_id)
    if row is None:
        raise HTTPException(404, "Run not found")
    return row


@app.get("/api/v1/datasets/{dataset_id}/conflicts")
def dataset_conflicts(dataset_id: UUID):
    from collections import Counter, defaultdict
    from itertools import combinations
    payload = _db(history.get_dataset, dataset_id)
    if payload is None:
        raise HTTPException(404, "Dataset not found")
    identity = dict(payload["registrations"])
    groups = defaultdict(set)
    for number, exam in payload["enrollments"]:
        groups[identity[number]].add(exam)
    pairs = Counter(pair for exams in groups.values()
                    for pair in combinations(sorted(exams), 2))
    return {"people_with_multiple_exams": sum(len(e) > 1 for e in groups.values()),
            "conflict_pair_count": len(pairs),
            "top_pairs": [{"exam_a": a, "exam_b": b, "shared_people": n}
                          for (a, b), n in sorted(pairs.items(), key=lambda item: (-item[1], item[0]))[:100]]}


def _dataset_summary(identifier, data, created_at=None):
    from collections import Counter
    counts = Counter(person for _, person in data["registrations"])
    return {"dataset_id": identifier, "created_at": created_at,
            "exams": len(data["durations"]), "people": len(counts),
            "registrations": len(data["registrations"]),
            "multi_registration_people": sum(n > 1 for n in counts.values()),
            "durations": data["durations"], "instructors": data["instructors"],
            "capacities": data["capacities"], "proctor_ids":sorted(data["proctor_availability"]), "course_names": data.get("course_names",{}),
            "programs":data.get("programs",[]),"mapped_import":data.get("mapped_import",False)}


@app.get("/api/v1/datasets")
def datasets(limit: Annotated[int, Field(ge=1, le=100)] = 100):
    return [_dataset_summary(row["dataset_id"], row["payload"], row["created_at"])
            for row in _db(history.list_datasets, limit)]


@app.post("/api/v1/datasets/demo", status_code=201)
def create_demo(account=Depends(require_access)):
    from backend.demo import demo_payload
    data = _validated_dataset(demo_payload())
    identifier = _db(history.save_dataset, data, account["username"])
    return _dataset_summary(identifier, data)


from backend import auth, publication, exports, security


class LoginRequest(BaseModel):
    username: Annotated[str, Field(min_length=1,max_length=128)]
    password: Annotated[str, Field(min_length=1,max_length=256)]


@app.post("/api/v1/auth/login")
def sign_in(credentials: LoginRequest):
    try:
        account = _db(auth.login, credentials.username, credentials.password)
    except security.LoginLimited as exc:
        raise HTTPException(429, 'Too many login attempts; retry later', headers={'Retry-After':'900'}) from exc
    if account is None:
        raise HTTPException(401, "Invalid credentials")
    return account


@app.get("/api/v1/auth/me")
def me(account=Depends(require_access)):
    return {"username": account["username"], "role": account["role"]}


@app.post("/api/v1/auth/logout")
def sign_out(request: Request):
    _db(auth.revoke, auth.bearer(request))
    return {"status": "ok"}


def _checked_run(run_id):
    row = _db(history.get_run, run_id)
    if row is None:
        raise HTTPException(404, "Run not found")
    payload = _db(history.get_dataset, row["dataset_id"])
    if payload is None:
        raise HTTPException(404, "Dataset not found")
    try:
        publication.verify_run(payload, row)
    except (ValueError, KeyError, TypeError, OverflowError) as exc:
        raise HTTPException(409, str(exc)) from exc
    return row, payload


@app.post("/api/v1/runs/{run_id}/publish")
def publish_run(run_id: UUID, account=Depends(require_access)):
    row, _ = _checked_run(run_id)
    _db(publication.publish, row["dataset_id"], run_id, account['username'])
    return {"status":"published","run_id":run_id}


@app.get("/api/v1/student/schedules")
def student_schedules(account=Depends(require_access)):
    if account["role"] != "student":
        raise HTTPException(403,"Student account required")
    return _db(publication.published_for_student, account["person_id"])


PdfView = Literal["week","agenda","room"]
PdfColor = Literal["blue","green","purple","orange","pink","cyan","gold","slate"]

class PdfOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    view: PdfView = "week"
    colors: dict[Annotated[str, Field(max_length=200)], PdfColor] = Field(default_factory=dict,max_length=5000)


def _pdf_response(run_id, options):
    from backend.schedule_pdf import schedule_pdf
    row,payload = _checked_run(run_id)
    try:
        content=schedule_pdf(payload,row,options.view,options.colors)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    return Response(content,media_type="application/pdf",
                    headers={"Content-Disposition":f"attachment; filename=iess-{options.view}.pdf"})


@app.post("/api/v1/runs/{run_id}/export/pdf")
def export_colored_pdf(run_id: UUID, options: PdfOptions):
    return _pdf_response(run_id,options)


@app.get("/api/v1/runs/{run_id}/export/{format}")
def export_run(run_id: UUID, format: str, view: PdfView = "week"):
    if format not in ("xlsx","pdf"):
        raise HTTPException(404,"Unknown export format")
    if format=="pdf":
        return _pdf_response(run_id,PdfOptions(view=view))
    row, payload = _checked_run(run_id)
    content = exports.xlsx_bytes(publication.schedule_rows(payload,row))
    return Response(content,media_type=XLSX,
                    headers={"Content-Disposition":"attachment; filename=iess-schedule.xlsx"})


@app.get("/api/v1/runs/{run_id}/diagnostics")
def run_diagnostics(run_id: UUID):
    from optimizer.diagnostics import diagnose
    row = _db(history.get_run, run_id)
    if row is None:
        raise HTTPException(404,"Run not found")
    payload = _db(history.get_dataset,row["dataset_id"])
    if payload is None:
        raise HTTPException(404,"Dataset not found")
    try:
        data = CampusRequest.model_validate(effective_data(payload, row["configuration"])).model_dump()
        report = diagnose(**data)
    except (ValueError, ValidationError) as exc:
        raise HTTPException(422,str(exc)) from exc
    return {"solver_status":row["status"],**report}


@app.middleware("http")
async def no_store_api(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/api/v1/admin/audit")
def audit_events(limit: Annotated[int, Field(ge=1, le=500)] = 100):
    return _db(security.recent_events,limit)


@app.delete("/api/v1/datasets/{dataset_id}")
def delete_dataset(dataset_id: UUID, account=Depends(require_access)):
    status = _db(security.delete_inactive_dataset,dataset_id,account["username"])
    if status == "missing":
        raise HTTPException(404,"Dataset not found")
    if status == "published":
        raise HTTPException(409,"Active published dataset cannot be deleted")
    return {"status":status}
