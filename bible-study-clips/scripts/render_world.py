"""Render a Blender world as a short, seamless, vertical background loop.

python scripts/render_world.py worlds/fathers_house_sample.py work/fathers_house_sample.mp4
python scripts/render_world.py worlds/fathers_house_sample.py work/preview.png --still

A world is a Python file with build(scene) that creates the objects, lights and a
camera set as scene.camera. The camera drifts gently side to side and ends where it
began, so the loop can run behind a clip of any length. A world with moving parts also has
animate(scene, phase), where phase runs 0 to 1 and the end must match the start.
"""
import argparse
import importlib.util
import math
import subprocess
import tempfile
from pathlib import Path

import bpy
import addon_utils  # only importable once bpy is loaded

LOOP_SECONDS = 8
RENDER_FPS = 15  # smoothed to 30 afterwards; the drift is slow, so this halves the render time


def main():
    p = argparse.ArgumentParser()
    p.add_argument("world")
    p.add_argument("out")
    p.add_argument("--still", action="store_true", help="one frame only, to check the look")
    p.add_argument("--drift", type=float, default=0.25, help="how far the camera moves, in metres")
    a = p.parse_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("cycles")
    scene = bpy.context.scene
    spec = importlib.util.spec_from_file_location("world", a.world)
    world = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(world)
    world.build(scene)

    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = 540, 960
    r.use_persistent_data = True
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.still:
        r.filepath = str(out.resolve())
        bpy.ops.render.render(write_still=True)
        return

    frames = LOOP_SECONDS * RENDER_FPS
    cam = scene.camera
    x0 = cam.location.x
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(frames):
            cam.location.x = x0 + a.drift * math.sin(2 * math.pi * i / frames)
            if hasattr(world, "animate"):
                world.animate(scene, i / frames)
            r.filepath = f"{tmp}/{i:04d}.png"
            bpy.ops.render.render(write_still=True)
        # Play the loop three times, smooth it, keep the middle pass: that hides the join.
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-stream_loop", "2", "-framerate", str(RENDER_FPS),
             "-i", f"{tmp}/%04d.png",
             "-vf", f"minterpolate=fps=30:mi_mode=mci,trim={LOOP_SECONDS}:{2 * LOOP_SECONDS},"
                    "setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos,format=yuv420p",
             "-c:v", "libx264", "-crf", "16", str(out)], check=True)
    print(out)


if __name__ == "__main__":
    main()
