# Product Requirements Document — Real-Time Voice Changer

> Status: **Core voice-cloning PROVEN** (trained model + good-quality live conversion). Next = deploy
> the engine on the Mac as a server (Phase A, §15). Date: 2026-07-21.
> Related: [ARCHITECTURE.md](ARCHITECTURE.md) · [TRAINING-COLAB.md](TRAINING-COLAB.md)

---

## 1. Summary

A desktop app that converts the user's live voice into a **selected cloned voice in real time**
and feeds it to a **virtual microphone**, so any call/streaming app (Zoom, Teams, Discord, Google
Meet, OBS) can use the cloned voice as its mic input with **no per-app integration**.

Think **"Voicemod, but with real voice cloning"** — the user keeps their own words, timing, and
emotion; only the *vocal identity* changes.

**Deployment model (finalized):** the heavy AI (the engine) runs on a **GPU server** — for us, the
team lead's **Apple Silicon Mac** on the local network. The user's laptop runs only a **thin client
+ GUI** that streams mic audio to the server and feeds the converted audio to a virtual mic. This
keeps **zero AI load on the user's laptop**, so any normal laptop can use it smoothly.

## 2. Problem & motivation

- Existing voice changers alter pitch/effects but don't produce a *believable, specific* target voice.
- Speech-to-text-to-speech clones exist but are **too slow** for live conversation (1–2s+) and strip
  away the speaker's natural prosody.
- Gap: a tool that is **both convincingly voice-cloned AND fast enough to feel live.**

## 3. Target users & use cases

| User | Use case |
|---|---|
| Team members / privacy-minded callers | Use a consistent cloned voice on work/social calls |
| Content creators / streamers | Perform as a character voice live in OBS |
| Localization/dubbing testers | Speak Urdu/English and output in a chosen voice, live |

Primary near-term user: **the internal team** (owner's laptop for build/test, team lead's Mac for the live demo).

## 4. Goals & non-goals

### Goals (MVP)
- G1. Convert live mic audio to a **trained target voice** with **exact-ish similarity**.
- G2. **Added latency ≤ ~250ms** on the real-time machine (feels live in a call).
- G3. Output routed to a **virtual mic** usable by Zoom/Teams/Discord/Meet/OBS.
- G4. Support **any spoken language** (Urdu, English, mixed) — conversion is language-agnostic.
- G5. Add new target voices by **recording a few minutes** and training a model.

### Non-goals (explicitly out of MVP)
- N1. Text editing / transcript / translation ("Studio mode") — later phase.
- N2. Shipping our own signed virtual-audio driver — use existing (VB-CABLE / BlackHole) for now.
- N3. CPU-only real-time — proven infeasible (see constraints); requires a GPU machine.
- N4. Mobile apps.

## 5. Functional requirements — MVP

- FR1. **Record** a target voice (5–10 min) on any machine; produce a clean training dataset.
- FR2. **Train** an RVC model from that dataset (on a GPU — free Google Colab).
- FR3. **Load** a trained model (`.pth` + `.index`) into the runtime.
- FR4. **Live convert** mic → cloned voice, streaming (chunked, low latency).
- FR5. **Route** converted audio to a virtual microphone.
- FR6. **Select / hot-swap** between trained voices without restarting the stream.
- FR7. **Monitor** toggle (hear your converted voice on headphones) + **panic/bypass** hotkey
  (instantly fall back to real voice if the clone glitches mid-call).
- FR8. **Latency + input-level readout** so the user can tune.

## 6. Requirements — later phases (not MVP)
- Custom branded UI (Tauri + React) wrapping the engine.
- One-click in-app training / voice management.
- Studio mode: editable transcript, AI rewrite, translation (Whisper + TTS).
- Own virtual-audio driver (signed) to remove the VB-CABLE/BlackHole dependency.
- Cloud-GPU option for users without a local GPU (jitter-buffered).

## 7. Success metrics
- **Latency:** median added mic→virtual-mic ≤ 250ms on the M-series Mac.
- **Quality:** blind listeners rate the clone as "clearly the target voice" and "natural, not robotic."
- **Reliability:** no dropouts/glitches over a 10-min call; panic key works instantly.
- **Onboarding:** a new voice goes from recording → usable model in < 2 hours (mostly unattended training).

## 8. Constraints & assumptions
- **Owner's dev laptop has NO GPU** → cannot do real-time or training locally.
  Measured: Seed-VC on CPU ran at **RTF ≈ 22.5** (22× slower than real-time).
- **Real-time target = team lead's Apple Silicon (M-series) MacBook** (Metal/MPS GPU).
- **Training = free Google Colab GPU** (no local GPU or paid cloud needed for MVP).
- **Windows cannot pip-install RVC** (fairseq won't compile) → use prebuilt tools / Colab / Mac.
- Voice conversion preserves the **input language** — output language always = spoken language.
- **Architecture is client-server (finalized):** engine on a GPU server (Mac on LAN); user laptop is
  a thin client. LAN keeps network latency negligible; cloud GPU is a later fallback for remote users.

## 9. Risks (see ARCHITECTURE.md §Risks for mitigations)
1. Real-time latency budget on the Mac not meeting ≤250ms.
2. Clone quality depends heavily on clean training audio.
3. Virtual-mic setup differs per OS/app; per-app testing needed.
4. Dependence on third-party tools (Applio/Colab/w-okada) that change over time.
5. Legal/ethical: cloning others' voices requires consent; add usage guardrails.

## 10. Roadmap / milestones
- **M0 — Engine proof (DONE):** ran voice conversion end-to-end on CPU; confirmed quality is viable
  and that a GPU is required for real-time.
- **M1 — First trained voice (IN PROGRESS):** record → train on Colab → test offline on laptop.
- **M2 — Real-time on the Mac:** w-okada + trained model → speaker out, measure latency.
- **M3 — Virtual mic:** route into Zoom/Teams/Discord; per-app test matrix.
- **M4 — Voice library + panic/monitor/hot-swap** polish.
- **M5 — Client-server split + custom GUI:** engine as a server on the Mac; custom thin-client GUI
  on user laptops (this is where the two-person split below applies).
- **M6 (later) — Studio mode** (transcript/translation).

---

## 11. System architecture (the three parts)

Because the engine runs on the Mac but the mic and virtual mic are on the user's laptop, the system
has **three** parts:

```
   USER'S LAPTOP (thin)                                   GPU SERVER = Mac (heavy)
 ┌──────────────────────────────────────────┐          ┌───────────────────────────┐
 │  [B] Client runtime                        │  audio  │  [A] Engine                │
 │      mic capture → stream out              │───────► │      RVC inference on GPU  │
 │      virtual-mic output ◄── converted audio│◄─────── │      trained voice models  │
 │              ▲  controls / status          │  (LAN)  └───────────────────────────┘
 │  [C] GUI ────┘ (talks to B on localhost)   │
 └──────────────────────────────────────────┘
```

- **[A] Engine** — runs on the Mac (GPU). Does the RVC voice conversion. **(Owner builds this.)**
- **[B] Client runtime** — runs on the user's laptop. Captures the mic, sends audio to the engine,
  receives converted audio, writes it to the virtual mic. Exposes a **local control API** for the GUI.
  **(Owner builds this.)**
- **[C] GUI** — runs on the user's laptop. A visual control panel that talks to **[B]** over
  `localhost`. **Does NOT touch audio or AI.** **(GUI developer builds this.)**

## 12. Team split (who builds what)

| Part | Owner |
|---|---|
| **[A] Engine** (RVC inference server on the Mac) | **Engine dev** (project owner) |
| **[B] Client runtime** (mic + virtual mic + streaming + local control API) | **Engine dev** (project owner) |
| **[C] GUI** (control-panel frontend) | **GUI developer** |

The GUI and the engine are decoupled by the **local control API** (§13.4). The GUI developer codes
against that API and can build in parallel — they never need to touch audio, GPU, or RVC.

---

## 13. GUI specification (for the frontend developer)

### 13.1 What the GUI is
A **control panel** for the voice changer. It lets the user connect to the engine, pick a voice,
start/stop live conversion, adjust a few settings, and see status (latency, levels, connection).
**It is a pure frontend** — it sends control commands to the local client runtime **[B]** and shows
status back. It does **not** record audio, run AI, or handle the virtual mic (the runtime does all that).

### 13.2 Where it runs
On the **user's laptop**, talking to the local client runtime at `http://127.0.0.1:<port>`.
Build it as a standalone web app (can later be wrapped as a desktop app). Suggested stack:
**React + TypeScript** (styling of your choice). No server code in the GUI project.

### 13.3 Screens & controls

**A. Connect / setup**
- Field to enter the **GPU server (Mac) address** (host:port) → sent to the runtime.
- **Connect** button + a clear status indicator (Disconnected / Connecting / Connected).

**B. Main control panel** (shown once connected)
- **Voice selector** — dropdown or cards listing the trained voices (from the engine). Selecting one
  hot-swaps the active voice.
- **Start / Stop** — big, obvious primary button. Start begins live conversion; Stop ends it.
- **Bypass / Panic** — prominent, always-reachable toggle that instantly passes the user's *real*
  voice through (for when the clone glitches mid-call).
- **Monitor** toggle — hear your own converted voice in headphones.
- **Pitch** slider — shift pitch up/down (semitones), e.g. −24…+24, default 0.
- **Similarity (Index)** slider — 0…1, how strongly to match the target voice (advanced, default ~0.5).
- **Device selectors** — input mic, output (virtual mic), optional monitor device.
- **Status/telemetry** — connection state, **latency (ms)**, **input & output level meters**, running indicator.
- **(Advanced/collapsible)** — chunk size, gain in/out, reconnect, light/dark theme.

### 13.4 Control API contract (GUI ⇄ local runtime) — proposal to finalize together

Base URL: `http://127.0.0.1:<port>` (the local client runtime **[B]**). Audio never goes through
these calls — they are control + status only.

| Method | Endpoint | Purpose | Example payload / response |
|---|---|---|---|
| GET | `/api/health` | is the runtime up | `{ "status": "ok", "version": "..." }` |
| POST | `/api/engine` | set/connect the Mac server address | `{ "host": "192.168.1.50", "port": 8080 }` |
| GET | `/api/engine` | engine connection status | `{ "connected": true, "latencyMs": 12 }` |
| GET | `/api/voices` | list trained voices | `[ { "id": "myvoice", "name": "My Voice" } ]` |
| GET | `/api/devices` | list local audio devices | `{ "inputs": [...], "outputs": [...] }` |
| POST | `/api/config` | set session settings | `{ "voiceId", "inputDeviceId", "outputDeviceId", "monitorDeviceId", "chunkMs", "pitch", "indexRate" }` |
| POST | `/api/start` | start live conversion | `{ "ok": true }` |
| POST | `/api/stop` | stop | `{ "ok": true }` |
| POST | `/api/voice` | hot-swap voice | `{ "voiceId": "friend" }` |
| POST | `/api/params` | live-update params | `{ "pitch": 0, "indexRate": 0.5, "gainIn": 1, "gainOut": 1 }` |
| POST | `/api/bypass` | panic/bypass on/off | `{ "enabled": true }` |
| POST | `/api/monitor` | monitor on/off | `{ "enabled": true }` |
| WS | `/api/status` | live status stream | `{ "running", "latencyMs", "inputLevel", "outputLevel", "bypass", "error" }` |

*(Endpoint names/shapes are a starting point — engine dev and GUI dev finalize them together. The
important part is the shape: control via REST, live status via WebSocket, no audio in the GUI.)*

### 13.5 UI states
`Disconnected → Connecting → Connected(Idle) → Running → (Bypassed) → Error`. Disable Start until
connected; make Bypass/Panic reachable whenever Running; show errors clearly (e.g. "engine
unreachable").

### 13.6 Out of scope for the GUI
Audio capture/playback, the virtual mic, RVC/AI, model training, and the network link to the Mac —
all handled by the client runtime **[B]** and engine **[A]**. The GUI only sends commands and shows status.

### 13.7 Definition of done (GUI)
Connect to the runtime → pick a voice → Start → see live latency + level meters → adjust pitch/index →
toggle monitor → hit Bypass → Stop. All via the control API, on both light and dark themes.

---

## 14. Current status — what's built & tested (as of 2026-07-21)

**✅ DONE / PROVEN:**
| Item | Status |
|---|---|
| Record a voice → train an **RVC model** | ✅ Done (trained on Google Colab / Applio) |
| Cloned-voice **quality** | ✅ Good — confirmed as clearly similar to the target |
| **Convert audio** with the model (file in → cloned voice out) | ✅ Works (e.g. friend's speech → owner's voice) |
| Run it **live** end-to-end | ✅ Proven on a Windows laptop via w-okada VCClient |
| Full **documentation** (this PRD, ARCHITECTURE, TRAINING) | ✅ Done |
| Trained model files | ✅ In `models/` — `myvoice_300e_7800s.pth` + `myvoice.index` |

**❌ NOT DONE YET (the gap to the product):**
| Item | Status |
|---|---|
| Engine running **on the Mac** as the server | ❌ Was tested on a laptop, not the Mac |
| **Thin client** on user laptop → connects to the Mac | ❌ Not set up |
| **Virtual mic** → shows up inside Zoom/Teams/Discord | ❌ Not done |
| **Custom desktop app** (our own UI) | ❌ Still using VCClient's built-in UI |

**Summary:** the hard part — the AI cloning — is **proven and good**. What remains is **plumbing**
(put it on the Mac, connect the laptop, add the virtual mic) and **polish** (our own desktop app).

**Key finding:** a user laptop **without a GPU cannot** run this in real time (measured ~22× too slow
on CPU → choppy). This is *why* the engine must run on the Mac (GPU), with the user laptop as a thin
client. This matches exactly what the team lead asked for.

## 15. Phase A — Mac-as-server setup (DO THIS NEXT, no coding)

Goal: prove the whole vision — **engine on the Mac, user laptop stays light, cloned voice into Zoom** —
using the prebuilt VCClient, before investing in the custom app (Phase B). See §11 for the architecture.

### 15.0 What's in the repo vs. what you download (READ FIRST)

**✅ You GET these when you clone the repo:**
- `docs/` — this PRD + ARCHITECTURE + TRAINING-COLAB
- `models/` — the **trained voice** (`myvoice_300e_7800s.pth` + `myvoice.index`) — ready to load
- `recordings/` — the source audio

**⬇️ NOT in the repo — download / install these yourself** (they were excluded because they're large
and re-downloadable — GitHub blocks files >100 MB):

| Thing | Why it's not in the repo | What to do |
|---|---|---|
| **VCClient app** (was `tools/`) | 2.5 GB + files >100 MB; and you need the **Mac** build anyway, not the Windows one | Download the Mac version — link in §15.1 |
| **RVC helper models** (hubert / contentvec / rmvpe) | Big; VCClient fetches them itself | **Nothing** — auto-downloads on first run |
| **VB-CABLE** (virtual mic) | OS-level audio driver, per machine | Install on the laptop running the client (§15.2) |

**Bottom line:** cloning gives you the **trained voice** already. You only need to download **VCClient (Mac)**
and **VB-CABLE**, then load the voice into VCClient. That's it.

### 15.1 On the team lead's Mac (the SERVER — does the AI work)
1. **Download VCClient for Mac (Apple Silicon):**
   `https://huggingface.co/wok000/vcclient000/resolve/main/vcclient_mac_2.0.78-beta.zip` (~0.5 GB)
2. **Unzip** it.
3. **Run `startHttps.command`** (use the **https** one — needed so the laptop's browser can access the mic).
   - macOS blocks unsigned apps: **Ctrl+click → Open**, then confirm.
   - **Allow microphone access** if prompted (System Settings → Privacy → Microphone).
4. **First run downloads helper models** (one-time). Wait until it prints it's ready (serves on port **18000**).
5. **Load the trained voice** into VCClient — the files are **already in the cloned repo's `models/` folder**
   (`myvoice_300e_7800s.pth` + `myvoice.index`). In VCClient: thumbnail strip → `edit` → empty slot →
   Voice Changer Type = **RVC** → select those two files → upload.
6. **Get the Mac's local IP** (System Settings → Wi-Fi → Details → e.g. `192.168.1.50`).
7. **Allow the port through the Mac firewall** so the laptop can connect.
8. **Keep the VCClient window running** — it *is* the server.

**Mac requirements:** Apple Silicon (M-series), ~3 GB free, on the **same Wi-Fi** as the user.

### 15.2 On the user's laptop (the thin CLIENT — stays light, GPU not required)
1. Install **VB-CABLE** (free virtual-audio device) — this is the "virtual mic" Zoom will use.
2. Open a browser (Chrome) → go to **`https://<mac-ip>:18000`** → accept the self-signed certificate warning once.
3. In the VCClient page: audio mode = **Client**; **input** = laptop mic; **output** = **VB-CABLE**.
4. Select the **myvoice** model → **Start** → talk → cloned voice comes out (processed on the Mac).
5. In **Zoom/Teams/Discord**, choose **VB-CABLE** as the microphone.

**Laptop requirements:** just a browser + VB-CABLE. **No GPU, no Python, no AI install.**

### 15.3 What we prepare / provide
- The trained model files (from `models/`) → copied to the Mac
- The Mac's IP address → entered on the laptop
- Both devices on the **same network**

### 15.4 Gotchas (known trip-ups)
- **Mic needs HTTPS:** browsers block the mic on plain `http://` for a remote address → always use
  `startHttps.command` + `https://<mac-ip>:18000` (accept the cert warning once).
- **Same network required:** if user and Mac aren't on the same Wi-Fi, use a secure tunnel
  (e.g. **Tailscale**) — a bit more setup and latency.

### 15.5 Success criteria for Phase A
Talking on the laptop → the **cloned voice** is heard in a **real Zoom/Discord call**, **smoothly**,
with the **user laptop staying light** (works with or without a GPU). If yes → the concept is validated
and we proceed to **Phase B** (custom desktop app + optionally move training onto the Mac too, per §12).
