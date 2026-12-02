"""The ten project types and the signals that hint at each one."""

TYPES = ("saas", "mobile", "desktop", "oss", "game", "ecommerce", "physical", "personal",
         "agency", "media")

# Signal = (kind, pattern, weight). Kinds:
#   file     a file name (case-insensitive, wildcards allowed) anywhere in the project
#   dir      a folder name anywhere in the project
#   dep      a dependency name in a manifest (whole name)
#   keyword  a word or phrase in the README or a manifest (case-insensitive)
Signal = tuple[str, str, int]

SIGNALS: dict[str, list[Signal]] = {
    "saas": [("dep", d, 3) for d in ("next", "react", "express", "django", "rails")]
            + [("keyword", k, 1) for k in ("dashboard", "saas", "platform")],
    "mobile": [("dir", "android", 3), ("dir", "ios", 3), ("file", "pubspec.yaml", 3),
               ("dep", "react-native", 3), ("dep", "expo", 3)],
    "desktop": [("dep", "electron", 3), ("dep", "tauri", 3), ("dir", "src-tauri", 3)],
    "oss": [("file", "CONTRIBUTING.md", 3), ("file", "CODE_OF_CONDUCT.md", 3),
            ("keyword", "library", 1), ("keyword", "open source", 1)],
    "game": [("file", "project.godot", 3), ("dir", "ProjectSettings", 3)]
            + [("dep", d, 3) for d in ("phaser", "pygame", "bevy", "three", "pixi.js",
                                       "babylonjs", "@babylonjs/core", "excalibur", "kaboom")]
            + [("keyword", k, 1) for k in ("game", "arcade", "racing")],
    "ecommerce": [("dep", d, 3) for d in ("stripe", "@shopify", "medusa")]
                 + [("keyword", k, 1) for k in ("shop", "store", "cart")],
    "physical": [("file", "*.step", 3), ("file", "*.stl", 3), ("file", "*.kicad_pro", 3),
                 ("keyword", "hardware", 1), ("keyword", "device", 1)],
    "personal": [("keyword", k, 1) for k in ("portfolio", "about me", "my work")],
    "agency": [("keyword", k, 1) for k in ("agency", "consulting", "our clients")],
    "media": [("keyword", k, 1) for k in ("podcast", "newsletter", "episode", "channel")],
}
