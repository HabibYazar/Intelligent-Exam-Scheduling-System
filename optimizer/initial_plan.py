"""Bounded constructive warm start for non-overlapping institutional periods."""
from collections import defaultdict
from random import Random
from time import monotonic
from optimizer.resources import DAY, _fits


def initial_plan(durations, allowed, pairs, attendees, capacities, room_availability,
                 instructors, instructor_availability, daily_limit, min_gap,
                 daily_minutes_limit, adjacent, room_priority, relaxed, seconds):
    deadline=monotonic()+seconds
    rng=Random(42)
    neighbors=defaultdict(set)
    for a,b in pairs:
        neighbors[a].add(b)
        neighbors[b].add(a)
    room_order=room_priority or sorted(capacities,key=lambda r:(-capacities[r],r))
    choices={}
    for e in sorted(durations):
        d=durations[e]
        choices[e]=[]
        for t in sorted(set(allowed[e])):
            if not _fits(t,d,instructor_availability[instructors[e]]):
                continue
            rooms=[r for r in room_order if _fits(t,d,room_availability[r])]
            if sum(capacities[r] for r in rooms)>=len(attendees[e]):
                choices[e].append((t,rooms))
        if not choices[e] or monotonic()>=deadline:
            return None
    best=None
    best_score=None
    for attempt in range(32):
        if monotonic()>=deadline:
            break
        starts,allocations={},{}
        occupied,teachers=set(),set()
        counts,minutes,load=defaultdict(int),defaultdict(int),defaultdict(int)
        affected=set()
        events=0
        jitter={e:rng.random() for e in sorted(durations)}
        order=sorted(durations,key=lambda e:(len(choices[e]),-len(neighbors[e])*(1+(jitter[e]*0.6 if attempt else 0)),-len(attendees[e]),e))
        for e in order:
            if monotonic()>=deadline:
                break
            people=attendees[e]
            d=durations[e]
            placed_neighbors=neighbors[e]&starts.keys()
            options=[]
            for t,rooms in choices[e]:
                day=t//DAY
                if (instructors[e],t) in teachers:
                    continue
                if daily_limit is not None and any(counts[p,day]>=daily_limit for p in people):
                    continue
                if daily_minutes_limit is not None and any(minutes[p,day]+d>daily_minutes_limit for p in people):
                    continue
                colliding=set()
                n_events=0
                blocked=False
                for other in placed_neighbors:
                    u=starts[other]
                    if (min(t,u),max(t,u)) in adjacent:
                        blocked=True
                        break
                    if t==u:
                        if not relaxed:
                            blocked=True
                            break
                        shared=people&attendees[other]
                        colliding.update(shared)
                        n_events+=len(shared)
                    elif t//DAY==u//DAY and not (t+d+min_gap<=u or u+durations[other]+min_gap<=t):
                        blocked=True
                        break
                if blocked:
                    continue
                remaining=len(people)
                allocation={}
                for r in rooms:
                    if (r,t) in occupied:
                        continue
                    n=min(remaining,capacities[r])
                    allocation[r]=n
                    remaining-=n
                    if remaining==0:
                        break
                if remaining:
                    continue
                score=(len(colliding-affected),n_events,load[day],len(allocation),rng.random() if attempt else t)
                options.append((score,t,allocation,colliding,n_events))
            if not options:
                break
            _,t,allocation,colliding,n_events=min(options,key=lambda x:x[0])
            starts[e]=t
            allocations[e]=allocation
            teachers.add((instructors[e],t))
            occupied.update((r,t) for r in allocation)
            for p in people:
                counts[p,t//DAY]+=1
                minutes[p,t//DAY]+=d
            load[t//DAY]+=1
            affected.update(colliding)
            events+=n_events
        if len(starts)==len(durations):
            score=(len(affected),events,max(load.values(),default=0))
            if best_score is None or score<best_score:
                best=(starts,allocations)
                best_score=score
            if not affected:
                break
    return best
