# Clucky Voice Engine
Minimal VoxCPM2 voice-generation component only. No Clucky Animation Studio source, personal data, private scripts, API credentials, or model weights are bundled. The included sample contains three fictional family-comedy lines.

## Run on GitHub
Create or use a public repository you control, placing these files at its root (including the hidden .github directory). Under **Actions**, open **Clucky — VoxCPM2 voice batch**, select **Run workflow**, and acknowledge that this is a public repository. Leave the JSON input empty for the sample. The workflow is manually triggered, standard CPU runner only, and skips private repositories to avoid potential charges. It has a 60-minute timeout. Do not submit confidential material or personal data: public run artifacts can be accessible to others. GitHub capacity and usage restrictions apply; free service is not assured.

If successful, download the artifact: individual WAVs and a studio-compatible voiced-project.json with embedded audio. Open the latter in Clucky Studio to use the voices without installing the model locally.

The engine is OpenBMB VoxCPM2 (Apache 2.0) and uses the official documented model API. It requires around 5 GB model weights plus dependencies and RAM. Cold CPU generation may be slow. The CPU setup pins PyTorch 2.8.0, TorchAudio 2.8.0, TorchCodec 0.7.0 and Transformers 4.56.2 to avoid the missing torch.jit.script API encountered on a newer PyTorch release. End-to-end cloud generation still needs verification.

## Local option (adequate RAM)
Python 3.10–3.12 and FFmpeg:
```sh
python setup_voices.py
python batch_voxcpm.py
```
Upstream: https://github.com/OpenBMB/VoxCPM | https://huggingface.co/openbmb/VoxCPM2
