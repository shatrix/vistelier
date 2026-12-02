# Contributing

Vistelier is a self-contained Agent Skill plus a stdlib-only Python CLI. Read
[AGENTS.md](AGENTS.md) before changing it.

## Requirements

- Python 3.10 or newer.
- POSIX `sh`; the repository's checks run it under `dash`.
- No third-party Python packages.

## Before a pull request

Run the full check:

```sh
sh scripts/check.sh
```

It runs the unit tests, checks the shell scripts, compiles every skill `.py`, checks for
symlinks, checks the forbidden-word rule and confirms the bundled ArtCraft skill is present.

## Rules that matter

- Keep `skills/vistelier/` self-contained. It must not read files outside the skill folder and
  must not use symlinks.
- Keep the CLI contract: every `vst.py` subcommand prints exactly one JSON object on stdout.
- Do not add generative AI image, video, voice or music features, flags, config keys or prompts.
- Do not add third-party assets unless they are CC0, public domain or compatible open-licence
  material, and record the source and licence.
- Examples and fixtures use neutral names such as “Example Project”.
- Commit messages describe the change. Do not add `Co-Authored-By:` or other attribution lines.

## Pull requests

Keep a pull request focused. Explain the user-visible change, the checks you ran and anything
you could not test. For a new package or a new CLI command, include a test and update the
relevant reference in `skills/vistelier/references/` and `CHANGELOG.md`.

For security reports, see [SECURITY.md](SECURITY.md).
