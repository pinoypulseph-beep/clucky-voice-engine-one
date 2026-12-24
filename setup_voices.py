"""Install only the optional open-source VoxCPM2 engine, CPU default."""
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent

def main():
    if not (3, 10) <= sys.version_info[:2] <= (3, 12):
        raise SystemExit("Use Python 3.10–3.12.")
    env = ROOT / ".venv-vox"
    venv.EnvBuilder(with_pip=True).create(env)
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    (env / "ready.txt").unlink(missing_ok=True)
    if os.environ.get("CLUCKY_VOX_DEVICE", "cpu") == "cpu" and sys.platform in ("linux", "win32"):
        subprocess.run([str(py), "-m", "pip", "install", "--index-url", "https://download.pytorch.org/whl/cpu",
                        "torch==2.8.0", "torchaudio==2.8.0", "torchcodec==0.7.0"], check=True)
    constraints = env / "constraints.txt"
    constraints.write_text("torch==2.8.0\ntorchaudio==2.8.0\ntorchcodec==0.7.0\ntransformers==4.56.2\n", encoding="utf-8")
    subprocess.run([str(py), "-m", "pip", "install", "-c", str(constraints), "voxcpm==2.0.3"], check=True)
    subprocess.run([str(py), "-m", "pip", "check"], check=True)
    subprocess.run([str(py), "-c", "import torch; print(torch.__version__); assert hasattr(torch.jit, 'script')"], check=True)
    subprocess.run([str(py), "-I", str(ROOT/"vox_worker.py"), "--warmup"], check=True)

if __name__ == "__main__":
    main()
