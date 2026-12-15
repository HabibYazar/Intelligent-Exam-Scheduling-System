# Architecture

The canonical person ID is issued by the university. Student numbers identify program registrations, not people. All enrollments are merged by person ID before constructing exam conflict edges. Missing or ambiguous mappings block scheduling. No national IDs or real student data belong in this repository.

Planned stack: FastAPI, PostgreSQL, React/TypeScript, OR-Tools CP-SAT, Docker.

Hard constraints: no overlapping exam intervals for any person, no room or invigilator overlap, room capacity, availability. Infeasible or unknown solver results must not be published as valid schedules. An independent validator must check all hard constraints before publication.

Current scope: identity mapping, conflict graph, first-stage CP-SAT feasibility solver and separate interval validator. Exam starts are restricted to the openings of permitted windows; times are integer minutes from one common origin. Room allocation, invigilators, preferences and full publication validation are not implemented. Install requirements.txt before running python -m unittest discover -s tests.
