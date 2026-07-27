# CLAUDE.md — Voice Cloner (read this first)

> **You are Claude Code running on the team lead's Mac.** This project was built and fully tested on a
> Windows laptop. Your job is to **install the dependencies for macOS and run it** — the app code is
> finished and cross-platform, so **do NOT rewrite it.** Follow the Setup steps below exactly; they are
> written to avoid every bug we already hit. On this Apple Silicon Mac the app will use the **GPU (MPS)**.

---

## 1. What this project is

A local **web app that clones voices** using **RVC (Retrieval-based Voice Conversion)**, driven by the
open-source tool **Applio**. One GUI, two features:

- **🎭 Convert** — record or upload audio, pick a voice, get it back in that cloned voice.
- **🎓 Train** — record or upload voice samples, train a **new** voice; it then appears in the Convert
  dropdown automatically.

It already works. It ships with one trained voice (`models/`). On this Mac, training and conversion
run on the GPU and are fast.

## 2. Architecture & file map (so you understand it before touching anything)

```
Browser GUI  ──HTTP──►  FastAPI server  ──spawns──►  isolated worker  ──►  Applio (RVC) + PyTorch
app/static/index.html   app/server.py               app/convert_runner.py   engines/applio/ + models/
                                                     app/train_runner.py
```

- `app/server.py` — the backend. **Deliberately lightweight: it never imports torch/Applio**, so the AI
  can't crash it. It serves the GUI and spawns short-lived worker processes.
- `app/engine.py` — conversion wrapper around Applio's `VoiceConverter`. **Auto-selects the device:
  CUDA → MPS → CPU.** Also splits long audio into chunks to fit RAM.
- `app/convert_runner.py` — runs ONE conversion in its own process (isolation).
- `app/train_runner.py` — the training job: preprocess → extract → train → index → export to `models/`.
  Auto-detects the Mac GPU (MPS).
- `app/static/index.html` — the whole GUI (Convert + Train tabs). Plain HTML/CSS/JS.
- `engines/applio/` — the RVC engine. **NOT in the repo** — you clone it during setup (pinned commit).
- `models/` — trained voices (`*.pth` + `*.index`). **Comes with the repo.** Auto-listed in the GUI.
- `setup.command` / `run.command` — Mac setup + launcher. `requirements-app.txt` — our extra libs.

## 3. SETUP — do this to get it running

### Prerequisites (install once)
This Mac needs **Homebrew**, **Python 3.12**, **ffmpeg**, and **git**. Install any that are missing:
```bash
# Homebrew (if missing): https://brew.sh
brew install python@3.12 ffmpeg git
```

### Option A — automated (try this first)
```bash
chmod +x setup.command run.command
bash setup.command
```
`setup.command` does everything in Option B automatically. If it completes without error, skip to §4.

### Option B — do it yourself (if setup.command fails, run these EXACT steps)
```bash
# 1. Clone the engine at the PINNED commit (do not use latest — the API may differ)
git clone https://github.com/IAHispano/Applio.git engines/applio
git -C engines/applio checkout 8c3616d6a2e9378ccdf4095e5854219a87e8409a

# 2. Create the venv with Python 3.12 (NOT 3.11 — the engine's libs require 3.12+)
python3.12 -m venv .venv-engine
source .venv-engine/bin/activate
python -m pip install --upgrade pip

# 3. Install the AI stack. On Mac this installs the MPS (Apple GPU) build of PyTorch automatically.
pip install -r engines/applio/requirements.txt

# 4. Install our app libraries
pip install -r requirements-app.txt

# 5. Download the voice models (rmvpe, embedder, pretrained base models)
( cd engines/applio && python core.py prerequisites )
```

## 4. RUN
```bash
bash run.command
# (or:  source .venv-engine/bin/activate && python app/server.py )
```
Then open **http://127.0.0.1:8000**. Keep the terminal open; it's the server (it auto-restarts if it
ever stops). Close the window to quit.

## 5. VERIFY it works (do these checks after setup)
```bash
source .venv-engine/bin/activate

# (a) Confirm the Mac GPU is available — should print: MPS available: True
python -c "import torch; print('MPS available:', torch.backends.mps.is_available())"

# (b) Test a conversion end-to-end. Make a short wav, then convert with the bundled voice.
#     (pick any short speech wav for INPUT; PROJECT is this repo's absolute path)
python app/convert_runner.py "<INPUT>.wav" "/tmp/clone_test.wav" myvoice_300e_7800s 0 0.75 0.5
#     -> should print "OK ..." and create /tmp/clone_test.wav

# (c) In the browser at http://127.0.0.1:8000:
#     - Convert tab: record or upload a clip -> Convert -> you hear it in the cloned voice
#     - Train tab: record samples + name -> Start training -> new voice appears in Convert dropdown
```
If (a) is True, (b) makes a wav, and (c) plays a clone, the project is fully working on the Mac.

## 6. Platform notes — the bugs that are ALREADY handled (don't re-introduce them)

- **Python 3.12+ is required.** Applio's `requirements.txt` pins versions (scipy, numpy…) that only
  exist for 3.12+. Do **not** create the venv with 3.11.
- **Do NOT apply the Windows workarounds.** On the Windows machine we had to downgrade `transformers`
  to 4.46 (because that machine had old torch 2.5.1 which failed a security check) and reuse an
  externally-downloaded rmvpe. **On Mac none of that applies** — install the FULL `engines/applio/
  requirements.txt` as-is (it brings torch ≥ 2.11 + transformers 5), and let `core.py prerequisites`
  fetch the models. Keep versions exactly as Applio pins them.
- **GPU (MPS) is automatic.** `app/engine.py::_best_device()` returns `"mps"` on Apple Silicon, and
  Applio's trainer auto-detects MPS. No code change needed. Just verify §5(a) is True.
- **ffmpeg must be on PATH** (`brew install ffmpeg`) — used to normalize/segment audio.
- **Long audio is auto-chunked** (`app/engine.py` `CHUNK_SEC = 10`) so it fits limited RAM and then
  rejoins. On the Mac (more RAM + GPU) you may raise `CHUNK_SEC` to ~30 for fewer seams — optional.
- **The server is crash-isolated**: it spawns the AI in worker processes, so a conversion failure never
  kills the app; the user just retries. `server.py` also uses pure-Python `h11`/`asyncio` (safe here).

## 7. What NOT to do
- ❌ Do **not** rewrite or "improve" the app — it is finished and tested. Only install deps and run.
- ❌ Do **not** copy the Windows `.venv-engine` — Python environments are per-OS; you must reinstall.
- ❌ Do **not** commit `engines/`, `.venv-engine/`, `out_local/`, `train_data/` (they are gitignored).
- ❌ Do **not** clone Applio at `latest` — use the pinned commit in §3.

## 8. Optional — let another laptop use this Mac as the engine (client-server, later)
The app currently runs fully on the Mac (open it on the Mac). To let a *different* laptop use the Mac
as the engine over the local network: in `app/server.py`, change the last line's `host="127.0.0.1"`
to `host="0.0.0.0"`, restart, and open `http://<this-mac-ip>:8000` from the other laptop.

---

**Summary for you, Claude on the Mac:** install prereqs → `bash setup.command` (or Option B) →
`bash run.command` → verify §5. The app is done; you're only wiring up the Mac's dependencies and GPU.
