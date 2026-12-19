"""Calendar windows derived from a dated institutional policy."""
from datetime import date, timedelta
from pydantic import BaseModel, ConfigDict, Field
from backend.rule_policy import check_rules
from typing import Annotated

Minute = Annotated[int, Field(strict=True, ge=0, le=1440)]
Weekday = Annotated[int, Field(strict=True, ge=0, le=6)]


class CalendarPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    end_date: date
    weekdays: list[Weekday] = Field(min_length=1, max_length=7)
    excluded_dates: list[date] = Field(default_factory=list, max_length=90)
    day_start: Minute = 610
    day_end: Minute = 1080
    periods: list[tuple[Minute, Minute]] = Field(min_length=1, max_length=24)


def calendar_windows(start_date, policy):
    if not start_date:
        raise ValueError("Takvim başlangıç tarihi zorunludur.")
    origin = date.fromisoformat(start_date) if isinstance(start_date, str) else start_date
    p = CalendarPolicy.model_validate(policy)
    span = (p.end_date - origin).days + 1
    if not 1 <= span <= 90:
        raise ValueError("Tarih aralığı 1–90 gün olmalıdır.")
    if not p.day_start < p.day_end:
        raise ValueError("Günlük başlangıç saati bitişten önce olmalıdır.")
    periods = sorted(p.periods)
    if any(not p.day_start <= a < b <= p.day_end for a,b in periods):
        raise ValueError("Periyotlar geçerli olmalı ve günlük saat aralığında kalmalıdır.")
    if any(b > c for (_,b),(c,_) in zip(periods,periods[1:])):
        raise ValueError("Sınav periyotları çakışamaz.")
    excluded = set(p.excluded_dates)
    windows = []
    for offset in range(span):
        day = origin + timedelta(days=offset)
        if day.weekday() in p.weekdays and day not in excluded:
            windows.extend((1440*offset+a,1440*offset+b) for a,b in periods)
    if not windows:
        raise ValueError("En az bir aktif sınav günü seçin.")
    return windows


class RoomEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room_id: str = Field(min_length=1, max_length=128)
    capacity: Annotated[int, Field(strict=True, ge=1, le=100000)]


class RoomPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rooms: list[RoomEntry] = Field(min_length=1, max_length=100)
    respect_availability: bool = True


class ProctorPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[str] = Field(min_length=1, max_length=500)
    respect_availability: bool = True


def effective_data(payload, configuration):
    """Apply the same saved policy for solve, diagnostics and publication."""
    config = dict(configuration)
    config.pop('minimum_conflict_fallback',None)
    origin = config.pop("start_date", None)
    policy = config.pop("calendar", None)
    rules = config.pop("rules", None)
    room_policy = config.pop("room_policy", None)
    proctor_policy = config.pop("proctor_policy", None)
    data = {**payload, **config}
    mapped = data.pop("mapped_import",False)
    data.pop("course_names",None)
    data.pop("programs",None)
    if mapped and (policy is None or room_policy is None):
        raise ValueError("Eşleştirilen veri için takvim ve salon listesi zorunludur.")
    if policy is not None:
        data["windows"] = calendar_windows(origin, policy)
        data["min_gap"] = 0
        data["daily_minutes_limit"] = None
    if room_policy is not None:
        rooms = RoomPolicy.model_validate(room_policy)
        names = [r.room_id for r in rooms.rooms]
        if any(n != n.strip() or not n.strip() for n in names) or len(set(names)) != len(names):
            raise ValueError("Salon adları boş veya tekrarlı olamaz.")
        original = payload["room_availability"]
        data["capacities"] = {r.room_id:r.capacity for r in rooms.rooms}
        data["room_priority"] = names
        data["room_availability"] = {
            n:original[n] if rooms.respect_availability and n in original else data["windows"]
            for n in names
        }
    if proctor_policy is not None and data.get('proctors_per_room',1)>0:
        proctors = ProctorPolicy.model_validate(proctor_policy)
        ids = proctors.ids
        if any(not p.strip() or p != p.strip() or len(p)>200 for p in ids) or len(set(ids))!=len(ids):
            raise ValueError("Gözetmen kodları boş veya tekrarlı olamaz.")
        original = payload["proctor_availability"]
        data["proctor_availability"] = {
            p: original[p] if proctors.respect_availability and p in original else data["windows"]
            for p in ids
        }
    if rules is not None:
        data['rules'] = check_rules(rules, data['durations'])
        # All displayed student rules are exclusively controlled by the new editor.
        data['daily_limit'] = None
        data['prevent_adjacent'] = False
    return data
