"""Bounded two-stage scheduling with truthful proof status."""
from dataclasses import asdict
from time import monotonic
from backend.draft import check_draft


def solve_with_fallback(data, enabled, solve):
    started=monotonic()
    budget=data["time_limit"]
    # Reserve time for a second search even if strict search is inconclusive.
    strict=solve(**{**data,"time_limit":budget*0.40} if enabled else data)
    result=asdict(strict)
    if not enabled or strict.status not in ("INFEASIBLE","UNKNOWN"):
        return result
    remaining=budget-(monotonic()-started)
    if remaining<=0:
        return {**result,"fallback_status":"UNKNOWN",
                "reason":"Alternatif çözüm için süre kalmadı."}
    relaxed=solve(**{**data,"time_limit":remaining},allow_student_overlap=True)
    if relaxed.status not in ("OPTIMAL","FEASIBLE"):
        return {**result,"status":"INFEASIBLE" if relaxed.status=="INFEASIBLE" else strict.status,
                "strict_status":strict.status,"fallback_status":relaxed.status,
                "reason":("Öğrenci çakışmasına izin verilse bile diğer zorunlu kısıtlar sağlanamıyor."
                          if relaxed.status=="INFEASIBLE" else
                          "İki arama aşamasında da süre içinde doğrulanmış takvim bulunamadı."
                          if relaxed.status=="UNKNOWN" else
                          "Alternatif takvim doğrulanamadı: "+relaxed.reason)}
    raw=asdict(relaxed)
    draft=check_draft(data,raw,raw["starts"])
    if not draft["conflicting_students"]:
        if strict.status=="INFEASIBLE" or not draft["valid"]:
            return {"status":"VALIDATION_FAILED","starts":{},"rooms":{},
                    "reason":"Fallback contradicts strict validation"}
        return {**raw,"status":"FEASIBLE","strict_status":strict.status}
    proven=relaxed.status=="OPTIMAL"
    return {**draft,"manual":False,"minimum_conflict":True,
            "minimum_proven":proven,
            "strict_status":strict.status,
            "student_pair_conflicts":sum(i["students"] for i in draft["issues"] if i["kind"]=="student"),
            "reason":"Minimum çakışmalı alternatif taslak." if proven else "Süre içinde bulunan en iyi alternatif taslak."}
