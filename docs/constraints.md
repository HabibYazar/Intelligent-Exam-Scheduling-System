# Configurable scheduling constraints

The source institution's December 2026 instructions are an **example**, not hard-coded policy. All course/date selections are made in the admin UI per dataset. No real course IDs, instructors, or dates are stored in source defaults.

- Rule schema: id, kind, enabled, mode (hard/soft), courses, slot, days, times, value and weight.
- Hard rules disallow violating assignments. Soft rules add weighted penalties and do not block feasibility. The solver prioritizes penalties over room/peak preferences for ordinary scheduling.
- Core student enrollment conflicts, simultaneous physical room/instructor duties and room capacities still remain strict unless the explicit existing minimum-conflict fallback is separately enabled (then student overlaps produce an unpublishable draft).
- Rule violations are stored on each result, visible in the schedule and checked again in publication. The result can be FEASIBLE with reported soft violations.
- Fixed: a selected course and an exact calendar-relative slot. Paired: selected courses share a time. Blocked: selected courses (or all) cannot use chosen dates and/or periods; day indices relative to start date. Heavy: pairwise minimum blank calendar days. Daily count: per canonical person. Adjacent: shared-person consecutive period penalty. Late days: count of days using a chosen (or final) period. Used slots/early periods: preference objectives.
- Room proximity and exception over-capacity are deliberately **not** implemented; physical capacity remains hard. Resource availability imported from workbooks remains binding.
- Program-year curriculum rules, proctor rank fairness, and a distinct notion of teacher coordinator vs room invigilator require additional structured institutional data, and are **not** represented by this first selectable-rule editor.
- A timed FEASIBLE solution is not proof of the minimum penalty. For cached prior runs, the full rule configuration must match.
- Legacy runs without a rule list continue using their original daily and consecutive policies.
