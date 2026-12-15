#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2.4 - Step 4 (A2 + B2, g=2531..3590) asset forge + Codex keyframe cleaner.

Everything Step 4 needs, forged at 2x and placed at 50 % in After Effects 2022:

  keyframes   the 17 user-approved Codex PNGs -> cleaned alpha (faint-halo strip, edge-connected
              neutral-white flood fill with a chroma guard as a safety pass, knockout-hole gate,
              zero-pink pass, alpha >= 190 snapped to a true 255), registered (blink twins on one
              canvas, A2 poses normalised onto the 1280x1280 / anchor [640,1160] assets_norm
              convention, the scene poses tight-cropped to their ink bbox with the exact
              anchor + display size the scene asks for) and stored at 2x
  S30/S31     green chalkboard plate (wood frame, tray, chalk, eraser, doodles) + 5 chalk
              formula lines + 2 underlined problem lines + blue ? mark + the v2.4 warm-orange /
              sapphire corner wedges and the white `q.` badge of the 0..4 s shot
  S32-S34     3 white speech bubbles (vocal-locked outline/text colour) + (v2.4) the tall SPIKY
              COMIC SHOUT bubble carrying the two-colour vertical duet line
  S35         80-frame liquid-level heart sequence (orange top / blue bottom / scrolling
              sine boundary inside the heart alpha) + top/bottom lyric banners
  S36         hand-drawn line-graph notebook sheet (Y 0..45, X 1..7, blue + orange curves),
              monochrome margin doodles, 8 vertical outlined lyrics, 3 slam letters,
              Steppin'!! (half blue / half orange), 2 duet hollow lyric plates
              (v2.4: the two black comic smoke clouds are GONE)
  S37         orange + blue comic smoke bursts, spiral-worry doodle, 6 outlined white-fill
              lyrics (vocal-locked ring colours, duet = orange | blue halves)
  S38         the measured sp_duo_pull_left FACE centroids + the expanding-fan geometry the
              builder turns into a live AE vector shape layer + 2 duet lyrics

Also computes the geometry the builder consumes: the peek-sprite bite offsets (v2.4 Fix 3), the
upside-down CL_S03_GLASS placement (Fix 2) and the S38 close-up / panorama camera positions
(Fix 6).

Reads  v2/step4_v2_spec.json, assets_norm/norm_manifest.json, tools/common.py
Writes assets_norm/DS_A2_HEADHOLD.png + assets_norm/DS_A2_DEADPAN.png (+ norm_manifest.json),
       assets/special/step4/*.png (11 cleaned Codex poses), v2/step4_assets/*.png,
       v2/step4_assets/heart_seq/heart_0000..0079.png, v2/step4_assets_manifest.json

Run from the workspace root:
    python -X utf8 v2/build_step4_assets.py
"""
import json
import math
import os
import random
import sys
from datetime import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from scipy.ndimage import (binary_dilation, distance_transform_edt, gaussian_filter, label,
                           maximum_filter, sum as nd_sum)  # noqa: E402

import common as C  # noqa: E402  (proven font stack + tofu gate)

SS = 2
AE = 50.0

SPEC_PATH = os.path.join(ROOT, 'v2', 'step4_v2_spec.json')
OUT = os.path.join(ROOT, 'v2', 'step4_assets')
HEART = os.path.join(OUT, 'heart_seq')
MANIFEST = os.path.join(ROOT, 'v2', 'step4_assets_manifest.json')
NORM_DIR = os.path.join(ROOT, 'assets_norm')
NORM_MANIFEST = os.path.join(NORM_DIR, 'norm_manifest.json')
LOG_PATH = os.path.join(ROOT, 'v2', 'build_step4_assets_log.txt')

with open(SPEC_PATH, encoding='utf-8') as _f:
    SPEC = json.load(_f)
PAL = SPEC['palette']
META = SPEC['meta']
W, H = META['width'], META['height']

BLUE, ORANGE, INK = PAL['blue'], PAL['orange'], PAL['ink']
WHITE = '#FFFFFF'

REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def solid(h, a=255):
    if isinstance(h, (tuple, list)):
        return (int(h[0]), int(h[1]), int(h[2]), int(a))
    return C.rgb(h, a)


def mix(h1, h2, t):
    a, b = C.rgb(h1), C.rgb(h2)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


# ================================================================== text engine
def run(draw, text, x0, ymid, size, fill, stroke_w=0, stroke_fill=None):
    x = float(x0)
    sw = int(round(stroke_w))
    for ch in text:
        a = C.advance(ch, size)
        if ch not in ' \u3000':
            f = C.font(C.fam_for(ch), size)
            if sw and stroke_fill is not None:
                draw.text((x + a / 2.0, ymid), ch, font=f, fill=fill, anchor='mm',
                          stroke_width=sw, stroke_fill=stroke_fill)
            else:
                draw.text((x + a / 2.0, ymid), ch, font=f, fill=fill, anchor='mm')
        x += a


def glyph_masks(text, size, ring_px, halo_px):
    """Glyph / ring / halo masks for one line (all in 2x plate pixels)."""
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    pad = int(halo_px + ring_px + size * 0.30 + 12)
    tw = int(adv + size * 0.60) + 2 * pad
    th = int(size * 1.60) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24
    fill_m = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(fill_m), text, x0, ymid, size, 255)
    gbox = fill_m.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)
    ring_m = Image.new('L', (tw, th), 0)
    if ring_px > 0.5:
        run(ImageDraw.Draw(ring_m), text, x0, ymid, size, 255, stroke_w=ring_px, stroke_fill=255)
    halo_m = Image.new('L', (tw, th), 0)
    if halo_px > 0.5:
        run(ImageDraw.Draw(halo_m), text, x0, ymid, size, 255, stroke_w=ring_px + halo_px,
            stroke_fill=255)
    return fill_m, ring_m, halo_m, gbox


def _col_split(w, h, left, right, split_x):
    """HARD half-and-half split (crisp division, no blue->orange blend = no purple midpoint)."""
    xx = np.arange(w)[None, :]
    lc = np.array(C.rgb(left)[:3], dtype=np.float32)
    rc = np.array(C.rgb(right)[:3], dtype=np.float32)
    t = (xx >= (split_x - 0.5)).astype(np.float32)[:, :, None]
    return np.broadcast_to(lc[None, None, :] * (1.0 - t) + rc[None, None, :] * t, (h, w, 3))


def _layer(mask, colour):
    arr = np.asarray(mask, dtype=np.float32) / 255.0
    h, w = arr.shape
    rgb = _col_split(w, h, colour[0], colour[1], w / 2.0) if isinstance(colour, (tuple, list)) \
        else np.array(C.rgb(colour)[:3], dtype=np.float32)[None, None, :]
    rgb = np.broadcast_to(rgb, (h, w, 3))
    return np.dstack([rgb, arr * 255.0]).astype(np.uint8)


def sticker(text, size, ring, ring_px, halo=None, halo_px=0, fill=WHITE, fill_split=None,
            split_x=None):
    """halo stroke -> ring stroke -> glyph fill.  ring / fill_split = (leftHex, rightHex)."""
    fill_m, ring_m, halo_m, gbox = glyph_masks(text, size, ring_px, halo_px)
    w, h = fill_m.size
    tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if halo and halo_px > 0.5:
        tile.alpha_composite(Image.fromarray(_layer(halo_m, halo), 'RGBA'))
    if ring and ring_px > 0.5:
        tile.alpha_composite(Image.fromarray(_layer(ring_m, ring), 'RGBA'))
    if fill_split:
        sx = split_x if split_x is not None else (gbox[0] + gbox[2]) / 2.0
        xx = np.arange(w)[None, :]
        lc = np.array(C.rgb(fill_split[0])[:3], dtype=np.float32)
        rc = np.array(C.rgb(fill_split[1])[:3], dtype=np.float32)
        t = (xx >= (sx - 0.5)).astype(np.float32)[:, :, None]
        rgb = np.broadcast_to(lc[None, None, :] * (1.0 - t) + rc[None, None, :] * t, (h, w, 3))
        arr = np.dstack([rgb, np.asarray(fill_m, dtype=np.float32)]).astype(np.uint8)
        tile.alpha_composite(Image.fromarray(arr, 'RGBA'))
    else:
        tile.alpha_composite(Image.fromarray(_layer(fill_m, fill), 'RGBA'))
    return tile, gbox


def fit_sticker(text, glyph_h, max_w, ring, ring_px, halo=None, halo_px=0, fill=WHITE,
                fill_split=None, stretch_x=1.0):
    size = float(glyph_h) * 1.32
    for _ in range(9):
        tile, gbox = sticker(text, size, ring, ring_px, halo, halo_px, fill, fill_split)
        gw, gh = gbox[2] - gbox[0], gbox[3] - gbox[1]
        k = min(glyph_h / max(1.0, float(gh)), (max_w / float(gw)) if gw > max_w else 9.0)
        if abs(k - 1.0) < 0.01:
            break
        size = max(12.0, size * k)
    bb = tile.getbbox()
    art = tile.crop(bb)
    if stretch_x != 1.0:
        art = art.resize((int(art.width * stretch_x), art.height), Image.LANCZOS)
    return art, gbox[2] - gbox[0], gbox[3] - gbox[1], size


def sticker3(text, size, ring, ring_px, halo, halo_px, fill):
    """ink halo stroke -> coloured/white ring stroke -> glyph fill (one pass, exact size)."""
    fm, rm, hm, gb = glyph_masks(text, size, ring_px, halo_px)
    tile = Image.new('RGBA', fm.size, (0, 0, 0, 0))
    if halo and halo_px > 0.5:
        tile.alpha_composite(Image.fromarray(_layer(hm, halo), 'RGBA'))
    if ring and ring_px > 0.5:
        tile.alpha_composite(Image.fromarray(_layer(rm, ring), 'RGBA'))
    tile.alpha_composite(Image.fromarray(_layer(fm, fill), 'RGBA'))
    return tile, gb


def fit_sticker3(text, glyph_h, max_w, ring, ring_px, halo, halo_px, fill):
    size = float(glyph_h) * 1.32
    for _ in range(9):
        tile, gb = sticker3(text, size, ring, ring_px, halo, halo_px, fill)
        gw, gh = gb[2] - gb[0], gb[3] - gb[1]
        k = min(glyph_h / max(1.0, float(gh)), (max_w / float(gw)) if gw > max_w else 9.0)
        if abs(k - 1.0) < 0.01:
            break
        size = max(12.0, size * k)
    return trim(tile, pad=2), gb[3] - gb[1]


def chalkify(im, seed=0, depth=0.22, holes=0.012):
    a = np.asarray(im.getchannel('A'), dtype=np.float32)
    rng = np.random.default_rng(seed)
    n = gaussian_filter(rng.random(a.shape).astype(np.float32), 2.2)
    n = (n - n.min()) / max(1e-6, (n.max() - n.min()))
    a2 = a * (1.0 - depth + depth * 1.55 * n)
    a2[rng.random(a.shape) < holes] *= 0.15
    out = im.copy()
    out.putalpha(Image.fromarray(np.clip(a2, 0, 255).astype(np.uint8), 'L'))
    return out


def render_hollow(text, size, ring_px, halo_px, left, right, fill_alpha=46):
    """Norainu hollow outline: opaque coloured ring (left|right split) + white halo +
    faint tinted interior you see the characters through."""
    fill_m, _r, _h, gbox = glyph_masks(text, size, 0, 0)
    cov = np.asarray(fill_m, dtype=np.float32) / 255.0
    dist = distance_transform_edt(cov <= 0.5).astype(np.float32)
    inner = np.clip(ring_px + 0.5 - dist, 0.0, 1.0)
    outer = np.clip(ring_px + halo_px + 0.5 - dist, 0.0, 1.0)
    ring_cov = inner * (1.0 - cov)
    halo_cov = (outer - inner) * (1.0 - cov)
    h, w = cov.shape
    tile = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    hl = np.zeros((h, w, 4), dtype=np.uint8)
    hl[:, :, :3] = 255
    hl[:, :, 3] = np.round(halo_cov * 235).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(hl, 'RGBA'))
    rg = _col_split(w, h, left, right, (gbox[0] + gbox[2]) / 2.0)
    rr = np.dstack([rg, np.round(ring_cov * 255.0)]).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(rr, 'RGBA'))
    tint = (244, 247, 255)   # neutral near-white interior (never a blue/orange purple midpoint)
    fr = np.dstack([np.broadcast_to(np.array(tint, dtype=np.float32), (h, w, 3)),
                    np.round(cov * fill_alpha)]).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(fr, 'RGBA'))
    bb = tile.getbbox()
    return tile.crop(bb), gbox[2] - gbox[0], gbox[3] - gbox[1]


def fit_hollow(text, glyph_h, max_w, ring_px, halo_px, left, right, fill_alpha=46):
    size = float(glyph_h) * 1.32
    for _ in range(9):
        art, gw, gh = render_hollow(text, size, ring_px, halo_px, left, right, fill_alpha)
        k = glyph_h / max(1.0, float(gh))
        if art.width > max_w:
            k = min(k, max_w / float(art.width))
        if abs(k - 1.0) < 0.008:
            break
        size = max(12.0, size * k)
    return art, gw, gh


# ================================================================== io helpers
def save(im, name, sub=''):
    d = OUT if not sub else os.path.join(OUT, sub)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    if im.mode != 'RGBA':
        im = im.convert('RGBA')
    im.save(p, optimize=False, compress_level=6)
    return p


PLATES = {}
SPECIAL = {}


def rec(key, im, name, scale=AE, **extra):
    d = dict(file='v2/step4_assets/' + name, w=im.width, h=im.height,
             display_w=round(im.width * scale / 100.0, 1),
             display_h=round(im.height * scale / 100.0, 1), scale=scale)
    d.update(extra)
    PLATES[key] = d
    return d


def trim(im, pad=4):
    bb = im.getbbox()
    if bb is None:
        raise SystemExit('empty plate')
    out = Image.new('RGBA', (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
    out.alpha_composite(im.crop(bb), (pad, pad))
    return out


# ================================================================== 0. keyframes
def de_pink(im):
    """Force any residual source magenta onto the warm-orange track (zero-pink gate).
    Direct RGB pull toward #FF7A2F is monotone (an HSV hue nudge from a dark magenta can
    land right back inside the pink window), so one pass always clears the mask."""
    rgb = np.asarray(im.convert('RGB')).astype(np.float32)
    al = np.asarray(im.getchannel('A'))
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    m = (al > 20) & (r > 130) & (b > 110) & (g < 150) & (r - g > 30) & (b - g > 25) & (np.abs(r - b) < 100)
    if not m.any():
        return im, 0
    tgt = np.array(C.rgb(ORANGE)[:3], dtype=np.float32)
    out_rgb = rgb.copy()
    out_rgb[m] = 0.30 * rgb[m] + 0.70 * tgt
    out = Image.fromarray(np.clip(out_rgb, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    out.putalpha(im.getchannel('A'))
    return out, int(m.sum())


def pink_count(im):
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    al = np.asarray(im.getchannel('A'))
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    m = (al > 20) & (r > 130) & (b > 110) & (g < 150) & (r - g > 30) & (b - g > 25) & (np.abs(r - b) < 100)
    return int(m.sum())


def flood_alpha(im, tol_lo=238, chroma=6):
    """CRITICAL background rule: edge-connected NEUTRAL near-white flood fill (4-connected
    to the canvas border, chroma <= 6) -> alpha 0 with a 1 px AA seam at 128.  Painted
    whites (lab coats / cream ruffles / tears, chroma >= 5..16 or enclosed) stay opaque."""
    a = np.asarray(im.convert('RGBA')).astype(np.int16)
    rgb = a[:, :, :3]
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    cand = (mn >= tol_lo) & ((mx - mn) <= chroma) & (a[:, :, 3] > 200)
    lab, _ = label(cand)
    seed = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    ids = np.unique(seed)
    ids = ids[ids != 0]
    bg = np.isin(lab, ids) if len(ids) else np.zeros_like(cand)
    out = a.copy()
    if bg.any():
        alpha = out[:, :, 3].copy()
        alpha[bg] = 0
        seam = binary_dilation(bg, iterations=1) & ~bg & (alpha > 0)
        alpha[seam] = np.minimum(alpha[seam], 128)
        out[:, :, 3] = alpha
    return Image.fromarray(out.astype(np.uint8), 'RGBA'), bg, cand


def solidify(im, lo=190):
    """The Codex PNGs ship pre-keyed with a 253/254 alpha interior (one decimal off 255).
    Snap every interior pixel back to a true 100 % opaque 255 while keeping the < lo AA
    fringe untouched, so white lab coats / cream ruffles / tears read as solid paint."""
    a = np.asarray(im.getchannel('A')).copy()
    snap = (a >= lo) & (a < 255)
    n = int(snap.sum())
    a[snap] = 255
    out = im.copy()
    out.putalpha(Image.fromarray(a, 'L'))
    return out, n


def strip_halo(im, thr=16):
    """Codex exports keep a 1 px rim of very faint (alpha 1..15) outer halo pixels.  On the
    white graph paper that reads as a grey dusting around the ink (worst on SP_B2_DRAG_DUO),
    so anything below `thr` is forced to a hard 0.  The real AA ramp starts at 16."""
    a = np.asarray(im.getchannel('A')).copy()
    m = (a > 0) & (a < thr)
    n = int(m.sum())
    if n:
        a[m] = 0
    out = im.copy()
    out.putalpha(Image.fromarray(a, 'L'))
    return out, n


def alpha_gates(im, cand, bg, name):
    """ART ALPHA GATE: every enclosed near-white blob keeps alpha 255, no knockout holes
    (an enclosed transparent blob whose rim is NOT ink lineart), lab-coat white solid."""
    al = np.asarray(im.getchannel('A'))
    lum = np.asarray(im.convert('RGB')).astype(np.float32).mean(axis=2)
    enc = cand & ~bg
    hole_white = int(((al == 0) & enc).sum())
    if hole_white:
        raise SystemExit('%s: %d enclosed white px made transparent (global threshold!)' % (name, hole_white))
    # painted-white proof: enclosed near-white blobs >= 100 px must be fully opaque
    lab, n = label(enc)
    kept = 0
    lost = 0
    if n:
        sizes = nd_sum(enc, lab, range(1, n + 1))
        for i in range(1, n + 1):
            if sizes[i - 1] >= 100:
                kept += 1
                if (al[lab == i] == 0).any():
                    lost += int(sizes[i - 1])
    if lost:
        raise SystemExit('%s: %d painted white px lost' % (name, lost))
    # knockout holes: enclosed transparent blobs >= 30 px whose rim is NOT dark lineart
    tr = al == 0
    lab, n = label(tr)
    knockout, legit = [], []
    if n:
        border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
        sizes = nd_sum(tr, lab, range(1, n + 1))
        for i in range(1, n + 1):
            if i in border or sizes[i - 1] < 30:
                continue
            m = lab == i
            rim = binary_dilation(m, iterations=3) & ~m & (al > 128)
            if rim.sum() == 0:
                continue
            dark = (lum[rim] < 90).mean()
            (legit if dark >= 0.85 else knockout).append(int(sizes[i - 1]))
    if knockout:
        raise SystemExit('%s: %d KNOCKOUT holes (light rim) inside the art: %r' % (name, len(knockout), knockout[:6]))
    opaque_white = int((al == 255).sum())
    solid_px = int((al > 0).sum())
    return dict(white_blobs_kept_opaque=kept, enclosed_white_px=int(enc.sum()),
                legit_lineart_gaps=len(legit), knockout_holes=0, opaque_px=opaque_white,
                solid_px=solid_px, opaque_frac=round(opaque_white / max(1.0, float(solid_px)), 4))


def stroke_width(im):
    """Pose-invariant art-scale metric: the Codex chibi art uses ONE uniform bold black
    outline, so the median stroke thickness scales 1:1 with the drawing and does not care
    about the pose (unlike ink area / bbox).  dt = distance transform inside the black-ink
    mask, ridge = its local maxima (the stroke centreline), width = 2 * median(dt[ridge])."""
    a = np.asarray(im.convert('RGBA')).astype(np.int16)
    al = a[:, :, 3]
    rgb = a[:, :, :3]
    black = (al > 200) & (rgb.mean(axis=2) < 70) & (rgb.max(axis=2) < 100)
    if black.sum() < 500:
        return 0.0
    dt = distance_transform_edt(black)
    ridge = (dt == maximum_filter(dt, size=9)) & (dt > 1.5)
    if not ridge.any():
        return 0.0
    return float(np.median(dt[ridge])) * 2.0


def hair_blob(im, kind):
    """Largest colour blob of one character's hair (Claude warm orange / DeepSeek deep blue
    + aqua streaks) -> objective head-mass centroid + bbox, used to cross-check the
    hand-measured anchors in the spec `b2_align` block."""
    a = np.asarray(im.convert('RGBA')).astype(np.int16)
    r, g, b, al = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    on = al > 200
    if kind == 'cl':
        m = on & (r >= 205) & (g >= 70) & (g <= 165) & (b <= 95) & ((r - g) >= 75)
    else:
        m = on & (((b >= 140) & (r <= 100) & (g >= 30) & (g <= 150) & ((b - r) >= 80)) |
                  ((b >= 190) & (g >= 150) & (r <= 140)))
    if m.sum() < 200:
        return None
    lab, n = label(m)
    sizes = nd_sum(m, lab, range(1, n + 1))
    big = lab == (int(np.argmax(sizes)) + 1)
    ys, xs = np.nonzero(big)
    return dict(area=int(big.sum()), bbox=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
                cx=round(float(xs.mean()), 1), cy=round(float(ys.mean()), 1))


def b2_align_report():
    """v2.3 whip-fling handoff geometry.

    The spec `b2_align` block carries hand-measured anchors in SOURCE-canvas pixels of the
    cleaned 1254x1254 Codex drawings (read off 1:1 100 px-grid renders).  They are converted
    here into the trimmed 2x plate space that After Effects actually parents, validated
    against the objective hair-mass centroids, and cross-checked for the 1:1 head-size match
    the whip-fling handoff at lf=712 demands."""
    spec = SPEC['b2_align']
    out = {}
    for slot in ('drag', 'fall_cl', 'fall_ds'):
        s = spec[slot]
        key = s['key']
        sp = SPECIAL[key]
        ox, oy = sp['src_origin']
        unit = s.get('unit', 'src')
        k = 2.0 * sp['scale'] / 100.0            # world px per source-canvas px
        row = dict(key=key, plate_w=sp['w'], plate_h=sp['h'], scale=sp['scale'],
                   anchor=sp['anchor'], stroke_px=sp['stroke_px'], unit=unit,
                   world_px_per_src_px=round(k, 4))
        for f in ('cl_hook', 'cl_head', 'ds_head', 'head'):
            if f in s:
                if unit == 'src':
                    row[f] = [round((s[f][0] - ox) * SS, 1), round((s[f][1] - oy) * SS, 1)]
                else:
                    row[f] = [round(float(s[f][0]), 1), round(float(s[f][1]), 1)]
        if 'ds_center_x' in s:
            row['ds_center_x'] = round((s['ds_center_x'] - ox) * SS, 1) if unit == 'src' \
                else round(float(s['ds_center_x']), 1)
        for f in ('cl_head_h', 'ds_head_h', 'head_h'):
            if f in s:
                row[f] = round(s[f] * SS, 1) if unit == 'src' else round(float(s[f]), 1)
        row['display_w'] = round(sp['w'] * sp['scale'] / 100.0, 1)
        row['display_h'] = round(sp['h'] * sp['scale'] / 100.0, 1)
        out[slot] = row
        # --- validation: every anchor must land inside the plate ink
        for f in ('cl_hook', 'cl_head', 'ds_head', 'head'):
            if f in row:
                x, y = row[f]
                if not (0 <= x <= sp['w'] and 0 <= y <= sp['h']):
                    raise SystemExit('b2_align %s.%s %r outside the %dx%d plate'
                                     % (key, f, row[f], sp['w'], sp['h']))
        log('  ALIGN %-24s plate %dx%d  scale %.2f -> display %.1fx%.1f  stroke %.2f px'
            % (key, sp['w'], sp['h'], sp['scale'], row['display_w'], row['display_h'],
               sp['stroke_px']))
        for f in ('cl_hook', 'cl_head', 'ds_head', 'head'):
            if f in row:
                log('        %-9s plate px %-14s (source %s)' % (f, row[f], s[f]))
        if 'ds_center_x' in row:
            log('        ds_center_x plate px %.1f (source %d)' % (row['ds_center_x'], s['ds_center_x']))

    # objective cross-check on the drag plate (hair_blob works on the 2x plate, so its
    # centroid is already in plate pixels)
    drag = Image.open(os.path.join(ROOT, SPECIAL[spec['drag']['key']]['file'])).convert('RGBA')
    hb_ds = hair_blob(drag, 'ds')
    hb_cl = hair_blob(drag, 'cl')
    if hb_ds:
        obj_x = round(hb_ds['cx'], 1)
        out['drag']['ds_center_obj'] = obj_x
        dx = abs(obj_x - out['drag']['ds_center_x'])
        log('  ALIGN drag objective DS hair centroid x=%.1f px (bbox %s) -> measured centreline '
            'delta %.1f px' % (obj_x, hb_ds['bbox'], dx))
        if dx > 90:
            raise SystemExit('b2_align: DS centreline %.1f vs hair centroid %.1f (> 90 px)'
                             % (out['drag']['ds_center_x'], obj_x))
    if hb_cl:
        out['drag']['cl_hair_obj'] = [round(hb_cl['cx'], 1), round(hb_cl['cy'], 1)]
        log('  ALIGN drag objective Claude hair centroid %s px (bbox %s)'
            % (out['drag']['cl_hair_obj'], hb_cl['bbox']))

    # 1:1 head-size proof (the whole point of the whip-fling handoff)
    kd = out['drag']['scale'] / 100.0
    res = {}
    pairs = (('cl', out['drag']['cl_head_h'], out['fall_cl']['head_h'],
              out['fall_cl']['key'], out['fall_cl']['scale']),
             ('ds', out['drag']['ds_head_h'], out['fall_ds']['head_h'],
              out['fall_ds']['key'], out['fall_ds']['scale']))
    for tag, hd, hf, fk, sf in pairs:
        wd = hd * kd
        wf = hf * sf / 100.0
        pct = 100.0 * (wf - wd) / wd
        res[tag] = dict(drag_head_px=hd, fall_head_px=hf, drag_head_world=round(wd, 1),
                        fall_head_world=round(wf, 1), delta_pct=round(pct, 2))
        log('  MATCH %-2s head  drag %6.1f px @%.2f = %6.1f world   %s %6.1f px @%.2f = %6.1f world'
            '  -> %+.2f %%' % (tag, hd, kd, wd, fk, hf, sf / 100.0, wf, pct))
        lim = spec.get('head_match_pct', {})
        lim = lim.get(tag, 3.0) if isinstance(lim, dict) else float(lim)
        if abs(pct) > lim + 0.01:
            raise SystemExit('b2_align: %s head-size match %.2f%% exceeds +/-%s%%'
                             % (tag, pct, lim))
    # line weight sanity (both drawings come from the same Codex batch but not the same page)
    sd = out['drag']['stroke_px'] * kd
    sf_ = out['fall_cl']['stroke_px'] * out['fall_cl']['scale'] / 100.0
    res['stroke'] = dict(drag_world=round(sd, 2), fall_world=round(sf_, 2),
                         delta_pct=round(100.0 * (sf_ - sd) / sd, 2))
    log('  MATCH stroke  drag %.2f px @%.2f = %.2f world   fall %.2f px = %.2f world  -> %+.2f %%'
        % (out['drag']['stroke_px'], kd, sd, out['fall_cl']['stroke_px'], sf_, res['stroke']['delta_pct']))
    out['head_match'] = res
    return out


def norm_pose(key, norm):
    """assets_norm convention: 1280x1280 canvas, ink bottom parked on the anchor, ink height
    locked to a reference sprite so a pose swap never changes the framing."""
    k = SPEC['keyframes'][key]
    im = Image.open(k['src']).convert('RGBA')
    im, halo = strip_halo(im, k.get('halo', 16))
    out, bg, cand = flood_alpha(im)
    out, npink = de_pink(out)
    out, nsolid = solidify(out)
    al = np.asarray(out.getchannel('A'))
    g = alpha_gates(out, cand, bg, key)
    ys, xs = np.nonzero(al > 8)
    src_h = ys.max() - ys.min() + 1
    s = k['ink_h'] / float(src_h)
    nw, nh = int(round(im.width * s)), int(round(im.height * s))
    big = out.resize((nw, nh), Image.LANCZOS)
    ba = np.asarray(big.getchannel('A'))
    ys2, xs2 = np.nonzero(ba > 8)
    cw, chh = k['canvas']
    ox = int(round(cw / 2 - (xs2.min() + xs2.max()) / 2.0))
    oy = int(round(k['anchor'][1] - 1 - ys2.max()))
    canvas = Image.new('RGBA', (cw, chh), (0, 0, 0, 0))
    canvas.alpha_composite(big, (ox, oy))
    canvas, npink2 = de_pink(canvas)       # kill resample-introduced mauve fringe
    npink += npink2
    dst = os.path.join(ROOT, k['dst'].replace('/', os.sep))
    canvas.save(dst, optimize=True)
    ca = np.asarray(canvas.getchannel('A'))
    cy, cx = np.nonzero(ca > 8)
    norm[key] = dict(file=k['dst'], w=cw, h=chh, anchor=k['anchor'],
                     vis_w=int(cx.max() - cx.min() + 1), vis_h=int(cy.max() - cy.min() + 1))
    SPECIAL[key] = dict(norm[key], norm=True, alpha=g, de_pink=npink, solidify=nsolid,
                        halo_strip=halo, flood_bg_px=int(bg.sum()))
    log('  KEY %-18s flood-fill bg px=%d  halo-strip=%d  de-pink=%d  solidify=%d  ink %dx%d -> x%.4f  '
        'canvas %d  ink bbox x%d..%d y%d..%d  bottom=%d (anchor %d)  %s'
        % (key, int(bg.sum()), halo, npink, nsolid, xs.max() - xs.min() + 1, src_h, s, cw,
           cx.min(), cx.max(), cy.min(), cy.max(), cy.max(), k['anchor'][1], g))


def skin_blob(path, top_frac=0.55):
    """Face centroid of a cleaned chibi sprite: largest warm-light SKIN blob in the upper part of
    the ink (the hair mass centroid sits on the forehead and would mis-frame a close-up)."""
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im).astype(np.int16)
    r, g, b, al = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    ys_all = np.nonzero((al > 8).any(axis=1))[0]
    lim = ys_all.min() + int((ys_all.max() - ys_all.min()) * top_frac)
    m = (al > 200) & (r > 235) & (g > 200) & (g < 240) & (b > 170) & (b < 225) & ((r - b) > 25)
    m[lim:, :] = False
    lab, n = label(m)
    if not n:
        raise SystemExit('skin_blob: no face blob in %s' % path)
    sizes = nd_sum(m, lab, range(1, n + 1))
    blob = lab == (int(np.argmax(sizes)) + 1)
    ys, xs = np.nonzero(blob)
    return dict(area=int(blob.sum()), cx=round(float(xs.mean()), 1), cy=round(float(ys.mean()), 1),
                w=int(xs.max() - xs.min() + 1), h=int(ys.max() - ys.min() + 1),
                bbox=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())])


def rot_pt(v, deg):
    a = deg * math.pi / 180.0
    return [v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a)]


def s38_report():
    """v2.4 Fix 6 geometry: ONE image (sp_duo_pull_left.png), three crisp camera beats.

    The close-ups are framed on the measured FACE centroids, and the widest close-up the plate
    allows is derived from the two faces: at 2.2x the full-shot scale the far edge still shows a
    sliver of the other girl, exactly like ORIG f=3520..3550."""
    s = SPEC['s38']
    sp = SPECIAL[s['sprite']]
    path = os.path.join(ROOT, sp['file'])
    # the two faces: the two largest warm-light SKIN blobs of the upper ink half
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im).astype(np.int16)
    r, g, b, al = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    ys_all = np.nonzero((al > 8).any(axis=1))[0]
    lim = ys_all.min() + int((ys_all.max() - ys_all.min()) * 0.55)
    m = (al > 200) & (r > 235) & (g > 200) & (g < 240) & (b > 170) & (b < 225) & ((r - b) > 25)
    m[lim:, :] = False
    lab, n = label(m)
    sizes = nd_sum(m, lab, range(1, n + 1))
    order = np.argsort(sizes)[::-1][:2]
    blobs = []
    for i in order:
        bb = lab == (int(i) + 1)
        ys, xs = np.nonzero(bb)
        blobs.append(dict(area=int(bb.sum()), cx=float(xs.mean()), cy=float(ys.mean()),
                          w=int(xs.max() - xs.min() + 1), h=int(ys.max() - ys.min() + 1),
                          bbox=[int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]))
    blobs.sort(key=lambda d: d['cx'])
    cl, ds = blobs[0], blobs[1]
    faces = {'cl': cl, 'ds': ds}
    # the REAL ink bbox of the plate (alpha > 8): its centre is what a panorama has to centre
    am = np.asarray(im.getchannel('A'))
    iy, ix = np.nonzero(am > 8)
    ink = [int(ix.max() - ix.min() + 1), int(iy.max() - iy.min() + 1),
           float((ix.min() + ix.max()) / 2.0), float((iy.min() + iy.max()) / 2.0)]
    ax, ay = sp['anchor']
    k_full = float(s['full_scale'])
    k_cu = k_full * float(s['cu_mul'])
    base = sp['scale'] / 100.0
    out = dict(sprite=s['sprite'], plate_w=sp['w'], plate_h=sp['h'], anchor=[ax, ay],
               base_scale=round(base, 4), k_full=round(k_full, 4), k_cu=round(k_cu, 4),
               cu_pct_of_full=round(100.0 * s['cu_mul'], 1),
               mul_full=round(k_full / base, 4), mul_cu=round(k_cu / base, 4),
               face_canvas={'cl': [round(cl['cx'], 1), round(cl['cy'], 1)],
                            'ds': [round(ds['cx'], 1), round(ds['cy'], 1)]},
               face_box={'cl': cl['bbox'], 'ds': ds['bbox']},
               ink=ink, pos={}, scale_pct={})
    for b in s['beats']:
        if b['head']:
            f = faces[b['head']]
            k = k_cu
            px = s['head_hint'][0] - (f['cx'] - ax) * k
            py = s['head_hint'][1] - (f['cy'] - ay) * k
            other = faces['ds' if b['head'] == 'cl' else 'cl']
            ox = px + (other['cx'] - ax) * k
            ow = other['w'] * k
            edge = 1920.0 if b['head'] == 'cl' else 0.0
            visible = (min(1920.0, ox + ow / 2.0) - max(0.0, ox - ow / 2.0)) if b['head'] == 'cl' \
                else (min(1920.0, ox + ow / 2.0) - 0.0)
            out.setdefault('sliver', {})[b['id']] = dict(other=b['head'] == 'cl' and 'ds' or 'cl',
                                                        face_x=round(ox, 2),
                                                        edge=round(abs(ox - edge), 2),
                                                        face_w=round(ow, 1),
                                                        visible_px=round(visible, 1))
            log('  S38   %-10s lf%d..%d  %s face (%.1f,%.1f) -> centre, k=%.3f (%.0f %% of the '
                'full shot)  pos [%.1f,%.1f]  %s face centre x=%.1f (%s edge by %.1f px, '
                '%.0f px of her face on screen)'
                % (b['id'], b['f0'], b['f1'], b['head'].upper(), f['cx'], f['cy'], k,
                   100.0 * s['cu_mul'], px, py,
                   out['sliver'][b['id']]['other'].upper(), ox,
                   'right' if b['head'] == 'cl' else 'left', abs(ox - edge), visible))
        else:
            k = k_full
            px = s['ink_center'][0] - (ink[2] - ax) * k
            py = s['ink_center'][1] - (ink[3] - ay) * k
            log('  S38   %-10s lf%d..%d  FULL DUO panorama  k=%.3f  pos [%.1f,%.1f]  ink %.0fx%.0f '
                '-> %0.0fx%.0f on screen, x %.0f..%.0f  y %.0f..%.0f'
                % (b['id'], b['f0'], b['f1'], k, px, py, ink[0], ink[1], ink[0] * k, ink[1] * k,
                   px + (ink[2] - ink[0] / 2.0 - ax) * k, px + (ink[2] + ink[0] / 2.0 - ax) * k,
                   py + (ink[3] - ink[1] / 2.0 - ay) * k, py + (ink[3] + ink[1] / 2.0 - ay) * k))
            if ink[1] * k > 1080 or ink[0] * k > 1920:
                raise SystemExit('s38 %s: the full-shot ink (%.0fx%.0f) does not fit the frame'
                                 % (b['id'], ink[0] * k, ink[1] * k))
        out['pos'][b['id']] = [round(px, 2), round(py, 2)]
        out['scale_pct'][b['id']] = round(k * 100.0, 3)
    # sliver sanity: the far girl's face centre must sit ON / just past the frame edge
    for bid, sl in out['sliver'].items():
        if sl['edge'] > 60.0:
            raise SystemExit('s38 %s: the far face centre is %.1f px from the edge (need <= 60)'
                             % (bid, sl['edge']))
    log('  S38   sliver gate: both close-ups keep the other girl\'s face centre within 60 px of '
        'the frame edge (%s)'
        % ', '.join('%s %.1f px' % (k, v['edge']) for k, v in out['sliver'].items()))
    return out


def s34_peek_report():
    """v2.4 Fix 2: place CL_S03_GLASS upside-down, hanging in from the top-right edge.

    Rotating about her FEET anchor by 176 deg puts her head BELOW the anchor, so the anchor has
    to sit above the frame: pos = face_target - Rot(face_canvas - anchor) * k."""
    p = SPEC['s34_peek']
    norm = json.load(open(NORM_MANIFEST, encoding='utf-8'))[p['sprite']]
    sp = SPECIAL.get(p['sprite'], norm)
    path = os.path.join(ROOT, norm['file'])
    face = skin_blob(path, 0.55)
    ax, ay = norm['anchor']
    k = p['scale'] / 100.0
    rp = rot_pt([face['cx'] - ax, face['cy'] - ay], p['rot'])
    pos = [p['face_target'][0] - rp[0] * k, p['face_target'][1] - rp[1] * k]
    # world head box: the hair mass around the face, rotated with the sprite
    hb = (face['bbox'][0] - 120, face['bbox'][1] - 200, face['bbox'][2] + 120, face['bbox'][3] + 130)
    corners = [rot_pt([x - ax, y - ay], p['rot']) for x in (hb[0], hb[2]) for y in (hb[1], hb[3])]
    xs = [pos[0] + c[0] * k for c in corners]
    ys = [pos[1] + c[1] * k for c in corners]
    out = dict(sprite=p['sprite'], rot=p['rot'], scale=p['scale'], pos=[round(pos[0], 2),
               round(pos[1], 2)], anchor=[ax, ay], face_canvas=[face['cx'], face['cy']],
               face_world=p['face_target'],
               head_box_world=[round(min(xs), 1), round(min(ys), 1), round(max(xs), 1),
                               round(max(ys), 1)],
               plate_w=norm['w'], plate_h=norm['h'], vis_w=norm['vis_w'], vis_h=norm['vis_h'])
    log('  PEEK  %-13s rot %g deg  scale %g %%  face canvas (%.1f,%.1f) -> world %s  '
        'anchor (feet) [%.1f, %.1f] (%.0f px ABOVE the frame top)'
        % (p['sprite'], p['rot'], p['scale'], face['cx'], face['cy'],
           tuple(round(v) for v in p['face_target']), pos[0], pos[1], -pos[1]))
    log('        world head box %s -> her face hangs upside-down inside the upper-right quadrant, '
        'shoulders cut by y=0' % (out['head_box_world'],))
    if out['head_box_world'][1] < 20:
        raise SystemExit('s34_peek: the head box starts at y=%.1f (needs to hang from the top '
                         'edge, not float)' % out['head_box_world'][1])
    if out['head_box_world'][2] < 1700 or out['head_box_world'][0] > 1560:
        raise SystemExit('s34_peek: head box x %s is not in the top-RIGHT quadrant'
                         % (out['head_box_world'][:3],))
    return out


def peek_flush_report(bite):
    """v2.4 Fix 3: how far DOWN from y_top_border each peek sprite's anchor has to sit so the
    hands weld onto the drawn border ink instead of floating on the AA row above it."""
    out = {}
    for key in ('DS_B2_PEEK_TOP', 'CL_B2_PEEK_TOP'):
        sp = SPECIAL[key]
        a = np.asarray(Image.open(os.path.join(ROOT, sp['file'])).getchannel('A'))
        solid = int(np.nonzero((a >= 250).any(axis=1))[0].max())
        any_ = int(np.nonzero((a > 0).any(axis=1))[0].max())
        gap = (sp['h'] - 1 - solid) * sp['scale'] / 100.0
        out[key] = round(gap + bite, 3)
        log('  FLUSH %-15s plate %dx%d @%.3f %%  last alpha>0 row y=%d, last SOLID (a>=250) row '
            'y=%d -> %.2f display px of AA fringe + %.1f px bite = dy %.2f px BELOW y_top_border'
            % (key, sp['w'], sp['h'], sp['scale'], any_, solid, gap, bite, out[key]))
    return out


def clean_keyframes():
    kf = SPEC['keyframes']
    os.makedirs(os.path.join(ROOT, 'assets', 'special', 'step4'), exist_ok=True)
    norm = json.load(open(NORM_MANIFEST, encoding='utf-8'))

    # ---- 1. A2 poses -> 1280x1280, bottom anchor [640,1160] (assets_norm convention).
    # DS_A2_DEADPAN is the v2.2 replacement for the S30 panic / S32 wink close-up and is
    # locked to the DS_Q01_WINK ink height (1045) so 145 % still puts the ahoge at y~15.
    # v2.3 adds the three no-lab-coat redraws: CL_A2_EXPLAIN (locked to CL_Q07_POINT_UP's
    # 1002 ink height so every S30/S31/S35/S36 placement stays valid), DS_S35_STARE and
    # DS_B2_GRAPH_STAND (both locked to DS_Q01_WINK's 1045).
    for key in ('DS_A2_HEADHOLD', 'DS_A2_DEADPAN', 'CL_A2_EXPLAIN', 'DS_S35_STARE',
                'DS_B2_GRAPH_STAND'):
        norm_pose(key, norm)
        with open(NORM_MANIFEST, 'w', encoding='utf-8') as f:
            json.dump(norm, f, ensure_ascii=False, indent=2)

    # ---- 2. blink twins: one canvas, one head centre, one scale (numerical registration)
    kc, kl = kf['DS_CRY_CLOSED'], kf['DS_CRY_LOOKUP']
    ic = Image.open(kc['src']).convert('RGBA')
    il = Image.open(kl['src']).convert('RGBA')

    def prep(im, name):
        o, bg, cand = flood_alpha(im)
        o, npk = de_pink(o)
        o, nsol = solidify(o)
        gg = alpha_gates(o, cand, bg, name)
        return o, gg, int(bg.sum()), npk, nsol
    oc, gc, bgc, npc, nsc = prep(ic, 'DS_CRY_CLOSED')
    ol, gl, bgl, npl, nsl = prep(il, 'DS_CRY_LOOKUP')

    def head_box(im):
        a = np.asarray(im.getchannel('A'))
        ys, xs = np.nonzero(a > 8)
        y0, y1 = ys.min(), ys.max()
        band = (a[y0:y0 + int((y1 - y0) * 0.42)] > 128)
        cols = np.nonzero(band.any(axis=0))[0]
        return dict(bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
                    head_cx=float((cols.min() + cols.max()) / 2.0), head_cy=float(y0 + (y1 - y0) * 0.21),
                    head_w=int(cols.max() - cols.min() + 1), h=int(y1 - y0 + 1), w=int(xs.max() - xs.min() + 1))
    bc, bl = head_box(oc), head_box(ol)
    dx = int(round((bc['bbox'][0] + bc['bbox'][2]) / 2.0 - (bl['bbox'][0] + bl['bbox'][2]) / 2.0))
    dy = int(round((bc['bbox'][1] + bc['bbox'][3]) / 2.0 - (bl['bbox'][1] + bl['bbox'][3]) / 2.0))
    shifted = Image.new('RGBA', ol.size, (0, 0, 0, 0))
    shifted.alpha_composite(ol, (dx, dy))
    ol = shifted
    bl = head_box(ol)
    # common window = union bbox + 24 px pad, so both twins share canvas + centre
    u = [min(bc['bbox'][0], bl['bbox'][0]) - 24, min(bc['bbox'][1], bl['bbox'][1]) - 24,
         max(bc['bbox'][2], bl['bbox'][2]) + 24, max(bc['bbox'][3], bl['bbox'][3]) + 24]
    twins = {}
    for key, im, gg, bgpx, npk, nsol in (('DS_CRY_CLOSED', oc, gc, bgc, npc, nsc),
                                         ('DS_CRY_LOOKUP', ol, gl, bgl, npl, nsl)):
        crop = im.crop(u).resize(((u[2] - u[0]) * SS, (u[3] - u[1]) * SS), Image.LANCZOS)
        crop, npk2 = de_pink(crop)         # kill resample-introduced mauve fringe
        npk += npk2
        a = np.asarray(crop.getchannel('A'))
        ys, xs = np.nonzero(a > 8)
        dst = os.path.join(ROOT, kf[key]['dst'].replace('/', os.sep))
        crop.save(dst, optimize=True)
        hb = head_box(crop)
        SPECIAL[key] = dict(file=kf[key]['dst'], w=crop.width, h=crop.height, scale=SPEC['blink']['scale'] / SS,
                            anchor=[crop.width / 2.0, crop.height / 2.0],
                            ink=[int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1),
                                 float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)],
                            head_center=[round(hb['head_cx'] / SS, 1), round(hb['head_cy'] / SS, 1)],
                            head_w=round(hb['head_w'] / SS, 1),
                            alpha=gg, de_pink=npk, solidify=nsol, flood_bg_px=bgpx)
        twins[key] = hb
        log('  KEY %-16s flood-fill bg px=%d  de-pink=%d  solidify=%d  canvas %dx%d (2x)  ink bbox %s  %s'
            % (key, bgpx, npk, nsol, crop.width, crop.height, hb['bbox'], gg))
    cc = ((twins['DS_CRY_CLOSED']['head_cx'] - twins['DS_CRY_LOOKUP']['head_cx']) / SS,
          (twins['DS_CRY_CLOSED']['head_cy'] - twins['DS_CRY_LOOKUP']['head_cy']) / SS)
    sc = 100.0 * abs(twins['DS_CRY_CLOSED']['head_w'] - twins['DS_CRY_LOOKUP']['head_w']) / twins['DS_CRY_CLOSED']['head_w']
    log('  BLINK ALIGN registration shift=(%d,%d) head-centre delta=(%.2f,%.2f) px  head-width scale delta=%.2f%%'
        % (dx, dy, cc[0], cc[1], sc))
    SPECIAL['blink'] = dict(shift=[dx, dy], centre_delta_px=[round(v, 2) for v in cc], scale_delta_pct=round(sc, 3),
                            canvas=[u[2] - u[0], u[3] - u[1]])

    # ---- 3. CL_HAND_REACH / SP_DUO_PULL_LEFT: cleaned, trimmed at 2x
    for key, target_w in (('CL_HAND_REACH', 680), ('SP_DUO_PULL_LEFT', 1380)):
        k = kf[key]
        im = Image.open(k['src']).convert('RGBA')
        o, bg, cand = flood_alpha(im)
        o, npk = de_pink(o)
        o, nsol = solidify(o)
        g = alpha_gates(o, cand, bg, key)
        o = trim(o, pad=12)
        o = o.resize((o.width * SS, o.height * SS), Image.LANCZOS)
        o, npk2 = de_pink(o)               # kill resample-introduced mauve fringe
        npk += npk2
        dst = os.path.join(ROOT, k['dst'].replace('/', os.sep))
        o.save(dst, optimize=True)
        ys, xs = np.nonzero(np.asarray(o.getchannel('A')) > 8)
        SPECIAL[key] = dict(file=k['dst'], w=o.width, h=o.height,
                            scale=round(100.0 * target_w / (xs.max() - xs.min() + 1), 3),
                            anchor=[o.width / 2.0, o.height / 2.0],
                            ink=[int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1),
                                 float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)],
                            target_w=target_w, alpha=g, de_pink=npk, solidify=nsol, flood_bg_px=int(bg.sum()))
        log('  KEY %-16s flood-fill bg px=%d  de-pink=%d  solidify=%d  2x plate %dx%d  ink %dx%d  %s'
            % (key, int(bg.sum()), npk, nsol, o.width, o.height, xs.max() - xs.min() + 1, ys.max() - ys.min() + 1, g))

    # ---- 4. v2.2/v2.3: the scene poses (user-approved Codex batch).  Same safe chain as every
    # other keyframe (faint-halo strip -> flood fill -> de-pink -> solidify -> alpha gates),
    # then a tight crop to the ink bbox + the exact anchor / display size the scene asks for:
    #   bottom-center [w/2, h]  -> hands or the cropped torso sit exactly on the anchor
    #   center       [w/2, h/2] -> free-falling sprites rotate about their own middle
    # `scale_abs` pins the AE scale outright (v2.3: the drag plate + both fall sprites are
    # stroke-matched so the whip-fling handoff has no size jump at all).
    for key in ('DS_B2_PEEK_TOP', 'CL_B2_PEEK_TOP', 'SP_B2_DRAG_HANDS_BACK',
                'CL_B2_FALL_HEADFIRST', 'DS_B2_FALL_UPSIDEDOWN',
                'CL_CRY_CROUCH', 'CL_S38_CHEER_CU', 'DS_S38_WIPETEAR_CU'):
        k = kf[key]
        im = Image.open(k['src']).convert('RGBA')
        o, halo = strip_halo(im, k.get('halo', 16))
        o, bg, cand = flood_alpha(o)
        o, npk = de_pink(o)
        o, nsol = solidify(o)
        g = alpha_gates(o, cand, bg, key)
        bb = o.getbbox()
        pad = k.get('pad', 8)
        origin = [bb[0] - pad, bb[1] - pad]          # cleaned-source px of the 2x plate's (0,0)
        o = trim(o, pad=pad)
        o = o.resize((o.width * SS, o.height * SS), Image.LANCZOS)
        o, npk2 = de_pink(o)               # kill resample-introduced mauve fringe
        npk += npk2
        o, halo2 = strip_halo(o, k.get('halo', 16))   # any LANCZOS fringe back on the rim
        dst = os.path.join(ROOT, k['dst'].replace('/', os.sep))
        o.save(dst, optimize=True)
        ys, xs = np.nonzero(np.asarray(o.getchannel('A')) > 8)
        ink_w, ink_h = int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)
        if k.get('scale_abs'):
            target = 'abs'
            tpx = k['scale_abs']
            sc = float(k['scale_abs'])
        elif k.get('target_w'):
            target = 'w'
            tpx = k['target_w']
            sc = 100.0 * tpx / ink_w
        else:
            target = 'h'
            tpx = k['target_h']
            sc = 100.0 * tpx / ink_h
        anc = [o.width / 2.0, float(o.height)] if k.get('anchor_mode') == 'bottom' \
            else [o.width / 2.0, o.height / 2.0]
        SPECIAL[key] = dict(file=k['dst'], w=o.width, h=o.height, scale=round(sc, 3),
                            anchor=[round(anc[0], 2), round(anc[1], 2)], anchor_mode=k.get('anchor_mode', 'center'),
                            ink=[ink_w, ink_h, float((xs.min() + xs.max()) / 2.0),
                                 float((ys.min() + ys.max()) / 2.0)],
                            target=target, target_px=tpx, display_w=round(ink_w * sc / 100.0, 1),
                            display_h=round(ink_h * sc / 100.0, 1),
                            src_origin=origin, ss=SS, stroke_px=round(stroke_width(o), 2),
                            alpha=g, de_pink=npk, solidify=nsol, halo_strip=halo + halo2,
                            flood_bg_px=int(bg.sum()))
        log('  KEY %-22s halo-strip=%d(+%d)  de-pink=%d  solidify=%d  2x plate %dx%d  ink %dx%d  '
            'target %s=%s -> display %.1fx%.1f  anchor %s  stroke=%.2f px  %s'
            % (key, halo, halo2, npk, nsol, o.width, o.height, ink_w, ink_h, target, tpx,
               ink_w * sc / 100.0, ink_h * sc / 100.0, SPECIAL[key]['anchor'],
               SPECIAL[key]['stroke_px'], g))


# ================================================================== 1. chalkboard
def _stroke(d, pts, w, col, closed=False):
    p = list(pts) + ([pts[0]] if closed else [])
    d.line(p, width=int(w), fill=col, joint='curve')
    for q in (pts if closed else (pts[0], pts[-1])):
        d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=col)


def build_board():
    bw, bh = SPEC['board']['w'], SPEC['board']['h']
    w, h = bw * SS, bh * SS
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # drop shadow
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([14 * SS, 22 * SS, w - 6 * SS, h - 6 * SS], radius=22 * SS,
                                         fill=(40, 30, 20, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(10 * SS))
    im.alpha_composite(sh)
    # wooden frame with grain
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=22 * SS, fill=solid(PAL['wood']),
                        outline=solid(PAL['wood_dark']), width=int(5 * SS))
    rng = random.Random(4)
    for i in range(70):
        y = rng.uniform(0, h)
        d.line([(0, y), (w, y + rng.uniform(-6, 6) * SS)], fill=solid(mix(PAL['wood'], PAL['wood_dark'], 0.35), 70),
               width=int(2 * SS))
    # board face
    fx0, fy0, fx1, fy1 = 38 * SS, 38 * SS, w - 38 * SS, h - 118 * SS
    d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=10 * SS, fill=solid(PAL['board']),
                        outline=solid(PAL['board_edge']), width=int(6 * SS))
    # chalk dust + subtle vertical gradient on the face
    face = np.asarray(im.crop((int(fx0), int(fy0), int(fx1), int(fy1)))).astype(np.float32)
    yy = np.mgrid[0:face.shape[0], 0:face.shape[1]][0].astype(np.float32) / face.shape[0]
    face[:, :, :3] *= (0.92 + 0.10 * yy)[:, :, None]
    dust = np.random.default_rng(9).random(face.shape[:2])
    m = dust < 0.012
    face[m, :3] = face[m, :3] * 0.6 + 255 * 0.4 * 0.5
    im.paste(Image.fromarray(np.clip(face, 0, 255).astype(np.uint8), 'RGBA'), (int(fx0), int(fy0)))
    d = ImageDraw.Draw(im)
    # wiped chalk smudges (very faint diagonal streaks)
    sm = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sm)
    for (x0, y0) in ((300, 520), (900, 300), (1200, 640)):
        sd.ellipse([x0 * SS, y0 * SS, (x0 + 260) * SS, (y0 + 60) * SS], fill=(255, 255, 255, 26))
    sm = sm.filter(ImageFilter.GaussianBlur(14 * SS))
    im.alpha_composite(sm)
    d = ImageDraw.Draw(im)
    # faint corner science doodles (chalk)
    CH = (255, 255, 255, 150)
    C.draw_text(im, '\u03c0', (150 * SS, 130 * SS), 64 * SS, CH, anchor='mm')
    C.draw_text(im, 'E=mc\u00b2', (1260 * SS, 120 * SS), 40 * SS, CH, anchor='mm')
    C.draw_text(im, '1+1', (128 * SS, 690 * SS), 44 * SS, CH, anchor='mm')
    C.draw_text(im, '\u221a', (1300 * SS, 700 * SS), 60 * SS, CH, anchor='mm')
    pts = [(1180 * SS + i * 5 * SS, 740 * SS - 40 * SS * math.exp(-((i - 20) / 9.0) ** 2)) for i in range(40)]
    d.line(pts, fill=CH, width=int(4 * SS), joint='curve')
    # beaker doodle bottom-right
    bx, by = 1150 * SS, 600 * SS
    d.line([(bx, by), (bx, by + 30 * SS), (bx - 28 * SS, by + 80 * SS), (bx + 28 * SS, by + 80 * SS), (bx, by + 30 * SS)],
           fill=CH, width=int(4 * SS), joint='curve')
    # tray
    ty0 = h - 112 * SS
    d.rounded_rectangle([24 * SS, ty0, w - 24 * SS, h - 24 * SS], radius=12 * SS, fill=solid(mix(PAL['wood'], '#FFFFFF', 0.12)),
                        outline=solid(PAL['wood_dark']), width=int(5 * SS))
    d.rectangle([40 * SS, ty0 + 8 * SS, w - 40 * SS, ty0 + 18 * SS], fill=(255, 240, 220, 110))
    for (cx, col, ln) in ((420, '#FFFDF6', 120), (560, '#CFE3FF', 96), (1560, '#FFE2C8', 110)):
        d.rounded_rectangle([cx * SS, ty0 + 38 * SS, (cx + ln) * SS, ty0 + 62 * SS], radius=12 * SS, fill=solid(col),
                            outline=(90, 70, 50, 120), width=int(2 * SS))
    d.rounded_rectangle([1380 * SS, ty0 + 28 * SS, 1520 * SS, ty0 + 70 * SS], radius=8 * SS, fill=solid('#E8D2B0'),
                        outline=solid(PAL['wood_dark']), width=int(4 * SS))
    d.rectangle([1380 * SS, ty0 + 28 * SS, 1520 * SS, ty0 + 44 * SS], fill=solid('#5A5A66'))
    # frame highlight
    d.rounded_rectangle([6 * SS, 6 * SS, w - 7 * SS, h - 7 * SS], radius=20 * SS, outline=(255, 240, 220, 120), width=int(3 * SS))
    save(im, 'board4.png')
    rec('BOARD4', im, 'board4.png', bw=bw, bh=bh)
    log('  BOARD board4.png %.0fx%.0f display (%s face, wood frame, tray)' % (bw, bh, PAL['board']))

    # chalk lines (parented to the board rig in AE): 5 formula lines + 2 problem lines
    ys_rel = [-250, -125, 0, 125, 250]
    for i, ln in enumerate(SPEC['board']['lines']):
        art, gw, gh, _ = fit_sticker(ln['text'], 92 * SS, 1180 * SS, None, 0, None, 0, fill='#FFFFFF')
        art = chalkify(art, seed=40 + i)
        name = 'ch4_l%d.png' % (i + 1)
        save(art, name)
        rec('CH4_L%d' % (i + 1), art, name, text=ln['text'], rel=[0, ys_rel[i]], f0=ln['f0'], glyph_h=round(gh / SS, 1))
        log('  CHALK CH4_L%d %-14r %.0fx%.0f display  rel y=%+d  pop lf%d' % (i + 1, ln['text'], art.width / SS, art.height / SS, ys_rel[i], ln['f0']))
    for i, ln in enumerate(SPEC['board']['problem']):
        art, gw, gh, _ = fit_sticker(ln['text'], 96 * SS, 1180 * SS, None, 0, None, 0, fill='#FFFFFF')
        art = chalkify(art, seed=50 + i)
        tile = Image.new('RGBA', (art.width + 24 * SS, art.height + 40 * SS), (0, 0, 0, 0))
        tile.alpha_composite(art, (12 * SS, 0))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle([12 * SS, art.height + 10 * SS, 12 * SS + art.width, art.height + 24 * SS], radius=7 * SS,
                            fill=solid(ln['underline'], 215))
        save(tile, 'ch4_p%d.png' % (i + 1))
        rec('CH4_P%d' % (i + 1), tile, 'ch4_p%d.png' % (i + 1), text=ln['text'], underline=ln['underline'],
            rel=[0, -70 + i * 170], glyph_h=round(gh / SS, 1))
        log('  CHALK CH4_P%d %-14r %.0fx%.0f display  underline %s' % (i + 1, ln['text'], tile.width / SS, tile.height / SS, ln['underline']))
    art, gw, gh, _ = fit_sticker('?', 150 * SS, 300 * SS, BLUE, 0, '#FFFFFF', 14 * SS, fill=BLUE)
    save(art, 'qmark.png')
    rec('QMARK', art, 'qmark.png', text='?')
    log('  QMARK ? %.0fx%.0f display (sapphire with white rim)' % (art.width / SS, art.height / SS))


# ================================================================== 1b. v2.11 seam-3 corners
# The 1:44 - 1:45 seam (g2530 = Step 3A lf730 -> g2531 = Step 4 lf0) is a hard cut
# between two slices.  Until v2.11 Step 4 re-drew its own corners (orange top-left
# wedge + WHITE `q.` at [96,74] @50 %) while Step 3A ends on a SAPPHIRE wedge + an
# ORANGE `Q.` with a white halo at [110,82] @11 % - a 4.5x size jump plus a colour
# flip in one frame.  v2.11 therefore imports the EXACT Step 3A plates instead of
# re-forging them: same bytes, same alpha, so the seam can only be 0 px apart.
STEP3_DIR = os.path.join(ROOT, 'v2', 'step3_assets')
SEAM3_SRC = {'TRI_TL_BLUE': 'tri_tl_blue.png',
             'TRI_BR_BLUE': 'tri_br_blue.png',
             'L_QDOT': 'l_qdot.png'}
SEAM3_SIZE = {'TRI_TL_BLUE': (880, 600), 'TRI_BR_BLUE': (880, 600),
              'L_QDOT': (1667, 1591)}


def _seam3_hash(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def build_corners():
    """v2.11 Seam 3: byte-identical Step 3A corner plates + orange `Q.` badge.

    Top-left  = Sapphire Blue #2D6BFF wedge + #A8DCFF accent  (was warm orange)
    Bottom-right = Sapphire Blue #2D6BFF wedge + #A8DCFF accent (unchanged)
    `Q.`      = Warm Orange #FF7A2F glyph + 18 display px WHITE halo, placed at the
                Step 3A screen position [110, 82] and the Step 3A scale 50*0.22 = 11 %
    """
    c = SPEC['corners']
    cw, ch = c['plate_w'], c['plate_h']
    if not os.path.isdir(STEP3_DIR):
        raise SystemExit('SEAM3 GATE FAIL: %s missing (Step 3A plates are the source of '
                         'truth for the 1:44 seam)' % STEP3_DIR)
    for slot in ('tl', 'br', 'q'):
        cfg = c[slot]
        key = cfg['key']
        if key not in SEAM3_SRC:
            raise SystemExit('SEAM3 GATE FAIL: no Step 3A source for %s' % key)
        src = os.path.join(STEP3_DIR, SEAM3_SRC[key])
        if not os.path.exists(src):
            raise SystemExit('SEAM3 GATE FAIL: %s missing' % src)
        im = Image.open(src).convert('RGBA')
        want = SEAM3_SIZE[key]
        if (im.width, im.height) != want:
            raise SystemExit('SEAM3 GATE FAIL: %s is %dx%d (Step 3A is %dx%d)'
                             % (key, im.width, im.height, want[0], want[1]))
        name = 'seam3_' + SEAM3_SRC[key]
        save(im, name)
        extra = dict(color=cfg.get('color'), accent=cfg.get('accent'),
                     seam3_source='v2/step3_assets/' + SEAM3_SRC[key],
                     seam3_sha256=_seam3_hash(src), display=[cw, ch])
        if slot == 'q':
            extra.update(text=cfg['text'], glyph_h=cfg['glyph_h'], scale_k=cfg['scale_k'],
                         halo=cfg['halo'], fill=cfg['fill'])
        rec(key, im, name, display=extra.pop('display'), **extra)
        log('  SEAM3 %-13s %dx%d  byte-identical Step 3A plate  sha256=%s'
            % (key, im.width, im.height, extra['seam3_sha256'][:16]))
    log('  SEAM3 corners: BLUE #%s TL wedge + BLUE #%s BR wedge + ORANGE %s `%s` with a '
        '%.0f px WHITE halo at %s scale %g*%g'
        % (c['tl']['color'].lstrip('#'), c['br']['color'].lstrip('#'),
           c['q']['fill'], c['q']['text'], c['q']['halo'], c['q']['pos'], 50.0,
           c['q']['scale_k']))


# ================================================================== 2. bubbles + wipes
def build_bubble(key, name, lines, stroke, txt_hex, tail, size, lh=96, vertical=False, pad=110):
    bw, bh = size
    pads = pad * SS
    w, h = bw * SS + 2 * pads, bh * SS + 2 * pads
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    m = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(m)
    rad = 40 * SS if not vertical else 56 * SS
    md.rounded_rectangle([pads, pads, pads + bw * SS, pads + bh * SS], radius=rad, fill=255)
    if tail == 'left':
        md.polygon([(pads + 30 * SS, pads + bh * SS * (0.70 if vertical else 0.58)),
                    (pads - 70 * SS, pads + bh * SS * (0.97 if vertical else 0.94)),
                    (pads + 110 * SS, pads + bh * SS * 0.86)], fill=255)
    else:
        md.polygon([(pads + bw * SS - 30 * SS, pads + bh * SS * 0.56),
                    (pads + bw * SS + 70 * SS, pads + bh * SS * 0.92),
                    (pads + bw * SS - 110 * SS, pads + bh * SS * 0.84)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(0.8))
    arr = np.asarray(m, dtype=np.float32) / 255.0
    dist_out = distance_transform_edt(arr <= 0.5).astype(np.float32)
    ring = ((dist_out <= 11 * SS) & (arr <= 0.5)).astype(np.float32) * 255
    r, g, b, _ = C.rgb(stroke)
    st = np.zeros((h, w, 4), dtype=np.uint8)
    st[:, :, 0], st[:, :, 1], st[:, :, 2] = r, g, b
    st[:, :, 3] = np.clip(ring, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(st, 'RGBA'))
    white = Image.new('RGBA', (w, h), (255, 255, 255, 255))
    white.putalpha(Image.fromarray((arr * 255).astype(np.uint8), 'L'))
    im.alpha_composite(white)
    if vertical:
        cols = lines  # right-to-left reading order: first entry = RIGHT column
        n = len(cols)
        cw = bw * SS / float(n)
        for ci, txt in enumerate(cols):
            cx = pads + bw * SS - cw * (ci + 0.5)
            k = len(txt)
            adv = (bh * SS * 0.86) / float(k)
            cy0 = pads + bh * SS * 0.5 - (k - 1) * adv / 2.0
            for i, ch in enumerate(txt):
                sz = C.fit_size(ch, adv * 0.92, cw * 0.86)
                C.draw_text(im, ch, (cx, cy0 + i * adv), int(sz), solid(txt_hex), anchor='mm')
    else:
        n = len(lines)
        for i, ln in enumerate(lines):
            sz = C.fit_size(ln, lh * SS, (bw - 90) * SS)
            C.draw_text(im, ln, (pads + bw * SS / 2.0, pads + bh * SS * (0.5 + (i - (n - 1) / 2.0) * 0.40)),
                        int(sz), solid(txt_hex), anchor='mm')
    edge = 12 * SS
    al = np.asarray(im.getchannel('A'))
    worst = max(int(al[:edge, :].max()), int(al[-edge:, :].max()), int(al[:, :edge].max()), int(al[:, -edge:].max()))
    if worst != 0:
        raise SystemExit('bubble %s edge strip alpha=%d' % (key, worst))
    save(im, name)
    ys, xs = np.nonzero(al)
    ink = [float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1),
           float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)]
    rec(key, im, name, tail=tail, lines=lines, pad=pad, edge_strip_alpha=0, ink=[round(v, 1) for v in ink],
        vertical=bool(vertical), stroke=stroke, text=txt_hex)
    log('  BUBBLE %-8s %-5s %-30s %dx%d display  ink %.0fx%.0f  stroke %s text %s'
        % (key, tail, '|'.join(lines), bw, bh, ink[0] / SS, ink[1] / SS, stroke, txt_hex))


def spiky_star_mask(w, h, cx, cy, rx, ry, n, so, si, tail):
    """Tall jagged comic-shout silhouette: 2n polygon vertices alternating between the base
    ellipse (si) and the spike tips (so), plus one merged bottom tail wedge."""
    m = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(m)
    pts = []
    for i in range(2 * n):
        ang = 2.0 * math.pi * i / (2.0 * n) - math.pi / 2.0
        k = si if i % 2 == 0 else so
        j = 1.0 + 0.030 * math.sin(3.7 * i + 0.8)     # deterministic organic wobble
        pts.append((cx + rx * k * j * math.cos(ang), cy + ry * k * j * math.sin(ang)))
    d.polygon(pts, fill=255)
    tx, ty = cx + tail['tip'][0] * rx, cy + tail['tip'][1] * ry
    hw = tail['half'] * rx
    d.polygon([(tx - hw, cy + 0.70 * ry), (tx, ty), (tx + hw, cy + 0.70 * ry)], fill=255)
    return m


def build_spiky_shout(b):
    """v2.4 Fix 2: tall vertical spiky comic shout bubble (crisp white fill, bold ink outline,
    jagged spikes all around, bottom tail tip) carrying the DUET vertical split -
    RIGHT column = warm orange (Claude / male vocal), LEFT column = sapphire (DeepSeek / female)."""
    bw, bh = b['size']
    pads = int(b.get('pad', 150))
    w, h = (bw + 2 * pads) * SS, (bh + 2 * pads) * SS
    cx, cy = w / 2.0, h / 2.0
    rx, ry = bw * SS / 2.0, bh * SS / 2.0
    m = spiky_star_mask(w, h, cx, cy, rx, ry, int(b['spike_points']), float(b['spike_out']),
                        float(b['spike_in']), b['tail'])
    m = m.filter(ImageFilter.GaussianBlur(0.8))
    arr = np.asarray(m, dtype=np.float32) / 255.0
    dist_out = distance_transform_edt(arr <= 0.5).astype(np.float32)
    dist_in = distance_transform_edt(arr >= 0.5).astype(np.float32)
    L = float(b['outline_px']) * SS
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    r0, g0, b0 = C.rgb(b['ink'])[:3]
    ring = np.zeros((h, w, 4), dtype=np.uint8)
    ring[:, :, 0], ring[:, :, 1], ring[:, :, 2] = r0, g0, b0
    ring[:, :, 3] = (np.clip(L + 0.5 - dist_out, 0.0, 1.0) * (arr <= 0.5) * 255.0).astype(np.uint8)
    im.alpha_composite(Image.fromarray(ring, 'RGBA'))
    white = Image.new('RGBA', (w, h), (255, 255, 255, 255))
    white.putalpha(Image.fromarray((arr * 255).astype(np.uint8), 'L'))
    im.alpha_composite(white)
    # ---- two-colour vertical duet text, drawn on its own layer so the padding can be gated
    texts = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    cols = b['columns']
    longest = max(len(c['text']) for c in cols)
    adv = (bh * SS * 0.80) / float(longest)
    sep = adv * 1.55
    for c in cols:
        sgn = 1.0 if c['side'] == 'R' else -1.0
        ccx = cx + sgn * sep / 2.0
        k = len(c['text'])
        cy0 = cy - (k - 1) * adv / 2.0
        for i, ch in enumerate(c['text']):
            sz = C.fit_size(ch, adv * 0.90, rx * 0.80)
            C.draw_text(texts, ch, (ccx, cy0 + i * adv), int(sz), solid(c['color']), anchor='mm')
    ta = np.asarray(texts.getchannel('A'))
    inside = (arr >= 0.5) & (dist_in >= 18 * SS)
    outside = int(((ta > 0) & ~inside).sum())
    if outside:
        raise SystemExit('spiky shout %s: %d text px outside the padded interior'
                         % (b['key'], outside))
    im.alpha_composite(texts)
    al = np.asarray(im.getchannel('A'))
    edge = 12 * SS
    worst = max(int(al[:edge, :].max()), int(al[-edge:, :].max()), int(al[:, :edge].max()),
                int(al[:, -edge:].max()))
    if worst != 0:
        raise SystemExit('spiky shout %s edge strip alpha=%d' % (b['key'], worst))
    save(im, b['key'].lower() + '.png')
    ys, xs = np.nonzero(al)
    ink = [float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1),
           float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)]
    # per-column colour proof (the gate in make_compare_step4.py re-measures this)
    col_px = {}
    for c in cols:
        sgn = 1.0 if c['side'] == 'R' else -1.0
        ccx = int(round(cx + sgn * sep / 2.0))
        band = im.crop((max(0, ccx - int(adv * 0.55)), int(cy - bh * SS * 0.42),
                        min(w, ccx + int(adv * 0.55)), int(cy + bh * SS * 0.42)))
        rr, gg, bb = C.rgb(c['color'])[:3]
        col_px[c['side']] = int(pink_count(band) * 0 + _near(band, (rr, gg, bb)))
    rec(b['key'], im, b['key'].lower() + '.png', spiky=True, columns=cols, size=[bw, bh],
        pad=pads, spike_points=int(b['spike_points']), spike_out=float(b['spike_out']),
        spike_in=float(b['spike_in']), outline_px=float(b['outline_px']), fill=b['fill'],
        ink_outline=b['ink'], ink=[round(v, 1) for v in ink], color_px=col_px,
        text_hint_px=int((longest - 1) * adv + adv * 0.9))
    log('  SPIKY  %-8s %dx%d display  %d spikes (out %.2f / in %.2f)  ink outline %.0f px  '
        'tail tip at %s  columns R=%s %s (%d px) L=%s %s (%d px)  ink %.0fx%.0f'
        % (b['key'], bw, bh, int(b['spike_points']), float(b['spike_out']), float(b['spike_in']),
           float(b['outline_px']), b['tail']['tip'], cols[0]['text'], cols[0]['color'],
           col_px['R'], cols[1]['text'], cols[1]['color'], col_px['L'], ink[0] / SS, ink[1] / SS))


def _near(im, rgb, tol=26):
    a = np.asarray(im.convert('RGBA')).astype(np.int16)
    al = a[:, :, 3]
    d = np.abs(a[:, :, :3] - np.array(rgb, dtype=np.int16)[None, None, :]).max(axis=2)
    return int(((al > 128) & (d <= tol)).sum())


def sheet_border(im):
    """Locate the DRAWN frame of the graph sheet inside the finished 2x plate.

    The plate is a trimmed canvas (the drop shadow makes the margins asymmetric), so the
    border can only be found by looking at the ink: rows / columns where the dark lineart
    paints a long continuous run (the frame stroke, 10 px at 2x) rather than a graph dot.
    Scanning the middle third keeps the rounded corners out of the statistics."""
    a = np.asarray(im.convert('RGBA'))
    al = a[:, :, 3]
    lum = a[:, :, :3].astype(np.float32).mean(axis=2)
    dark = (al > 200) & (lum < 110)
    h, w = dark.shape
    mid_c = dark[:, int(w * 0.30):int(w * 0.70)]
    mid_r = dark[int(h * 0.30):int(h * 0.70), :]
    rows = mid_c.sum(axis=1) / float(mid_c.shape[1])
    cols = mid_r.sum(axis=0) / float(mid_r.shape[0])
    rset = np.nonzero(rows > 0.60)[0]
    cset = np.nonzero(cols > 0.60)[0]
    if not len(rset) or not len(cset):
        raise SystemExit('graph border: no continuous frame line found (%.2f / %.2f)'
                         % (rows.max(), cols.max()))
    # the stroke bands are the leading / trailing runs of the hits
    top = int(rset[0])
    bot = int(rset[-1])
    left = int(cset[0])
    right = int(cset[-1])
    # stroke thickness = length of the leading horizontal band
    band = 0
    while top + band < h and rows[top + band] > 0.60:
        band += 1
    return dict(y_top=top, y_bottom=bot, x_left=left, x_right=right, stroke_px=int(band))


def build_bubbles():
    for b in SPEC['bubbles']:
        if b.get('spiky'):
            build_spiky_shout(b)
            continue
        build_bubble(b['key'], b['key'].lower() + '.png', b['lines'], b['stroke'], b['text'], b['tail'],
                     tuple(b['size']), vertical=b.get('vertical', False))


def build_wipes():
    """REMOVED in v2.3: the three stage changes at 09 s / 10.5 s / 14 s are AE-native
    ADBE Venetian Blinds wipes applied to the incoming background solid (see
    build_step4_v2.jsx -> venetian()), not sliding stripe plates.  Nothing is forged here;
    the function is kept as the single place that documents the removal."""
    log('  WIPE stripe plate NOT forged (v2.3: AE-native ADBE Venetian Blinds wipes instead)')


# ================================================================== 3. liquid heart sequence
def heart_frame(lf, n, w, h):
    """One frame: orange top / blue bottom / scrolling sine boundary inside the heart alpha."""
    pw, ph = w * SS, h * SS
    pad = 30 * SS
    base = C.heart_points(0.0, 0.0, 1.0, 480)          # size = 1 -> unit heart around origin
    bx0, bx1 = min(p[0] for p in base), max(p[0] for p in base)
    by0, by1 = min(p[1] for p in base), max(p[1] for p in base)
    s = min((pw - 2 * pad) / (bx1 - bx0), (ph - 2 * pad) / (by1 - by0))
    ox = pw / 2.0 - (bx0 + bx1) / 2.0 * s
    oy = ph / 2.0 - (by0 + by1) / 2.0 * s
    cx, cy = pw / 2.0, ph / 2.0 + 4 * SS
    m = Image.new('L', (pw, ph), 0)
    ImageDraw.Draw(m).polygon([(ox + p[0] * s, oy + p[1] * s) for p in base], fill=255)
    cov = np.asarray(m, dtype=np.float32) / 255.0
    dist_in = distance_transform_edt(cov >= 0.5).astype(np.float32)
    dist_out = distance_transform_edt(cov <= 0.5).astype(np.float32)
    t = lf / float(n)
    xx = np.arange(pw, dtype=np.float32)[None, :]
    yb = cy + 34 * SS * np.sin(2 * math.pi * (xx / (230.0 * SS) - 2.0 * t)) \
        + 16 * SS * np.sin(2 * math.pi * (xx / (95.0 * SS) + 3.0 * t) + 1.3)
    yy = np.mgrid[0:ph, 0:pw][0].astype(np.float32)
    blend = np.clip((yy - yb) / (3.0 * SS) + 0.5, 0.0, 1.0)
    k = (1.0 - blend)                     # 1 = orange (above the wave), 0 = blue (below)
    k = np.clip(k, 0.0, 1.0)
    o = np.array(C.rgb(ORANGE)[:3], dtype=np.float32)
    b = np.array(C.rgb(BLUE)[:3], dtype=np.float32)
    rgb = o[None, None, :] * k[:, :, None] + b[None, None, :] * (1.0 - k[:, :, None])
    # soft top-light + bottom shade for volume
    light = (1.0 + 0.10 * np.clip((cy - yy) / cy, 0, 1))[:, :, None]
    rgb = rgb * light
    # white foam line on the boundary
    foam = np.clip(1.0 - np.abs(yy - yb) / (4.0 * SS), 0.0, 1.0) * cov
    rgb = rgb * (1.0 - foam[:, :, None]) + 255.0 * foam[:, :, None]
    # glossy highlight blob (top-left lobe)
    hl = Image.new('L', (pw // 4, ph // 4), 0)
    ImageDraw.Draw(hl).ellipse([pw * 0.20 / 4, ph * 0.12 / 4, pw * 0.40 / 4, ph * 0.30 / 4], fill=70)
    hl = hl.filter(ImageFilter.GaussianBlur(10)).resize((pw, ph), Image.BILINEAR)
    hla = (np.asarray(hl, dtype=np.float32) / 255.0) * cov * (k * 0.9 + 0.1)
    rgb = rgb * (1.0 - hla[:, :, None]) + 255.0 * hla[:, :, None]
    # comic sticker: ink outline 6 px inside the edge + white rim 18 px outside the edge
    ink = (cov >= 0.5) & (dist_in <= 6 * SS)
    rim = (cov <= 0.5) & (dist_out <= 18 * SS)
    alpha = np.where(cov >= 0.5, 1.0, np.clip(18 * SS + 0.5 - dist_out, 0.0, 1.0))
    rgb = np.where(ink[:, :, None], np.array(C.rgb(INK)[:3], dtype=np.float32), rgb)
    rgb = np.where(rim[:, :, None], np.array([255.0, 255.0, 255.0]), rgb)
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha * 255.0, 0, 255)]).astype(np.uint8)
    frame = Image.fromarray(out, 'RGBA')
    frame, _np = de_pink(frame)      # zero-pink: the blue->orange wave seam never goes mauve
    return frame


def build_heart():
    hs = SPEC['heart']
    os.makedirs(HEART, exist_ok=True)
    for f in os.listdir(HEART):
        if f.endswith('.png'):
            os.remove(os.path.join(HEART, f))
    w, h = hs['w'] + 120, hs['h'] + 120          # canvas incl. white rim
    n = hs['frames']
    for lf in range(n):
        heart_frame(lf, n, w, h).save(os.path.join(HEART, 'heart_%04d.png' % lf), compress_level=6)
        if lf % 20 == 0:
            log('  HEART frame %02d/%d' % (lf, n))
    # gate: boundary really moves and both colours live inside the heart on every 10th frame
    first = np.asarray(heart_frame(0, n, w, h))
    for lf in range(0, n, 10):
        a = np.asarray(heart_frame(lf, n, w, h))
        opaque = a[:, :, 3] > 250
        o = np.abs(a[:, :, :3].astype(int) - np.array(C.rgb(ORANGE)[:3])).sum(axis=2) < 40
        b = np.abs(a[:, :, :3].astype(int) - np.array(C.rgb(BLUE)[:3])).sum(axis=2) < 40
        if (o & opaque).sum() < 20000 or (b & opaque).sum() < 20000:
            raise SystemExit('heart frame %d lost a colour' % lf)
    diff = np.abs(first[:, :, :3].astype(int) - np.asarray(heart_frame(10, n, w, h))[:, :, :3].astype(int)).sum() / 1e6
    if diff < 1.0:
        raise SystemExit('heart boundary does not animate (diff=%.2f)' % diff)
    log('  HEART SEQ OK: %d frames %dx%d px (2x) f%d..f%d  liquid boundary animates (diff=%.1f)'
        % (n, w * SS, h * SS, hs['f0'], hs['f1'], diff))


# ================================================================== 4. banners / graph / lyrics
def build_banners():
    # v2.1 polish 4: bold 125 px display bars (was a thin 112 px ribbon) with 84 px crisp
    # white glyphs so the two vocal-locked banners read at cinema scale like ORIG g=2880/2920.
    for b in SPEC['banners']:
        bar_h = b.get('height', 125)
        glyph = b.get('glyph_h', 84)
        w, h = W * SS, int(bar_h * SS)
        im = Image.new('RGBA', (w, h), solid(b['color']))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, w - 1, 5 * SS], fill=(255, 255, 255, 150))
        d.rectangle([0, h - 6 * SS, w - 1, h - 1], fill=(0, 0, 0, 60))
        d.rectangle([0, 0, w - 1, h - 1], outline=(255, 255, 255, 90), width=int(2 * SS))
        art, _gw, _gh, _ = fit_sticker(b['text'], glyph * SS, 1740 * SS, None, 0, None, 0,
                                       fill='#FFFFFF')
        im.alpha_composite(art, ((w - art.width) // 2, (h - art.height) // 2))
        save(im, b['key'].lower() + '.png')
        rec(b['key'], im, b['key'].lower() + '.png', text=b['text'], color=b['color'],
            vocal=b['vocal'], height=bar_h, glyph_h=glyph)
        log('  BANNER %-12s %-14r %s (%s)  bar %d px, glyph_h %d px'
            % (b['key'], b['text'], b['color'], b['vocal'], bar_h, glyph))


def build_graph():
    g = SPEC['graph']
    w, h = g['w'] * SS, g['h'] * SS
    im = Image.new('RGBA', (w + 60 * SS, h + 60 * SS), (0, 0, 0, 0))
    ox = oy = 30 * SS
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([ox + 10 * SS, oy + 16 * SS, ox + w, oy + h], radius=20 * SS, fill=(40, 36, 60, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(9 * SS))
    im.alpha_composite(sh)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([ox, oy, ox + w - 1, oy + h - 1], radius=20 * SS, fill=solid('#FFFDF7'),
                        outline=solid(INK), width=int(5 * SS))
    # ruled lines (horizontal) + plot grid
    for y in range(int(110 * SS), int(h - 70 * SS), int(44 * SS)):
        d.line([(ox + 60 * SS, oy + y), (ox + w - 50 * SS, oy + y)], fill=solid('#D5DEE8'), width=int(2 * SS))
    d.line([(ox + 100 * SS, oy + 50 * SS), (ox + 100 * SS, oy + h - 50 * SS)], fill=solid('#FFCFA8'), width=int(2 * SS))
    px0, py0, px1, py1 = 150 * SS, 110 * SS, (g['w'] - 70) * SS, (g['h'] - 120) * SS
    for i in range(1, g['x_max']):
        x = px0 + (px1 - px0) * i / float(g['x_max'])
        d.line([(ox + x, oy + py0), (ox + x, oy + py1)], fill=solid('#E3ECF7'), width=int(2 * SS))
    for i in range(1, 9):
        y = py1 - (py1 - py0) * i / 9.0
        d.line([(ox + px0, oy + y), (ox + px1, oy + y)], fill=solid('#E3ECF7'), width=int(2 * SS))
    # axes with arrowheads
    _stroke(d, [(ox + px0, oy + py0 - 10 * SS), (ox + px0, oy + py1), (ox + px1 + 10 * SS, oy + py1)], 6 * SS, solid(INK))
    d.polygon([(ox + px0 - 9 * SS, oy + py0 - 10 * SS), (ox + px0 + 9 * SS, oy + py0 - 10 * SS), (ox + px0, oy + py0 - 26 * SS)], fill=solid(INK))
    d.polygon([(ox + px1 + 10 * SS, oy + py1 - 9 * SS), (ox + px1 + 10 * SS, oy + py1 + 9 * SS), (ox + px1 + 26 * SS, oy + py1)], fill=solid(INK))
    # labels
    for i in range(0, 10):
        v = i * 5
        y = py1 - (py1 - py0) * i / 9.0
        C.draw_text(im, str(v), (ox + px0 - 22 * SS, oy + y), 24 * SS, solid(INK), anchor='rm')
    for i in range(1, g['x_max'] + 1):
        x = px0 + (px1 - px0) * i / float(g['x_max'])
        C.draw_text(im, str(i), (ox + x, oy + py1 + 28 * SS), 24 * SS, solid(INK), anchor='mm')
    # jagged curves (hand-drawn jitter), blue + orange
    rng = random.Random(11)
    series = [(BLUE, [40, 22, 34, 12, 28, 8, 20]), (ORANGE, [10, 30, 16, 36, 18, 40, 26])]
    for col, vals in series:
        pts = []
        for i, v in enumerate(vals):
            x = px0 + (px1 - px0) * i / float(len(vals) - 1) + rng.uniform(-2, 2) * SS
            y = py1 - (py1 - py0) * v / float(g['y_max']) + rng.uniform(-2, 2) * SS
            pts.append((ox + x, oy + y))
        for i in range(len(pts) - 1):
            _stroke(d, [pts[i], pts[i + 1]], 9 * SS, solid(col))
        for p in pts:
            d.ellipse([p[0] - 11 * SS, p[1] - 11 * SS, p[0] + 11 * SS, p[1] + 11 * SS], fill=solid('#FFFFFF'),
                      outline=solid(col), width=int(5 * SS))
    # legend
    for j, (col, _v) in enumerate(series):
        y = oy + 60 * SS + j * 30 * SS
        d.line([(ox + w - 300 * SS, y), (ox + w - 230 * SS, y)], fill=solid(col), width=int(7 * SS))
        C.draw_text(im, 'AB'[j], (ox + w - 205 * SS, y), 24 * SS, solid(INK), anchor='lm')
    # corner doodles on the sheet (ink)
    d.polygon(C.heart_points(ox + 60 * SS, oy + 50 * SS, 26 * SS), fill=solid(ORANGE))
    im = trim(im, pad=2)
    save(im, 'graph_sheet.png')
    # NOTE: w/h must stay the REAL 2x plate size - the AE builder uses w/2,h/2 as the anchor,
    # so overriding them with the 860 spec size shifted the whole sheet 232 px right + down.
    # v2.3: measure the DRAWN border inside the finished plate so the builder can put the
    # peeking hands / the drag duo PIXEL-FLUSH on it instead of guessing an offset.
    border = sheet_border(im)
    rec('GRAPH_SHEET', im, 'graph_sheet.png', sheet_w=g['w'], sheet_h=g['h'], border=border)
    log('  GRAPH graph_sheet.png %.0fx%.0f display (Y 0..45, X 1..7, blue + orange jagged curves)'
        % (im.width / SS, im.height / SS))
    log('  GRAPH border @2x px: top y=%d  left x=%d  right x=%d  bottom y=%d  stroke=%d px '
        '(display top y=%.1f left x=%.1f -> rig-local y=%.1f x=%.1f at scale 50)'
        % (border['y_top'], border['x_left'], border['x_right'], border['y_bottom'],
           border['stroke_px'], border['y_top'] / float(SS), border['x_left'] / float(SS),
           border['y_top'] / float(SS) - im.height / 2.0 / SS,
           border['x_left'] / float(SS) - im.width / 2.0 / SS))

    # monochrome margin doodles
    G = solid('#5A5A6A')
    im = Image.new('RGBA', (300 * SS, 640 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for s in (-1, 1):
        pts = [(150 * SS + s * 60 * SS * math.sin(i / 40.0 * 6.2832 * 1.6), 30 * SS + i * 14.5 * SS) for i in range(41)]
        d.line(pts, fill=G, width=int(10 * SS), joint='curve')
    for i in range(6):
        y = (58 + i * 98) * SS
        d.line([(150 * SS - 56 * SS, y), (150 * SS + 56 * SS, y)], fill=G, width=int(10 * SS))
    im = trim(im)
    save(im, 'doodle_dna_mono.png')
    rec('DOODLE_DNA', im, 'doodle_dna_mono.png')
    im = Image.new('RGBA', (320 * SS, 320 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for ang in (0, 60, 120):
        t = Image.new('RGBA', (340 * SS, 340 * SS), (0, 0, 0, 0))
        ImageDraw.Draw(t).ellipse([20 * SS, 120 * SS, 320 * SS, 220 * SS], outline=G, width=int(8 * SS))
        t = t.rotate(ang, resample=Image.BICUBIC, center=(170 * SS, 170 * SS))
        im.alpha_composite(t, (-10 * SS, -10 * SS))
    d.ellipse([146 * SS, 146 * SS, 174 * SS, 174 * SS], fill=G)
    im = trim(im)
    save(im, 'doodle_atom_mono.png')
    rec('DOODLE_ATOM', im, 'doodle_atom_mono.png')
    im = Image.new('RGBA', (300 * SS, 380 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(130 * SS, 30 * SS), (130 * SS, 120 * SS), (50 * SS, 330 * SS), (250 * SS, 330 * SS), (170 * SS, 120 * SS), (170 * SS, 30 * SS)],
           fill=G, width=int(9 * SS), joint='curve')
    d.line([(100 * SS, 34 * SS), (200 * SS, 34 * SS)], fill=G, width=int(9 * SS))
    d.polygon([(70 * SS, 270 * SS), (230 * SS, 270 * SS), (250 * SS, 330 * SS), (50 * SS, 330 * SS)], fill=solid('#B9B9C4'))
    im = trim(im)
    save(im, 'doodle_flask_mono.png')
    rec('DOODLE_FLASK', im, 'doodle_flask_mono.png')
    log('  DOODLES dna / atom / flask (monochrome)')

    # vertical outlined lyrics: thick colour ring + ink halo + white interior, one glyph per row.
    # v2.1 polish 4: ~1.50x bolder stacks (glyph_h 78 -> 117) so every column boldly spans
    # 780..1040 px of the side margins; the two long lines are capped to the frame height.
    VL_BASE, VL_K, VL_MAX_H = 78.0, 1.50, 1040.0

    def vcol(v, k):
        glyph = VL_BASE * k
        tiles = []
        for ch in v['text']:
            t, _gw, _gh, _ = fit_sticker(ch, glyph * SS, 190 * SS * k, v['color'], 16 * SS * k,
                                         INK, 6 * SS * k, fill='#FFFFFF')
            tiles.append(t)
        tw = max(t.width for t in tiles)
        gap = int(round(12 * SS * k))
        th = sum(t.height for t in tiles) + gap * (len(tiles) - 1)
        col = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
        y = 0
        for t in tiles:
            col.alpha_composite(t, ((tw - t.width) // 2, y))
            y += t.height + gap
        return col

    for v in g['vertical_lyrics']:
        k = VL_K
        col = vcol(v, k)
        h_disp = col.height / SS
        if h_disp > VL_MAX_H:                      # long lines can only grow to the frame
            k = max(1.0, k * VL_MAX_H / h_disp)
            col = vcol(v, k)
        name = v['key'].lower() + '.png'
        save(col, name)
        rec(v['key'], col, name, text=v['text'], color=v['color'], side=v['side'], f0=v['f0'],
            f1=v['f1'], vocal='male' if v['color'] == ORANGE else 'female', glyph_h=VL_BASE * k)
        log('  VLYRIC %-6s %s %-10r %6.0fx%-6.0f display  x%.2f  glyph_h %.0f  %s  lf%d..%d'
            % (v['key'], v['side'], v['text'], col.width / SS, col.height / SS, k, VL_BASE * k,
               v['color'], v['f0'], v['f1']))

    # slam letters + Steppin'!!  (ink outline -> white rim -> fill)
    for s in g['slam']:
        tile, _gh = fit_sticker3(s['text'], s['glyph_h'] * SS, 1740 * SS, '#FFFFFF', 24 * SS,
                                 INK, 11 * SS, s['color'])
        name = s['key'].lower() + '.png'
        save(tile, name)
        rec(s['key'], tile, name, text=s['text'], color=s['color'], pos=s['pos'], f0=s['f0'],
            glyph_h=s['glyph_h'])
        log('  SLAM %-9s %-6r %.0fx%.0f display  glyph_h %d  %s  lf%d'
            % (s['key'], s['text'], tile.width / SS, tile.height / SS, s['glyph_h'], s['color'],
               s['f0']))
    sp = g['steppin']
    tile, _gh = fit_sticker3(sp['text'], sp.get('glyph_h', 180) * SS, 1740 * SS, '#FFFFFF', 22 * SS,
                             INK, 13 * SS, (BLUE, ORANGE))
    save(tile, 'steppin.png')
    rec('STEPPIN', tile, 'steppin.png', text=sp['text'], pos=sp['pos'], rot=sp['rot'],
        f0=sp['f0'], f1=sp['f1'], glyph_h=sp.get('glyph_h', 180))
    log('  STEPPIN steppin.png %.0fx%.0f display (half blue | half orange, white rim, ink outline)'
        % (tile.width / SS, tile.height / SS))

    # duet hollow lyrics (S36 sub-beat 5)
    for hh in g['duet_hollow']:
        art, gw, gh = fit_hollow(hh['text'], hh['glyph_h'] * SS, 1760 * SS, 24 * SS, 12 * SS,
                                 hh['left'], hh['right'])
        name = hh['key'].lower() + '.png'
        save(art, name)
        rec(hh['key'], art, name, text=hh['text'], left=hh['left'], right=hh['right'],
            pos=hh['pos'], hollow=True, glyph_h=hh['glyph_h'])
        log('  HOLLOW %-10s %-12r %.0fx%.0f display  glyph_h %d  %s|%s'
            % (hh['key'], hh['text'], art.width / SS, art.height / SS, hh['glyph_h'],
               hh['left'], hh['right']))


def build_smoke():
    def cloud(key, name, col, w, h, lobes, hi=True, k=1.0):
        w = int(round(w * k))
        h = int(round(h * k))
        lobes = [(x * k, y * k, rx * k, ry * k) for (x, y, rx, ry) in lobes]
        im = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
        m = Image.new('L', im.size, 0)
        md = ImageDraw.Draw(m)
        for (cx, cy, rx, ry) in lobes:
            md.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=255)
        arr = np.asarray(m, dtype=np.float32) / 255.0
        dist_out = distance_transform_edt(arr <= 0.5).astype(np.float32)
        dist_in = distance_transform_edt(arr >= 0.5).astype(np.float32)
        rgb = np.zeros((im.height, im.width, 3), dtype=np.float32)
        rgb[:] = np.array(C.rgb(col)[:3], dtype=np.float32)
        ink = (arr >= 0.5) & (dist_in <= 7 * SS)
        rgb[ink] = np.array(C.rgb(INK)[:3], dtype=np.float32)
        # lighter top lobes (cel shade)
        if hi:
            yy = np.mgrid[0:im.height, 0:im.width][0].astype(np.float32) / im.height
            lit = (arr >= 0.5) & (yy < 0.45) & (dist_in > 14 * SS)
            rgb[lit] = rgb[lit] * 0.55 + 255 * 0.45
        alpha = np.clip(arr * 1.5, 0, 1)
        out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha * 255, 0, 255)]).astype(np.uint8)
        o = Image.fromarray(out, 'RGBA')
        # a few white curl highlights
        d = ImageDraw.Draw(o)
        for (x0, y0, x1, y1) in ((0.18, 0.30, 0.34, 0.52), (0.56, 0.22, 0.72, 0.44)):
            d.arc([min(x0, x1) * o.width, min(y0, y1) * o.height, max(x0, x1) * o.width, max(y0, y1) * o.height],
                  150, 300, fill=(255, 255, 255, 220), width=int(6 * SS))
        o = trim(o)
        save(o, name)
        rec(key, o, name, color=col)
        log('  SMOKE %-16s %.0fx%.0f display  %s' % (key, o.width / SS, o.height / SS, col))

    # v2.4 Fix 4: the two black comic smoke clouds are DELETED.  They used to sit at [300,880]
    # / [1620,880] behind the Steppin'!! slam; the operator wants S36 clean and uncluttered, so
    # the plates are never forged at all (make_compare_step4.py asserts they are absent).
    burst_o = [(350, 300, 190, 150), (150, 250, 120, 110), (540, 240, 130, 115), (300, 120, 110, 100), (480, 420, 100, 90), (120, 420, 90, 80)]
    burst_b = [(350, 300, 190, 150), (150, 250, 120, 110), (540, 240, 130, 115), (300, 120, 110, 100), (480, 420, 100, 90), (120, 420, 90, 80)]
    cloud('SMOKE_ORANGE', 'smoke_orange.png', ORANGE, 700, 560, burst_o)
    cloud('SMOKE_BLUE', 'smoke_blue.png', BLUE, 700, 560, burst_b)
    # spiral-worry doodle
    im = Image.new('RGBA', (200 * SS, 200 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for i in range(300):
        t = i / 299.0
        ang = t * 3.2 * 2 * math.pi
        r = 8 * SS + t * 80 * SS
        pts.append((100 * SS + r * math.cos(ang), 100 * SS + r * math.sin(ang)))
    d.line(pts, fill=solid(INK), width=int(7 * SS), joint='curve')
    im = trim(im)
    save(im, 'spiral_worry.png')
    rec('SPIRAL_WORRY', im, 'spiral_worry.png')
    log('  SPIRAL spiral_worry.png')


def build_dark_lyrics():
    # v2.1 polish 4: the 8 climax plates are 1.6x bolder (glyph_h 125..155, max_w 1720) so the
    # emotional punch matches ORIG g=3270..3570, still strictly inside y = 30..1050 in the comp.
    for ly in SPEC['cry_lyrics'] + SPEC['spotlight_lyrics']:
        art, _gw, _gh, _ = fit_sticker(ly['text'], ly['glyph_h'] * SS, 1720 * SS, (ly['left'], ly['right']),
                                       20 * SS, INK, 12 * SS, fill='#FFFFFF')
        name = ly['key'].lower() + '.png'
        save(art, name)
        vocal = 'duet' if ly['left'] != ly['right'] else ('male' if ly['left'] == ORANGE else 'female')
        rec(ly['key'], art, name, text=ly['text'], left=ly['left'], right=ly['right'], pos=ly['pos'],
            f0=ly['f0'], f1=ly['f1'], vocal=vocal, glyph_h=ly['glyph_h'])
        log('  LYRIC %-10s %-14r %.0fx%.0f display  glyph_h %d  ring %s|%s (%s)  lf%d..%d'
            % (ly['key'], ly['text'], art.width / SS, art.height / SS, ly['glyph_h'],
               ly['left'], ly['right'], vocal, ly['f0'], ly['f1']))


def build_beam():
    w, h = W * SS, H * SS
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    core = Image.new('L', (w, h), 0)
    cd = ImageDraw.Draw(core)
    cd.polygon([(120 * SS, 0), (430 * SS, 0), (1920 * SS, 780 * SS), (1920 * SS, 1080 * SS), (1500 * SS, 1080 * SS), (0, 190 * SS), (0, 0)], fill=255)
    core = core.filter(ImageFilter.GaussianBlur(9 * SS))
    cd = ImageDraw.Draw(core)
    cd.polygon([(170 * SS, 0), (380 * SS, 0), (1920 * SS, 820 * SS), (1920 * SS, 1080 * SS), (1560 * SS, 1080 * SS), (0, 240 * SS), (0, 150 * SS)], fill=255)
    soft = Image.new('L', (w, h), 0)
    ImageDraw.Draw(soft).polygon([(60 * SS, 0), (490 * SS, 0), (1920 * SS, 740 * SS), (1920 * SS, 1080 * SS), (1440 * SS, 1080 * SS), (0, 150 * SS), (0, 0)], fill=255)
    soft = soft.filter(ImageFilter.GaussianBlur(26 * SS))
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[:, :, 0], arr[:, :, 1] = 255, 240
    arr[:, :, 2] = 102
    a = np.clip(np.asarray(core, dtype=np.float32) * 0.95 + np.asarray(soft, dtype=np.float32) * 0.55, 0, 255)
    arr[:, :, 3] = a.astype(np.uint8)
    im = Image.fromarray(arr, 'RGBA').resize((W, H), Image.LANCZOS)
    save(im, 'beam_yellow.png')
    rec('BEAM_YELLOW', im, 'beam_yellow.png', scale=100.0)
    log('  BEAM beam_yellow.png %dx%d @100%% (%s diagonal spotlight)' % (im.width, im.height, PAL['yellow']))


# ================================================================== main
def main():
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(OUT)):
        if f.lower().endswith('.png'):
            os.remove(os.path.join(OUT, f))
    log('STEP 4 asset forge - %s  (2x plates, AE scale %g%%)' % (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), AE))

    texts = [l['text'] for l in SPEC['board']['lines']] + [l['text'] for l in SPEC['board']['problem']]
    for b in SPEC['bubbles']:
        texts += [c['text'] for c in b['columns']] if b.get('spiky') else b['lines']
    texts += [SPEC['corners']['q']['text']]
    texts += [b['text'] for b in SPEC['banners']] + [v['text'] for v in SPEC['graph']['vertical_lyrics']]
    texts += [s['text'] for s in SPEC['graph']['slam']] + [SPEC['graph']['steppin']['text']]
    texts += [h['text'] for h in SPEC['graph']['duet_hollow']] + [l['text'] for l in SPEC['cry_lyrics']]
    texts += [l['text'] for l in SPEC['spotlight_lyrics']] + ['?', 'E=mc\u00b2', '\u03c0', '\u221a', '1+1', 'AB', '0', '45']
    missing = C.audit_text(texts, 'step4 v2 typography')
    log('FONT COVERAGE: %d strings, missing glyphs = %d' % (len(texts), len(missing)))

    log('')
    log('[0] Codex keyframes -> cleaned alpha + registration')
    clean_keyframes()
    log('')
    log('[0b] v2.3 B2 whip-fling alignment (graph border, drag hook, 1:1 fall handoff)')
    align = b2_align_report()
    log('')
    log('[1] chalkboard + chalk text + v2.4 corner wedges / white q.')
    build_board()
    build_corners()
    log('')
    log('[2] bubbles (v2.4: the tall spiky comic shout bubble carries the two-colour duet line)')
    build_bubbles()
    build_wipes()
    log('')
    log('[3] liquid-level heart sequence')
    build_heart()
    log('')
    log('[4] banners, graph sheet, vertical lyrics, slams, Steppin, hollow duets')
    build_banners()
    build_graph()
    log('')
    log('[5] smoke (no black clouds) + spiral + dark lyrics + beam')
    build_smoke()
    build_dark_lyrics()
    build_beam()
    log('')
    log('[6] v2.4 geometry the builder consumes (S38 close-ups, inverted glass peek, peek bite)')
    s38 = s38_report()
    peek = s34_peek_report()
    flush = peek_flush_report(float(SPEC['graph'].get('peek_bite_px', 3.0)))
    align['peek_flush_dy'] = flush
    log('')

    # ---- file gates
    bad = []
    pngs = sorted(f for f in os.listdir(OUT) if f.lower().endswith('.png'))
    for f in pngs + [os.path.join('heart_seq', x) for x in sorted(os.listdir(HEART))]:
        p = os.path.join(OUT, f)
        im = Image.open(p)
        if im.mode != 'RGBA' or im.getbbox() is None:
            bad.append((f, im.mode))
            continue
        npink = pink_count(im)
        if npink:
            bad.append((f, 'pink %d px' % npink))
    for key, s in SPECIAL.items():
        if key == 'blink':
            continue
        im = Image.open(os.path.join(ROOT, s['file']))
        if im.mode != 'RGBA':
            bad.append((s['file'], im.mode))
            continue
        npink = pink_count(im)
        if npink:
            bad.append((s['file'], 'pink %d px' % npink))
    log('')
    log('FILE GATE: %d plates + %d heart frames + %d keyframes, %s'
        % (len(pngs), len(os.listdir(HEART)), len([k for k in SPECIAL if k != 'blink']),
           'OK (RGBA, zero pink)' if not bad else repr(bad)))
    if bad:
        raise SystemExit('asset gate failed: %r' % (bad,))

    man = dict(meta=dict(slice='step4_v2', version=META.get('version', '2.4'), ss=SS, ae_scale=AE,
                         fps=META['fps'], total_frames=META['total_frames'],
                         global_f0=META['global_f0'], width=W, height=H, bpm=META['bpm'],
                         generated=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                         palette=PAL, font_sc=C.FONT_SC, font_jp=C.FONT_JP, weight=C.WEIGHT),
               plates=PLATES, special=SPECIAL,
               b2_align=align,
               corners=dict(SPEC['corners'], keys=dict(
                   tl=PLATES[SPEC['corners']['tl']['key']], br=PLATES[SPEC['corners']['br']['key']],
                   q=PLATES[SPEC['corners']['q']['key']])),
               s34_peek=peek,
               s38=s38,
               graph_border=PLATES['GRAPH_SHEET']['border'],
               venetian=SPEC['venetian'],
               whip=SPEC['whip'],
               heart=dict(dir='v2/step4_assets/heart_seq', pattern='heart_%04d.png', count=SPEC['heart']['frames'],
                          f0=SPEC['heart']['f0'], f1=SPEC['heart']['f1'], fps=24,
                          w=(SPEC['heart']['w'] + 120) * SS, h=(SPEC['heart']['h'] + 120) * SS,
                          pos=SPEC['heart']['pos'], scale=AE))
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    log('MANIFEST -> v2/step4_assets_manifest.json (%d plates)' % len(PLATES))
    with open(LOG_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(REPORT) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
