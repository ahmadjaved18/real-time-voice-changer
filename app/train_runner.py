"""Training job — runs the full Applio pipeline as a background process.
preprocess -> extract -> train -> index -> export model into models/.
Writes progress to train_data/<name>/status.json so the server/GUI can poll it.

Usage: python app/train_runner.py <name> <dataset_dir> <epochs> [use_pretrained]
NOTE: the TRAIN step is GPU-heavy. On a CPU it is very slow (for testing only);
on the GPU machine it runs properly in ~30-60 min.
"""
import sys
import os
import json
import glob
import shutil

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPLIO = os.path.join(PROJ, "engines", "applio")
MODELS_DIR = os.path.join(PROJ, "models")
os.makedirs(MODELS_DIR, exist_ok=True)

# Applio resolves its bundled models relative to CWD
sys.path.insert(0, APPLIO)
os.chdir(APPLIO)

import torch  # noqa: E402
import core   # noqa: E402

SR = 40000


def set_status(path, step, message, progress, done=False, error=False):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"step": step, "message": message, "progress": progress,
                   "done": done, "error": error}, f)


def main():
    name = sys.argv[1]
    dataset = sys.argv[2]
    epochs = int(sys.argv[3])

    status_path = os.path.join(PROJ, "train_data", name, "status.json")
    gpu = "0" if torch.cuda.is_available() else "-"   # "-" = CPU (extract); train auto-detects MPS
    has_gpu = torch.cuda.is_available() or (
        getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
    # GPU (NVIDIA or Mac MPS) -> use pretrained base models (better + faster). CPU -> from scratch.
    use_pretrained = bool(has_gpu)

    try:
        set_status(status_path, "preprocess", "Slicing your audio into clips…", 10)
        core.run_preprocess_script(name, dataset, SR, 2, "Automatic",
                                   False, True, 0.5, 3.0, 0.3, "post")

        set_status(status_path, "extract", "Extracting voice features (pitch + content)…", 30)
        core.run_extract_script(name, "rmvpe", 2, gpu, SR, "contentvec", None, 2)

        set_status(status_path, "train", f"Training the voice model ({epochs} epochs)…", 55)
        core.run_train_script(
            name,
            max(1, epochs // 4),   # save_every_epoch
            True,                  # save_only_latest
            True,                  # save_every_weights
            epochs,                # total_epoch
            SR,                    # sample_rate
            4,                     # batch_size
            gpu,                   # gpu ("-" = CPU)
            use_pretrained,        # pretrained
            False,                 # cleanup
            index_algorithm="Auto",
            vocoder="HiFi-GAN",
        )

        set_status(status_path, "index", "Building the retrieval index…", 88)
        core.run_index_script(name, "Auto")

        # export the trained model into models/ (appears in the dropdown)
        logs = os.path.join(APPLIO, "logs", name)
        pths = [p for p in glob.glob(os.path.join(logs, "*.pth"))
                if not os.path.basename(p).startswith(("G_", "D_"))]
        idxs = glob.glob(os.path.join(logs, "*.index"))
        if not pths:
            raise RuntimeError("Training finished but no model weight was produced.")
        pths.sort(key=os.path.getmtime)
        shutil.copy(pths[-1], os.path.join(MODELS_DIR, f"{name}.pth"))
        if idxs:
            idxs.sort(key=os.path.getmtime)
            shutil.copy(idxs[-1], os.path.join(MODELS_DIR, f"{name}.index"))

        set_status(status_path, "done", f"Done! '{name}' is ready to use.", 100, done=True)
    except Exception as e:
        set_status(status_path, "error", f"Training failed: {e}", 0, done=True, error=True)


if __name__ == "__main__":
    main()
