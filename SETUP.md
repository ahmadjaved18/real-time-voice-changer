# Voice Cloner — Setup (Mac / Linux)

Get the app running on a new machine. On an **Apple Silicon Mac it automatically uses the GPU (MPS)**,
so conversion and training are fast.

> **The honest 30-second summary:** you can't skip *installing* the AI libraries on a new machine
> (a few GB of Mac-specific PyTorch, etc.) — that's one command. After that, you just double-click
> **`run.command`** and it runs. No code changes, nothing to fix.

---

## 1. One-time prerequisites (install these once)

The Mac needs **Homebrew**, **Python 3.12**, **ffmpeg**, and **git**. If you already have them, skip ahead.

Open **Terminal** and run:

```bash
# Homebrew (skip if you already have it) — https://brew.sh
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# The tools we need
brew install python@3.12 ffmpeg git
```

## 2. Get the project

Copy the project folder to the Mac (or `git clone` your repo). Then in Terminal:

```bash
cd /path/to/realtime-voice-changer
chmod +x setup.command run.command      # make the launchers runnable
```

## 3. Set it up (one command, one time)

```bash
bash setup.command
```

This automatically:
- downloads the engine (Applio, pinned version)
- creates an isolated Python environment
- installs all AI libraries (**Mac gets the GPU/MPS build of PyTorch automatically**)
- downloads the voice models (rmvpe, embedder, pretrained)

It downloads several GB, so give it time. Do it once per machine.

## 4. Run it (every time)

**Double-click `run.command`** (or `bash run.command`).
- A Terminal window opens — **keep it open** (it's the server)
- The app opens at **http://127.0.0.1:8000**
- Close the window to stop

That's it. **🎭 Convert** and **🎓 Train** both work, and on the Mac they use the GPU.

---

## What already carries over (no work needed)
- ✅ Your **trained voices** (`models/`) come with the project — they show up in the dropdown immediately
- ✅ The **code is cross-platform** — it detects the Mac GPU (MPS) automatically, no edits
- ✅ Long-audio chunking, auto-retry, and crash-isolation all apply here too

## Troubleshooting
- **"Python 3.12+ not found"** → `brew install python@3.12`, then re-run `setup.command`
- **"ffmpeg not found"** → `brew install ffmpeg`
- **`run.command` won't open (permission)** → `chmod +x run.command`
- **macOS blocks the script** → right-click → Open, then Allow
- **Slow / not using GPU?** → confirm it's an Apple Silicon Mac (M1/M2/M3/M4); Intel Macs have no usable GPU

## Later: use it from another laptop (thin client → Mac server)
Right now the app runs fully on the Mac (open it on the Mac itself). To let *another* laptop use the
Mac as the engine over the network, change the last line of `app/server.py` from `host="127.0.0.1"`
to `host="0.0.0.0"`, then open `http://<mac-ip>:8000` from the other laptop. (That's the client-server
step from the architecture doc — a small change when you're ready.)
