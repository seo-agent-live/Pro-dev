# Configuration

PRO DEV v0.2 has no required external services or credentials. The local orchestration CLI stores state under `.pro-dev/progress.json` in the selected project. The installer places a local `.gitignore` there so state is not accidentally committed. Keep the data private if it contains confidential task descriptions or evidence. Run one write-producing CLI process per project at a time; concurrent writers are not coordinated.

Project-specific policies should be documented in the target project's own instructions. Never store credentials in tracked Markdown files. Use the target environment's secret manager or untracked local environment configuration where appropriate.

Future configuration should be:
- explicit and validated;
- minimal by default;
- safe to commit when it contains no secrets;
- documented with defaults and examples;
- backwards-compatible where practical.
