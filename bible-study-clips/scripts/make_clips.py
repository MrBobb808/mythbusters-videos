"""Cut the clips in a plan, remove the green, and put the speaker in the world.

python scripts/make_clips.py plans/love.json            # every clip in the plan
python scripts/make_clips.py plans/love.json --only love-01-short-description
python scripts/make_clips.py plans/love.json --draft    # allowed before the channel name is set
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30


def probe(path, entries):
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entries,
                           "-of", "csv=p=0", str(path)], check=True, capture_output=True, text=True).stdout.strip()


def find_green(recording, at, crop):
    """Median colour of the green pixels in one frame."""
    vf = (f"crop={crop}," if crop else "") + "scale=320:320"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(recording), "-frames:v", "1",
                          "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], check=True, capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(int)
    green = px[(px[:, 1] > 60) & (px[:, 1] > 1.25 * px[:, 0]) & (px[:, 1] > 1.25 * px[:, 2])]
    if len(green) < 0.1 * len(px):
        sys.exit(f"No green screen found at {at}s in {recording}. Set speaker.green in the plan, e.g. \"0x2f9e44\".")
    return "0x%02x%02x%02x" % tuple(int(v) for v in np.median(green, axis=0))


def stamp(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def clean(text):
    return text.replace("\\", "").replace("{", "(").replace("}", ")")


def caption_lines(words, segments, fixes):
    """Words inside the kept segments, moved to clip time, in groups of up to four."""
    groups, offset = [], 0.0
    for a, b in segments:
        group, first = [], len(groups)
        for w in words:
            if not a <= (w["start"] + w["end"]) / 2 < b:
                continue
            bare = w["word"].strip(".,!?;:")
            text = w["word"].replace(bare, fixes[bare]) if bare in fixes else w["word"]
            start, end = max(w["start"], a) - a + offset, min(w["end"], b) - a + offset
            if group and (len(group) == 4 or start - group[-1][1] > 0.6):
                groups.append(group)
                group = []
            group.append((start, end, text))
            if text[-1:] in ".?!":
                groups.append(group)
                group = []
        if group:
            groups.append(group)
        # Join a word left alone to the caption before it, unless that ended a sentence.
        for i in range(len(groups) - 1, first, -1):
            if len(groups[i]) == 1 and groups[i - 1][-1][2][-1] not in ".?!":
                groups[i - 1] += groups.pop(i)
        offset += b - a
    return [(g[0][0], g[-1][1], " ".join(t for _, _, t in g)) for g in groups]


def write_ass(path, captions, title, spoken, total, settings, caption_bottom):
    style = "Inter,{size},&H00FFFFFF,&H00FFFFFF,&H00201008,&H80000000,-1,0,0,0,100,100,0,0,1,{edge},2,{align},90,90,{margin},1"
    # Margins keep text clear of Instagram's own buttons and caption at the bottom and top.
    out = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
           "[V4+ Styles]",
           "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,"
           "StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
           "Style: Caption," + style.format(size=76, edge=6, align=2, margin=caption_bottom),
           "Style: Title," + style.format(size=68, edge=5, align=8, margin=260),
           "Style: End," + style.format(size=78, edge=5, align=5, margin=0), "",
           "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]

    def add(style_name, a, b, text):
        out.append(f"Dialogue: 0,{stamp(a)},{stamp(b)},{style_name},,0,0,0,,{text}")

    if title:
        add("Title", 0, min(4, spoken), "{\\fad(0,300)}" + clean(title))
    for i, (a, b, text) in enumerate(captions):
        nxt = captions[i + 1][0] if i + 1 < len(captions) else spoken
        add("Caption", a, min(max(b, a + 0.3) + 0.25, max(nxt, a + 0.05), spoken), clean(text))
    channel = settings["youtube_channel_name"]
    add("End", spoken + 0.2, total, "{\\fad(250,0)}" + clean(settings["end_card_line"])
        + ("\\N\\N{\\fs110}" + clean(channel) if channel else ""))
    path.write_text("\n".join(out) + "\n")


def over_time(keys):
    """An ffmpeg expression that eases through [[seconds, value], ...]."""
    expr = str(keys[-1][1])
    for (a, u), (b, v) in reversed(list(zip(keys, keys[1:]))):
        k = f"((t-{a})/{b - a:.3f})"
        expr = f"if(lt(t,{b}),{u}+({v - u:.4f})*{k}*{k}*(3-2*{k}),{expr})"
    return expr


def make(plan, clip, settings, words, draft):
    recording = ROOT / plan["recording"]
    # [[0, world], [seconds into the clip, next world], ...]
    worlds = clip.get("worlds") or [[0, plan["world"]]]
    sp = {"height": 0.72, "center_x": 0.5, "crop": None, "green": None, "key_low": 0.15, "key_high": 0.5, "grade": None, "wrap": 0, "grain": 0,
          **plan.get("speaker", {}), **clip.get("speaker", {})}
    # Optional [[seconds, height, center_x], ...] so he moves through the world with the camera.
    move = sp.get("move") or [[0, sp["height"], sp["center_x"]]]
    tall = max(h for _, h, _ in move)
    size = over_time([[t, round(h / tall, 4)] for t, h, _ in move])
    center = over_time([[t, x] for t, _, x in move])
    segs = clip["segments"]
    length = float(probe(recording, "format=duration"))
    for a, b in segs:
        if not 0 <= a < b <= length + 0.1:
            sys.exit(f"{clip['name']}: segment {a}-{b} is outside the recording (0-{length:.1f})")
    spoken = sum(b - a for a, b in segs)
    total = spoken + settings["end_card_seconds"]
    if abs(total - settings["clip_seconds"]) > 15:
        print(f"note: {clip['name']} runs {total:.0f}s; the target is about {settings['clip_seconds']}s")

    green = sp["green"] or find_green(recording, (segs[0][0] + segs[0][1]) / 2, sp["crop"])
    ass = ROOT / "work" / f"{clip['name']}.ass"
    ass.parent.mkdir(exist_ok=True)
    write_ass(ass, caption_lines(words, segs, plan.get("caption_fixes", {})), clip.get("title"), spoken, total, settings,
              plan.get("caption_bottom", 470))

    cmd = ["ffmpeg", "-v", "error", "-y"]
    for _, world in worlds:
        cmd += ["-stream_loop", "-1", "-t", f"{total}", "-i", str(ROOT / world)]
    for a, b in segs:
        cmd += ["-ss", str(a), "-t", str(b - a), "-i", str(recording)]
    n = len(segs)
    crop = f"crop={sp['crop']}," if sp["crop"] else ""
    parts = [f"[{i}:v]fps={FPS},setpts=PTS-STARTPTS[v{i}];"
             # A 30 ms fade at each cut stops clicks.
             f"[{i}:a]aresample=48000,asetpts=PTS-STARTPTS,afade=t=in:d=0.03,"
             f"afade=t=out:st={max(0, b - a - 0.03):.3f}:d=0.03[a{i}]" for i, (a, b) in enumerate(segs, len(worlds))]
    parts.append("".join(f"[v{i}][a{i}]" for i in range(len(worlds), len(worlds) + n)) + f"concat=n={n}:v=1:a=1[sv][sa]")
    # Key on how far green rises above red and blue. Unlike ffmpeg's chromakey, this keeps
    # black hair, white shirts and grey solid. The same comparison removes green spill.
    rgb = [int(green[i:i + 2], 16) for i in (2, 4, 6)]
    excess = rgb[1] - max(rgb[0], rgb[2])
    low, high = sp["key_low"] * excess, sp["key_high"] * excess
    parts.append(f"[sv]{crop}scale=-2:{int(H * tall) // 2 * 2}:flags=lanczos,format=gbrp,"
                 "extractplanes=r+g+b[r][g][b];[g]split[g1][g2];[b]split=3[b1][b2][b3];[r]split=3[r1][r2][r3];"
                 "[b1][r1]blend=all_mode=lighten[m1];"
                 f"[g1][m1]blend=all_mode=subtract,lut=c0='clip(({high:.2f}-val)/({high - low:.2f})*255,0,255)'[matte];"
                 "[b3][r3]blend=all_mode=average[limit];"
                 "[g2][limit]blend=all_mode=darken[g3];[g3][b2][r2]mergeplanes=0x001020:gbrp"
                 f"{',' + sp['grade'] if sp['grade'] else ''}[despilled];"
                 f"[despilled][matte]alphamerge,format=yuva420p,fade=t=out:st={spoken - 0.4:.3f}:d=0.4:alpha=1[speaker]")
    parts.append(f"[0:v]fps={FPS},scale={W}:{H}[w0]")
    for i, (at, _) in enumerate(worlds[1:], 1):  # each new world fades in over the last
        parts.append(f"[{i}:v]fps={FPS},scale={W}:{H},format=yuva420p,fade=t=in:st={at}:d=0.8:alpha=1[n{i}];"
                     f"[w{i - 1}][n{i}]overlay[w{i}]")
    parts.append(f"[w{len(worlds) - 1}]colorlevels=romax=0.5:gomax=0.5:bomax=0.5:enable='gte(t,{spoken:.3f})'[bg]")
    place = f"overlay=x='{W}*({center})-w/2':y=H-h:eof_action=pass"
    parts.append(f"[speaker]scale=w='2*trunc(iw*({size})/2)':h='2*trunc(ih*({size})/2)':eval=frame:flags=bicubic[mover]")
    if sp["wrap"]:  # light from the world spills over his edges, as it would on a real set
        parts.append("[mover]split[m1][m2];[bg]split=3[bg1][bg2][bg3];"
                     f"[bg1][m1]{place}[scene];[bg3]drawbox=c=black:t=fill,format=yuva420p,colorchannelmixer=aa=0[empty];"
                     f"[empty][m2]{place}:format=auto,alphaextract,split[a1][a2];[a2]gblur=sigma=22[soft];"
                     f"[a1][soft]blend=all_expr='A*(255-B)/255*{sp['wrap']}'[edge];"
                     "[bg2]gblur=sigma=30[haze];[haze][edge]alphamerge[light];[scene][light]overlay[joined]")
    else:
        parts.append(f"[bg][mover]{place}[joined]")
    grain = f"noise=alls={sp['grain']}:allf=t," if sp["grain"] else ""
    # Captions are burnt in; paths are relative because ffmpeg treats ':' and '\\' in filters specially.
    parts.append(f"[joined]{grain}ass=work/{ass.name},format=yuv420p[v]")
    parts.append(f"[sa]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:{total}[a]")
    finished = ROOT / "finished"
    finished.mkdir(exist_ok=True)
    out = finished / f"{clip['name']}{'-DRAFT' if draft else ''}.mp4"
    cmd += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", "-t", f"{total}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, cwd=ROOT)
    print(f"{out}  ({total:.1f}s, green {green})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("plan")
    p.add_argument("--only")
    p.add_argument("--draft", action="store_true")
    a = p.parse_args()
    settings = json.loads((ROOT / "settings.json").read_text())
    if not settings["youtube_channel_name"] and not a.draft:
        sys.exit("youtube_channel_name in settings.json is not set, so clips cannot point to the channel. "
                 "Set it, or use --draft for a test.")
    plan = json.loads(Path(a.plan).read_text())
    words = json.loads((ROOT / plan["transcript"]).read_text())
    clips = [c for c in plan["clips"] if a.only in (None, c["name"])]
    if not clips:
        sys.exit("No clip in the plan has that name.")
    for clip in clips:
        make(plan, clip, settings, words, a.draft)


if __name__ == "__main__":
    main()
