# Vistelier: rules for changing this kit

Vistelier is an Agent Skill (`skills/vistelier/`) plus a stdlib-only Python CLI. The design
document is `docs/design.md`.

## Global constraints

- Python >= 3.10, stdlib only; POSIX `sh` scripts must pass `sh -n` under `dash`.
- The skill is self-contained: nothing under `skills/vistelier/` links to or reads files outside
  it, and there are no symlinks. Relative links between its own files only.
- `SKILL.md` front matter: `name: vistelier` (matches the folder) and a `description` under
  1024 characters. `SKILL.md` stays under 250 lines.
- No generative AI media, ever. No code path, flag, config key or doc text offers image, video,
  voice or music generation, or writes prompts for outside generators.
- Nothing from any earlier client project. Every example, fixture, name, rule and test is
  generic and new. Example content uses neutral names ("Example Project", "Headline").
- FigCraft is the UI design tool, never Figma. Outside assets: CC0 or public domain only.
- Vistelier writes only inside its workspace folder (`brand/`, or `vistelier/` as the fallback).
  The one exception is `vst.py apply run`: after the kit is approved and the client says yes
  to the exact diff, it copies prepared files into the product, with a backup and undo. The
  installer writes only the skill copies and the marked instruction blocks. Never edit product
  code by hand, never run `git commit` in a client project.
- CLI contract: every `vst.py` subcommand prints exactly one JSON object on stdout:
  `{"ok": true, ...}` with exit 0, or `{"ok": false, "error": "<plain sentence>"}` with exit 1.
  `check`, `lint`, `qa`, `audit`, `export launch`, `brand check`, `kit check` and `package check` are reports: they print
  `"ok": true` and exit 1 when they find problems.
  No tracebacks on expected errors.
- Generated files are deterministic: sorted keys, `indent=2`, a trailing newline, no timestamps
  except in records (`records/*`), which use ISO dates `YYYY-MM-DD`.
- Licence Apache-2.0; Linux first (Ubuntu/Debian x86_64).

## Working rules

- Run every command before documenting it.
- Record the tested version (tool and version) next to any documented command.
- Tests: `python3 -m unittest discover -s tests -t .` from the repo root.

## Commits

- Commit messages describe the change only. **Never add `Co-Authored-By:` lines**, "Generated
  with" lines, or any other attribution or mention of an AI agent, model or tool. This applies to
  every commit in this repository, by any agent or person.

## Quick checks

- `sh scripts/check.sh` runs the unit tests, `sh -n install.sh`, a compile of every skill `.py`,
  the no-symlink check and the forbidden-word check, and stops at the first failure.
  Tested with Python 3.14.4 and dash 0.5.12-12ubuntu3.
