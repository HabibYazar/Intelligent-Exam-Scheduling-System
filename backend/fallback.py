"""Two-stage scheduling: strict proof first; bounded minimum-harm draft second."""
from dataclasses import asdict
from time import monotonic
from backend.draft import check_draft


def solve_with_fallback(data, enabled, solve):
    started=monotonic()
    strict=solve(**data)
    result=asdict(strict)
    # UNKNOWN is not proof of infeasibility. Never silently relax in that case.
    if not enabled or strict.status!="INFEASIBLE":
        return result
    remaining=data["time_limit"]-(monotonic()-started)
    if remaining<=0:
        return {**result,"fallback_status":"UNKNOWN",
                "reason":"Sıfır çakışmalı çözüm imkânsız; alternatif çözüm için süre kalmadı."}
    relaxed=solve(**{**data,"time_limit":remaining},allow_student_overlap=True)
    if relaxed.status not in ("OPTIMAL","FEASIBLE"):
        return {**result,"fallback_status":relaxed.status,
                "reason":("Öğrenci çakışmasına izin verilse bile diğer zorunlu kısıtlar sağlanamıyor."
                          if relaxed.status=="INFEASIBLE" else
                          "Sıfır çakışma imkânsız; süre içinde alternatif takvim bulunamadı."
                          if relaxed.status=="UNKNOWN" else
                          "Alternatif takvim doğrulanamadı: "+relaxed.reason)}
    raw=asdict(relaxed)
    draft=check_draft(data,raw,raw["starts"])
    # The relaxed solver independently validates all non-relaxed constraints.
    # Keep the existing draft/publication gate; never label a clash as valid.
    if not draft["conflicting_students"]:
        return {"status":"VALIDATION_FAILED","starts":{},"rooms":{},
                "reason":"Minimum-conflict fallback inconsistent with strict infeasibility"}
    return {**draft,"manual":False,"minimum_conflict":True,
            "minimum_proven":relaxed.status=="OPTIMAL",
            "strict_status":"INFEASIBLE",
            "student_pair_conflicts":sum(i["students"] for i in draft["issues"] if i["kind"]=="student"),
            "reason":"Sıfır çakışma imkânsız. Minimum çakışmalı alternatif taslak."}
