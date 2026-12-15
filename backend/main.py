"""Local prototype API. Do not expose to untrusted networks without authentication."""
from dataclasses import asdict
from typing import Annotated
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from optimizer.campus import solve_campus
from backend.db import check_database

app = FastAPI(title="IESS", version="0.3.0")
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
