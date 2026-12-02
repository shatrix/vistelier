# Third-party notices

Vistelier itself is licensed under Apache-2.0; see `LICENSE`.

## ArtCraft agent kit

`skills/artcraft` is a bundled copy of the ArtCraft agent skill from
<https://github.com/shatrix/artcraft-agent-kit>, pinned in `vendor/artcraft.json`.

- Source: <https://github.com/shatrix/artcraft-agent-kit>
- Commit: `589abafda1d6b8b02997d2a001f7cefca6dd5731`
- Licence: Apache-2.0

The ArtCraft applications themselves are separate projects under their own licences. The
installer in `skills/artcraft/scripts/install.sh` installs or updates those applications from
their upstream releases.

## Fonts and other assets

The font files under `tests/fixtures/fonts/` are tiny synthetic test files, not usable fonts.
Runtime font downloads are limited to the open-licence families listed in
`skills/vistelier/references/library/fonts.json`; the licence for each downloaded family is
recorded in the generated workspace.

Other visual assets in this repository are original Vistelier material or are covered by the
licence notice in the file that introduced them.
