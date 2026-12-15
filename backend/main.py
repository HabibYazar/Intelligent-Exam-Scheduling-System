"""Local prototype API. Do not expose to untrusted networks without authentication."""
from dataclasses import asdict
from typing import Annotated
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from optimizer.campus import solve_campus
from backend.db import check_database

app = FastAPI(title="IESS", version="0.5.0")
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
    room_availability: dict[str, list[Window]]
    proctor_availability: dict[str, list[Window]]
    instructors: dict[str, str]
    instructor_availability: dict[str, list[Window]]
    daily_limit: Positive | None = 2
    min_gap: Annotated[int, Field(strict=True, ge=0, le=1440)] = 60
    proctors_per_room: Annotated[int, Field(strict=True, ge=1, le=20)] = 1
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

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class RunConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    daily_limit: Positive | None = 2
    min_gap: Annotated[int, Field(strict=True, ge=0, le=1440)] = 60
    proctors_per_room: Annotated[int, Field(strict=True, ge=1, le=20)] = 1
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
async def import_dataset(request: Request):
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
        identifier = _db(history.save_dataset, data)
        return _dataset_summary(identifier, data)
    return await run_in_threadpool(process)


@app.post("/api/v1/datasets/{dataset_id}/solve")
def solve_dataset(dataset_id: UUID, configuration: RunConfiguration):
    payload = _db(history.get_dataset, dataset_id)
    if payload is None:
        raise HTTPException(404, "Dataset not found")
    try:
        options = configuration.model_dump()
        data = CampusRequest.model_validate({**payload, **options})
        result = asdict(solve_campus(**data.model_dump()))
    except (ValidationError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    run_id = _db(history.save_run, dataset_id, options, result)
    return {"run_id": run_id, **result}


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
            "durations": data["durations"], "instructors": data["instructors"]}


@app.get("/api/v1/datasets")
def datasets(limit: Annotated[int, Field(ge=1, le=100)] = 100):
    return [_dataset_summary(row["dataset_id"], row["payload"], row["created_at"])
            for row in _db(history.list_datasets, limit)]


@app.post("/api/v1/datasets/demo", status_code=201)
def create_demo():
    from backend.demo import demo_payload
    data = _validated_dataset(demo_payload())
    identifier = _db(history.save_dataset, data)
    return _dataset_summary(identifier, data)
