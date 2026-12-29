# Perform a security-focused review

## Objective
Perform a security-focused review using PRO DEV's evidence-first engineering process.

## Procedure
1. Identify assets, actors, trust boundaries, and sensitive data.
2. Inspect authentication and authorization.
3. Review input handling, output encoding, file and network access.
4. Check secrets, logging, dependencies, and configuration.
5. Prioritise findings and provide concrete mitigations.

## Expected output
A risk-ranked security review with limitations; not a certification.

## Guardrails
- Read `AGENTS.md` and relevant project documentation first.
- Do not invent tool results or claim tests were run when they were not.
- Ask for approval before destructive or consequential external actions.
