# Turing Love v2.7 — Seam 2 / Seam 5 Complete Fix Report

Date: 2026-12-06
Workspace: `<REPO>`

## Fixes shipped

1. **White flash removed** in `v2/build_chorus1_v2.jsx` + `v2/build_chorus2_v2.jsx`.
   The old `TRANS_FLASH` solid (opacity 100 on lf641..643, 0 on lf644) is gone.
   Both chorus tails now hold the normal chorus image with no white flash.
2. **Q11_TURN_SHY ending** in both specs. `lf629..644` is a steady cel beat
   `CL_Q11_TURN_SHY` / `DS_Q11_TURN_SHY`, `lean_in=42`, `tilt=±2.5`, no Q12 jump.
   Final top/bottom lyric plates fade 635→640 and are 100% gone at lf=640.
   Exact tail: CL `[427,1215] @112, +2.5°`; DS `[1493,1225] @108, -2.5°`.
3. **Chorus 1 zero-pink palette**. `chorus1_v2_spec.json` now carries the exact
   Chorus 2 Blue `#2D6BFF` × Orange `#FF7A2F` background/hook/lyric/badge palette.
   `build_chorus1_assets.py` uses the same blue/orange ramps, BPM styles, hearts and a
   hard ZERO-PINK gate. Choreography, Chinese lyrics, Euler/Fermat cameos untouched.
4. **Exact Chorus → Step 3 handoff**. Each chorus AEP now also builds a
   `CH*_HANDOFF_BG` comp: the real stage camera with every non-background layer disabled,
   inset-masked, with the real inset border. `v2/handoff/chorus1_bg_lf644.png` and
   `chorus2_bg_lf644.png` are rendered from those comps at lf=644. Step 3A/3B place that
   plate at lf=0, hold the seam pose at `[427,1215] / [1493,1225] @ ±2.5°`, then settle to
   the approved `[385,1215] / [1535,1225] @ 0°` framing by lf=6 while the paper/stripe
   silhouettes take over.
5. **Step 3A opening repaired**. The giant horizontal `SLASH_STRIPES` bar is removed.
   The S22 manga card is a crisp bottom-up rise (no motion blur), y:
   `1650,1550,1430,1280,1100,900,700,580,540` over lf0..8.
6. **Seam 5 zero-lag card**. Chorus 2 renders the exact same Manga 2 DS panel group
   (PF_MINT / IF_MINT / DS_MANGA_02_NOMOUTH / closed mouth) at lf643..644:
   y `1500 → 1440`, then Step 3B continues `1380 → 1290 → 1160 → 1000 → 850 → 760 → 700 → 620 → 540`
   over lf0..8 — 0-frame lag, no 1px jump.

## Final deliverables

| file | frames | size |
|---|---:|---:|
| `out/slice_chorus1_v2.mp4` | 645 | 50,111,681 B |
| `out/slice_chorus2_v2.mp4` | 645 | 50,909,536 B |
| `out/slice_step3a_v2.mp4` | 731 | 22,398,229 B |
| `out/slice_step3b_v2.mp4` | 330 | 10,130,441 B |
| `out/turing_love_v2_1080p.mp4` | 5299 | 288,526,427 B |

## ffprobe — master

```
2 streams
video: h264, yuv420p, 1920x1080, 24/1, nb_read_frames=5299, duration=220.791667
audio: aac, 48000 Hz, 2 ch, duration=220.791667
format duration=220.791667, size=288526427
```

## HARD QA gates

- **No white flash**: `g=1790..1808` max mean luma **211.147** (0 frames >248);
  `g=4226..4244` max mean luma **210.838** (0 frames >248).
- **Pixel continuity** (mean abs RGB diff):
  - 1798→1799: full **0.567**, static **0.597**
  - 1799→1800: full **1.348**, static **1.312**
  - 4234→4235: full **2.583**, static **0.613**
  - 4235→4236: full **4.622**, static **1.532**
  (static = background + characters, moving Manga 2 card masked out)
- **Zero pink**: 72/72 Chorus 1 forged PNGs scanned, **0 pink px**.
- **Regression**: Step 3A 20 s `g=2280` mean diff **0.0788**; 22 s `g=2328`
  mean diff **0.4769** vs pre-fix baseline (encode noise only; no content shift).
- **Master assembly**: 7/7 slices exact, 5299 frames, 2 streams, PTS uniform
  `1/24 s` (5299 packets, max deviation 0.0000 frame), audio lag 0 samples,
  correlation 0.999533, 0 `_tmp_*.mov`, `MASTER RESULT: PASS`.

## Comparison sheets

- `v2/compare_seam2_seam5_fixed.jpg` — 12 dense ORIG/V2 pairs.
- `v2/compare_master_seams.jpg` — all 6 slice joins, both sides.
- `v2/compare_chorus1_v2_vs_orig.jpg`
- `v2/compare_chorus2_v2_vs_orig.jpg`

## Notes

- Master re-encoded at CRF 12 (from CRF 16) so the transcode-only generation loss is
  small enough for the assembly seam gate to distinguish real motion from encode noise.
- All `.jsx` files are pure ASCII; syntax checked with `node --check`.
