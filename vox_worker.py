"""VoxCPM2 subprocess. Keep model memory outside the lightweight studio.
JSON lines on stdout; model logs on stderr. No external service after setup.
"""
import contextlib
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent
MODEL_ID = "openbmb/VoxCPM2"
MODEL_DIR = ROOT / ".venv-vox" / "model"
DEVICE = os.environ.get("CLUCKY_VOX_DEVICE", "cpu")

def load_model(allow_download=False):
    from voxcpm import VoxCPM
    # Download the checkpoint once, then use its local path. Disable denoiser download.
    if allow_download:
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=MODEL_ID, local_dir=str(MODEL_DIR))
    if not (MODEL_DIR / "config.json").is_file():
        raise RuntimeError("VoxCPM2 model missing; run the Tagalog engine setup.")
    return VoxCPM.from_pretrained(str(MODEL_DIR), device=DEVICE,
                                  optimize=False, load_denoiser=False)

def generate(model, text, control, seed, out, reference=None):
    import random
    import numpy as np
    import soundfile as sf
    import torch
    # VoxCPM 2.0.3 has no seed keyword in its public generation API.
    # Seed the underlying RNGs instead; exact reproducibility may vary by device.
    random.seed(int(seed))
    np.random.seed(int(seed) % (2**32))
    torch.manual_seed(int(seed))
    instruction = control.replace("(", " ").replace(")", " ").replace("（", " ").replace("）", " ")
    kwargs = dict(text=f"({instruction}){text}", cfg_value=2.0,
                  inference_timesteps=10, normalize=False, denoise=False)
    if reference:
        kwargs["reference_wav_path"] = str(reference)
    wav = np.asarray(model.generate(**kwargs), dtype=np.float32).reshape(-1)
    if len(wav) == 0 or not np.isfinite(wav).all() or np.max(np.abs(wav)) < 1e-5:
        raise RuntimeError("VoxCPM2 returned empty, invalid or silent audio")
    path = pathlib.Path(out)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part.wav")
    sf.write(str(tmp), np.clip(wav, -1, 1), model.tts_model.sample_rate, subtype="PCM_16")
    tmp.replace(path)

def handle(model, job):
    anchor = pathlib.Path(job["anchor"])
    if not anchor.is_file():
        generate(model, "Kumusta! Ako ito. Tara, magkuwentuhan tayo.",
                 job["identity"] + "; relaxed, friendly, conversational delivery",
                 job["seed"], anchor)
    generate(model, job["text"], job["control"], job["seed"], job["out"], anchor)
    return {"ok": True, "out": job["out"], "model": MODEL_ID}

def main():
    if "--warmup" in sys.argv:
        with contextlib.redirect_stdout(sys.stderr):
            model = load_model(allow_download=True)
            path = ROOT / ".venv-vox" / "test.wav"
            generate(model, "Kumusta! Handa na ang boses.",
                     "Adult Filipino voice, natural conversational Tagalog", 891, path)
            (ROOT / ".venv-vox" / "ready.txt").write_text(MODEL_ID, encoding="utf-8")
        return
    model = None
    for line in sys.stdin:
        try:
            job = json.loads(line)
            with contextlib.redirect_stdout(sys.stderr):
                if model is None:
                    model = load_model()
                reply = handle(model, job)
        except Exception as exc:
            reply = {"error": f"{type(exc).__name__}: {exc}"[:500]}
        print(json.dumps(reply), flush=True)

if __name__ == "__main__":
    main()
