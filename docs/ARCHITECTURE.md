# Architecture — Real-Time Voice Changer

> Status: MVP in progress. Date: 2026-07-21.
> Related: [PRD.md](PRD.md) · [TRAINING-COLAB.md](TRAINING-COLAB.md)

---

## 1. The core decision: Voice Conversion (VC), not Speech-to-Text-to-Speech

We convert the **timbre/identity** of the voice while keeping the user's **words, prosody, timing,
and emotion**, streaming frame-by-frame. We do **not** transcribe to text and re-synthesize.

Why: STT→TTS (e.g. Whisper → TTS clone) has a hard latency floor of ~1–2s and discards prosody —
it can never feel "live." VC has no text round-trip and streams in small chunks → the only path to
real-time. **Engine = RVC** (trained per-voice models) for *exact* voice similarity.

### Decision history (settled — don't re-litigate)
- **STT→TTS rejected:** ~1–2s latency floor + loses prosody → chose **Voice Conversion** instead.
- **Seed-VC (zero-shot) was the first proof-of-concept, then dropped:** zero-shot gets *close* to a
  voice but not *exact*. Requirement is exact similarity, and we're willing to record a few minutes
  per voice → chose **RVC** (trained). (Seed-VC remains a possible future "instant voice from a clip" mode.)
- **No GPU on the dev laptop** (measured RTF ≈ 22 on CPU) → **train on free Colab**, **run real-time on the Mac**.
- **Deployment = client-server** (engine on Mac, thin client on user laptops) so user machines carry no AI load.

## 2. Two architectures: build-time pipeline vs runtime product

### 2a. Build-time pipeline (how a voice model is made) — 3 machines

```
 [Owner laptop, no GPU]        [Google Colab, free GPU]         [Owner laptop, CPU]
  Record 5-10 min voice   ──►   Train RVC model (Applio)   ──►   Offline test (w-okada CPU)
  ffmpeg → clean WAV            → myvoice.pth + myvoice.index     hear quality on a file
```

Each stage runs on the machine that fits it: recording needs only a mic, training needs a GPU
(rented for free from Colab), testing is fine slow on CPU.

### 2b. Runtime product (the live voice changer) — on the M-series Mac

```
 Mic ─► Noise suppression ─► VAD ─► RVC inference ─► virtual mic (BlackHole) ─► Zoom/Teams/Discord/OBS
        (RNNoise-style)     (skip   (chunked +        (macOS virtual audio      pick BlackHole as
                            silence) overlap-add       device)                  their mic input
                                     crossfade)
   └──────────────── AUDIO HOT PATH: one low-latency streaming process ────────────────┘

   Control plane (separate): select voice · latency/level readout · monitor toggle · panic/bypass hotkey
```

**Critical rule:** audio frames stay inside one in-process streaming callback. Any UI/control
messaging is a *separate* control plane — **never** put PCM audio on a websocket in local mode.

## 3. Latency budget (the "feels live" math)

Total delay in a call = **our added latency + the call platform's network latency.** We control the
first. It is dominated by **chunk size** (we must buffer a chunk before inference can run):

```
Input chunk buffer      80–160 ms   ◄── dominant knob; tune in the real-time tool
RVC inference           10–40 ms    (fast on M-series GPU; ~22× slower on CPU → unusable)
Overlap-add / crossfade ~½ chunk    (needed so small chunks don't sound robotic)
Output buffer           20–40 ms
────────────────────────────────
Target added latency    ~120–250 ms
```

The enabling trick for low latency without artifacts: **overlap-add with a context/look-back
window** — feed the model recent past audio as context, infer on the small new chunk, crossfade the
seam. (This is what w-okada already implements — we don't reinvent it.)

## 4. Tooling — buy vs build

**MVP = assemble proven tools, don't build the engine.** The AI models and the real-time loop
already exist; we wire them together and add trained voices.

| Concern | MVP choice | Why |
|---|---|---|
| Voice model training | **Applio (RVC)** on Colab | Free GPU, cross-platform, No-UI notebook is ToS-safe |
| Offline test (laptop) | **w-okada** (CPU mode) | Prebuilt bundle — sidesteps the Windows fairseq wall |
| Real-time engine (Mac) | **w-okada** (MPS) | Solves streaming/crossfade/device-routing already |
| Virtual mic | **BlackHole** (macOS) / VB-CABLE (Win) | No custom driver needed for MVP |
| (Later) custom app | **Tauri + React + Python sidecar** | Branded UX; only after the engine is proven |

## 5. Key engineering rules (carried from the design phase)
1. Keep audio **out** of any websocket hot path — in-process streaming callback only.
2. **Chunk size is a tunable**, not a fixed value — sweep it for the quality/latency knee.
3. **VAD onset look-back** (~100–200ms ring buffer) so speech attacks aren't clipped.
4. **Noise suppression before conversion** — mic noise wrecks VC quality.
5. **Panic/bypass hotkey** to instantly route the real voice if the clone glitches mid-call.
6. **Monitor toggle** to hear the converted voice on a separate output.
7. **Per-app test matrix** — Zoom/Teams/Discord each handle mic selection + their own noise
   suppression differently.

## 6. Cross-platform notes (learned the hard way)
- **Windows + Python 3.11:** do **NOT** pip-install RVC / rvc-python — they need `fairseq`, which has
  no prebuilt wheel and fails to compile. Use Colab (Linux GPU) or the prebuilt w-okada app.
- **PyTorch on Windows:** torch **2.4.0 has a broken `fbgemm.dll`** dependency — use **2.5.1+** (CPU).
- **Apple Silicon:** PyTorch uses the GPU via **MPS** — this is what makes real-time viable locally.
- **Virtual mic:** BlackHole (macOS) is the equivalent of VB-CABLE (Windows).

## 7. Risks & mitigations
| Risk | Mitigation |
|---|---|
| Latency > 250ms on the Mac | Tune chunk size + overlap-add; measure early in M2 |
| Weak clone quality | Fix = cleaner / more training audio (not more epochs) |
| Virtual-mic quirks per app | Dedicated per-app test matrix in M3 |
| Third-party tool drift (Applio/Colab) | Pin versions; document exact steps; keep models locally |
| Ethics/consent for cloned voices | Require consent; add usage guardrails + disclosure |

## 8. Open questions
- Do we ship the product *as* configured w-okada + models, or build a custom wrapper UI? (M5 decision)
- Which chunk size wins the quality/latency knee on the specific M-series chip? (measure in M2)
- One canonical voice library vs user-trained voices — how are models packaged/distributed?
