"""Run in a fresh process per size; JSON output is a reproducible measurement."""
import argparse
import json
import platform
import time
from collections import defaultdict
from optimizer.campus import solve_campus, validate_campus
from benchmarks.generate import generate, SIZES


def metrics(payload, result):
    if result.status not in ("FEASIBLE","OPTIMAL"):
        return {"validated":False,"student_overlap_count":None,"room_utilization":None}
    errors = validate_campus(**payload,result=result)
    identity = dict(payload["registrations"])
    groups = defaultdict(set)
    for number,exam in payload["enrollments"]:
        groups[identity[number]].add(exam)
    overlaps = 0
    for exams in groups.values():
        ordered = sorted(exams,key=lambda e:result.starts[e])
        overlaps += sum(result.starts[a]+payload["durations"][a]>result.starts[b]
                        for a,b in zip(ordered,ordered[1:]))
    occupied = sum(a.seats for rooms in result.rooms.values() for a in rooms.values())
    capacity = sum(payload["capacities"][r] for rooms in result.rooms.values() for r in rooms)
    return {"validated":not errors,"validation_errors":errors,
            "student_overlap_count":overlaps,"room_utilization":occupied/capacity if capacity else None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size",choices=SIZES,default="small")
    parser.add_argument("--mode",choices=["solve","witness"],default="solve")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--time-limit",type=float,default=30)
    parser.add_argument("--broad",action="store_true")
    parser.add_argument("--require-feasible",action="store_true",
                        help="Exit nonzero unless an independently validated solution exists")
    args = parser.parse_args()
    start = time.perf_counter()
    payload,witness = generate(*SIZES[args.size],seed=args.seed,broad=args.broad)
    generation = time.perf_counter()-start
    wall,cpu = time.perf_counter(),time.process_time()
    result = solve_campus(**payload,time_limit=args.time_limit) if args.mode=="solve" else witness
    elapsed,cpu = time.perf_counter()-wall,time.process_time()-cpu
    check_start = time.perf_counter()
    verification = metrics(payload,result)
    verification_seconds = time.perf_counter()-check_start
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_mib = peak/(1024*1024 if platform.system()=="Darwin" else 1024)
    except ImportError:
        peak_mib = None
    report = dict(size=args.size,mode=args.mode,seed=args.seed,broad=args.broad,
                  people=SIZES[args.size][0],double_majors=SIZES[args.size][1],
                  exams=SIZES[args.size][2],registrations=len(payload["registrations"]),
                  enrollment_rows=len(payload["enrollments"]),rooms=len(payload["capacities"]),
                  status=result.status,reason=result.reason,generation_seconds=generation,
                  operation_wall_seconds=elapsed,operation_cpu_seconds=cpu,
                  verification_seconds=verification_seconds,
                  peak_process_rss_mib=peak_mib,platform=platform.platform(),
                  **verification)
    print(json.dumps(report,indent=2))
    if result.status in ("OPTIMAL","FEASIBLE") and not verification["validated"]:
        raise SystemExit(1)
    if (args.mode=="witness" or args.require_feasible) and not verification["validated"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
