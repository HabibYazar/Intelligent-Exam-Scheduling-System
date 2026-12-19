export interface Dataset {proctor_ids?:string[];course_names?:Record<string,string>;programs?:string[];mapped_import?:boolean;dataset_id:string;created_at?:string;exams:number;people:number;registrations:number;multi_registration_people:number;durations:Record<string,number>;instructors:Record<string,string>;capacities:Record<string,number>}
export interface Conflicts {people_with_multiple_exams:number;conflict_pair_count:number;top_pairs:{exam_a:string;exam_b:string;shared_people:number}[]}
export interface Allocation {seats:number;proctors:string[]}
export interface DraftIssue {kind:string;message:string;exams:string[];students?:number}
export interface Result {rule_violations?:RuleViolation[];minimum_conflict?:boolean;minimum_proven?:boolean;student_pair_conflicts?:number;strict_status?:string;fallback_status?:string;manual?:boolean;valid?:boolean;reused?:boolean;issues?:DraftIssue[];conflicting_exams?:string[];conflicting_students?:number;status:string;starts:Record<string,number>;rooms:Record<string,Record<string,Allocation>>;reason:string;run_id?:string}
export interface Run {run_id:string;dataset_id:string;created_at:string;status:string}
export interface RunDetail extends Run {result:Result;configuration:Configuration}
export interface CalendarPolicy {end_date:string;weekdays:number[];excluded_dates:string[];day_start:number;day_end:number;periods:[number,number][]}
export interface RoomEntry {room_id:string;capacity:number}
export interface RoomPolicy {rooms:RoomEntry[];respect_availability:boolean}
export interface ProctorPolicy {ids:string[];respect_availability:boolean}
export type RuleKind='fixed'|'together'|'blocked'|'heavy_gap'|'daily_count'|'adjacent'|'late_days'|'used_slots'|'early_slots';
export interface SchedulingRule {id:string;kind:RuleKind;enabled:boolean;mode:'hard'|'soft';courses:string[];slot:number|null;days:number[];times:number[];value:number;weight:number}
export interface RuleViolation {id:string;kind:RuleKind;mode:'hard'|'soft';count:number;details:{exams:string[];detail:string;students?:number}[]}
export interface Configuration {rules?:SchedulingRule[]|null;minimum_conflict_fallback?:boolean;proctor_policy?:ProctorPolicy|null;room_policy?:RoomPolicy|null;calendar?:CalendarPolicy|null;prevent_adjacent?:boolean;daily_limit:number|null;daily_minutes_limit?:number|null;min_gap:number;proctors_per_room:number;time_limit:number;start_date?:string|null}

export interface Session {token:string;role:'admin'|'student';username:string}
export interface PersonalExam {exam:string;date:string;start:string;end:string;room:string}
export interface PersonalSchedule {run_id:string;exams:PersonalExam[]}

export interface Diagnostics {solver_status:string;proven_infeasible:boolean;issues:{code:string;message:string;exam?:string;required?:number;upper_bound?:number;available_rooms?:number;available_room_seats?:number;eligible_proctors?:number;proctors_per_room?:number;people?:number;exams?:number;available_days?:number;daily_limit?:number;required_minutes?:number;daily_minutes_limit?:number}[];note:string}

export interface AuditEvent {event_id:number;created_at:string;actor:string;action:string;target:string}

export interface WorkbookSheet {name:string;headers:{index:number;label:string}[];suggestions:Record<string,number>}
export interface WorkbookInspection {legacy:boolean;sheets:WorkbookSheet[]}
export interface MappingOptions {sheet:string;mapping:Record<string,number>;default_duration:number;proctor_ids:string[];confirm_identity:boolean}
