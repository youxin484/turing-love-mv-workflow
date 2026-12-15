# Turing Love v2.13 — Final 5-Point Polish · Report

Scope: 4 slices rebuilt + re-rendered, master re-assembled, all v2.10 / v2.12 hard rules preserved.
Proof sheet: `v2/compare_v213_final_polish.jpg` (2470×2560, 1.04 MB, decoded 1:1 from the deliverables).

---

## Item 1 — exact callout tilt `+14°` (left) / `-14°` (right)

| where | layer | before | after |
|---|---|---|---|
| Chorus 1 | `PROP_Q` shout `\ Question! /` | rot −10, dx 170, dy −415 | **rot +14.0**, dx +135, dy −485 |
| Chorus 1 | `PROP_A` shout `\ Answer! /` | rot +10, dx −170, dy −415 | **rot −14.0**, dx −135, dy −485 |
| Chorus 2 | same two (exact −2 shift kept) | same | same |
| Outro | 3 × `CALLOUT_O` / `CALLOUT_B`, left + right | y 650, −10 / +10 | **y 615**, left **[285,615,+14.0]**, right **[1635,615,−14.0]** |

`+14°` = clockwise = sloping down-right on the LEFT, `−14°` = counter-clockwise on the RIGHT —
100 % parallel to the cameos' `+14°` / `−14°` inward lean, as in the original MV `f=4606`.
AE gate (`POP GATE`, both chorus builds):

```
POP STICKER PROP_Q_SHOUT '\ Question! /' rotated bbox x 156..594  y 564..760  (face top 805 -> 45 px clear)  rot 14
POP STICKER PROP_A_SHOUT '\ Answer! /'   rotated bbox x 1344..1746 y 563..751  (face top 807 -> 56 px clear)  rot -14
```

Both stickers stay fully inside 1920×1080 (≥24 px margin) and 45 / 56 px clear of the faces.

## Item 2 — slightly larger cameos + mathematically ZERO-gap under BOTH rotated bottom corners

Every cameo is pinned per-plate instead of at one fixed y:

```
uplift = (w * scale/100 / 2) * sin(14°)
Outro  cy = ceil(1080 + uplift + 14)      Chorus  yb = ceil(1080 + uplift + 12)
```

| set | scale | pin | highest rotated bottom corner |
|---|---|---|---|
| Outro beats 1/3 `CHEER_GEMINI` / `CHEER_CHATGPT` | 56 → **64** | 1150 / 1146 | 1094.1 / 1095.0 |
| Outro beat 2 `CAMEO_EULER` / `CAMEO_FERMAT` | 45 → **52** | 1147 / 1148 | 1094.4 / 1094.4 |
| Outro beat 4 `CHEER_GEMINI` / `CAMEO_PYTH` / `CAMEO_RIEM` / `CHEER_CHATGPT` | 56/38/38/56 → **62/44/44/62** | 1149 / 1156 / 1154 / 1144 | 1094.9 / 1094.0 / 1094.3 / 1094.6 |
| Chorus `PROP_Q` / `PROP_A` | 56 → **62** | 1147 / 1142 | 1092.9 / 1092.6 |
| Chorus `PROP_EULER` / `PROP_FERMAT` (C1), `PROP_PYTH` / `PROP_RIEM` (C2) | 46 → **52** | 1145 / 1146, 1166 / 1163 | 1092.4 / 1092.4, 1092.8 / 1092.4 |

Gates: `OUTRO POP GATE OK: 10/10 … HIGHEST rotated bottom corner >= 1094 > 1080 -> 0.0 px white gap
under BOTH rotated bottom corners`; `POP GATE OK: 6 corner layers … HIGHEST rotated bottom corner
>= 1080 => 0.0 px gap on BOTH corners` (Chorus 1 and Chorus 2, still 24 f windows 7 f pop / 13 f
hold / 4 f retract, `motionBlur=false`, Chorus 2 exactly −2 f).
Proof: row 1b of the sheet draws the **real plate rectangle** (yellow) plus the `y=1079` frame edge
(magenta) on identical 2× corner crops — v2.12 (`.pre_v213.bak` geometry) vs v2.13.

## Item 3 — Outro `3:25` chalk credits `DeepSeek娘` / `Claude娘` (fixed font size)

`build_vertical_chalk_credit()` replaced the per-character `fit_sticker()` loop:

* ONE fixed font size per column, fitted so capital `S` / `C` ink = `cap_h_2x`
  (DeepSeek娘 → size 112 @2x = 56 px, cap 42 px display; Claude娘 → size 119 @2x, cap 46 px).
* every glyph (upper / lower / CJK) rendered at that exact size, tight-cropped, centred into one
  column, `chalkify(depth=0.28, holes=0.02)`; white chalk fill + theme stroke + white rim.
* HARD GATE: `ink_height('S') / ink_height('e') = 86/66 = 1.303 ≥ 1.25` ✔
* `CHALK_V_L` `DeepSeek娘` @ **[825, 315]**, 80×430 px display (target 410–445) ✔
* `CHALK_V_R` `Claude娘` @ **[1150, 645]**, 84×365 px display (target 345–380) ✔
* title `图灵之爱` untouched; the only Chinese on the whole board is `图灵之爱` + `娘`
  (asserted in the builder: any other CJK char raises `SystemExit`).

**Note (scene, not a regression):** at `lf 350..409` (beat 2A) chibi Claude stands in front of the
right column — identical to v2.12 — so at the brief's proof frame `lf 370` the column is ~74 %
covered. It is fully clear during `lf 410..439` (Claude hangs off-frame), which is what the sheet's
`lf 430` cells show. If an always-visible credit is preferred, the measured alternatives are
`x=760, y=645` (99.5 % visible, left of the title) or `x=1150, y=250` (90.5 % visible, upper right).

## Item 4 — Step 2 `0:10` blackboard `DeepSeek娘`

`vstack_chars()` now resolves ONE fixed font size for the whole string (capital fitted to
`glyph_h`, `fixed_size_for_cap()`), then renders every glyph at that size:

* `CH_SUB_L` `DeepSeek娘`: fixed size **139 @2x**, `ink(S)=107 / ink(e)=83 = 1.289 ≥ 1.25` ✔
  column 67×530 px display (was 52×551 with an inflated lowercase `e`).
* `CH_SUB_R` `Claude娘`: fixed size 134 @2x, 64×404 px display, capital `C` taller than `l/a/u/e`.
* `CH_SUB_BOTH` white-on-white rim `8*SS → 0` → `rim_px 0` in the manifest, plate height 74 → 58 px
  (clean single-layer chalk, same crispness as the credit cards).
* Side benefit: the `AI Love？` / `You Know？` silhouette gags use the same helper and now read with
  correct capital/lowercase proportions.

## Item 5 — Outro `3:30` wider `♥ × 🧪`

`CHALK_HEART` 716 → **648**, `CHALK_X` **960** (unchanged), `CHALK_FLASK` 1214 → **1276** →
**312 / 316 px** centre-to-centre (was 244 / 254), same scales 34 / 30 / 38.

---

## Build / render / master results

| stage | result |
|---|---|
| `build_step2_assets.py --skip-pie-if-exists` | 90 plates, 247 pie frames **reused**, ZERO-PINK 0 px, cap-height gate OK |
| `render_step2_v2.ps1` | `out/slice_step2_v2.mp4` **1155 f**, 2 streams h264 yuv420p + aac, 48.125 s, 25.8 MB |
| `build_chorus1_assets.py` + `render_chorus1_v2.ps1` | 74 PNG, 0 pink, `BUILD_RESULT failures=0`, `out/slice_chorus1_v2.mp4` **645 f**, 26.875 s |
| `build_chorus2_assets.py` + `render_chorus2_v2.ps1` | idem, **645 f**, −2 shift preserved (`PROP_Q 192..216` vs C1 `194..218`) |
| `build_outro_assets.py` + `render_outro_v2.ps1` | 36 plates, solid-core 6/6, `BUILD_RESULT failures=0`, `out/slice_outro_v2.mp4` **733 f**, 30.542 s |
| `verify_handoff_v210.py` | `CH1_HANDOFF_BG` / `CH2_HANDOFF_BG` lf 644 → mean **0.000000 / 0.000000** → Step 3A / 3B NOT re-rendered |
| `qa_seam2_seam5.py` | **QA PASS: ALL SEAM 2 / SEAM 5 GATES GREEN** (re-run on the new master) |
| `assemble_master_v2.py` | `out/turing_love_v2_1080p.mp4` **5299 f** / 220.791667 s / 247.9 MB / CRF 12 / 2 streams v+a / PTS grid uniform 1/24 s / audio 0-sample lag / 7-7 slice gate / **0 `_tmp_*.mov`** / **MASTER RESULT: PASS** |

Preserved rules: full Sapphire `#2D6BFF` × Warm Orange `#FF7A2F`, ZERO PINK (0 px on every forged
plate; `cheer_gemini_a.png` eyes/hair exemption only), ZERO white lab coat on chibi Claude,
ZERO wobble / hop / rotation on the Chorus 1 & 2 main characters (`ZERO-WOBBLE GATE OK`,
`POS_KFS GATE OK`), v2.10 motion trajectories, `lf=644` handoff 0.000000, Chorus 2 −2, v2.12
24 f cameo windows with 7 f pop / 4 f retract, and the `\ 证明吧！ /` white-fill + coloured-stroke
+ white-rim callout style.
