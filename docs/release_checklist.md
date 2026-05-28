# v0.1.0 Release Checklist

Status: ready for publish after P1 retag.

- [x] Git status clean before release changes.
- [x] `uv sync` passed before release changes.
- [x] `uv run pytest` passed before release changes.
- [x] Executable evals passed before release changes.
- [x] Version references checked for `0.1.0`.
- [x] Docs updated.
- [x] `CHANGELOG.md` updated.
- [x] Release notes updated.
- [x] Six-tool CLI smoke passed in a fresh `MARAG_DATA_DIR`.
- [x] Fresh `MARAG_DATA_DIR` smoke passed.
- [x] Final `uv sync` passed.
- [x] Final `uv run pytest` passed.
- [x] Final executable evals passed.
- [x] Final `git diff --check` passed.
- [x] Release docs committed.
- [x] Tag created locally.
- [x] P1 `get_evidence(id=...)` schema/wrapper blocker fixed.
- [x] Focused wrapper/schema/evidence tests passed after P1 fix.
- [x] Full pytest passed after P1 fix.
- [x] Fresh six-tool CLI smoke passed after P1 fix.
- [x] Local `v0.1.0` tag moved after publish-blocker fix.
- [x] Remote push not performed.

Release tag:

- `v0.1.0`

Final release commit:

- `f04fa34 fix: accept schema id in get_evidence tool`

Remote push:

- Not performed. Push only after explicit owner instruction.
