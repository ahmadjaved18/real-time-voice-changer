# Training your RVC voice model on Google Colab (free GPU)

Uses the **official Applio No-UI notebook** — the account-safe option.
(Running a Web-UI on free Colab violates Google's ToS and can limit your account. The No-UI
notebook is code-cells only, which is fine.)

**Notebook:** https://colab.research.google.com/github/iahispano/applio/blob/main/assets/Applio_NoUI.ipynb

Input: your `recordings/test_recording.wav` (7 min, mono 44.1kHz — already prepared).
Output: two files — `myvoice.pth` (the voice model) + `myvoice.index` (retrieval index).

---

## Phase 1 — Set up (do first)

1. Open the notebook link above (signed in to your Google account).
2. **Turn on the free GPU:** menu **Runtime → Change runtime type → Hardware accelerator = T4 GPU → Save.**
   (Without this, training is impossibly slow.)
3. Run **Cell 1 "Mount Google Drive"** (click the ▶ play button). Approve the popup that asks
   for Drive access. Wait for the green check.
4. **Upload your dataset to Google Drive:**
   - In Google Drive (drive.google.com), create a new folder named **`myvoice_dataset`**.
   - Upload `e:\realtime-voice-changer\recordings\test_recording.wav` into that folder.
5. Run **Cell 2 "Setup runtime environment"** (▶). This installs Applio — takes ~5–10 min.
   Wait for it to finish before moving on.

> ⏸️ Checkpoint: once Cell 2 finishes, move to Phase 2.

---

## Phase 2 — Train (run these cells in order)

**Skip cells 3–6** (those are sync/inference, not needed for training).

### Cell 7 "Setup model parameters"
- `model_name` = **`myvoice`**
- `sample_rate` = **`40k`**  (standard for voice; good quality/speed balance)
- Run ▶

### Cell 8 "Preprocess Dataset"
- `dataset_path` = **`/content/drive/MyDrive/myvoice_dataset`**
- `cut_preprocess` = **`Automatic`**  (auto-slices into clean chunks, skips silence)
- `noise_reduction` = **`True`**  (light cleanup — your recording is decent but this helps)
- `normalization_mode` = **`post`**
- Leave the rest default. Run ▶

### Cell 9 "Extract Features"
- `f0_method` = **`rmvpe`**  (best pitch accuracy)
- `embedder_model` = **`contentvec`**  (standard)
- Run ▶

### Cell 10 "Generate index file"
- `index_algorithm` = **`Auto`**
- Run ▶

### Cell 11 "Start Training"
- `total_epoch` = **`300`**  (good for ~7 min of audio; more risks "overtraining")
- `batch_size` = **`8`**  (fits a Colab T4; lower to 4 if you hit an out-of-memory error)
- `save_every_epoch` = **`25`**
- `pretrained` = **`True`**
- `overtraining_detector` = **`True`**  (auto-stops if it stops improving)
- `vocoder` = **`HiFi-GAN`**
- Run ▶ — this is the long one: roughly **30–60 min** on a T4. Watch the loss go down.

### Cell 13 "Export model"
- `export_for` = **`inference`**  (gives just the `.pth` + `.index` — what we need)
- Run ▶ — files land in Google Drive under **`ApplioExported/`**.

---

## Phase 3 — Bring the model back to the laptop
1. Download the exported `.pth` and `.index` from Google Drive (`ApplioExported/`).
2. Put both files in `e:\realtime-voice-changer\models\`.
3. Tell Claude — we'll load them into **w-okada** and hear your cloned voice.

---

## Notes / troubleshooting
- **Out-of-memory (CUDA OOM) in Cell 11:** lower `batch_size` to 4, re-run the cell.
- **"No GPU" / very slow:** you forgot Phase 1 step 2 (set Runtime to T4 GPU).
- **Colab disconnects:** free tier has time limits. Because we back up to Drive, you can re-run
  setup cells and resume. Keep the browser tab active.
- **Quality later:** if the clone is weak, the fix is almost always *better/more training audio*,
  not more epochs.
