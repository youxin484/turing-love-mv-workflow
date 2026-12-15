#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""v2/split_duo_point.py - v2.10 Upgrade 1 asset step.

Split assets_norm/DUO_POINT.png CLEANLY along its vertical centre (x = W // 2) into

    assets_norm/DUO_POINT_CL.png   left  half  (Claude, pointing right)
    assets_norm/DUO_POINT_DS.png   right half  (DeepSeek, pointing left)

so the two halves can slide INWARD / settle independently (see chorus_choreo.py) and, at
rest (dx = dy = 0, both layers at the duo framing [960, 620] @ 120 %), reassemble into a
pixel-identical copy of the original DUO_POINT plate.

WHY THE HALVES KEEP THE FULL CANVAS
-----------------------------------
The two halves are NOT re-cropped: both keep the exact 1536x1024 canvas and the exact
[768, 512] anchor of DUO_POINT.png.  The norm pipeline crops / re-anchors sprites, which
would shift each half by its own bbox and open a seam at rest; keeping the canvas means
zero seam by construction:

    CL  = original, every pixel with  x >= 768  zeroed
    DS  = original, every pixel with  x <  768  zeroed
    => CL (over) DS == original, exactly, for every channel

Hard gates (this script refuses to write if any fails):
  * union reconstruction: sum of the two alpha masks == original alpha, pixel for pixel
  * zero clipped fingertip pixels: the alpha of the original columns that carry the
    touching fingertips is fully preserved (no column / no pixel dropped on the seam)
  * both halves carry real ink AND real fingertip ink near the seam
  * the two halves together carry exactly as many opaque pixels as the original

Run:
    python -X utf8 v2/split_duo_point.py
Called by v2/build_chorus1_assets.py and v2/build_chorus2_assets.py (idempotent).
"""
import json
import os

import numpy as np
from PIL import Image

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
NORM_DIR = os.path.join(ROOT, 'assets_norm')
SRC = os.path.join(NORM_DIR, 'DUO_POINT.png')
NORM_MANIFEST = os.path.join(NORM_DIR, 'norm_manifest.json')

CL_NAME = 'DUO_POINT_CL'
DS_NAME = 'DUO_POINT_DS'
SEAM_SCAN = 40          # columns either side of the seam inspected for fingertip ink


def _log_default(s):
    print(s)


def ensure_duo_split(log=None):
    """Forge the two halves + their norm_manifest entries.  Returns a stats dict."""
    log = log or _log_default
    if not os.path.exists(SRC):
        raise SystemExit('missing source plate %s' % SRC)

    src = Image.open(SRC).convert('RGBA')
    W, H = src.size
    cx = W // 2
    arr = np.array(src, dtype=np.uint8)

    left = arr.copy()
    left[:, cx:, :] = 0
    right = arr.copy()
    right[:, :cx, :] = 0

    # ---- hard gate 1: the union must reconstruct the original plate exactly
    a_src = arr[:, :, 3].astype(np.int32)
    a_l = left[:, :, 3].astype(np.int32)
    a_r = right[:, :, 3].astype(np.int32)
    if np.any(a_l + a_r != a_src):
        raise SystemExit('DUO SPLIT GATE FAIL: alpha union != original '
                         '(%d px differ)' % int((a_l + a_r != a_src).sum()))
    # colours: every pixel of a half must be byte-identical to the source pixel it kept
    for tag, half in (('CL', left), ('DS', right)):
        m = half[:, :, 3] > 0
        if np.any(half[m] != arr[m]):
            raise SystemExit('DUO SPLIT GATE FAIL: %s recolours its kept pixels' % tag)
    # no pixel of the original is clipped at the seam: the two half masks are disjoint
    if np.any((a_l > 0) & (a_r > 0)):
        raise SystemExit('DUO SPLIT GATE FAIL: halves overlap (%d px)'
                         % int(((a_l > 0) & (a_r > 0)).sum()))

    # ---- hard gate 2: fingertip ink around the seam survives on BOTH sides
    lo, hi = max(0, cx - SEAM_SCAN), min(W, cx + SEAM_SCAN)
    ink_l = int((a_l[:, lo:hi] > 20).sum())
    ink_r = int((a_r[:, lo:hi] > 20).sum())
    seam_l = int((a_l[:, cx - 2:cx] > 20).sum())      # last 2 columns of the left half
    seam_r = int((a_r[:, cx:cx + 2] > 20).sum())      # first 2 columns of the right half
    if ink_l == 0 or ink_r == 0:
        raise SystemExit('DUO SPLIT GATE FAIL: one half carries no ink near the seam '
                         '(left=%d right=%d)' % (ink_l, ink_r))
    if seam_l == 0 or seam_r == 0:
        raise SystemExit('DUO SPLIT GATE FAIL: fingertip pixels clipped at the seam '
                         '(left=%d right=%d)' % (seam_l, seam_r))

    # ---- hard gate 3: opaque-pixel bookkeeping
    op_src = int((a_src > 0).sum())
    op_sum = int((a_l > 0).sum()) + int((a_r > 0).sum())
    if op_src != op_sum:
        raise SystemExit('DUO SPLIT GATE FAIL: opaque px %d != %d' % (op_sum, op_src))

    paths = {}
    for name, half in ((CL_NAME, left), (DS_NAME, right)):
        p = os.path.join(NORM_DIR, name + '.png')
        Image.fromarray(half, 'RGBA').save(p, optimize=True)
        paths[name] = p

    # ---- norm_manifest: same canvas, same anchor as DUO_POINT (zero seam at rest)
    with open(NORM_MANIFEST, encoding='utf-8') as f:
        norm = json.load(f)
    base = norm.get('DUO_POINT')
    if not base:
        raise SystemExit('DUO SPLIT GATE FAIL: DUO_POINT missing from norm_manifest.json')
    if (base['w'], base['h']) != (W, H) or base['anchor'] != [cx, H // 2]:
        raise SystemExit('DUO SPLIT GATE FAIL: unexpected DUO_POINT norm entry %r' % (base,))
    for name, side, half in ((CL_NAME, 'left', left), (DS_NAME, 'right', right)):
        ys, xs = np.nonzero(half[:, :, 3])
        norm[name] = dict(file='assets_norm/%s.png' % name,
                          w=W, h=H, anchor=[cx, H // 2],
                          vis_w=int(xs.max() - xs.min() + 1),
                          vis_h=int(ys.max() - ys.min() + 1),
                          split_of='DUO_POINT', half=side, seam_x=cx,
                          rest_position=[960, 620], rest_scale=120.0)
    with open(NORM_MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(norm, f, ensure_ascii=False, indent=2)
        f.write('\n')

    stats = dict(w=W, h=H, seam_x=cx,
                 cl_bytes=os.path.getsize(paths[CL_NAME]),
                 ds_bytes=os.path.getsize(paths[DS_NAME]),
                 opaque_px=op_src, seam_ink=[ink_l, ink_r], seam_edge=[seam_l, seam_r])
    log('DUO SPLIT: DUO_POINT.png %dx%d seam x=%d -> %s.png + %s.png '
        '(%d B / %d B, %d opaque px, 0 clipped)'
        % (W, H, cx, CL_NAME, DS_NAME, stats['cl_bytes'], stats['ds_bytes'], op_src))
    log('DUO SPLIT GATE OK: CL+DS reconstruct DUO_POINT byte-for-byte, '
        'fingertip ink preserved both sides (left %d / right %d px, seam edge %d / %d), '
        'identical canvas %dx%d + anchor [%d,%d] -> zero seam at rest [960,620]@120'
        % (ink_l, ink_r, seam_l, seam_r, W, H, cx, H // 2))
    return stats


if __name__ == '__main__':
    ensure_duo_split()
