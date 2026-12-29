# Contributing to PRO DEV

Thanks for helping improve PRO DEV.

## Before opening a change

- Search existing issues and documentation to avoid duplicate work.
- Keep changes focused and explain the problem they solve.
- Do not add credentials, personal data, generated caches, or local environment files.
- Prefer standard-library tooling unless a dependency is clearly justified.

## Pull request checklist

- [ ] The change has a clear purpose.
- [ ] Existing conventions are followed.
- [ ] Documentation is updated where needed.
- [ ] `python scripts/validate.py` passes.
- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] Security and compatibility implications are described.
- [ ] No unsupported capability claims are introduced.

## Reporting issues

Include the expected behaviour, actual behaviour, reproduction steps, environment, and relevant redacted logs. Never post API keys, passwords, access tokens, or private user data.
