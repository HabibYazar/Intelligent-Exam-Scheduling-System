"""Composable hard and soft exam scheduling rules with evidence of relaxations."""
from collections import Counter, defaultdict
from itertools import combinations
from ortools.sat.python import cp_model
from optimizer.resources import DAY

def _choices(rule, durations):
    return rule["courses"] or sorted(durations)

def _blocked(t, rule):
    days,times=rule["days"],rule["times"]
    return (not days or t//DAY in days) and (not times or t%DAY in times)

def _late_times(rule, windows):
    return set(rule["times"] or [max(a%DAY for a,b in windows)])

def violations(rules, starts, durations, groups, pairs, windows):
    """Single source of truth for server-visible rule violations and hard validation."""
    report=[]
    by_pair=Counter()
    for exams in groups.values():
        for a,b in combinations(sorted(exams),2):
            by_pair[a,b]+=1
    unique_groups=Counter(tuple(sorted(exams)) for exams in groups.values())
    for rule in rules:
        if not rule["enabled"]:
            continue
        kind=rule["kind"]
        events=[]
        if kind=="fixed":
            e=rule["courses"][0]
            if starts[e]!=rule["slot"]: events.append({"exams":[e],"detail":"İstenen sabit periyoda yerleştirilemedi."})
        elif kind=="together":
            base=rule["courses"][0]
            for e in rule["courses"][1:]:
                if starts[e]!=starts[base]:
                    events.append({"exams":[base,e],"detail":"Eş sınavlar aynı periyotta değil."})
        elif kind=="blocked":
            for e in _choices(rule,durations):
                if _blocked(starts[e],rule):
                    events.append({"exams":[e],"detail":"Seçilen yasaklı gün veya periyot kullanıldı."})
        elif kind=="heavy_gap":
            for a,b in combinations(rule["courses"],2):
                if abs(starts[a]//DAY-starts[b]//DAY)<=rule["value"]:
                    events.append({"exams":[a,b],"detail":f"Arada {rule['value']} boş takvim günü bırakılmadı."})
        elif kind=="daily_count":
            affected=Counter()
            for exams,mult in unique_groups.items():
                for day in set(starts[e]//DAY for e in exams):
                    same=[e for e in exams if starts[e]//DAY==day]
                    if len(same)>rule["value"]:
                        affected[day]+=mult
            for day,num in sorted(affected.items()):
                events.append({"exams":[],"detail":f"{day+1}. günde {num} öğrencinin günlük sınırı aşıldı.","students":num})
        elif kind=="adjacent":
            from optimizer.campus import adjacent_starts
            neighbors=adjacent_starts(windows)
            for a,b in sorted(pairs):
                if (min(starts[a],starts[b]),max(starts[a],starts[b])) in neighbors:
                    events.append({"exams":[a,b],"detail":f"Art arda periyot; {by_pair[a,b]} ortak öğrenci.","students":by_pair[a,b]})
        elif kind=="late_days":
            times=_late_times(rule,windows)
            late_days=sorted({t//DAY for t in starts.values() if t%DAY in times})
            if len(late_days)>rule["value"]:
                events.append({"exams":[e for e,t in starts.items() if t//DAY in late_days and t%DAY in times],"detail":f"Geç oturum kullanılan gün: {len(late_days)} / {rule['value']}."})
        # used_slots and early_slots are objective-only preferences, not violations.
        if events:
            report.append({"id":rule["id"],"kind":kind,"mode":rule["mode"],
                           "count":len(events),"details":events[:100]})
    return report

def attach(model, rules, starts, day_flags, allowed, groups, pairs, windows, durations):
    """Attach enabled rules; return weighted soft violation expressions and upper bound."""
    terms=[]
    upper=0
    cache={}
    all_starts=sorted({t for v in allowed.values() for t in v})
    def at(e,t):
        key=e,t
        if key not in cache:
            v=model.NewBoolVar(f"at_{e}_{t}")
            model.Add(starts[e]==t).OnlyEnforceIf(v)
            model.Add(starts[e]!=t).OnlyEnforceIf(v.Not())
            cache[key]=v
        return cache[key]
    def add(rule,expr,cap):
        nonlocal upper
        w=rule["weight"]
        terms.append(w*expr)
        upper+=w*cap
    for rule in rules:
        if not rule["enabled"]:
            continue
        kind,hard=rule["kind"],rule["mode"]=="hard"
        if kind=="fixed":
            e=rule["courses"][0]
            chosen=at(e,rule["slot"])
            if hard:model.Add(chosen==1)
            else:add(rule,1-chosen,1)
        elif kind=="together":
            e0=rule["courses"][0]
            for e in rule["courses"][1:]:
                if hard:model.Add(starts[e0]==starts[e])
                else:
                    same=model.NewBoolVar(f"same_{rule['id']}_{e}")
                    model.Add(starts[e0]==starts[e]).OnlyEnforceIf(same)
                    model.Add(starts[e0]!=starts[e]).OnlyEnforceIf(same.Not())
                    add(rule,1-same,1)
        elif kind=="blocked":
            for e in _choices(rule,durations):
                banned=[t for t in allowed[e] if _blocked(t,rule)]
                if not banned:continue
                if hard:model.AddForbiddenAssignments([starts[e]],[(t,) for t in banned])
                else:add(rule,sum(at(e,t) for t in banned),1)
        elif kind=="heavy_gap":
            for a,b in combinations(rule["courses"],2):
                bad=[(x,y) for x in {t//DAY for t in allowed[a]}
                       for y in {t//DAY for t in allowed[b]} if abs(x-y)<=rule["value"]]
                if not bad:continue
                if hard:
                    for x,y in bad:
                        model.Add(day_flags[a,x]+day_flags[b,y]<=1)
                else:
                    v=model.NewBoolVar(f"gap_{rule['id']}_{a}_{b}")
                    for x,y in bad:
                        model.AddBoolOr([day_flags[a,x].Not(),day_flags[b,y].Not(),v])
                    add(rule,v,1)
        elif kind=="daily_count":
            multiplicities=Counter(tuple(sorted(v)) for v in groups.values())
            for exams,mult in multiplicities.items():
                if len(exams)<=rule["value"]:continue
                for day in sorted({d for e in exams for d in {t//DAY for t in allowed[e]}}):
                    flags=[day_flags[e,day] for e in exams if (e,day) in day_flags]
                    if len(flags)<=rule["value"]:continue
                    if hard:model.Add(sum(flags)<=rule["value"])
                    else:
                        excess=model.NewIntVar(0,len(flags)-rule["value"],f"daily_{rule['id']}_{day}_{len(terms)}")
                        model.Add(excess>=sum(flags)-rule["value"])
                        add(rule,mult*excess,mult*(len(flags)-rule["value"]))
        elif kind=="adjacent":
            from optimizer.campus import adjacent_starts
            adjacent=adjacent_starts(windows)
            if not adjacent:continue
            tuples=sorted(adjacent|{(y,x) for x,y in adjacent})
            overlap_counts=Counter()
            for exams in groups.values():
                for a,b in combinations(sorted(exams),2):overlap_counts[a,b]+=1
            for a,b in sorted(pairs):
                if hard:model.AddForbiddenAssignments([starts[a],starts[b]],tuples)
                else:
                    v=model.NewBoolVar(f"adj_{rule['id']}_{a}_{b}")
                    model.AddAllowedAssignments([starts[a],starts[b]],tuples).OnlyEnforceIf(v)
                    model.AddForbiddenAssignments([starts[a],starts[b]],tuples).OnlyEnforceIf(v.Not())
                    add(rule,overlap_counts[a,b]*v,overlap_counts[a,b])
        elif kind=="late_days":
            times=_late_times(rule,windows)
            flags=[]
            for day in sorted({t//DAY for t in all_starts}):
                matches=[at(e,t) for e in starts for t in allowed[e] if t//DAY==day and t%DAY in times]
                if not matches:continue
                any_late=model.NewBoolVar(f"late_{rule['id']}_{day}")
                model.AddMaxEquality(any_late,matches)
                flags.append(any_late)
            if hard:model.Add(sum(flags)<=rule["value"])
            else:
                excess=model.NewIntVar(0,len(flags),f"late_extra_{rule['id']}")
                model.Add(excess>=sum(flags)-rule["value"])
                add(rule,excess,len(flags))
        elif kind=="used_slots":
            flags=[]
            for t in all_starts:
                matches=[at(e,t) for e in starts if t in allowed[e]]
                if not matches:continue
                used=model.NewBoolVar(f"slot_used_{rule['id']}_{t}")
                model.AddMaxEquality(used,matches)
                flags.append(used)
            add(rule,sum(flags),len(flags))
        elif kind=="early_slots":
            for e in sorted(starts):
                # Preference for earlier periods within a day, not earlier calendar dates.
                slot=model.NewIntVar(0,1439,f"within_day_{rule['id']}_{e}")
                model.AddModuloEquality(slot,starts[e],DAY)
                add(rule,slot,1439)
    return sum(terms),upper
