---
name: 2d-fan-mv-studio
description: >-
  End-to-end production workflow for creating frame-locked 1080p/24fps 2D fan-remake MVs
  (and matching 16:9 + 4:3 covers) using a strict three-way division of labor: Antigravity
  (Lead Director, frame-by-frame analysis, deterministic briefs, visual QA), Codex CLI
  (all character/prop/effect artwork), and DeepSeek Harness `dsh` (Pillow 2x asset forging,
  After Effects 2022 JSX project builds, aerender, FFmpeg slice/master assembly). Use this
  skill whenever the user wants to remake a 2D anime/Vocaloid/pop MV with custom characters,
  polish MV slices/seams/choreography, or generate matching 16:9 & 4:3 Bilibili/YouTube covers.
---

# 2D Fan-MV Studio (Frame-Locked Slice Production Workflow)

Battle-tested on the full-length 1080p/24fps **《Turing Love（图灵之恋）· Claude 娘 × DeepSeek 娘》** remake (`5299 frames / 220.79s`, 7 frame-exact slices, 0-frame drift, 0-sample audio lag, CRF 12, matching 16:9 & 4:3 covers; reference repo `<REPO>`).

Read [AE, FFmpeg, Motion & QA Hard Rules](./references/ae_ffmpeg_and_qa_rules.md) whenever writing or reviewing briefs for choreography, AE JSX builders, typography, seam handoffs, or covers.

---

## 1. Strict Three-Way Division of Labor (NEVER Violate)

| Role | Owner | Responsibilities | Strictly Forbidden |
|---|---|---|---|
| **Lead Director & QA** | **Antigravity** | Analyze original MV frame-by-frame, measure exact pose/pause/shift/motion `(dx, dy)` pixel curves, lock palette & visual rules (`MV_RULES_LOCKED.md`), write deterministic briefs, visually inspect every rendered contact sheet & 2× crop. | Drawing/editing character art; writing large Python/JSX pipelines directly (unless user explicitly opts in). |
| **Art Studio** | **Codex CLI** (`run_codex_batch.py`, `-s read-only`) | Generate, pose-match, normalize, and refine ALL character sprites, expressions, cameos, and custom illustrated props. | Coding AE/FFmpeg assembly pipelines. |
| **Engineering & Render** | **DeepSeek Harness (`dsh`)** (`run-dsh.ps1`) | Build all 2× Pillow plates/typography/UI assets, author/run After Effects 2022 JSX builders, run `aerender`, encode slices, run automated hard gates, assemble CRF 12 master, and render QA proof sheets & covers. | Inventing unverified choreography, bypassing hard gates, or leaving `_tmp_*.mov` files. |

### `dsh` Channel Priority (Machine Standard)
1. **Primary**: Volcano Engine Ark Agent Plan (`-Patch <DSH_PATCH_PATH>`, GLM-5.4).
2. **Automatic Fallback (on `429 AccountQuotaExceeded`)**: Official DeepSeek (`-Patch none`, V4.1 Flash).
3. **Mandatory 5-Min Supervision**: For every long `dsh`/AE task, immediately start a `*/5 * * * *` monitoring cron checking `manage_task(status)` and `Get-Process AfterFX, aerender, ffmpeg`. If `AfterFX.exe` stalls (`>5 min`, low CPU, `FATAL` in build log), kill the hung process to unblock `dsh`. **Cancel the cron immediately when the task completes.**

---

## 2. Six-Phase Production Pipeline

### Phase 1 — Source Decomposition & Locked Rules
1. Extract single continuous master audio (`source/audio.wav`, 48kHz stereo) and inspect exact frame count `N`, FPS (`24/1` CFR), and BPM of `source/<orig>.mp4`.
2. Partition the MV into **6–8 logical, frame-exact slices** whose frame counts sum strictly to `N` (e.g., Intro/A1/B1, Chorus 1, Interlude/Manga 1, A2/B2, Chorus 2, Manga 2, Outro).
3. Create `v2/MV_RULES_LOCKED.md` locking:
   - Vocal-to-color mapping (e.g., Female = Sapphire Blue `#2D6BFF`, Male = Warm Orange `#FF7A2F`, Duet = Hard Left|Right Split, **ZERO PINK/MAGENTA** with explicit exemptions only for canonical multi-color guest sprites).
   - Character canon rules (e.g., zero unauthorized clothing such as white lab coats on chibi sprites).
   - Cross-slice hard-cut plate-reuse law & zero-wobble choreography law.

### Phase 2 — Sprite Generation & Normalization (Codex)
1. Catalog every unique pose, expression, cameo, and prop needed across slices.
2. Generate all sprites via Codex (`run_codex_batch.py`) and normalize to a uniform transparent canvas (`assets_norm/`, consistent foot anchor `[640, 1160]`, tight alpha threshold, face-center probes recorded in manifest).

### Phase 3 — Frame-Accurate Analysis & Deterministic Briefs (Antigravity)
Before delegating any slice to `dsh`, **measure the original MV directly** (never guess):
1. **Choreography**: Extract frame-by-frame pose intervals & pauses; cross-correlate repeated sections (e.g., Chorus 2 vs Chorus 1) to catch exact global frame shifts (`-2f` in Turing Love).
2. **Motion Curves**: Track exact `(dx, dy)` pixel translations per pose (inward slide-together on split-duo poses, crisp vertical settle dips on hand-drops/palm-flips, subtle U-arc during chest waves, fast directional flick *before* corner cameos pop).
3. **Seam Handoffs**: Capture `last_frame(slice_k)` and `first_frame(slice_{k+1})` side-by-side; require exact handoff BG plates (`mean_diff == 0.000000`) or byte-identical (`sha256`) shared corner/UI plates across hard cuts.
4. Write a self-contained brief (`v2/dsh_<step>_brief.md`) specifying exact frame ranges, coordinates, scale/rotation keyframes, hard gates, and required QA comparison sheets.

### Phase 4 — Asset Forging, AE Build, & Slice Rendering (`dsh`)
1. Forge all UI, typography, speech bubbles, callouts, and procedural backgrounds at **2× supersampling** (`SS=2`, placed at `50%` in AE) with automated `pinkgate.pink_px == 0` and tofu/font audits.
2. Build `.aep` via `AfterFX.exe -r v2/build_<slice>.jsx` (serial only — never run two AE instances concurrently), verifying `BUILD_RESULT failures=0` and zero `FATAL` entries.
3. Render via `aerender.exe` → temp `.mov` → encode `out/slice_<name>_v2.mp4` (`h264 yuv420p`, `24fps CFR`, audio trimmed from `source/audio.wav`) → **delete temp `.mov` immediately** → run `ffprobe` stream/frame assertions → generate `v2/compare_<slice>_v2_vs_orig.jpg`.

### Phase 5 — Master Assembly & All-Seam Hard Gates (`dsh` + Antigravity QA)
Run `v2/assemble_master_v2.py` to stitch all slices against the **single continuous `source/audio.wav`** at `CRF 12`:
- **Slice & PTS Gate**: Exact sum `== N` frames, uniform `1/fps` PTS grid (`0.0000` frame drift).
- **Audio Gate**: Whole-track & per-seam cross-correlation lag `== 0 samples`, `corr > 0.998`, strictly `2 streams` (`h264 + aac`).
- **Seam & Flash Gate**: Every seam's `master` vs `slice` transcode diff `<= 3.0/255` (typically `< 0.9/255`), zero black frames, dense seam-window max-luma `< 248` (catches hidden 1-frame white flashes).
- **Zero-Temp Gate**: `0` leftover `_tmp_*.mov` anywhere in workspace.
- **Visual QA (Antigravity)**: Visually inspect `compare_<slice>_v2_vs_orig.jpg`, `compare_master_seams.jpg`, and 2× detail crops via `read_file` (obeying the 14MB yellow / 20MB red file-size iron rules; never read raw >10MB MP4s directly).

### Phase 6 — Official-Style 16:9 & 4:3 Covers (`dsh` + Antigravity QA)
1. Fetch or extract the original MV's official cover reference.
2. Forge native 2× covers (`3840×2160` → `1920×1080` 16:9, AND **native recomposed** `2880×2160` → `1440×1080` 4:3 for Bilibili — never center-crop 16:9!).
3. Export both lossless `.png` and `q95 / 4:4:4 (subsampling=0)` `.jpg`, asserting `pink_px == 0`, `title × character overlap == 0 px`, `clearance >= 12 px`, and `|eye_y_L - eye_y_R| <= 1 px`.
4. Visually inspect the side-by-side comparison sheet against the original cover before delivery.
