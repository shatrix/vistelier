# MCP servers: when and how

Every ArtCraft CLI has an MCP server: `APP-cli mcp` speaks JSON-RPC over stdio. It runs headless
with its own in-process document, or connects to the running desktop app.

## When to use MCP instead of CLI scripts

- **CLI scripts (default):** reproducible builds, batch work, anything you will rebuild.
- **MCP:** exploring an unfamiliar app command by command, inspecting a document interactively,
  or driving the user's open app window so they watch it happen. Once a sequence works, write it
  into a script.

## Registering a server

MCP clients take a command plus arguments. **Use absolute paths for roots**: the client's working
directory is not predictable.

Generic JSON (most clients; the top-level key varies, e.g. `mcpServers`, or `servers` in VS Code):

```json
{
  "mcpServers": {
    "wordcraft": {
      "command": "wordcraft-cli",
      "args": ["mcp", "--automation-read-root", "/abs/project", "--automation-write-root", "/abs/project"]
    }
  }
}
```

Claude Code: `claude mcp add wordcraft -- wordcraft-cli mcp --automation-read-root /abs/project --automation-write-root /abs/project`

SolidCraft writes its own client entry: `solidcraft-cli mcp setup --client claude-code|opencode|claude-desktop|cursor [--dry-run]`.
Craft Anything registers itself with `craft-anything-cli setup`.

## Confinement (do this)

- Most servers take `--automation-read-root DIR` and `--automation-write-root DIR` (repeatable).
  Once any root is given, a kind left out grants nothing, so pass both.
- PdfCraft also takes `--root DIR`; MaterialCraft and TextureCraft also accept `--read-root` and
  `--write-root`.
- **PhotoCraft's server has no file access at all without roots.**
- No root flags (the server has the user's own file access): AniCraft, CADCraft, FilmCraft,
  GridCraft, LightCraft. Isolate them (container) when that matters.
- SolidCraft has its own allow-list (the design's folder, folders opened or saved in, `--allow-path
  DIR`); avoid `--allow-any-path`.
- MailCraft: `--files DIR` limits only imported/exported files; its owner gate refuses send, delete,
  accounts, mailbox and settings headless unless `--allow …`. Don't widen it without the user.
- Root flags confine only the headless server; a running app enforces its own settings.

## Connecting to the running app

Start the app with its control channel (`APP --control PORT`), then:

| App | Connect flag |
|---|---|
| CADCraft, DeckCraft, DesignCraft, GridCraft, LightCraft, MailCraft, SoundCraft, VectorCraft, WordCraft, SolidCraft | `mcp --connect PORT` (or HOST:PORT) |
| EffectCraft, MaterialCraft, PhotoCraft, TextureCraft | `mcp --bridge PORT` |
| FilmCraft | `filmcraft-cli --bridge 127.0.0.1:PORT mcp` |
| FigCraft | `mcp --attach PORT` (start the app with the same roots) |
| PdfCraft | no MCP bridge: `pdfcraft-cli ui --control FILE METHOD` |
| AniCraft | no MCP bridge: `anicraft-cli serve` (JSON lines) |

Some commands are UI-only and need the running app; a headless run rejects them and says so.

## Habits

- List the tools/commands first and check a command's parameters before running it.
- VectorCraft: pass `--headless` (otherwise it tries a running app on 127.0.0.1:7979 first).
- PdfCraft and LightCraft expose very many tools: `--compact` gives a core set plus search/call.
- `mcp --help` is not reliable everywhere (some CLIs reject it; SoundCraft starts the server).
  Use the top-level `--help` and the full guide (`artcraft-cli-guide.md`, "Automation and MCP
  reference").
