"""Render a Blender world as a vertical background video.

python scripts/render_world.py worlds/NAME.py work/NAME.mp4
python scripts/render_world.py worlds/NAME.py work/look.png --still --at 12.5   # one frame, to check the look

A world is a Python file with build(scene), which creates everything and sets scene.camera. There are two kinds:

- A journey has DURATION (seconds) and at(scene, t), which moves the camera and everything else to
  where it should be t seconds into the clip.
- Without those, the camera drifts side to side and ends where it began, giving an 8-second loop that
  repeats behind a clip of any length. It may have animate(scene, phase), phase 0 to 1, for moving parts.

Finished frames are kept in work/frames/NAME, so a stopped render carries on where it left off.
Delete that folder after changing the world.
"""
import argparse
import importlib.util
import math
import subprocess
from pathlib import Path

import bpy
import addon_utils  # only importable once bpy is loaded

LOOP_SECONDS = 8
RENDER_FPS = 15  # smoothed to 30 afterwards, which halves the render time


def use_nvidia(scene):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        if prefs.get_devices_for_type(kind):
            prefs.compute_device_type = kind
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return
    raise SystemExit("Blender finds no NVIDIA graphics card on this computer.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("world")
    p.add_argument("out")
    p.add_argument("--still", action="store_true")
    p.add_argument("--at", type=float, default=0, help="seconds, with --still")
    p.add_argument("--drift", type=float, default=0.25, help="how far a loop's camera moves, in metres")
    p.add_argument("--nvidia", action="store_true", help="render on an NVIDIA card, at full size and higher quality")
    p.add_argument("--from", type=float, default=0, dest="start", help="seconds: render only part of a journey")
    p.add_argument("--to", type=float)
    p.add_argument("--width", type=int, default=540)
    p.add_argument("--samples", type=int, default=12)
    p.add_argument("--fps", type=int, default=RENDER_FPS, help="30 gives true motion; less is smoothed up to 30")
    a = p.parse_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("cycles")
    scene = bpy.context.scene
    spec = importlib.util.spec_from_file_location("world", a.world)
    world = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(world)
    world.build(scene)
    journey = hasattr(world, "DURATION")

    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = (1080, 1920) if a.nvidia else (a.width, a.width * 16 // 9)
    r.use_persistent_data = True
    scene.cycles.device = "CPU"
    scene.cycles.samples = 128 if a.nvidia else a.samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6 if a.nvidia else 3
    scene.cycles.sample_clamp_indirect = 3
    if a.nvidia:
        use_nvidia(scene)

    seconds = world.DURATION if journey else LOOP_SECONDS
    x0 = scene.camera.location.x

    def pose(t):
        if journey:
            # Set the frame before and after too, so fast things blur as they do on a real camera.
            moving = getattr(world, "o", {}).get("blur", [])
            for step in (-1, 1, 0) if moving else (0,):
                world.at(scene, max(0, t + step / a.fps))
                for ob in moving:
                    ob.keyframe_insert("location", frame=10 + step)
                    ob.keyframe_insert("rotation_euler", frame=10 + step)
            if moving:
                r.use_motion_blur, r.motion_blur_shutter = True, 0.5
                scene.frame_set(10)
            return
        scene.camera.location.x = x0 + a.drift * math.sin(2 * math.pi * t / LOOP_SECONDS)
        if hasattr(world, "animate"):
            world.animate(scene, t / LOOP_SECONDS)

    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.still:
        pose(a.at)
        r.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        return

    frames = out.parent / "frames" / out.stem
    frames.mkdir(parents=True, exist_ok=True)
    end = (a.to or seconds) if journey else seconds
    first = round(a.start * a.fps)
    for i in range(first, math.ceil(end * a.fps)):
        frame = frames / f"{i:05d}.png"
        if frame.exists():
            continue
        pose(i / a.fps)
        part = frames / "part.png"  # renamed when complete, so a stopped render leaves no half frame
        r.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        part.rename(frame)

    smooth = "" if a.fps == 30 else "minterpolate=fps=30:mi_mode=mci,"
    # A loop is played three times and the middle pass kept, which hides the join.
    trim = "" if journey else f"trim={LOOP_SECONDS}:{2 * LOOP_SECONDS},setpts=PTS-STARTPTS,"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *([] if journey else ["-stream_loop", "2"]),
                    "-framerate", str(a.fps), "-start_number", str(first), "-i", str(frames / "%05d.png"),
                    "-vf", f"{smooth}{trim}scale=1080:1920:flags=lanczos,format=yuv420p",
                    "-c:v", "libx264", "-crf", "16", str(out)], check=True)
    print(out)


if __name__ == "__main__":
    main()
