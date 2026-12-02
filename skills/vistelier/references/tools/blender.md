# Blender (headless)

Tested here: Blender 5.0.1 (`blender --version`; checked: render, `.blend` render, 3-frame range, glTF export), Linux, no display. Detected as tool `blender`.
Use it for 3D modelling, 3D renders and motion work when the ArtCraft apps in the routing table
are not installed. It is a fallback, never the first choice for those capabilities.

Always pass `-b` (no window) and `--factory-startup` (ignore the user's own add-ons and settings),
and use absolute output paths in your own scripts and commands (a `//` path means "next to the
`.blend` file" and fails when no file is saved). Examples use `/abs/...` for such paths.

```sh
# version check, the same call env detection makes (first line: "Blender 5.0.1")
blender --version

# run a script on an empty scene; the script builds, renders and exports
blender -b --factory-startup --python build_scene.py

# one expression, for quick checks
blender -b --factory-startup --python-expr "import bpy; print(bpy.app.version_string)"

# render frame 1 of an existing file to PNG: output is <prefix>NNNN.png
blender -b /abs/scene.blend -o /abs/render_#### -F PNG -x 1 -f 1

# render frames 1 to 48
blender -b /abs/scene.blend -o /abs/frames/f_#### -F PNG -x 1 -s 1 -e 48 -a
```

Inside a script, these ran here without errors:

```python
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)       # start from nothing
bpy.ops.mesh.primitive_cube_add()
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 320, 240
sc.render.filepath = "/abs/path/out.png"               # absolute
bpy.ops.render.render(write_still=True)                # needs a camera in the scene
bpy.ops.export_scene.gltf(filepath="/abs/path/model.glb")
```

The glTF export writes the file and also logs a Draco "library could not be found" line; the
`.glb` is still written.

Notes
- Blender 5.0 lists one render engine here, `BLENDER_EEVEE`; it rendered in background mode.
- `-o`, `-F` and `-f` must come after the `.blend` file; `-a` renders the whole frame range.
- Arguments after `--` are ignored by Blender and left for your script (`sys.argv`).
- Check the result: the files exist, are not empty and have the expected pixel size.
