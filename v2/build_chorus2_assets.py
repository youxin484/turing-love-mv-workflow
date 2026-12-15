#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - Chorus 2 asset forge (2x supersampled RGBA typography + props).

Clone of build_chorus1_assets.py (v2.2_zero_mirror).  The typography engine, the hollow
outline gate, the fitter and the manifest schema are byte-identical; only the palette is
normalised onto MV_RULES_LOCKED Rule #7 (Blue #2D6BFF x Orange #FF7A2F, ZERO PINK) and the
lyric strings come from chorus2_v2_spec.json.

Every plate is rendered at 2x the display size and placed in AE at scale 50 %, so the
final 1080p edges are a 50 % downscale of a 2x rasterised glyph - the Norainu
"crisp sticker" look, with zero AE text-layer font-substitution risk.

Reads (read-only):
    v2/chorus2_v2_spec.json          authoritative frame-locked spec
    assets/special/cameo_euler.png   comic cameos
    assets/special/cameo_fermat.png

Writes:
    v2/chorus2_assets/*.png                     (RGBA, straight alpha)
    v2/chorus2_assets_manifest.json             (sizes + AE scale for build_chorus2_v2.jsx)

Glyph stack inherited verbatim from tools/common.py (the proven v1 helper):
    SC  C:\\Windows\\Fonts\\NotoSansSC-VF.ttf  pinned to wght 900
    JP  C:\\Windows\\Fonts\\NotoSansJP-VF.ttf  pinned to wght 900
    per-codepoint cmap routing + hard tofu gate (C.audit_text).

Norainu sticker stack, painted in this order:
    1. white sticker rim      (rim_px *outside* the coloured stroke)
    2. bold coloured stroke
    3. vertical pastel gradient fill clipped to the glyph ink
Targets are expressed on the GLYPH ink box (the visible letter), while the fitter also
bounds the whole sticker so nothing overflows the 1680 px safe width.

BACK_TB lyric lines are the exception - they are HOLLOW / translucent-interior outline
typography (the exact ORIG MV look), built from the crisp solid glyph mask:
    glyph_mask                      solid glyph ink (0..255)
    ring   = dilate(18px @2x) MINUS glyph_mask   opaque coloured outline, interior KO
    halo   = dilate(26px @2x) MINUS dilate(18px) thin crisp white outer rim (alpha 215)
    fill   = glyph_mask * alpha 38/255           pastel gradient seen-through interior
so the characters behind stay readable through the letters and 100 % of every word stays
legible on top of them.

Run from the workspace root:
    python -X utf8 v2/build_chorus2_assets.py
"""
import json
import math
import os
import sys
from datetime import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(_HERE), 'tools'))
sys.path.insert(0, _HERE)
from split_duo_point import ensure_duo_split   # noqa: E402  (v2.10 U1 asset step)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402
from scipy.ndimage import distance_transform_edt  # noqa: E402

import common as C  # noqa: E402  (proven font stack + tofu gate + colour helpers)
import build_step4_assets as S4  # noqa: E402  (the Outro's own sticker engine -> identical callout style)

ROOT = C.ROOT
SPEC_PATH = os.path.join(ROOT, 'v2', 'chorus2_v2_spec.json')
OUT_DIR = os.path.join(ROOT, 'v2', 'chorus2_assets')
MANIFEST = os.path.join(ROOT, 'v2', 'chorus2_assets_manifest.json')

SS = 2                       # supersample factor
AE_SCALE = 100.0 / SS        # scale to use inside After Effects

with open(SPEC_PATH, encoding='utf-8') as f:
    SPEC = json.load(f)

META = SPEC['meta']
W, H = META['width'], META['height']

# --------------------------------------------------------------------------- design table
# (glyph ink height at 1x, outline/halo radii at 2x, max sticker width at 2x)
TB_GLYPH_H = 160.0           # spec: 142..164 px display height
TB_RING = 18                 # coloured outline ring, px @2x (= 9 px @1x)
TB_HALO = 26                 # outer white halo radius, px @2x (= 13 px @1x, 4 px rim)
TB_FILL_ALPHA = 38           # hollow interior: 38/255 = 15 % pastel see-through fill
TB_HALO_ALPHA = 215          # crisp white separation rim (not fully opaque)
TB_MAX_W = 1740.0 * SS       # every line stays inside 1740 px @1x

HOOK_GLYPH_H = 78.0          # ~100 px display sticker height incl. rim + stroke
HOOK_RIM, HOOK_SW = 6 * SS, 5.5 * SS

BPM_MID_GLYPH_H = 118.0
BPM_V_GLYPH_H = 78.0
BPM_LETTER_GLYPH_H = 168.0

BADGE_GLYPH_H = 300.0

# chunk index -> extra word gap before that letter (English words must read top-to-bottom)
WORD_SPLIT = {
    'L01_HOOK_TL1': [6],          # Turing / Love
    'L09_HOOK_TL2': [6],
    'L03_HOOK_WIL': [4, 6],       # What / is / Love
    'L11_HOOK_FL': [7],           # Falling / Love
}

PALETTES = {
    # Rule #7: Blue #2D6BFF x Orange #FF7A2F only - zero pink (chorus1's pink/mint,
    # blue/pink and lavender/pink ramps become the four locked blue/orange pairs)
    'orange_blue':   [('#FF7A2F', '#FFC49B'), ('#2D6BFF', '#A8C8FF'),
                      ('#FF9442', '#FFD7B8'), ('#47B5FF', '#BFE4FF')],
    'blue_orange':   [('#2D6BFF', '#A8C8FF'), ('#FF7A2F', '#FFC49B'),
                      ('#47B5FF', '#BFE4FF'), ('#FF9442', '#FFD7B8')],
    'blue_orange2':  [('#47B5FF', '#C2E2FF'), ('#FF9442', '#FFD3B0'),
                      ('#2D6BFF', '#A8C8FF'), ('#FFC48A', '#FFE6CD')],
}
STROKE_FOR = {'orange_blue': '#FF7A2F', 'blue_orange': '#2D6BFF', 'blue_orange2': '#2D6BFF'}

REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


# --------------------------------------------------------------------------- colour


def solid(hexstr, a=255):
    r, g, b, _ = C.rgb(hexstr)
    return (r, g, b, a)


def mix(h1, h2, t):
    a, b = C.rgb(h1), C.rgb(h2)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def vgrad(size, c_top, c_bot, y0, y1):
    """Vertical RGB gradient over `size`, mapping c_top->c_bot across y0..y1."""
    w, h = size
    strip = Image.new('RGB', (1, max(2, h)))
    px = strip.load()
    span = max(1.0, float(y1 - y0))
    for y in range(h):
        t = (y - y0) / span
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        px[0, y] = mix(c_top, c_bot, t)
    return strip.resize((w, h), Image.BILINEAR).convert('RGBA')


# --------------------------------------------------------------------------- text runs


def run(draw, text, x0, ymid, size, fill, stroke_w=0, stroke_fill=None):
    """Per-glyph run (identical advances to C._draw_run) so mixed SC/JP/ASCII stays aligned."""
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


def render_text(text, size, stroke_hex, fill_top, fill_bot, rim, stroke_px, fill_hex=None):
    """Triple-layer sticker text at `size` px (already 2x).

    Returns (tile, glyph_w, glyph_h).  The tile is cropped to the full sticker ink and
    padded symmetrically, therefore the tile centre IS the sticker centre -> in AE the
    layer position lands exactly on the wanted optical centre.
    """
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    pad = int(rim + stroke_px + size * 0.30 + 10)
    tw = int(adv + size * 0.55) + 2 * pad
    th = int(size * 1.55) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24

    # ---- 1) glyph-only mask (gradient fill + true glyph metrics)
    mask = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(mask), text, x0, ymid, size, 255)
    gbox = mask.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)

    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)

    # ---- 2) white sticker rim (widest pass -> rim_px stays visible outside the stroke)
    run(d, text, x0, ymid, size, (255, 255, 255, 0),
        stroke_w=rim + stroke_px, stroke_fill=solid('#FFFFFF'))

    # ---- 3) bold coloured stroke
    run(d, text, x0, ymid, size, (0, 0, 0, 0),
        stroke_w=stroke_px, stroke_fill=solid(stroke_hex))

    # ---- 4) fill: vertical pastel gradient (or flat), clipped to glyph ink
    if fill_hex is not None:
        fill_img = Image.new('RGBA', (tw, th), solid(fill_hex))
    else:
        fill_img = vgrad((tw, th), fill_top, fill_bot, gbox[1], gbox[3])
    fill_img.putalpha(mask)
    tile.alpha_composite(fill_img)

    bb = tile.getbbox()
    if bb is None:
        raise SystemExit('EMPTY TILE for %r' % text)
    out = Image.new('RGBA', (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    out.alpha_composite(tile.crop(bb), (4, 4))
    return out, bb[2] - bb[0], bb[3] - bb[1]


def fit_text(text, glyph_h, max_sticker_w, stroke_hex, fill_top, fill_bot, rim, stroke_px,
             size0=None, fill_hex=None):
    """Fit so the GLYPH ink height == glyph_h (2x px) and the sticker stays <= max width."""
    size = size0 if size0 else float(glyph_h) * 1.32
    art = sw = sh = 0
    for _ in range(6):
        art, sw, sh = render_text(text, size, stroke_hex, fill_top, fill_bot, rim,
                                  stroke_px, fill_hex=fill_hex)
        # glyph ink = sticker ink minus the ring painted around it
        ring = 2 * (rim + stroke_px)
        gw, gh = max(1.0, sw - ring), max(1.0, sh - ring)
        k = min(glyph_h / gh, (max_sticker_w / float(sw)) if sw > max_sticker_w else 9.0)
        if abs(k - 1.0) < 0.012:
            break
        size = max(12.0, size * k)
    return art, sw, sh, size


# --------------------------------------------------------------------- hollow (BACK_TB)
def render_hollow(text, size, stroke_hex, fill_top, fill_bot):
    """Norainu hollow lyric line at `size` px (already 2x).

    glyph_mask            crisp solid glyph ink (0..255)
    ring   = dilate(RING) MINUS glyph_mask -> 100 % opaque coloured outline, interior KO
    halo   = dilate(HALO) MINUS dilate(RING) -> thin crisp white rim at alpha 215
    fill   = glyph_mask at alpha 38/255      -> pastel gradient you can see characters through

    Returns (tile, glyph_w, glyph_h) on the GLYPH ink box at 2x.
    """
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    pad = int(TB_HALO + size * 0.32 + 12)
    tw = int(adv + size * 0.60) + 2 * pad
    th = int(size * 1.60) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24

    # ---- 1) the crisp solid glyph mask everything else is derived from
    mask = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(mask), text, x0, ymid, size, 255)
    gbox = mask.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)

    cov = np.asarray(mask, dtype=np.float32) / 255.0        # glyph coverage 0..1
    # distance (px @2x) from every non-ink pixel to the nearest ink pixel
    dist = distance_transform_edt(cov <= 0.5).astype(np.float32)

    ring_cov = np.clip(TB_RING + 0.5 - dist, 0.0, 1.0) * (1.0 - cov)
    halo_cov = (np.clip(TB_HALO + 0.5 - dist, 0.0, 1.0) -
                np.clip(TB_RING + 0.5 - dist, 0.0, 1.0)) * (1.0 - cov)

    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))

    # ---- 2) thin white outer halo rim (sits outside the coloured ring only)
    halo = np.zeros((th, tw, 4), dtype=np.uint8)
    halo[:, :, :3] = 255
    halo[:, :, 3] = np.round(halo_cov * TB_HALO_ALPHA).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(halo, 'RGBA'))

    # ---- 3) 100 % opaque crisp coloured outline ring (interior knocked out)
    r, g, b, _ = C.rgb(stroke_hex)
    stroke = np.zeros((th, tw, 4), dtype=np.uint8)
    stroke[:, :, 0], stroke[:, :, 1], stroke[:, :, 2] = r, g, b
    stroke[:, :, 3] = np.round(ring_cov * 255.0).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(stroke, 'RGBA'))

    # ---- 4) translucent hollow interior: pastel gradient at ~15 %
    fill = np.array(vgrad((tw, th), fill_top, fill_bot, gbox[1], gbox[3]).convert('RGB'))
    fill_rgba = np.dstack([fill, np.round(cov * TB_FILL_ALPHA).astype(np.uint8)])
    tile.alpha_composite(Image.fromarray(fill_rgba, 'RGBA'))

    bb = tile.getbbox()
    if bb is None:
        raise SystemExit('EMPTY TILE for %r' % text)
    out = Image.new('RGBA', (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    out.alpha_composite(tile.crop(bb), (4, 4))
    return out, gbox[2] - gbox[0], gbox[3] - gbox[1]


def fit_hollow(text, glyph_h, max_sticker_w, stroke_hex, fill_top, fill_bot):
    """Fit so the GLYPH ink height == glyph_h (2x px) and the sticker stays <= max width."""
    size = float(glyph_h) * 1.32
    art = gw = gh = 0
    for _ in range(8):
        art, gw, gh = render_hollow(text, size, stroke_hex, fill_top, fill_bot)
        k = glyph_h / max(1.0, float(gh))
        if art.width > max_sticker_w:
            k = min(k, max_sticker_w / float(art.width))
        if abs(k - 1.0) < 0.008:
            break
        size = max(12.0, size * k)
    return art, gw, gh, size


# --------------------------------------------------------------------------- io


def save(im, name):
    path = os.path.join(OUT_DIR, name)
    im.save(path, optimize=True)
    if im.mode != 'RGBA':
        raise SystemExit('not RGBA: ' + name)
    return path


def rec_for(name, art, scale=AE_SCALE, **extra):
    d = dict(file='v2/chorus2_assets/' + name, w=art.width, h=art.height,
             display_w=round(art.width / SS, 1), display_h=round(art.height / SS, 1),
             scale=scale)
    d.update(extra)
    return d


# --------------------------------------------------------------------------- builders


def build_back_lyrics():
    out = {}
    for e in SPEC['lyrics']:
        if e['kind'] != 'BACK_TB':
            continue
        rec = {}
        for key in ('top', 'bot'):
            art, gw, gh, size = fit_hollow(e[key], TB_GLYPH_H * SS, TB_MAX_W,
                                           e['stroke'], e['fill_top'], e['fill_bot'])
            name = 'tb_%s_%s.png' % (e['id'], key)
            save(art, name)
            rec[key] = rec_for(name, art, text=e[key], ss_size=round(size, 1),
                               glyph_h=round(gh / SS, 1), glyph_w=round(gw / SS, 1),
                               hollow=dict(ring_px=TB_RING, halo_px=TB_HALO,
                                           fill_alpha=TB_FILL_ALPHA,
                                           halo_alpha=TB_HALO_ALPHA, stroke=e['stroke']))
            log('  TB   %-13s %-3s %-9s glyph %5.1fx%5.1f  sticker %5.1fx%5.1f  hollow '
                'ring %d/%d halo %d/%d  font2x %.1f'
                % (e['id'], key, e[key], gw / SS, gh / SS, art.width / SS, art.height / SS,
                   TB_FILL_ALPHA, 255, TB_HALO_ALPHA, 255, size))
        out[e['id']] = rec
    return out


def check_hollow(name, stroke_hex):
    """Hard self-check on ONE rendered BACK_TB PNG: hollow interior / opaque ring / empty bg."""
    path = os.path.join(OUT_DIR, name)
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im.getchannel('A'), dtype=np.uint8)
    rgb = np.asarray(im.convert('RGB'), dtype=np.uint8)
    h, w = a.shape

    # -- background: the four corners of the tile must be fully transparent
    corners = [int(a[0, 0]), int(a[0, w - 1]), int(a[h - 1, 0]), int(a[h - 1, w - 1])]

    # -- walk the middle row: empty bg -> opaque ring -> translucent interior
    row = a[h // 2]
    i_ring = next((i for i in range(w) if row[i] == 255), None)
    if i_ring is None:
        raise SystemExit('SELF-CHECK FAIL %s: no fully opaque outline pixel in centre row' % name)
    i_fill = next((i for i in range(i_ring + 1, w) if 25 <= row[i] <= 55), None)
    if i_fill is None:
        raise SystemExit('SELF-CHECK FAIL %s: no translucent interior pixel after the ring' % name)

    ring_w = 0
    while i_ring + ring_w < w and row[i_ring + ring_w] == 255:
        ring_w += 1
    ring_rgb = tuple(int(v) for v in rgb[h // 2, i_ring])
    stroke_rgb = tuple(C.rgb(stroke_hex)[:3])
    ring_delta = max(abs(ring_rgb[k] - stroke_rgb[k]) for k in range(3))

    # -- global numbers: interior must stay hollow everywhere, ring must stay 255
    hollow = a[(a > 0) & (a < 100)]
    interior_median = float(np.median(hollow)) if hollow.size else 0.0
    ring_px = int((a == 255).sum())
    bad = []
    if corners != [0, 0, 0, 0]:
        bad.append('corner alpha %r != 0' % (corners,))
    if not (25 <= row[i_fill] <= 55):
        bad.append('interior alpha %d outside [25..55]' % row[i_fill])
    if not (TB_RING - 2 <= ring_w <= TB_RING + 6):
        bad.append('ring width %d px @2x outside [%d..%d]' % (ring_w, TB_RING - 2, TB_RING + 6))
    if ring_delta > 3:
        bad.append('ring rgb %r != stroke %r' % (ring_rgb, stroke_rgb))
    if not (25.0 <= interior_median <= 55.0):
        bad.append('interior median alpha %.1f outside [25..55]' % interior_median)
    if ring_px < 2000:
        bad.append('only %d opaque outline pixels' % ring_px)
    if bad:
        raise SystemExit('SELF-CHECK FAIL %s: %s' % (name, '; '.join(bad)))

    halo_vals = a[(a > 120) & (a < 250)]
    halo_peak = int(halo_vals.max()) if halo_vals.size else 0
    log('  CHECK %-18s bg corners=%s interior alpha @%dpx=%d (median %.0f)  ring=%dpx @2x, '
        'alpha 255, rgb%r  halo peak=%d  hollow px=%d'
        % (name, corners, i_fill - i_ring - ring_w // 2, row[i_fill], interior_median,
           ring_w, ring_rgb, halo_peak, int(hollow.size)))
    return dict(file=name, interior_alpha=int(row[i_fill]), ring_px_at_2x=ring_w,
                ring_rgb=list(ring_rgb), interior_median=interior_median,
                halo_peak_alpha=halo_peak, opaque_px=ring_px, corner_alpha=corners)


def build_hooks():
    out = {}
    for e in SPEC['lyrics']:
        if e['kind'] != 'HOOK_VERT_SCATTER':
            continue
        chunks = e['chunks']
        splits = WORD_SPLIT.get(e['id'], [])
        pal = PALETTES[e['palette']]
        stroke = STROKE_FOR[e['palette']]
        letters = []
        for i, ch in enumerate(chunks):
            c_top, c_bot = pal[i % len(pal)]
            art, sw, sh, size = fit_text(ch, HOOK_GLYPH_H * SS, 420 * SS, stroke,
                                         c_top, c_bot, HOOK_RIM, HOOK_SW)
            name = 'hook_%s_%02d_u%04x.png' % (e['id'], i, ord(ch))
            save(art, name)
            letters.append(rec_for(name, art, char=ch, idx=i,
                                   gap_before=bool(i in splits and i > 0)))
        out[e['id']] = dict(letters=letters, palette=e['palette'], stroke=stroke,
                            lf0=e['lf0'], lf1=e['lf1'], snap_lf=e['snap_lf'])
        log('  HOOK %-13s %2d letters  sticker %.0fx%.0f  (%s)'
            % (e['id'], len(letters), letters[0]['display_w'], letters[0]['display_h'],
               ' '.join(l['char'] for l in letters)))
    return out


def build_bpm():
    rec = {}
    RIM, SW = 12 * SS, 14 * SS

    art, sw, sh, size = fit_text('只属于我们的', BPM_MID_GLYPH_H * SS, 1100 * SS,
                                 '#2D6BFF', '#FF9F43', '#FFD8B6', RIM, SW)
    save(art, 'bpm_mid_h.png')
    rec['mid_h'] = rec_for('bpm_mid_h.png', art)
    log('  BPM  mid_h  sticker %.0fx%.0f' % (art.width / SS, art.height / SS))

    # vertical phrase: one glyph per row, centred column (tighter ring so the column
    # stays level with the B / P / M blocks)
    gap = 10 * SS
    VRIM, VSW = 5 * SS, 6 * SS
    tiles = []
    for ch in '只属于我们的':
        a, _sw, _sh, _s = fit_text(ch, BPM_V_GLYPH_H * SS, 420 * SS, '#2D6BFF',
                                   '#FF9F43', '#FFD8B6', VRIM, VSW)
        tiles.append(a.crop(a.getbbox()))
    tw = max(t.width for t in tiles)
    th = sum(t.height for t in tiles) + gap * (len(tiles) - 1)
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    y = 0
    for t in tiles:
        canvas.alpha_composite(t, ((tw - t.width) // 2, y))
        y += t.height + gap
    save(canvas, 'bpm_mid_v.png')
    rec['mid_v'] = rec_for('bpm_mid_v.png', canvas)
    log('  BPM  mid_v  sticker %.0fx%.0f' % (canvas.width / SS, canvas.height / SS))

    spec_letters = next(e for e in SPEC['lyrics'] if e['kind'] == 'CENTER_BPM_SPLIT')['bpm_letters']
    styles = {'B': ('#2D6BFF', '#47B5FF', '#BFE4FF'),
              'P': ('#FF7A2F', '#FFC93C', '#FFE9A6'),
              'M': ('#2D6BFF', '#47B5FF', '#DFEEFF')}
    letters = []
    for ch in spec_letters:
        stroke, f_top, f_bot = styles[ch]
        art, sw, sh, size = fit_text(ch, BPM_LETTER_GLYPH_H * SS, 420 * SS, stroke,
                                     f_top, f_bot, RIM, SW)
        name = 'bpm_%s.png' % ch
        save(art, name)
        letters.append(rec_for(name, art, char=ch))
        log('  BPM  %r     sticker %.0fx%.0f' % (ch, art.width / SS, art.height / SS))
    rec['letters'] = letters
    return rec


def build_heart(key, c_top, c_bot, stroke):
    """Sticker heart: white rim -> coloured stroke -> pastel gradient fill."""
    dia = 118 * SS
    rim, sw = 8 * SS, 9 * SS
    pad = int(rim + sw + dia * 0.10 + 8)
    side = int(dia * 1.35 + 2 * pad)
    tile = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)

    def pts(scale):
        return C.heart_points(side / 2.0, side / 2.0 + dia * 0.05, dia * scale)

    d.polygon(pts(1.0 + (rim + sw) * 2.0 / dia), fill=solid('#FFFFFF'))
    d.polygon(pts(1.0 + sw * 2.0 / dia), fill=solid(stroke))
    fillmask = Image.new('L', (side, side), 0)
    ImageDraw.Draw(fillmask).polygon(pts(1.0), fill=255)
    grad = vgrad((side, side), c_top, c_bot, pad, side - pad)
    grad.putalpha(fillmask)
    tile.alpha_composite(grad)
    tile = tile.crop(tile.getbbox())
    name = 'heart_%s.png' % key
    save(tile, name)
    log('  HEART %-5s %.0fx%.0f display' % (key, tile.width / SS, tile.height / SS))
    return rec_for(name, tile)


def de_pink_hue(im, target='#FF7A2F'):
    """Rotate every pink / magenta pixel onto the Warm Orange HUE, keeping S and V.

    A blend toward #FF7A2F would keep a residue inside the magenta window and would also
    flatten the sprite's shading; replacing ONLY the hue leaves the value structure (and
    therefore the cel shading and the blush gradient) completely intact, and lands the
    pixel at hue 21.6 deg where it can never be counted as pink again.
    """
    a = np.asarray(im.convert('RGBA'))
    rgb = a[:, :, :3].astype(np.float32)
    al = a[:, :, 3]
    m = pink_mask(rgb.astype(np.uint8), al)
    n = int(m.sum())
    if not n:
        return im, 0
    f = rgb / 255.0
    mx = f.max(axis=2)
    mn = f.min(axis=2)
    d = mx - mn
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    th = C.rgb(target)
    tr, tg, tb = (th[0] / 255.0, th[1] / 255.0, th[2] / 255.0)
    tmx, tmn = max(tr, tg, tb), min(tr, tg, tb)
    td = tmx - tmn
    if tmx == tr:
        thue = (60.0 * ((tg - tb) / td)) % 360.0
    elif tmx == tg:
        thue = 60.0 * ((tb - tr) / td) + 120.0
    else:
        thue = 60.0 * ((tr - tg) / td) + 240.0
    hh = thue / 60.0
    i = int(hh) % 6
    ff = hh - int(hh)
    V, S = mx, s
    P0 = V * (1.0 - S)
    Q0 = V * (1.0 - S * ff)
    T0 = V * (1.0 - S * (1.0 - ff))
    chans = {0: (V, T0, P0), 1: (Q0, V, P0), 2: (P0, V, T0),
             3: (P0, Q0, V), 4: (T0, P0, V), 5: (V, P0, Q0)}[i]
    out = rgb.copy()
    for c in range(3):
        out[:, :, c] = np.where(m, chans[c] * 255.0, rgb[:, :, c])
    o = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    o.putalpha(im.getchannel('A'))
    return o, n


def pink_mask(rgb, al):
    """EXACTLY the window `pink_count` below scores (Rule #7 magenta), so the de-pink pass
    and the gate can never disagree about what a pink pixel is."""
    rgb = np.asarray(rgb).astype(np.int16)
    al = np.asarray(al)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    return ((al > 20) & (r > 130) & (b > 110) & (g < 150) & ((r - g) > 30)
            & ((b - g) > 25) & (np.abs(r - b) < 100))


SHOUT_GLYPH_H = 66.0        # display glyph ink height (brief: 64..70 px)
SHOUT_MAX_W = 720.0         # display max sticker width
SHOUT_STROKE = 7 * SS       # bold theme-coloured stroke, EXACTLY the Outro callout
SHOUT_HALO = 6 * SS         # crisp white outer rim, EXACTLY the Outro callout


def trim_pad(im, pad):
    bb = im.getbbox()
    if bb is None:
        raise SystemExit('empty shout plate')
    out = Image.new('RGBA', (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad),
                    (0, 0, 0, 0))
    out.alpha_composite(im.crop(bb), (pad, pad))
    return out


def build_shout(key, name, sh, glyph_h=SHOUT_GLYPH_H, max_w=SHOUT_MAX_W):
    """`\\ Question! /` and `\\ Answer! /` - the EXACT English sibling of the Outro's
    `\\ 证明吧！ /` corner callout (build_outro_assets.build_proof, lines 163-166).

    white interior fill  -> fill='#FFFFFF'
    bold theme stroke    -> #2D6BFF (Question) / #FF7A2F (Answer), 7*SS
    crisp white rim      -> #FFFFFF, 6*SS
    ZERO dark #241E33 ink, ZERO muddy shadow, ZERO slant, ZERO glow.

    The glyph geometry (66 px ink height, 720 px max width) is exactly the Outro callout's
    64-70 px band, so the two slices read as one hand-lettered sticker set.
    """
    txt = sh['text']
    art, gw, gh, size = S4.fit_sticker(txt, glyph_h * SS, max_w * SS, sh['accent'],
                                       SHOUT_STROKE, '#FFFFFF', SHOUT_HALO, fill='#FFFFFF')
    art = trim_pad(art, 4)
    save(art, name)
    d = rec_for(name, art, shout=True, text=txt, accent=sh['accent'],
                dx=sh['dx'], dy=sh['dy'], rot=sh['rot'],
                glyph_h=round(gh / SS, 1), glyph_w=round(gw / SS, 1), max_w=max_w,
                style=('Outro \\ 证明吧！ / callout: #FFFFFF fill + %s stroke %d px + '
                       '#FFFFFF rim %d px' % (sh['accent'], SHOUT_STROKE // SS,
                                              SHOUT_HALO // SS)))
    log('  SHOUT %-10s %-16r glyph %4.1f  sticker %5.1fx%5.1f display  #FFFFFF fill + %s '
        'stroke 7 + #FFFFFF rim 6  (zero #241E33 / zero glow / zero slant)'
        % (key, txt, gh / SS, art.width / SS, art.height / SS, sh['accent']))
    return d


def build_props():
    rec = {}
    for e in SPEC['props']:
        if e['kind'] != 'CAMEO_IMG':
            continue
        src = os.path.join(ROOT, e['file'].replace('/', os.sep))
        if not os.path.exists(src):
            raise SystemExit('missing cameo ' + src)
        im = Image.open(src).convert('RGBA')
        a = im.getchannel('A').point(
            lambda v: 0 if v < 12 else int(round((v - 12) * 255.0 / 243.0)))
        im.putalpha(a)
        im = im.crop(im.getbbox())
        stem = os.path.splitext(os.path.basename(e['file']))[0]
        exempt = stem.startswith('cheer_gemini')
        before = pink_count(im)
        fixed = 0
        if not exempt:
            for _ in range(3):
                im, n_fixed = de_pink_hue(im)
                fixed += n_fixed
                if not pink_count(im):
                    break
        after = pink_count(im)
        if after and not exempt:
            raise SystemExit('cameo %s still has %d pink px' % (e['id'], after))
        name = 'cameo_%s.png' % stem.replace('cameo_', '')
        save(im, name)
        extra = dict(scale=e['scale'], side=e['side'], yb=e['yb'],
                     x=e['x'], lf0=e['lf0'], lf1=e['lf1'],
                     pink_before=before, pink_after=after)
        if exempt:
            extra['pink_exempt'] = ('canonical Gemini chibi art (eyes / hair magenta) - '
                                    'same exemption as the Outro')
        rec[e['id']] = rec_for(name, im, **extra)
        log('  CAMEO %-10s %-24s cleaned %dx%d (display %.0fx%.0f at %g%%)  pink %d -> %d%s'
            % (e['id'], os.path.basename(e['file']), im.width, im.height,
               im.width * e['scale'] / 100.0, im.height * e['scale'] / 100.0, e['scale'],
               before, after,
               '  [EXEMPT canonical sprite]' if exempt
               else ('  (de-pinked %d px)' % fixed if fixed else '')))
        sh = e.get('shout')
        if sh:
            rec[e['id'] + '_SHOUT'] = build_shout(e['id'], 'shout_%s.png' % stem, sh)

    rec['HEART_BLUE'] = build_heart('blue', '#BFD2FF', '#2D6BFF', '#1E4FCC')
    rec['HEART_ORANGE'] = build_heart('orange', '#FFD2A8', '#FF7A2F', '#D94E00')
    return rec


def pink_count(im):
    """MV_RULES_LOCKED Rule #7 magenta window (identical to build_step4_assets.pink_count)."""
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    al = np.asarray(im.getchannel('A'))
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    m = (al > 20) & (r > 130) & (b > 110) & (g < 150) & (r - g > 30) & (b - g > 25) & (np.abs(r - b) < 100)
    return int(m.sum())


# --------------------------------------------------------------------------- main


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # v2.10 U1: split the duo plate into DUO_POINT_CL / DUO_POINT_DS (idempotent,
    # gated: byte-exact union, zero clipped fingertip px, same canvas + anchor)
    duo_stats = ensure_duo_split(log=log)
    for f in sorted(os.listdir(OUT_DIR)):
        if f.lower().endswith('.png'):
            os.remove(os.path.join(OUT_DIR, f))

    all_text = []
    for e in SPEC['lyrics']:
        if e['kind'] == 'BACK_TB':
            all_text += [e['top'], e['bot']]
        elif e['kind'] == 'HOOK_VERT_SCATTER':
            all_text += list(e['chunks'])
        elif e['kind'] == 'CENTER_BPM_SPLIT':
            all_text += [e['mid_text']] + list(e['bpm_letters'])
    all_text += [p['shout']['text'] for p in SPEC['props'] if p.get('shout')]
    missing = C.audit_text(all_text, 'chorus2 v2 typography')
    log('FONT COVERAGE: %d strings, missing glyphs = %d' % (len(all_text), len(missing)))
    log('')
    log('building 2x plates (placed at %g%% in AE) -> v2/chorus2_assets/' % AE_SCALE)

    manifest = {
        'meta': dict(slice='chorus2_v2', ss=SS, ae_scale=AE_SCALE, fps=META['fps'],
                     total_frames=META['total_frames'], width=W, height=H,
                     inset_rect=META['inset_rect'], bpm=META['bpm'],
                     generated=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                     font_sc=C.FONT_SC, font_jp=C.FONT_JP, weight=C.WEIGHT,
                     tb_style='norainu hollow-outline (translucent interior + opaque ring '
                              '+ white halo)'),
        'back_tb': build_back_lyrics(),
        'hooks': build_hooks(),
        'bpm': build_bpm(),
        'props': build_props(),
    }

    # ---- hollow-outline gate: prove it on two rendered BACK_TB plates before anything ships
    tb_first = next(e for e in SPEC['lyrics'] if e['kind'] == 'BACK_TB')
    tb_last = [e for e in SPEC['lyrics'] if e['kind'] == 'BACK_TB'][-1]
    log('')
    log('HOLLOW INTERIOR SELF-CHECK (alpha @2x, ring must be 255, interior ~38, bg 0):')
    manifest['meta']['hollow_check'] = [
        check_hollow('tb_%s_top.png' % tb_first['id'], tb_first['stroke']),
        check_hollow('tb_%s_bot.png' % tb_last['id'], tb_last['stroke']),
    ]

    pngs = sorted(f for f in os.listdir(OUT_DIR) if f.lower().endswith('.png'))
    manifest['meta']['png_count'] = len(pngs)
    manifest['meta']['png_bytes'] = sum(os.path.getsize(os.path.join(OUT_DIR, f)) for f in pngs)

    bad = []
    for f in pngs:
        p = os.path.join(OUT_DIR, f)
        im = Image.open(p)
        if im.mode != 'RGBA':
            bad.append((f, 'mode ' + im.mode))
            continue
        if im.getbbox() is None:
            bad.append((f, 'empty alpha'))
        if im.width < 8 or im.height < 8:
            bad.append((f, 'tiny %r' % (im.size,)))
        if im.getchannel('A').getextrema()[1] < 200:
            bad.append((f, 'max alpha %d' % im.getchannel('A').getextrema()[1]))
    log('')
    log('FILE GATE: %d PNG, %.1f MB, %s'
        % (len(pngs), manifest['meta']['png_bytes'] / 1e6,
           'OK (all RGBA, ink present, opaque cores)' if not bad else repr(bad)))
    if bad:
        raise SystemExit('asset gate failed: %r' % (bad,))

    # ---- ZERO-PINK GATE (Rule #7): every forged plate is measured with Step 4's exact
    # magenta window; nothing pink may ship in a Blue x Orange slice.
    exempt_files = set()
    for k, v in manifest['props'].items():
        if isinstance(v, dict) and v.get('pink_exempt'):
            exempt_files.add(os.path.basename(v['file']))
    pink = []
    exempt_px = 0
    for f in pngs:
        p = os.path.join(OUT_DIR, f)
        if f in exempt_files:
            exempt_px += pink_count(Image.open(p))
            continue
        n = pink_count(Image.open(p))
        if n:
            pink.append((f, n))
    log('')
    log('ZERO-PINK GATE: %d PNG scanned, %s'
        % (len(pngs), 'OK (0 pink px)' if not pink else 'FAIL %r' % (pink,)))
    log('ZERO-PINK GATE exemption: %s -> %d px kept verbatim (canonical Gemini chibi eyes / '
        'hair, identical to the Outro)' % (sorted(exempt_files) or '-', exempt_px))
    if pink:
        raise SystemExit('zero-pink gate failed: %r' % (pink,))
    manifest['meta']['pink_gate'] = dict(plates=len(pngs), pink_px=0,
                                     exempt_files=sorted(exempt_files),
                                     exempt_pink_px=exempt_px)

    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    log('MANIFEST -> v2/chorus2_assets_manifest.json (%d bytes)' % os.path.getsize(MANIFEST))
    log('')
    log('SUMMARY: %d back-lyric lines / %d hook letters / %d BPM plates / %d props'
        % (len(manifest['back_tb']) * 2,
           sum(len(v['letters']) for v in manifest['hooks'].values()),
           len(manifest['bpm'].get('letters', [])) + 2,
           len([k for k in manifest['props'] if not k.startswith('HEART')])))
    return 0


if __name__ == '__main__':
    sys.exit(main())
