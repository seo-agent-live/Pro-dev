# Compatibility

PRO DEV separates reusable Markdown guidance from runtime-specific files.

| Environment | Included integration | Verification status |
|---|---|---|
| Codex | `AGENTS.md`, `.agents/skills/` | Uses the documented repository skill location and `SKILL.md` format; discovery not yet verified in a live client |
| Claude Code | `.claude/agents/`, `.claude/skills/` | Uses the documented project skill and agent locations; discovery not yet verified in a live client |
| Other coding agents | Portable `commands/`, `workflows/`, `templates/` | Manual adaptation required |

## Provider execution status

| Provider path | Status |
|---|---|
| OpenAI-compatible Chat Completions | Implemented with an opt-in stdlib HTTP adapter; mock-tested only, no live endpoint verified |
| Codex CLI | Implemented through non-interactive `codex exec`; CLI/auth verified and one isolated live file-edit task completed |
| Claude Code CLI | Adapter implemented with non-interactive print mode; no local CLI available, so live interface and execution remain unverified |

The project skills can guide Codex and Claude Code when those clients load them. That is separate from the orchestration engine launching or managing those clients as provider processes.

## Using the included skills

- In Codex, invoke a skill by name with `$product-architect`, `$qa-engineer`, or another specialist name.
- In Claude Code, invoke a skill with `/product-architect`, `/qa-engineer`, or another specialist name. Claude Code supports project skills in `.claude/skills/<name>/SKILL.md`; its current documentation describes custom commands as merged into skills.
- In any assistant, ask it to follow a portable playbook such as `commands/plan.md`. The `commands/` directory is framework content; those files are not installed as native slash commands by themselves.

Official references: [Codex skills](https://developers.openai.com/codex/skills) and [Claude Code skills](https://code.claude.com/docs/en/skills).

Client conventions can change. Before claiming compatibility, verify current official documentation and test the files in the exact client version. Do not infer successful integration from directory names alone.
