# Architecture

The canonical person ID is issued by the university. Student numbers identify program registrations, not people. All enrollments are merged by person ID before constructing exam conflict edges. Missing or ambiguous mappings block scheduling. No national IDs or real student data belong in this repository.

Planned stack: FastAPI, PostgreSQL, React/TypeScript, OR-Tools CP-SAT, Docker.

Hard constraints: no overlapping exam intervals for any person, no room or invigilator overlap, room capacity, availability. Infeasible or unknown solver results must not be published as valid schedules. An independent validator must check all hard constraints before publication.

Current scope: identity mapping and conflict graph only. Run tests with python -m unittest discover -s tests.
