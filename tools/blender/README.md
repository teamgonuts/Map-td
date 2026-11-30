# Blender asset pipeline (headless)

Needs Python 3.13 and the `bpy` 5.x wheel (Blender as a Python module); no Blender install or GPU required.

    python3.13 -m venv ~/.venvs/bpy && ~/.venvs/bpy/bin/pip install bpy==5.3.0
    ~/.venvs/bpy/bin/python tools/blender/build_models.py   # -> assets/models/<name>.glb (6 models, +Y up, facing +Z)
    ~/.venvs/bpy/bin/python tools/blender/render_sheet.py   # -> assets/renders/character_sheet.png + assets/sprites/<name>.png

`build_models.py [name ...]` rebuilds only the named models. Models are pure code: edit the builder functions and `MATERIALS`.
`render_sheet.py` renders the exported .glb files with Cycles (CPU, 64 samples, OpenImageDenoise), about 1.5 min on 4 cores.
