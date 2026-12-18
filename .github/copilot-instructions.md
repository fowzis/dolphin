# Copilot instructions

Read `AGENTS.md` at the repository root before making changes. It is the project memory and contains the architecture, conventions, validation commands, and known project notes.

When modifying this repository:

- Work within the existing Home Assistant custom-integration structure.
- Prefer focused changes that preserve existing config-entry, coordinator, API, and entity behavior.
- Keep API concerns in `custom_components/dolphin/API/` and entity concerns in platform modules.
- Use repository constants and existing async patterns.
- Validate changed Python files with `python -m py_compile`.
- Do not introduce a test framework or dependency setup unless the task requires it.
