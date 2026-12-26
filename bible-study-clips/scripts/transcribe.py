"""Write every spoken word, with its time, to a JSON file.

python scripts/transcribe.py recordings/love.mov work/love.words.json
Also writes a readable .txt beside it, used to choose the clips.
"""
import json
import sys
from pathlib import Path

from faster_whisper import WhisperModel


def main(recording, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(recording, word_timestamps=True, vad_filter=True)
    words, lines = [], []
    for seg in segments:
        lines.append(f"[{seg.start:8.1f} - {seg.end:8.1f}] {seg.text.strip()}")
        words += [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()} for w in seg.words]
    if not words:
        sys.exit(f"No speech found in {recording}")
    out.write_text(json.dumps(words, ensure_ascii=False))
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    print(f"{len(words)} words -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
