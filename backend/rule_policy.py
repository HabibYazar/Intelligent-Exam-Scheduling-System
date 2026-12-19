"""Explicit, configurable scheduling preferences; no institution-specific defaults."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class SchedulingRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    kind: Literal["fixed","together","blocked","heavy_gap","daily_count","adjacent",
                  "late_days","used_slots","early_slots"]
    enabled: bool = True
    mode: Literal["hard","soft"] = "soft"
    courses: list[str] = Field(default_factory=list, max_length=100)
    slot: int | None = Field(default=None, ge=0, le=129600)
    days: list[int] = Field(default_factory=list, max_length=90)
    times: list[int] = Field(default_factory=list, max_length=24)
    value: int = Field(default=2, ge=0, le=90)
    weight: int = Field(default=3, ge=1, le=10)

    @model_validator(mode="after")
    def validate_shape(self):
        if not self.enabled:
            # In-progress disabled editor entries must not stop scheduling.
            return self
        if len(set(self.courses)) != len(self.courses) or any(not x or len(x)>200 for x in self.courses):
            raise ValueError("Ders kodları geçerli ve tekrarsız olmalıdır.")
        if any(type(d) is not int or not 0 <= d < 90 for d in self.days):
            raise ValueError("Günler başlangıç tarihinden itibaren 0–89 olmalıdır.")
        if any(type(t) is not int or not 0 <= t < 1440 for t in self.times):
            raise ValueError("Periyot saatleri 00:00–23:59 arasında olmalıdır.")
        if len(set(self.days))!=len(self.days) or len(set(self.times))!=len(self.times):
            raise ValueError("Gün veya periyot tekrarlanamaz.")
        if self.kind=="fixed" and (len(self.courses)!=1 or self.slot is None):
            raise ValueError("Sabit sınav için tek ders ve tarih/periyot seçin.")
        if self.kind in ("together","heavy_gap") and len(self.courses)<2:
            raise ValueError("Bu kural en az iki ders gerektirir.")
        if self.kind=="blocked" and (not self.days and not self.times):
            raise ValueError("Yasaklı gün veya periyot seçin.")
        if self.kind in ("daily_count","late_days") and self.value<1:
            raise ValueError("Sınır en az 1 olmalıdır.")
        if self.kind in ("used_slots","early_slots") and self.mode=="hard":
            raise ValueError("Tercih amaçları yalnızca tercihe bağlı olabilir.")
        return self

def check_rules(rules, courses):
    active=[SchedulingRule.model_validate(x) for x in rules]
    ids=[r.id for r in active]
    if len(set(ids))!=len(ids) or len(active)>100:
        raise ValueError("En fazla 100 benzersiz kural tanımlanabilir.")
    for rule in active:
        if any(e not in courses for e in rule.courses):
            raise ValueError(f"{rule.id}: Seçilen ders veri setinde yok.")
    return [r.model_dump(mode="json") for r in active]
