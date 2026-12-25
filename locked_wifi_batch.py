"""One-off approved public rendering job; only fictional cast references and episode dialogue."""
import base64, hashlib, json, pathlib, wave, time
import vox_worker
ROOT = pathlib.Path(__file__).resolve().parent
job = json.loads((ROOT / "jobs/wifi-approved.json").read_text(encoding="utf-8"))
hashes = {
    "clucky": "b0b2666dd4e844dd69f01a9aa7a51a6feb827e3e7531adf264ea43ebd5221726",
    "mrs": "430403bf0a0751c4029f8368d368467b3cb389038bd2ce36c2d1ed733b0e9142",
    "jr": "a457403a97588bf12ae6ec0fb9ad5e91fb125a40967427ebe7fdf62e0adc3b53",
}
refs = ROOT / "fixed-cast"
refs.mkdir(exist_ok=True)
for speaker, expected in hashes.items():
    raw = base64.b64decode(job["cast"][speaker], validate=True)
    assert hashlib.sha256(raw).hexdigest() == expected, speaker
    (refs / (speaker + ".wav")).write_bytes(raw)
out = ROOT / "voice-output"
out.mkdir(exist_ok=True)
identities = {"clucky": "Adult Filipino father", "mrs": "Adult Filipina mother", "jr": "Mischievous youthful Filipino character"}
moods = {"scared":"startled and worried", "smug":"dryly amused", "confused":"puzzled", "neutral":"matter-of-fact", "happy":"cheerful", "angry":"firm and exasperated", "excited":"excited", "surprised":"surprised"}
seeds = {"clucky":15001, "mrs":15002, "jr":15003}
lines = job["lines"]
assert len(lines) == 14 and all(x["speaker"] in hashes for x in lines)
model = vox_worker.load_model()
seen = set()
first, rest = [], []
for x in lines:
    (rest if x["speaker"] in seen else first).append(x)
    seen.add(x["speaker"])
report = []
for x in first + rest:
    speaker = x["speaker"]
    name = f"{x['index']:02d}-{speaker}.wav"
    print("Generating", name, flush=True)
    control = identities[speaker] + ", keep the same reference voice timbre; native conversational Filipino Taglish; " + moods.get(x["mood"],"natural") + "; concise clear speech"
    start = time.monotonic()
    vox_worker.generate(model, x["text"], control, seeds[speaker], out/name, refs/(speaker+".wav"))
    with wave.open(str(out/name)) as f:
        duration = f.getnframes()/f.getframerate()
    assert 0.15 < duration < 20, (name, duration)
    report.append({"index":x["index"], "speaker":speaker, "filename":name, "seconds":duration, "reference_sha256":hashes[speaker]})
    (out/"manifest.json").write_text(json.dumps({"engine":vox_worker.MODEL_ID,"lines":report},indent=2), encoding="utf-8")
    print(name, "duration", round(duration,2), "generated in", round(time.monotonic()-start,1), "seconds", flush=True)
print("Complete fixed-reference episode", flush=True)
