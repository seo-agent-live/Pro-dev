# Quality Gates

Each gate is `PASS`, `FAIL`, or `N/A` with a short evidence note. `N/A` requires a reason.

1. **Requirements:** scope and acceptance criteria are clear.
2. **Architecture:** implementation follows approved decisions or records a justified change.
3. **Implementation:** requested behaviour exists; no fake controls or placeholder success paths.
4. **Testing:** relevant tests were actually executed; failures and skips are visible.
5. **Security:** relevant trust boundaries, data handling, permissions, and secrets were reviewed.
6. **Code review:** changed code was inspected for correctness, maintainability, and regressions.
7. **Documentation:** user-facing and developer-facing instructions match the implementation.
8. **Completion:** report is evidence-based and outstanding risks are explicit.

A gate is not passed because an agent says it is passed. Record the command, observation, or review evidence.
