"""Engine wrapper — the [A] piece.
Wraps Applio's VoiceConverter behind a tiny, clean interface: list_voices() + convert().
Reuses the RVC models already on disk. This module is the ONLY place that knows about Applio,
so later we can swap it for a GPU/remote engine without touching the server or GUI.
"""
import os
import sys
import glob
import time
import shutil
import subprocess
import soundfile as sf

CHUNK_SEC = 10  # convert long audio in short pieces so it fits on low-RAM machines

# --- paths ---
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # E:\realtime-voice-changer
APPLIO = os.path.join(PROJ, "engines", "applio")
MODELS_DIR = os.path.join(PROJ, "models")
OUT_DIR = os.path.join(PROJ, "out_local")
os.makedirs(OUT_DIR, exist_ok=True)

# Applio resolves its bundled models (rmvpe, embedder) RELATIVE to the current dir,
# so we run from the Applio folder and reference everything else by absolute path.
sys.path.insert(0, APPLIO)
os.chdir(APPLIO)

from rvc.infer.infer import VoiceConverter  # noqa: E402

_vc = None


def _best_device():
    """cuda on NVIDIA, mps on Apple Silicon, else cpu — makes it use the Mac GPU automatically."""
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda:0"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"


def _get_vc():
    global _vc
    if _vc is None:
        _vc = VoiceConverter()
        try:
            _vc.config.device = _best_device()  # ensure Mac (MPS) / NVIDIA GPU is used
        except Exception:
            pass
    return _vc


def _pretty(name: str) -> str:
    return name.split("_")[0].replace("-", " ").title()


def _find_index(pth: str):
    """Pair a .pth model with an .index (prefer shared name prefix, else any)."""
    prefix = os.path.basename(pth).split("_")[0]
    indexes = glob.glob(os.path.join(MODELS_DIR, "*.index"))
    for idx in indexes:
        if os.path.basename(idx).startswith(prefix):
            return idx
    return indexes[0] if indexes else ""


def list_voices():
    """Every .pth in models/ becomes a selectable voice."""
    voices = []
    for pth in sorted(glob.glob(os.path.join(MODELS_DIR, "*.pth"))):
        name = os.path.splitext(os.path.basename(pth))[0]
        voices.append({
            "id": name,
            "name": _pretty(name),
            "pth": pth,
            "index": _find_index(pth),
        })
    return voices


def _convert_one(inp, outp, voice, pitch, index_rate, protect, f0_method):
    # retry: this locked-down machine's security scanner can transiently block file writes
    last = None
    for attempt in range(4):
        try:
            _get_vc().convert_audio(
                audio_input_path=inp,
                audio_output_path=outp,
                model_path=voice["pth"],
                index_path=voice["index"],
                pitch=int(pitch),
                f0_method=f0_method,
                index_rate=float(index_rate),
                protect=float(protect),
                embedder_model="contentvec",
                export_format="WAV",
            )
            if os.path.exists(outp):
                return
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(0.8)
    if last:
        raise last
    raise RuntimeError(f"Conversion produced no output for {inp}")


def _duration(path):
    try:
        info = sf.info(path)
        return info.frames / float(info.samplerate)
    except Exception:
        return 0.0


def convert(input_wav: str, voice_id: str, pitch: int = 0,
            index_rate: float = 0.75, protect: float = 0.5,
            f0_method: str = "rmvpe") -> str:
    """Convert input_wav into the chosen voice. Returns the output .wav path.
    Long audio is split into short chunks so it fits in limited RAM, then rejoined.
    """
    voice = next((v for v in list_voices() if v["id"] == voice_id), None)
    if not voice:
        raise ValueError(f"Voice not found: {voice_id}")
    out_path = os.path.join(OUT_DIR, f"converted_{voice_id}.wav")

    if _duration(input_wav) <= CHUNK_SEC + 4:
        _convert_one(input_wav, out_path, voice, pitch, index_rate, protect, f0_method)
        return out_path

    # long audio: split -> convert each piece (low memory) -> concatenate
    work = os.path.join(OUT_DIR, "_chunks")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", input_wav, "-f", "segment",
         "-segment_time", str(CHUNK_SEC), "-ac", "1", "-ar", "44100",
         os.path.join(work, "in%03d.wav")],
        capture_output=True,
    )
    out_chunks = []
    for i, ic in enumerate(sorted(glob.glob(os.path.join(work, "in*.wav")))):
        oc = os.path.join(work, f"out{i:03d}.wav")
        _convert_one(ic, oc, voice, pitch, index_rate, protect, f0_method)
        if os.path.exists(oc):
            out_chunks.append(oc)

    listf = os.path.join(work, "list.txt")
    with open(listf, "w", encoding="utf-8") as f:
        for oc in out_chunks:
            f.write("file '%s'\n" % oc.replace("\\", "/"))
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listf, out_path],
        capture_output=True,
    )
    shutil.rmtree(work, ignore_errors=True)
    return out_path
