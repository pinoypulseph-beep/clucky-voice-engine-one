"""Generate a project offline or in a manually dispatched cloud workflow.
Outputs per-line WAVs and a project JSON with embedded clips for any studio PC.
No paid API; any hosting/compute limits are the caller's responsibility.
"""
import argparse
import base64
import json
import math
import pathlib
import tempfile

import subprocess
import wave
import vox_bridge

RATE = 24000
CAST_DEFAULTS = vox_bridge.DESIGNS

def synth(text, speaker, mood, strength, cast, cache):
    src = vox_bridge.synth_file(text, speaker, mood, max(0,min(2,strength)), cast, cache)
    return subprocess.check_output(["ffmpeg","-v","error","-i",str(src),"-ac","1","-ar",str(RATE),"-f","s16le","pipe:1"])

def pcm_to_wav(pcm, path):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm)

ROOT = pathlib.Path(__file__).resolve().parent

def run_batch(proj, output):
    if not isinstance(proj, dict):
        raise ValueError("Upload a Clucky Studio project JSON.")
    lines = proj.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 15:
        raise ValueError("Cloud batch supports 1–15 dialogue lines per run.")
    cast = proj.get("castVoices") or {}
    if not isinstance(cast, dict):
        raise ValueError("Invalid castVoices")
    for line in lines:
        if not isinstance(line, dict) or line.get("speaker") not in CAST_DEFAULTS:
            raise ValueError("Invalid line character")
        if len(str(line.get("say") or line.get("text") or "")) > 600:
            raise ValueError("Each dialogue line must be 600 characters or shorter.")
    output = pathlib.Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="clucky-batch-") as td:
        for i, line in enumerate(lines, 1):
            if line.get("audio") or line.get("voiceMode") == "silent":
                continue
            text = str(line.get("say") or line.get("text") or "").strip()
            if not text:
                continue
            print(f"Generating line {i}/{len(lines)} ({line['speaker']})", flush=True)
            pcm = synth(text, line["speaker"], line.get("mood", "neutral"),
                               float(line.get("strength", 1)), cast, td)
            if not pcm or len(pcm) > 30 * RATE * 2:
                raise ValueError(f"Line {i} is empty or exceeds 30 seconds. Shorten it.")
            filename = f"{i:02d}-{line['speaker']}.wav"
            wav = output / filename
            pcm_to_wav(pcm, wav)
            line["audio"] = base64.b64encode(wav.read_bytes()).decode("ascii")
            line["audioName"] = f"VoxCPM2 — {filename}"
            line["duration"] = round(len(pcm) / (2 * RATE), 3)
        proj["engine"] = "voxcpm2"
        result = output / "voiced-project.json"
        result.write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved {result.name}; open it in the studio (embedded audio clips take precedence).", flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=pathlib.Path, default=ROOT / "samples" / "emergency-fund.json")
    ap.add_argument("--output", type=pathlib.Path, default=ROOT / "voice-output")
    args = ap.parse_args()
    run_batch(json.loads(args.project.read_text(encoding="utf-8")), args.output)
