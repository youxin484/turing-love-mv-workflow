# AE 2022, FFmpeg 8, Choreography, Typography & QA Hard Rules

Reference checklist distilled from 13 production iterations (`v2.0` → `v2.13`) of **《Turing Love（图灵之恋）》**. Include the relevant rules in every `dsh` brief.

---

## 1. Workstation Paths & CLI Gotchas
- **Python**: Always invoke `python` (never bare `python`, which hits the broken WindowsApps stub).
- **After Effects 2022**: `<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe` and `aerender.exe`. Always run AE builds/renders **serially** (never parallel).
- **FFmpeg 8**: `-vsync` is removed; ALWAYS use `-fps_mode cfr` or `-fps_mode vfr`.
- **File-Size Safety**: Never read raw videos >10MB directly; extract compact JPG contact sheets (<3MB) for visual QA.

---

## 2. After Effects 2022 ExtendScript (JSX) Survival Laws
1. **Fresh-Handle Law (prevents `FATAL ReferenceError: 对象无效`)**:
   - In AE 2022, calling `addProperty()` on a vector shape group invalidates previously cached JS references to sibling properties/groups.
   - **Rule**: Perform ALL structural `addProperty()` calls first, then re-walk fresh handles (`grp.property(...)`) before setting values or keyframes.
2. **Modal-Free Shutdown**:
   - Always close projects with `app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES)` before `app.quit()` so AE never hangs on a "Save changes?" modal.
3. **Hard Build Gate**:
   - Every JSX builder must log `BUILD_RESULT layers=<n> failures=0 ...` and run Z-order & geometry assertions before saving `.aep`. The PowerShell render wrapper must abort if `FATAL` appears or `failures != 0`.

---

## 3. Zero-Wobble Choreography & Motion Tracking Laws
1. **No Procedural Wobble**: Main dancing characters in chorus sections MUST keep `Rotation == 0.00°`, constant `Scale` (no jelly/squash-stretch pop), and `motionBlur = false`. Never add artificial left-right rocking or hopping.
2. **Original-MV Frame Lock**: Follow original pose switches AND multi-frame holds (`>=8f` dead-flat `(0, 0)` holds). Split paired poses (e.g., `DUO_POINT`) into zero-seam left/right halves when the two characters slide toward each other and snap home on the next pose.
3. **Repeated-Section Shift Detection**: Always cross-correlate Chorus 2 vs Chorus 1 (or repeated bridges) against the original MV to catch exact sub-beat offsets (e.g., `-2` frames in Turing Love), and generate the second chorus spec from the first via a single source-of-truth script.
4. **Crisp Dynamic Accents**:
   - Vertical settle dips (`+dy`) on arm drops / palm flips / beat accents, returning cleanly to `0`.
   - Subtle U-arc (`dx: ∓28 -> ±28`, midpoint `dy: +28 -> 0`) on swaying wave phrases.
   - Fast directional flicks (`4f` windup → fast flip) complete *before* bottom-corner cameos pop in.

---

## 4. Bottom-Corner Pop-Out Cameos & Callout Stickers
1. **Zero-Gap Rotated Bottom-Edge Formula ("零镂空")**:
   - Rotating a sprite of display width `W_disp = a.w * (scale / 100)` by `|tilt|` around bottom-center `(cx, cy)` lifts the outer bottom corner UP to `y_high = cy - (W_disp / 2) * sin(|tilt|)`.
   - **Mandatory pin**: `cy = Math.ceil(1080 + (W_disp / 2) * Math.sin(Math.abs(tilt) * Math.PI / 180) + 14)`.
   - **Hard Gate**: Assert `highest_bottom_corner_y = cy - uplift >= 1080` for EVERY corner cameo (guarantees `0.0 px` white gap under BOTH rotated bottom corners).
2. **Readable Pop Kinematics**:
   - Turn `motionBlur = false` on corner cameos so characters stay 100% solid and sharp (no translucent blur streaks).
   - Recommended timing (24fps): `24f` (`1.00s`) minimum window for chorus cameos (`7f` tilted slide-out `±26° -> ±12° -> ±14°` → `13f` solid hold at `±14°` → `4f` fast tilted retract `±14° -> ±28°` back off the corner).
3. **Callout Stickers (`\ ... /` Style)**:
   - Match uniform light comic style: white fill (`#FFFFFF`), bold theme-colored stroke (`7px`), crisp white outer rim (`6px`), flanking `\ ... /` brackets, `motionBlur = false`, Z-rank **above** the cameos.
   - **Tilt Sign Lock**: Left callout tilts **clockwise (`+14°`)** parallel to the left character's `+14°` inward lean; right callout tilts **counter-clockwise (`-14°`)** parallel to the right character's `-14°` lean.
   - Retract and fade/scale the sticker **with** the character across `f1-4..f1` so it never floats alone after the body leaves.

---

## 5. Typography & Color Laws
1. **Fixed-Font-Size Vertical Latin+CJK Columns**:
   - NEVER call per-character `fit_text(ch, glyph_h)` on mixed-case Latin strings (e.g., `DeepSeek娘`) — that stretches lowercase `e` to match capital `S`, making `DeepSeek` look like `Deepseek`!
   - Always pick **ONE fixed font size** for the entire vertical column (fitting capital `'D'`/`'S'` to `cap_h`), crop each glyph tightly, stack vertically, and assert **`ink_height('S') / ink_height('e') >= 1.25`**.
2. **Zero-Pink HSV Gate**:
   - Scan every forged plate & procedural frame with `pinkgate.pink_px` (HSV hue `313..352`, `sat >= 0.40`). Require `0 px` on all forged UI/plates/backgrounds/covers.
   - Explicitly exempt only canonical multi-color guest character art (e.g., `cheer_gemini_a.png` eyes/hair) — never butcher canonical sprite colors.
   - Avoid direct Orange `#FF7A2F` → Blue `#2D6BFF` linear gradients on text/edges (the midpoint crosses purple/magenta); use hard splits or per-glyph alternating colors instead.

---

## 6. Cross-Slice Seam & Cover Gates
1. **Seam Plate-Reuse Law**: Across any hard cut where corner wedges, borders, or backgrounds persist (e.g., Seam 2, Seam 3, Seam 5), the downstream slice MUST import the **byte-identical** (`sha256` asserted) plates or exported `lf_last` handoff PNG (`mean_diff == 0.000000`) from the upstream slice.
2. **Anti-Hidden-Flash Gate**: Run dense per-frame max-luma checks (`< 248`) across `[seam - 10 .. seam + 10]` so single-frame white flashes hidden 1 frame before a seam can never slip past single-frame seam strips.
3. **16:9 (`1920×1080`) & 4:3 (`1440×1080`) Dual Covers**:
   - Forge at 2× (`3840×2160` / `2880×2160`) → LANCZOS downsample; export lossless `.png` + `q95 / 4:4:4 (subsampling=0)` `.jpg`.
   - Recompose 4:3 **natively** (never center-crop 16:9).
   - Hard gates: `pink_px == 0`, `title × character overlap == 0 px`, `clearance >= 12 px` on both sides, `|eye_y_L - eye_y_R| <= 1.0 px`, zero clipped face/hands/tail at left & right edges.
