export interface Dataset {dataset_id:string;created_at?:string;exams:number;people:number;registrations:number;multi_registration_people:number;durations:Record<string,number>;instructors:Record<string,string>}
export interface Conflicts {people_with_multiple_exams:number;conflict_pair_count:number;top_pairs:{exam_a:string;exam_b:string;shared_people:number}[]}
export interface Allocation {seats:number;proctors:string[]}
export interface Result {status:string;starts:Record<string,number>;rooms:Record<string,Record<string,Allocation>>;reason:string;run_id?:string}
export interface Run {run_id:string;dataset_id:string;created_at:string;status:string}
export interface RunDetail extends Run {result:Result;configuration:Configuration}
export interface Configuration {daily_limit:number|null;min_gap:number;proctors_per_room:number;time_limit:number}
