"""Publication validation and deterministic individual room assignment."""
from collections import defaultdict
from datetime import date, timedelta
from optimizer.campus import CampusResult, RoomAllocation, validate_campus
from backend.calendar_policy import effective_data


def assignments(payload, result, room_priority=None):
    identity = dict(payload["registrations"])
    people = defaultdict(set)
    for number, exam in payload["enrollments"]:
        people[exam].add(identity[number])
    assigned = {}
    for exam, members in people.items():
        remaining = sorted(members)
        rank = {r:i for i,r in enumerate(room_priority or [])}
        for room, allocation in sorted(result["rooms"][exam].items(),
                                       key=lambda item:(rank.get(item[0],len(rank)),item[0])):
            n = allocation["seats"]
            for person in remaining[:n]:
                assigned[exam, person] = room
            remaining = remaining[n:]
        if remaining:
            raise ValueError("Seat assignments incomplete")
    return assigned


def verify_run(payload, run):
    if run["status"] not in ("OPTIMAL", "FEASIBLE") or run["result"]["status"] != run["status"]:
        raise ValueError("Only successful runs can be published")
    config = dict(run["configuration"])
    origin = config.pop("start_date", None)
    if not origin:
        raise ValueError("A real start date is required for publication")
    origin = date.fromisoformat(origin)
    data = effective_data(payload, run["configuration"])
    data.pop("time_limit", None)
    raw = run["result"]
    result = CampusResult(raw["status"], raw["starts"],
                          {e: {r: RoomAllocation(**a) for r,a in rooms.items()}
                           for e,rooms in raw["rooms"].items()})
    errors = validate_campus(**data, result=result)
    if errors:
        raise ValueError("Publication validation failed: " + "; ".join(errors))
    for start in result.starts.values():
        origin + timedelta(days=start // 1440)
    assignments(payload, raw, data.get('room_priority'))


def schedule_rows(payload, run, person_id=None):
    origin = date.fromisoformat(run["configuration"]["start_date"])
    result = run["result"]
    policy = run["configuration"].get("room_policy")
    priority = [r["room_id"] for r in policy["rooms"]] if policy else payload.get("room_priority")
    individual = assignments(payload, result, priority) if person_id is not None else {}
    rows = []
    for exam, start in sorted(result["starts"].items(), key=lambda item: (item[1],item[0])):
        if person_id is not None and (exam,person_id) not in individual:
            continue
        end = start + payload["durations"][exam]
        day = origin + timedelta(days=start//1440)
        def clock(n):
            return f"{n//60:02}:{n%60:02}"
        rows.append({"exam":exam,"date":day.isoformat(),"start":clock(start%1440),
                     "end":clock(end-start//1440*1440),
                     "room":individual[exam,person_id] if person_id is not None else ", ".join(sorted(result["rooms"][exam]))})
    return rows


def publish(dataset_id, run_id, actor=None):
    from backend.history import _connect
    with _connect() as conn:
        # A publication represents the entire campus, not an independent department.
        conn.execute("LOCK TABLE published_runs IN EXCLUSIVE MODE")
        conn.execute("DELETE FROM published_runs WHERE dataset_id<>%s", (dataset_id,))
        conn.execute("INSERT INTO published_runs(dataset_id,run_id) VALUES (%s,%s) "
                     "ON CONFLICT(dataset_id) DO UPDATE SET run_id=excluded.run_id,published_at=now()",
                     (dataset_id,run_id))
        if actor:
            conn.execute("INSERT INTO audit_events(actor,action,target) VALUES (%s,%s,%s)", (actor,'run.published',str(run_id)))


def published_for_student(person_id):
    from backend.history import _connect
    with _connect() as conn:
        rows = conn.execute("SELECT r.*,d.payload FROM published_runs p "
                            "JOIN scheduling_runs r ON r.run_id=p.run_id AND r.dataset_id=p.dataset_id "
                            "JOIN scheduling_datasets d ON d.dataset_id=p.dataset_id "
                            "WHERE EXISTS (SELECT 1 FROM jsonb_array_elements(d.payload->'registrations') a "
                            "WHERE a->>1=%s) ORDER BY p.published_at DESC", (person_id,)).fetchall()
    return [{"run_id":row["run_id"],"exams":schedule_rows(row["payload"],row,person_id)} for row in rows]
