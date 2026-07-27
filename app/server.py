"""Backend server — the [B] piece.
Deliberately LIGHTWEIGHT: it never imports torch/Applio, so the AI can't crash it.
It serves the GUI and spawns short-lived worker processes for convert/train.
Run:  python app/server.py   -> open http://127.0.0.1:8000
"""
import os
import re
import sys
import json
import glob
import shutil
import subprocess
import uuid

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(PROJ, "app", "static")
MODELS_DIR = os.path.join(PROJ, "models")
OUT_DIR = os.path.join(PROJ, "out_local")
TMP = os.path.join(OUT_DIR, "_tmp")
TRAIN_DATA = os.path.join(PROJ, "train_data")
for d in (OUT_DIR, TMP, TRAIN_DATA):
    os.makedirs(d, exist_ok=True)

PY = sys.executable
CONVERT_RUNNER = os.path.join(PROJ, "app", "convert_runner.py")
TRAIN_RUNNER = os.path.join(PROJ, "app", "train_runner.py")

app = FastAPI(title="Voice Cloner")


def _pretty(name: str) -> str:
    return name.split("_")[0].replace("-", " ").title()


def _safe_name(n: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "", n.strip().replace(" ", "_")) or "voice"


def list_voices():
    return [{"id": os.path.splitext(os.path.basename(p))[0],
             "name": _pretty(os.path.splitext(os.path.basename(p))[0])}
            for p in sorted(glob.glob(os.path.join(MODELS_DIR, "*.pth")))]


@app.get("/", response_class=HTMLResponse)
def index():
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as f:
        return f.read()


@app.get("/api/voices")
def voices():
    return list_voices()


@app.post("/api/convert")
async def convert(
    file: UploadFile = File(...),
    voice: str = Form(...),
    pitch: int = Form(0),
    index_rate: float = Form(0.75),
    protect: float = Form(0.5),
):
    uid = uuid.uuid4().hex
    raw = os.path.join(TMP, f"{uid}_raw")
    wav = os.path.join(TMP, f"{uid}.wav")
    out = os.path.join(OUT_DIR, f"clone_{uid}.wav")
    with open(raw, "wb") as f:
        shutil.copyfileobj(file.file, f)
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-ac", "1", "-ar", "44100", wav],
                   capture_output=True)
    if not os.path.exists(wav):
        return JSONResponse({"error": "Could not read that audio file."}, status_code=400)

    # Run the AI in an ISOLATED process so it can never crash the server
    r = subprocess.run(
        [PY, CONVERT_RUNNER, wav, out, voice, str(pitch), str(index_rate), str(protect)],
        capture_output=True, text=True,
    )
    for p in (raw, wav):
        try:
            os.remove(p)
        except OSError:
            pass
    if r.returncode != 0 or not os.path.exists(out):
        return JSONResponse(
            {"error": "Conversion failed — please try again."}, status_code=500)
    return FileResponse(out, media_type="audio/wav", filename="clone.wav")


@app.post("/api/train/start")
async def train_start(
    name: str = Form(...),
    epochs: int = Form(300),
    files: list[UploadFile] = File(...),
):
    vname = _safe_name(name)
    ddir = os.path.join(TRAIN_DATA, vname)
    os.makedirs(ddir, exist_ok=True)
    for i, uf in enumerate(files):
        raw = os.path.join(ddir, f"clip{i}_raw")
        wav = os.path.join(ddir, f"clip{i}.wav")
        with open(raw, "wb") as f:
            shutil.copyfileobj(uf.file, f)
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-ac", "1", "-ar", "44100", wav],
                       capture_output=True)
        try:
            os.remove(raw)
        except OSError:
            pass

    with open(os.path.join(ddir, "status.json"), "w", encoding="utf-8") as f:
        json.dump({"step": "queued", "message": "Starting…", "progress": 5,
                   "done": False, "error": False}, f)

    subprocess.Popen(
        [PY, TRAIN_RUNNER, vname, ddir, str(epochs)],
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    return {"started": True, "name": vname}


@app.get("/api/train/status")
def train_status(name: str):
    p = os.path.join(TRAIN_DATA, _safe_name(name), "status.json")
    if not os.path.exists(p):
        return {"step": "none", "message": "No training found", "progress": 0,
                "done": False, "error": False}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    import uvicorn
    print("\n  Voice Cloner running ->  http://127.0.0.1:8000\n", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning",
                loop="asyncio", http="h11")
