# Real-Time Voice Changer

Clone a voice with RVC (Retrieval-based Voice Conversion), then speak in it. The model keeps your
words, timing and emotion and changes only the voice they come out in.

This repo contains a working local web app with two parts:

- **Convert:** record or upload a clip, pick a trained voice and get the clip back in that voice.
- **Train:** record or upload 5–10 minutes of someone's speech, train a new voice, and it appears
  in the Convert list when training finishes.

> **Status:** voice cloning works end to end on files. Live conversion (microphone in, virtual
> microphone out, for Zoom, Discord or OBS) is designed but **not built yet**. See
> [Roadmap](#roadmap) and [docs/PRD.md](docs/PRD.md).

## How it works

```
Browser GUI  ──HTTP──►  FastAPI server  ──spawns──►  worker process  ──►  Applio (RVC) + PyTorch
app/static/index.html   app/server.py               convert_runner.py      engines/applio/ + models/
                                                    train_runner.py
```

- **The server never imports PyTorch or Applio.** It serves the page, cleans up the uploaded audio
  with ffmpeg and starts a separate worker for every job. If a model run crashes, the server keeps
  running and the user can simply try again.
- **Picks the hardware automatically:** an NVIDIA GPU (CUDA) if there is one, else an Apple GPU
  (MPS), else the CPU.
- **Splits long audio** into 10-second chunks, converts each one and joins them again, so long
  clips fit in limited memory.
- **Trains with the full Applio pipeline:** slice the audio, extract pitch (RMVPE) and content
  (ContentVec) features, train with a HiFi-GAN vocoder, build the retrieval index and copy the
  model into `models/`. The page checks the job's status file to show progress.
- `app/engine.py` is the only file that knows about Applio, so the engine can be swapped without
  changing the server or the page.

### Why voice conversion, not speech-to-text then text-to-speech

Turning speech into text and back has a delay of about 1–2 seconds and loses the speaker's
intonation. Voice conversion works directly on the audio, in small chunks, so it can eventually
run live. An earlier prototype used Seed-VC, which clones a voice from a single sample. It came
close but didn't sound exactly like the target, so this project trains an RVC model for each voice.
The full reasoning is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements

- Python **3.12 or newer** (Applio's pinned libraries don't install on 3.11)
- ffmpeg and git
- Several GB of disk space for PyTorch and the base models
- A GPU is strongly recommended. Conversion runs on a CPU, but training on one is only practical
  as a test. Apple Silicon Macs use their GPU through MPS.

## Setup (macOS / Linux)

```bash
# macOS prerequisites
brew install python@3.12 ffmpeg git

git clone https://github.com/ahmadjaved18/real-time-voice-changer.git
cd real-time-voice-changer
bash setup.command
```

`setup.command` clones Applio at a pinned commit into `engines/applio`, creates `.venv-engine`,
installs Applio's requirements and this app's own ([requirements-app.txt](requirements-app.txt)),
and downloads the RMVPE, embedder and pretrained base models. It takes a while the first time.
Step-by-step setup and troubleshooting are in [SETUP.md](SETUP.md).

## Run

```bash
bash run.command
```

Open <http://127.0.0.1:8000>. The terminal window is the server: leave it open while you use the
app. The script restarts the server if it stops.

On Windows, `run.bat` starts the app, but there is no setup script yet, and `run.bat` assumes the
project is in `E:\realtime-voice-changer`.

### From the command line

```bash
source .venv-engine/bin/activate
python app/convert_runner.py input.wav output.wav <voice_id> <pitch> <index_rate> <protect>
# example: python app/convert_runner.py in.wav out.wav myvoice_300e_7800s 0 0.75 0.5
```

## Conversion settings

| Setting | Range | What it does |
|---|---|---|
| Pitch | −12 to +12 | Shifts the pitch by this many semitones. Use it when the target voice is higher or lower than yours. |
| Similarity (index rate) | 0 – 1 | How strongly the retrieval index pulls the result toward the target voice's timbre. Higher sounds more like the target, but can add artifacts. |
| Protect | 0 – 0.5 | Protects breaths and consonants from conversion. Lower values protect more. |

## Training a voice

The best training data is 5–10 minutes of one person speaking naturally in a quiet room, with no
music or echo. Quality depends mostly on the recording, not the number of epochs: 300 epochs is a
good default. Without a local GPU, train on a free Google Colab GPU using Applio's notebook, then
copy the resulting `.pth` and `.index` files into `models/`. See
[docs/TRAINING-COLAB.md](docs/TRAINING-COLAB.md).

Every `.pth` file in `models/` shows up as a voice. Each one is matched to the `.index` file whose
name starts the same way.

## Project layout

```
app/
  server.py          FastAPI backend: serves the page, runs the workers
  engine.py          Applio wrapper: device choice, chunking, retries
  convert_runner.py  one conversion, in its own process
  train_runner.py    the training pipeline, reports progress to status.json
  static/index.html  the whole page: Convert and Train tabs, plain HTML/CSS/JS
models/              trained voices (.pth + .index)
docs/                PRD, architecture, Colab training guide
setup.command        one-time setup (macOS / Linux)
run.command          start the app (macOS / Linux)
run.bat              start the app (Windows)
```

The setup creates `engines/` and `.venv-engine/`, and the app creates `out_local/` and
`train_data/` as it runs. Git ignores all four.

## API

| Method | Path | Body | Returns |
|---|---|---|---|
| GET | `/api/voices` | | `[{id, name}]` |
| POST | `/api/convert` | form: `file`, `voice`, `pitch`, `index_rate`, `protect` | WAV file |
| POST | `/api/train/start` | form: `name`, `epochs`, `files[]` | `{started, name}` |
| GET | `/api/train/status?name=` | | `{step, message, progress, done, error}` |

## Roadmap

- [x] Prove conversion works, and measure CPU speed: about 22× slower than real time, so live use
  needs a GPU
- [x] Train a first voice on Colab
- [x] Local web app for converting files and training voices
- [ ] Real-time conversion on an Apple Silicon Mac, aiming to add at most 250 ms of delay
- [ ] Send the converted audio to a virtual microphone (BlackHole / VB-CABLE) for Zoom, Teams,
  Discord and OBS
- [ ] Switch voices while the audio keeps running, a monitor toggle and a hotkey that switches
  straight back to your real voice
- [ ] Client and server: the model runs on the GPU machine, and other laptops connect over the
  local network

## Use responsibly

Only clone a voice with its owner's consent, and don't use a cloned voice to deceive anyone or
pretend to be them.

## Credits

Built on [Applio](https://github.com/IAHispano/Applio) (RVC). Pitch extraction uses RMVPE and
content features use ContentVec.
