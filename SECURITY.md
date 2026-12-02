# Security

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private vulnerability
reporting on this repository, or email the maintainer at
[sherif.e.mousa@gmail.com](mailto:sherif.e.mousa@gmail.com).

Include the affected version, the command or file involved, and a minimal reproduction. Do not
include real credentials, private keys or client data.

## Scope

Vistelier runs locally and writes only inside its workspace, except for the explicitly approved
`apply run` step. Its installer copies skills and edits marked instruction blocks. Relevant
areas include:

- command injection or path traversal in `vst.py`, `install.sh` or the skill scripts;
- writes outside the workspace or an approved apply target;
- leaks of local paths, secrets or project data into generated files;
- remote requests that bypass the local-only capture and render rules.

The ArtCraft applications are separate projects; report vulnerabilities in those applications to
their own maintainers.
