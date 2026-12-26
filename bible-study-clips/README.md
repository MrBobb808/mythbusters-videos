# Bible study clips (Instagram)

Turns Gary's existing full-length Bible study recordings, filmed in front of a green screen, into
vertical clips of about 60 seconds, with a Blender world behind him that illustrates the point.

**Separate from Bible MythBusters.** These clips never go to the MythBusters channel or its folders
(`videos/`, `longform/`, `sheets/`, `layer-sheets/`). Nothing here posts anywhere: Gary downloads the
finished clips and posts them on Instagram himself. Each clip ends by pointing to the YouTube channel
that has the full teaching.

**This repository is public.** Recordings, transcripts and finished clips are ignored by git and must
not be committed. Hand finished clips to Gary directly.

## Making clips from one recording

Run from this folder, in a Python 3.13 environment with `pip install -r requirements.txt`. It also needs `ffmpeg`.

1. Put the recording in `recordings/`, e.g. `recordings/love.mov`.
2. `python scripts/transcribe.py recordings/love.mov work/love.words.json`
3. Read `work/love.words.txt` and choose the moments. Each clip makes one complete point, opens on a
   strong line and is not cut so that it changes what he meant. `segments` can skip pauses and asides.
4. Copy `plans/EXAMPLE.json` to `plans/love.json` and fill it in. Check Scripture names and references
   against the audio; put corrections in `caption_fixes`.
5. Build the world: a file in `worlds/` with `build(scene)`. Check it with `--still`, then render it:
   `python scripts/render_world.py worlds/NAME.py work/NAME.mp4`. The aim is a journey: he
   travels through the world with the camera, and what he says happens around him on the word. See
   `worlds/forgiveness_journey.py` for the story beats, and `worlds/forgiveness_sea_realistic.py` for the look
   Gary wants: hyper realistic, never blocky or choppy. Its times are clip times, so settle the `segments` first. A simpler world
   can be an 8-second loop, like `worlds/fathers_house_sample.py`.
6. `python scripts/make_clips.py plans/love.json`. Clips land in `finished/`, 1080x1920.
7. Watch every clip through before handing it over.

`speaker` in the plan sets his size and position, and crops out anything beyond the edge of the green
screen (`"crop": "width:height:x:y"`). If he looks see-through, raise `key_low`; if green remains, lower `key_high`.
`grade` is an ffmpeg colour filter that takes out the tint the screen throws on him. `caption_bottom` is the
captions' height from the bottom, in pixels. `move` is `[[seconds, height, center_x], ...]`,
which slides him gently as the camera travels. A clip can also change world:
`"worlds": [[0, "work/A.mp4"], [41.6, "work/B.mp4"]]`, timed in seconds into the clip.

**The realistic look** comes from real material: a photographed 360° sky that also lights the scene, photoscanned
rocks and sand (all free from polyhaven.com, fetched by `scripts/get_assets.py`), Blender's ocean simulation,
motion blur, and a true 30 frames a second (`--fps 30 --width 720`). `wrap` and `grain` in the plan's `speaker`
let the world's light spill over his edges and put one film grain over everything.

Rendering without a graphics card takes about an hour for a one-minute journey, at half size and then enlarged.
On a computer with an NVIDIA card, add `--nvidia` for full size and higher quality (written, not yet tried).

Ask for the original video file. A phone screen recording works, but the picture is small and the Photos
app's buttons have to be cut around.

## Not decided yet

- **The YouTube channel's name.** `youtube_channel_name` in `settings.json` is empty, and clips will not
  build without it except as `--draft`.
- **Reusable worlds.** One idea is three or four 3D sets (temple courtyard, hillside, starry night) swapped
  in as needed; the other is a world made for each topic. The scripts work either way.
  The journey in `worlds/` was made for the first draft clip, on forgiveness.
