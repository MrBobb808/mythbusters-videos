"""Download free (CC0) real skies, photoscanned objects and ground textures from polyhaven.com into work/assets.

python scripts/get_assets.py hdri:belfast_sunset_puresky:8k model:boulder_01:2k texture:coast_sand_rocks_02:2k
"""
import json
import subprocess
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "work" / "assets"


def fetch(url, to):
    if not to.exists():
        to.parent.mkdir(parents=True, exist_ok=True)
        part = to.with_name(to.name + ".part")
        subprocess.run(["curl", "-sSf", "--retry", "3", "-A", "blender-script", "-o", str(part), url], check=True)
        part.rename(to)


def inside(folder, name):
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        sys.exit(f"Unsafe file name from the server: {name}")
    return path


for item in sys.argv[1:]:
    kind, name, size = item.split(":")
    files = json.loads(subprocess.run(["curl", "-sSf", "-A", "blender-script", f"https://api.polyhaven.com/files/{name}"],
                                      check=True, capture_output=True, text=True).stdout)
    folder = ASSETS / name
    if kind == "hdri":
        fetch(files["hdri"][size]["hdr"]["url"], folder / f"{name}.hdr")
    elif kind == "model":
        entry = files["gltf"][size]["gltf"]
        fetch(entry["url"], folder / f"{name}.gltf")
        for path, part in entry["include"].items():
            fetch(part["url"], inside(folder, path))
    else:
        for label, key in (("color", "Diffuse"), ("normal", "nor_gl"), ("rough", "Rough")):
            fetch(files[key][size]["jpg"]["url"], folder / f"{label}.jpg")
    print(name)
