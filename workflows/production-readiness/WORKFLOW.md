# Production Readiness Workflow

## Entry criteria
The task, project context, and applicable constraints are known. If requirements are not approved, return to planning.

## Stages
1. **Review architecture and known risks.** Record the output and unresolved issues before proceeding.
2. **Check configuration and secret handling.** Record the output and unresolved issues before proceeding.
3. **Run production build and tests.** Record the output and unresolved issues before proceeding.
4. **Review observability and operational runbooks.** Record the output and unresolved issues before proceeding.
5. **Assess backup, recovery, and rollback.** Record the output and unresolved issues before proceeding.
6. **Record approval requirements and residual risks.** Record the output and unresolved issues before proceeding.

## Exit artefact
Readiness assessment; no deployment is performed by this workflow.

## Gate handling
Mark each relevant gate `PASS`, `FAIL`, or `N/A` with evidence. A failed gate blocks a completion claim unless the user explicitly accepts the documented limitation.
