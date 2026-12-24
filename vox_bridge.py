"""Host-side VoxCPM2 adapter, standard library only; never calls a paid API."""
import atexit
import hashlib
import json
import os
import pathlib
import queue
import subprocess
import threading

ROOT = pathlib.Path(__file__).resolve().parent
ENV = ROOT / ".venv-vox"
MODEL_ID = "openbmb/VoxCPM2"
DESIGNS = {
    "clucky": "Adult Filipino father, male, medium-low voice, natural Manila Tagalog and Taglish, warm and comically expressive",
    "mrs": "Adult Filipino mother, female, clear medium register, natural Manila Tagalog and Taglish, confident and authoritative",
    "jr": "Youthful fictional cartoon boy, bright higher register, natural Manila Tagalog and Taglish, cheeky and playful",
}
SEEDS = {"clucky": 2211, "mrs": 3781, "jr": 5407}
DELIVERIES = {
    "neutral": "natural conversational delivery",
    "happy": "warm upbeat and smiling",
    "excited": "energetic, fast, delighted",
    "angry": "stern, indignant and emphatic",
    "surprised": "startled, pitch rises suddenly",
    "sad": "sad and subdued, gentle slower delivery",
    "crying": "tearful voice with small sobbing inflections",
    "scared": "panicked, defensive, slightly breathless",
    "smug": "mischievous, cheeky, sly and playful",
    "confused": "puzzled, questioning intonation",
    "sleepy": "drowsy, soft and slow",
    "disgusted": "disgusted, disapproving and sarcastic",
}
_worker = None

def python_path():
    return next((p for p in (ENV / "Scripts" / "python.exe", ENV / "bin" / "python") if p.is_file()), None)

def available():
    if not python_path() or not (ENV / "ready.txt").is_file() or not (ENV / "model" / "config.json").is_file():
        return False, "VoxCPM2 not installed. Run SETUP-TAGALOG-ENGINE-WINDOWS.bat or python setup_voices.py --tagalog. On low-RAM PCs, use the optional cloud batch instead."
    return True, "VoxCPM2 ready: Tagalog, Taglish, English. First line is slow (creates a cast voice); CPU inference can take minutes."

def identity_for(speaker, cast=None):
    default = DESIGNS.get(speaker, DESIGNS["clucky"])
    values = (cast or {}).get(speaker, {})
    custom = values.get("voxDesign") if isinstance(values, dict) else None
    return " ".join(str(custom or default).split())[:300] or default

def job_for(text, speaker, mood, strength, cast, cache):
    identity = identity_for(speaker, cast)
    intensity = "subtle" if strength < .5 else "natural" if strength <= 1.1 else "strong and theatrical"
    style = "neutral, relaxed and conversational" if strength == 0 else f"{intensity} {DELIVERIES.get(mood, DELIVERIES['neutral'])}"
    seed = SEEDS.get(speaker, SEEDS["clucky"])
    anchor_id = hashlib.sha256(json.dumps([MODEL_ID, identity, seed], ensure_ascii=False).encode()).hexdigest()[:24]
    anchor = ROOT / ".voice-cache" / "vox-anchors" / (anchor_id + ".wav")
    control = identity + "; " + style
    key = hashlib.sha256(json.dumps([MODEL_ID, text, control, seed, anchor_id], ensure_ascii=False).encode()).hexdigest()[:24]
    return dict(text=text, control=control, identity=identity, seed=seed,
                anchor=str(anchor), out=str(pathlib.Path(cache) / ("vox-" + key + ".wav")))

class Worker:
    def __init__(self):
        self.responses = queue.Queue()
        log_dir = ROOT / ".voice-cache"
        log_dir.mkdir(exist_ok=True)
        self.log = (log_dir / "voxcpm.log").open("a", encoding="utf-8")
        try:
            self.p = subprocess.Popen([str(python_path()), "-I", str(ROOT / "vox_worker.py")],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
        except Exception:
            self.log.close()
            raise
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.p.stdout:
            self.responses.put(line)
        self.responses.put(None)

    def ask(self, job):
        if self.p.poll() is not None:
            raise RuntimeError("VoxCPM2 worker stopped. See .voice-cache/voxcpm.log.")
        self.p.stdin.write(json.dumps(job, ensure_ascii=True) + "\n")
        self.p.stdin.flush()
        try:
            response = self.responses.get(timeout=1200)
        except queue.Empty:
            self.close()
            raise RuntimeError("VoxCPM2 timed out after 20 minutes. Try a shorter line or a more capable computer.")
        if response is None:
            raise RuntimeError("VoxCPM2 stopped (possibly out of memory). See .voice-cache/voxcpm.log.")
        reply = json.loads(response)
        if reply.get("error"):
            raise ValueError("VoxCPM2: " + reply["error"])
        if reply.get("model") != MODEL_ID or not pathlib.Path(job["out"]).is_file():
            raise ValueError("VoxCPM2 did not return a valid output file.")

    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        for stream in (self.p.stdin, self.p.stdout, self.log):
            if stream and not stream.closed:
                stream.close()

def close():
    global _worker
    if _worker is not None:
        _worker.close()
        _worker = None

def synth_file(text, speaker, mood, strength, cast, cache):
    global _worker
    ok, note = available()
    if not ok:
        raise ValueError(note)
    job = job_for(text, speaker, mood, strength, cast, cache)
    out = pathlib.Path(job["out"])
    if out.is_file():
        return out
    if _worker is None or _worker.p.poll() is not None:
        close()
        _worker = Worker()
    try:
        _worker.ask(job)
    except Exception:
        close()
        raise
    return out

atexit.register(close)
