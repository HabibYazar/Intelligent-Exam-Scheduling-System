# Local MVP acceptance

Release candidate version: 1.0.0-mvp.

## Required before merge/tag

- Backend and PostgreSQL integration tests pass.
- Frontend TypeScript build and helper tests pass.
- Small/medium/large CP-SAT solves return independently validated zero-overlap results.
- Four synthetic known-schedule witnesses validate.
- Fresh Docker Compose stack and browser E2E complete admin login, demo creation, dated solve, publish, PDF/XLSX downloads, audit and student portal.
- Review candidate branch and record exact commit/CI links in PR.

## Not a production sign-off

Representative institutional data, complete input reconciliation, official approval, TLS, SSO, rate-limit policy, data protection and backup/retention/erasure, dependency locking, resource quotas, security review and special exam accommodations remain separate requirements. Stress-scale actual optimization is not a mandatory MVP gate; witness validation is not equivalent to solving. Do not call this a production-ready system.
