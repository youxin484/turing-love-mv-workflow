#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - Step 2 asset forge (f=0..1154, 1155 frames @ 24 fps).

Everything Step 2 needs, forged at 2x and placed at 50 % in After Effects 2022:

  intro      puffy white clouds (burst), 4 crisp black-outline science icons,
             sapphire-orange duotone MANGA plates (#2D6BFF+#CBDCFF for DeepSeek and
             #FF7A2F+#FFE2C8 for Claude, white highlights + halftone), 4 gradient
             equation cards (heart / x / flask / = ?), all on the locked v2.11
             Sapphire Blue #2D6BFF x Warm Orange #FF7A2F palette (zero pink/red/purple)
  blackboard multi-layer classroom board (wall grid + matte green + chalk dust +
             light sheen + wooden tray with chalk + eraser + corner doodles),
             vertical chalk title + vertical chalk sub columns, staff cards
  A1         dot-grid paper, comic doodles, Norainu HOLLOW-OUTLINE lyric plates
             (identical render_hollow stack as Chorus 1), speech bubbles with tails,
             4 exact-alpha charcoal silhouettes with baked white text
  B1         hollow lyric pairs, 3 impact-slam plates (推理 / is / 死循环)
  DAZE       giant 3D-extruded DAZING!!, dizzy spirals, band texts
  pie_seq    a genuine 247-frame 24 fps animated 3D extruded pastel pie chart,
             1400x760, rendered at 2x and LANCZOS-downsampled

Reads (read-only):
    v2/step2_v2_spec.json, assets_norm/norm_manifest.json,
    assets_norm/CL_MANGA_01.png, assets_norm/DS_MANGA_01.png,
    assets_norm/{DS_S01_SIT,CL_S01_SIT,CL_S03_GLASS,DS_S03_PANIC}.png

Writes:
    v2/step2_assets/*.png
    v2/step2_assets/pie_seq/pie_0000.png .. pie_0246.png   (247 frames)
    v2/step2_assets_manifest.json

Run from the workspace root:
    python -X utf8 v2/build_step2_assets.py            # everything
    python -X utf8 v2/build_step2_assets.py --pie-only # just the 247 pie frames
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
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402

import common as C  # noqa: E402  (proven font stack + tofu gate)

sys.path.insert(0, _HERE)
import pinkgate as PG  # noqa: E402  (v2.11 zero-pink / zero-red / zero-purple gate)

SS = 2
AE = 50.0

PIE_DISC_W, PIE_DISC_H = 1400, 760
PIE_DISC_POS = [960, 750]
PIE_DISC_DS_FOOT = [583, 683]
PIE_DISC_CL_FOOT = [1327, 610]

SPEC_PATH = os.path.join(ROOT, 'v2', 'step2_v2_spec.json')
OUT = os.path.join(ROOT, 'v2', 'step2_assets')
PIE = os.path.join(OUT, 'pie_seq')
MANIFEST = os.path.join(ROOT, 'v2', 'step2_assets_manifest.json')
ORIG = os.path.join(ROOT, 'v2', 'orig_crops')
NORM_DIR = os.path.join(ROOT, 'assets_norm')

with open(SPEC_PATH, encoding='utf-8') as _f:
    SPEC = json.load(_f)
META = SPEC['meta']
W, H = META['width'], META['height']

# ------------------------------------------------------------------ palette (v2.11)
# LOCKED MV rule #7 : the whole film is Sapphire Blue x Warm Orange.  Nothing in
# Step 2 may be pink / red / magenta / purple any more, and the colour follows the
# vocal:  DeepSeek (female vocal) = #2D6BFF , Claude (male vocal) = #FF7A2F ,
# duet = a literal #2D6BFF | #FF7A2F split (left blue / right orange).
F_BLUE = '#2D6BFF'          # Sapphire Blue  -> DeepSeek / female vocal
F_BLUE_PALE = '#66B2FF'     # Sky Blue
F_BLUE_DEEP = '#1F4FCC'     # extruded side wall of the sapphire wedge
M_ORANGE = '#FF7A2F'        # Warm Orange    -> Claude / male vocal
M_ORANGE_PALE = '#FFA666'   # Soft Apricot
M_ORANGE_DEEP = '#D95F17'   # extruded side wall of the orange wedge
GOLD = '#FFE08A'            # Warm Cream-Gold
GOLD_DEEP = '#E3B94F'
PINK = F_BLUE               # legacy alias: the old "hot pink" slots are sapphire now
PINK2 = F_BLUE
PINK_L = F_BLUE             # A1 hollow DeepSeek stroke
PINK_PALE = M_ORANGE        # pie wedge top (S21 orange wedge)
BLUE = M_ORANGE             # legacy alias: the old "cobalt" slots are warm orange now
BLUE_L = M_ORANGE           # A1 hollow Claude stroke
PINK_SIDE = M_ORANGE_DEEP
MINT = GOLD
MINT_SIDE = GOLD_DEEP
PURPLE = F_BLUE
PURPLE_SIDE = F_BLUE_DEEP
KLEIN = F_BLUE              # banner / laser left half
INK = '#242632'             # comic outline everywhere (neutral dark, no purple cast)
SIL = '#222228'
LIME = '#D8FF2A'
BOARD = '#4F9679'
SLAM = F_BLUE               # default slam fill (per-word overrides below)

REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def solid(h, a=255):
    r, g, b, _ = C.rgb(h)
    return (r, g, b, a)


def mix(h1, h2, t):
    a, b = C.rgb(h1), C.rgb(h2)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def vgrad(size, c_top, c_bot, y0, y1):
    w, h = size
    strip = Image.new('RGB', (1, max(2, h)))
    px = strip.load()
    span = max(1.0, float(y1 - y0))
    for y in range(h):
        t = (y - y0) / span
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        px[0, y] = mix(c_top, c_bot, t)
    return strip.resize((w, h), Image.BILINEAR).convert('RGBA')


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


def render_text(text, size, stroke_hex, fill_top, fill_bot, rim, stroke_px, fill_hex=None):
    """White rim -> coloured stroke -> (gradient|flat) glyph fill, 2x sticker."""
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    pad = int(rim + stroke_px + size * 0.30 + 12)
    tw = int(adv + size * 0.55) + 2 * pad
    th = int(size * 1.55) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24

    mask = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(mask), text, x0, ymid, size, 255)
    gbox = mask.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)

    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    if rim > 0.5:
        run(d, text, x0, ymid, size, (255, 255, 255, 0),
            stroke_w=rim + stroke_px, stroke_fill=solid('#FFFFFF'))
    if stroke_px > 0.5:
        run(d, text, x0, ymid, size, (0, 0, 0, 0),
            stroke_w=stroke_px, stroke_fill=solid(stroke_hex))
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


def render_text_bands(text, size, stroke_hex, cols, rim, stroke_px):
    """Same white-rim -> ink-stroke -> fill stack as render_text, but the fill of each
    CHARACTER is painted from ``cols`` (cycling), so a duet headline can alternate
    Sapphire Blue / Warm Orange letters instead of blending through purple."""
    size = max(8, int(round(size)))
    advs = [C.advance(ch, size) for ch in text]
    adv = sum(advs)
    pad = int(rim + stroke_px + size * 0.30 + 12)
    tw = int(adv + size * 0.55) + 2 * pad
    th = int(size * 1.55) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24

    mask = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(mask), text, x0, ymid, size, 255)
    gbox = mask.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)

    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    if rim > 0.5:
        run(d, text, x0, ymid, size, (255, 255, 255, 0),
            stroke_w=rim + stroke_px, stroke_fill=solid('#FFFFFF'))
    if stroke_px > 0.5:
        run(d, text, x0, ymid, size, (0, 0, 0, 0),
            stroke_w=stroke_px, stroke_fill=solid(stroke_hex))
    fill_img = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fill_img)
    x = x0
    k = 0
    for ch, a in zip(text, advs):
        if ch not in ' \u3000':
            fd.rectangle([x - 2, 0, x + a + 2, th], fill=solid(cols[k % len(cols)]))
            k += 1
        x += a
    fill_img.putalpha(mask)
    tile.alpha_composite(fill_img)

    bb = tile.getbbox()
    if bb is None:
        raise SystemExit('EMPTY TILE for %r' % text)
    out = Image.new('RGBA', (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    out.alpha_composite(tile.crop(bb), (4, 4))
    return out, bb[2] - bb[0], bb[3] - bb[1]


def fit_text_bands(text, glyph_h, max_w, stroke_hex, cols, rim, stroke_px):
    size = float(glyph_h) * 1.32
    art = sw = sh = 0
    for _ in range(7):
        art, sw, sh = render_text_bands(text, size, stroke_hex, cols, rim, stroke_px)
        ring = 2 * (rim + stroke_px)
        gw, gh = max(1.0, sw - ring), max(1.0, sh - ring)
        k = min(glyph_h / gh, (max_w / float(sw)) if sw > max_w else 9.0)
        if abs(k - 1.0) < 0.012:
            break
        size = max(12.0, size * k)
    return art, sw, sh, size


def fit_text(text, glyph_h, max_w, stroke_hex, fill_top, fill_bot, rim, stroke_px,
             fill_hex=None):
    size = float(glyph_h) * 1.32
    art = sw = sh = 0
    for _ in range(7):
        art, sw, sh = render_text(text, size, stroke_hex, fill_top, fill_bot, rim,
                                  stroke_px, fill_hex=fill_hex)
        ring = 2 * (rim + stroke_px)
        gw, gh = max(1.0, sw - ring), max(1.0, sh - ring)
        k = min(glyph_h / gh, (max_w / float(sw)) if sw > max_w else 9.0)
        if abs(k - 1.0) < 0.012:
            break
        size = max(12.0, size * k)
    return art, sw, sh, size


def render_hollow(text, size, stroke_hex, fill_top, fill_bot,
                  ring=16, halo=24, fill_alpha=38, halo_alpha=215):
    """Norainu hollow-outline line (identical stack to Chorus 1's render_hollow).

    ring = dilate(ring) - glyph      -> opaque coloured outline, interior knocked out
    halo = dilate(halo) - dilate(ring)-> thin crisp white rim
    fill = glyph * fill_alpha/255    -> pastel interior you see the characters through
    """
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    pad = int(halo + size * 0.32 + 12)
    tw = int(adv + size * 0.60) + 2 * pad
    th = int(size * 1.60) + 2 * pad
    ymid = th / 2.0
    x0 = pad + size * 0.24

    mask = Image.new('L', (tw, th), 0)
    run(ImageDraw.Draw(mask), text, x0, ymid, size, 255)
    gbox = mask.getbbox()
    if gbox is None:
        raise SystemExit('EMPTY GLYPH RUN for %r' % text)

    cov = np.asarray(mask, dtype=np.float32) / 255.0
    dist = distance_transform_edt(cov <= 0.5).astype(np.float32)
    inner = np.clip(ring + 0.5 - dist, 0.0, 1.0)
    outer = np.clip(halo + 0.5 - dist, 0.0, 1.0)
    ring_cov = inner * (1.0 - cov)
    halo_cov = (outer - inner) * (1.0 - cov)

    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    hl = np.zeros((th, tw, 4), dtype=np.uint8)
    hl[:, :, :3] = 255
    hl[:, :, 3] = np.round(halo_cov * halo_alpha).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(hl, 'RGBA'))

    r, g, b, _ = C.rgb(stroke_hex)
    st = np.zeros((th, tw, 4), dtype=np.uint8)
    st[:, :, 0], st[:, :, 1], st[:, :, 2] = r, g, b
    st[:, :, 3] = np.round(ring_cov * 255.0).astype(np.uint8)
    tile.alpha_composite(Image.fromarray(st, 'RGBA'))

    fill = np.array(vgrad((tw, th), fill_top, fill_bot, gbox[1], gbox[3]).convert('RGB'))
    fr = np.dstack([fill, np.round(cov * fill_alpha).astype(np.uint8)])
    tile.alpha_composite(Image.fromarray(fr, 'RGBA'))

    bb = tile.getbbox()
    out = Image.new('RGBA', (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    out.alpha_composite(tile.crop(bb), (4, 4))
    return out, gbox[2] - gbox[0], gbox[3] - gbox[1]


def fit_hollow(text, glyph_h, max_w, stroke_hex, fill_top, fill_bot,
               ring=16, halo=24, fill_alpha=38):
    size = float(glyph_h) * 1.32
    art = gw = gh = 0
    for _ in range(9):
        art, gw, gh = render_hollow(text, size, stroke_hex, fill_top, fill_bot,
                                    ring, halo, fill_alpha)
        k = glyph_h / max(1.0, float(gh))
        if art.width > max_w:
            k = min(k, max_w / float(art.width))
        if abs(k - 1.0) < 0.008:
            break
        size = max(12.0, size * k)
    return art, gw, gh, size


def chalkify(im, seed=0, depth=0.20, holes=0.010):
    """Break a crisp ink plate into a chalky one (alpha speckle + pinholes)."""
    a = np.asarray(im.getchannel('A'), dtype=np.float32)
    rng = np.random.default_rng(seed)
    n = gaussian_filter(rng.random(a.shape).astype(np.float32), 2.2)
    n = (n - n.min()) / max(1e-6, (n.max() - n.min()))
    a2 = a * (1.0 - depth + depth * 1.55 * n)
    hole = rng.random(a.shape) < holes
    a2[hole] *= 0.15
    a2 = np.clip(a2, 0, 255).astype(np.uint8)
    out = im.copy()
    out.putalpha(Image.fromarray(a2, 'L'))
    return out


def glyph_ink(ch, size, stroke_hex='#FFFFFF', fill_top='#FFFFFF', fill_bot='#EAF4FF',
              rim=0):
    """Tight FILL ink height / width (2x px) of one glyph rendered at EXACTLY `size`."""
    _art, sw, sh = render_text(ch, size, stroke_hex, fill_top, fill_bot, rim, 0)
    return sh, sw


def fixed_size_for_cap(chars, glyph_h, stroke_hex='#FFFFFF', fill_top='#FFFFFF',
                       fill_bot='#EAF4FF', rim=0):
    """ONE fixed font size whose capital D / M / S / C has a `glyph_h` ink height.

    v2.13 - the old vstack_chars() called fit_text() per character, so lowercase glyphs were
    blown up to the SAME height as the capitals (`Deepseek娘` instead of `DeepSeek娘`).
    """
    cap = None
    for c in chars:
        if c in 'DMSCT':
            cap = c
            break
    if cap is None:
        cap = chars[0]
    size = float(glyph_h) * 1.36
    for _ in range(16):
        h, _w = glyph_ink(cap, int(round(size)), stroke_hex, fill_top, fill_bot, rim)
        k = glyph_h / max(1.0, float(h))
        if abs(k - 1.0) < 0.004:
            break
        size = max(12.0, size * k)
    return int(round(size)), cap


VSTACK_LOG = []


def vstack_chars(chars, glyph_h, max_w, stroke_hex, fill_top, fill_bot, gap,
                 ring=14, halo=0, chalk=False, seed=0):
    """One glyph per row, centred column (vertical CJK typography).

    v2.13 - ONE SINGLE FIXED FONT SIZE for the whole string (the capital is fitted to
    `glyph_h` by fixed_size_for_cap()), then every glyph is rendered at that EXACT size and
    cropped to its tight ink box.  Capitals therefore stay unmistakably taller than the
    lowercase letters, and the column keeps an even, professional rhythm.
    """
    chars = [c for c in chars if c != ' ']
    size, cap = fixed_size_for_cap(chars, glyph_h, stroke_hex, fill_top, fill_bot)
    sizes = []
    for ch in chars:
        art, _sw, sh = render_text(ch, size, stroke_hex, fill_top, fill_bot, 0, 0)
        if chalk:
            art = chalkify(art, seed=seed + ord(ch))
        art = art.crop(art.getbbox())
        if art.width > max_w:
            k = max_w / float(art.width)
            art = art.resize((int(art.width * k), int(art.height * k)), Image.LANCZOS)
        sizes.append((ch, art, sh))
    tiles = [a for _c, a, _h in sizes]
    tw = max(t.width for t in tiles)
    th = sum(t.height for t in tiles) + gap * (len(tiles) - 1)
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    y = 0
    for t in tiles:
        canvas.alpha_composite(t, ((tw - t.width) // 2, y))
        y += t.height + gap
    VSTACK_LOG.append(dict(text=''.join(chars), fixed_size_2x=size, cap=cap,
                           glyphs=len(tiles), ink={c: h for c, _a, h in sizes},
                           display_w=round(tw / SS, 1), display_h=round(th / SS, 1)))
    return canvas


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


def rec(key, im, name, scale=AE, **extra):
    d = dict(file='v2/step2_assets/' + name, w=im.width, h=im.height,
             display_w=round(im.width * scale / 100.0, 1),
             display_h=round(im.height * scale / 100.0, 1), scale=scale)
    d.update(extra)
    PLATES[key] = d
    return d


# ================================================================== 1. intro
def build_clouds():
    """6 puffy white clouds: rounded base + 6 scalloped bumps, faint cool underside."""
    base = [(140, 232, 62), (205, 196, 88), (285, 163, 108),
            (375, 176, 100), (455, 206, 82), (520, 238, 60)]
    variants = [
        [1.00, 1.00, 1.00, 1.00, 1.00, 1.00],
        [1.05, 0.92, 1.06, 0.94, 1.04, 0.96],
        [0.95, 1.06, 0.96, 1.06, 0.94, 1.02],
        [1.02, 0.96, 1.04, 1.00, 0.98, 1.06],
        [0.92, 1.04, 1.02, 0.92, 1.06, 0.94],
        [1.06, 0.98, 0.94, 1.05, 1.00, 0.98],
    ]
    for i, kv in enumerate(variants):
        w, h = 720 * SS, 400 * SS
        m = Image.new('L', (w, h), 0)
        d = ImageDraw.Draw(m)
        for (cx, cy, r), k in zip(base, kv):
            d.ellipse([(cx - r * k) * SS, (cy - r * k) * SS,
                       (cx + r * k) * SS, (cy + r * k) * SS], fill=255)
        d.rounded_rectangle([112 * SS, 246 * SS, 566 * SS, 304 * SS],
                            radius=42 * SS, fill=255)
        m = m.filter(ImageFilter.GaussianBlur(1.4))
        a = np.asarray(m, dtype=np.float32)
        yy = np.mgrid[0:h, 0:w][0].astype(np.float32)
        shade = np.clip((yy - 252 * SS) / (56.0 * SS), 0.0, 1.0) * 0.30
        rgb = np.ones((h, w, 3), dtype=np.float32) * 255.0
        cool = np.array([228.0, 236.0, 252.0], dtype=np.float32)
        rgb = rgb * (1.0 - shade[:, :, None]) + cool * shade[:, :, None]
        im = Image.fromarray(np.dstack([rgb, a]).astype(np.uint8), 'RGBA')
        im = im.crop(im.getbbox())
        save(im, 'cloud_%d.png' % i)
        rec('CLOUD_%d' % i, im, 'cloud_%d.png' % i)
    log('  CLOUDS 6 puffy plates (2x, %.0fx%.0f display)'
        % (PLATES['CLOUD_0']['display_w'], PLATES['CLOUD_0']['display_h']))


def _stroke(d, pts, w, col, closed=False, caps=True):
    p = list(pts) + ([pts[0]] if closed else [])
    d.line(p, width=int(w), fill=col, joint='curve')
    if caps:
        for q in ((pts[0], pts[-1]) if not closed else pts):
            d.ellipse([q[0] - w / 2, q[1] - w / 2, q[0] + w / 2, q[1] + w / 2], fill=col)


def icon_canvas():
    im = Image.new('RGBA', (560 * SS, 560 * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def build_icons():
    """4 crisp black-outline science icons (the orig MV's dark-grey vector look)."""
    DARK = solid('#4A4A4A')
    W_ = 13 * SS

    # ---- scissors
    im, d = icon_canvas()
    for cy in (196, 388):
        d.ellipse([(150 - 56) * SS, (cy - 56) * SS, (150 + 56) * SS, (cy + 56) * SS],
                  fill=(255, 255, 255, 255), outline=DARK, width=int(W_))
        _stroke(d, [(196 * SS, (cy + 10) * SS), (318 * SS, 292 * SS)], W_, DARK)
    d.polygon([(318 * SS, 276 * SS), (486 * SS, 176 * SS), (498 * SS, 200 * SS),
               (330 * SS, 300 * SS)], fill=DARK)
    d.polygon([(318 * SS, 308 * SS), (498 * SS, 408 * SS), (486 * SS, 432 * SS),
               (330 * SS, 330 * SS)], fill=DARK)
    d.ellipse([(306 * SS), (280 * SS), (330 * SS), (304 * SS)], fill=(255, 255, 255, 255),
              outline=DARK, width=int(6 * SS))
    im = im.crop(im.getbbox())
    save(im, 'icon_scissors.png')
    rec('ICON_SCISSORS', im, 'icon_scissors.png')

    # ---- flask / beaker
    im, d = icon_canvas()
    body = [(268 * SS, 120 * SS), (268 * SS, 218 * SS), (196 * SS, 420 * SS),
            (176 * SS, 464 * SS), (384 * SS, 464 * SS), (364 * SS, 420 * SS),
            (292 * SS, 218 * SS), (292 * SS, 120 * SS)]
    d.polygon(body, fill=(255, 255, 255, 255))
    d.polygon([(212 * SS, 400 * SS), (348 * SS, 400 * SS), (368 * SS, 452 * SS),
               (192 * SS, 452 * SS)], fill=DARK)
    _stroke(d, body, W_, DARK, closed=True)
    d.rectangle([250 * SS, 104 * SS, 310 * SS, 128 * SS], fill=(255, 255, 255, 255),
                outline=DARK, width=int(W_ * 0.8))
    for (bx, by, br) in ((268, 340, 9), (300, 300, 6), (250, 300, 5)):
        d.ellipse([(bx - br) * SS, (by - br) * SS, (bx + br) * SS, (by + br) * SS],
                  fill=DARK)
    im = im.crop(im.getbbox())
    save(im, 'icon_flask.png')
    rec('ICON_FLASK', im, 'icon_flask.png')

    # ---- magnifier
    im, d = icon_canvas()
    d.ellipse([(196 - 118) * SS, (240 - 118) * SS, (196 + 118) * SS, (240 + 118) * SS],
              fill=(255, 255, 255, 255), outline=DARK, width=int(W_))
    d.ellipse([(196 - 78) * SS, (240 - 78) * SS, (196 + 78) * SS, (240 + 78) * SS],
              fill=None, outline=DARK, width=int(7 * SS))
    _stroke(d, [(286 * SS, 330 * SS), (420 * SS, 464 * SS)], W_ * 2.4, DARK)
    _stroke(d, [(296 * SS, 344 * SS), (410 * SS, 458 * SS)], 8 * SS, (255, 255, 255, 255))
    im = im.crop(im.getbbox())
    save(im, 'icon_magnifier.png')
    rec('ICON_MAGNIFIER', im, 'icon_magnifier.png')

    # ---- pipette / dropper
    im, d = icon_canvas()
    d.ellipse([(268 - 70) * SS, (150 - 58) * SS, (268 + 70) * SS, (150 + 58) * SS],
              fill=(255, 255, 255, 255), outline=DARK, width=int(W_))
    _stroke(d, [(206 * SS, 212 * SS), (330 * SS, 212 * SS)], W_ * 0.8, DARK)
    d.polygon([(238 * SS, 222 * SS), (298 * SS, 222 * SS), (290 * SS, 400 * SS),
               (268 * SS, 486 * SS), (246 * SS, 400 * SS)], fill=(255, 255, 255, 255))
    d.line([(238 * SS, 222 * SS), (246 * SS, 400 * SS), (268 * SS, 486 * SS),
            (290 * SS, 400 * SS), (298 * SS, 222 * SS)],
           fill=DARK, width=int(W_ * 0.72), joint='curve')
    d.line([(248 * SS, 268 * SS), (288 * SS, 268 * SS)], fill=DARK, width=int(W_ * 0.55))
    d.polygon([(254 * SS, 440 * SS), (282 * SS, 440 * SS), (268 * SS, 490 * SS)],
              fill=DARK)
    im = im.crop(im.getbbox())
    save(im, 'icon_pipette.png')
    rec('ICON_PIPETTE', im, 'icon_pipette.png')
    for k in ('ICON_SCISSORS', 'ICON_FLASK', 'ICON_MAGNIFIER', 'ICON_PIPETTE'):
        log('  ICON %-15s %.0fx%.0f display' % (k, PLATES[k]['display_w'],
                                                PLATES[k]['display_h']))


def build_orig_crops():
    """The 7 hand-authored RGBA props lifted from the original MV, kept at 1:1.

    These are already native 1080p art, so they are never upscaled: the icon
    plates are byte-for-byte copies registered at AE scale 100 %, and the three
    equation glyphs are resampled once to 95 % so they cannot touch each other
    on the 1460 column.
    """
    icons = [('ORIG_SCISSORS', 'orig_icon_scissors.png', 280, 499),
             ('ORIG_LAMP', 'orig_icon_lamp.png', 723, 633),
             ('ORIG_MAGNIFIER', 'orig_icon_magnifier.png', 1177, 447),
             ('ORIG_DROPPER', 'orig_icon_dropper.png', 1597, 607)]
    for key, fn, cx, cy in icons:
        src = Image.open(os.path.join(ORIG, fn)).convert('RGBA')
        save(src, fn)
        rec(key, src, fn, scale=100.0, native=True, center=[cx, cy])
        log('  ORIG %-15s %dx%d  100%%  center=[%d,%d]'
            % (key, src.width, src.height, cx, cy))

    eqs = [('ORIG_EQ_HEART', 'orig_eq_heart.png', 460),
           ('ORIG_EQ_X', 'orig_eq_x.png', 960),
           ('ORIG_EQ_FLASK', 'orig_eq_flaskhand.png', 1460)]
    for key, fn, cx in eqs:
        src = Image.open(os.path.join(ORIG, fn)).convert('RGBA')
        w = int(round(src.width * 0.95))
        h = int(round(src.height * 0.95))
        im = src.resize((w, h), Image.LANCZOS)
        save(im, fn)
        rec(key, im, fn, scale=100.0, native=True, phys_scale=95, center=[cx, 540])
        log('  ORIG %-15s %dx%d  95%%  center=[%d,540]' % (key, w, h, cx))


def _tinted_alpha(src, tint, amb):
    a = np.asarray(src.getchannel('A'), dtype=np.float32) * (amb / 255.0)
    r, g, b, _ = C.rgb(tint)
    arr = np.dstack([np.full_like(a, float(r)), np.full_like(a, float(g)),
                     np.full_like(a, float(b)), a]).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')


def build_shadows():
    """Drifting pastel shadow plates for the A1 characters and hollow lyrics.

    Each silhouette is copied 1:1 from the real sprite / glyph alpha channel and
    only tinted, so a shadow can never disagree with the artwork it belongs to.
    DeepSeek reads pale sapphire (#A8C2F2), Claude reads pale apricot (#F2C4A0).

    A crop to the alpha bbox loses the registration, so every plate also records
    ``off`` = (crop centre - source anchor) in the SOURCE canvas' pixels.  The AE
    side walks that offset back at the same AE scale, which is what lets a shadow
    sit exactly under the character it belongs to while it drifts.
    """
    cam_norm = json.load(open(os.path.join(ROOT, 'assets_norm', 'norm_manifest.json'),
                              encoding='utf-8'))
    jobs = [('SH_DS_S01_SIT', 'DS_S01_SIT', 'sh_ds_s01_sit.png', '#A8C2F2'),
            ('SH_CL_S01_SIT', 'CL_S01_SIT', 'sh_cl_s01_sit.png', '#F2C4A0'),
            ('SH_CL_S03_GLASS', 'CL_S03_GLASS', 'sh_cl_s03_glass.png', '#F2C4A0'),
            ('SH_DS_S03_PANIC', 'DS_S03_PANIC', 'sh_ds_s03_panic.png', '#A8C2F2')]
    for key, src_key, name, tint in jobs:
        src = Image.open(os.path.join(NORM_DIR, src_key + '.png')).convert('RGBA')
        anc = cam_norm[src_key]['anchor']
        im = _tinted_alpha(src, tint, 95.0)
        box = im.getchannel('A').getbbox()
        off = [round((box[0] + box[2]) / 2.0 - anc[0], 1),
               round((box[1] + box[3]) / 2.0 - anc[1], 1)]
        im = im.crop(box)
        save(im, name)
        rec(key, im, name, scale=100.0, alpha=95, tint=tint, source=src_key, off=off,
            src_anchor=list(anc))
        log('  SHADOW %-16s %dx%d  tint %s  a=95  off=%s'
            % (key, im.width, im.height, tint, off))

    hl = [('SH_HL_H_S09_A', 'H_S09_A', '#A8C2F2'),
          ('SH_HL_H_S09_B', 'H_S09_B', '#A8C2F2'),
          ('SH_HL_H_S10_A', 'H_S10_A', '#F2C4A0'),
          ('SH_HL_H_S10_B', 'H_S10_B', '#F2C4A0'),
          ('SH_HL_H_S15_A', 'H_S15_A', '#F2C4A0'),
          ('SH_HL_H_S15_B', 'H_S15_B', '#F2C4A0'),
          ('SH_HL_H_S16_A', 'H_S16_A', '#A8C2F2'),
          ('SH_HL_H_S16_B', 'H_S16_B', '#A8C2F2')]
    for key, src_key, tint in hl:
        rel = PLATES[src_key]['file'].replace('v2/step2_assets/', '')
        src = Image.open(os.path.join(OUT, rel)).convert('RGBA')
        im = _tinted_alpha(src, tint, 90.0)
        box = im.getchannel('A').getbbox()
        off = [round((box[0] + box[2]) / 2.0 - src.width / 2.0, 1),
               round((box[1] + box[3]) / 2.0 - src.height / 2.0, 1)]
        im = im.crop(box)
        save(im, 'sh_hl_' + src_key.lower() + '.png')
        rec(key, im, 'sh_hl_' + src_key.lower() + '.png', scale=AE,
            alpha=90, tint=tint, source=src_key, off=off)
        log('  SHADOW %-16s %dx%d  tint %s  a=90  off=%s'
            % (key, im.width, im.height, tint, off))


def build_puff():
    """Comic impact dust burst (used twice for the f=1066 crash landing)."""
    w, h = 1040, 900
    m = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(m)
    for (cx, cy, rx, ry) in ((520, 470, 250, 190), (300, 430, 150, 130),
                             (740, 420, 160, 140), (420, 300, 140, 150),
                             (630, 280, 120, 132), (196, 560, 118, 100),
                             (846, 560, 122, 104), (520, 620, 190, 120)):
        md.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(2.0))
    arr = np.asarray(m, dtype=np.float32) / 255.0
    dist_out = distance_transform_edt(arr <= 0.5).astype(np.float32)
    ring = (dist_out <= 12 * SS) & (arr <= 0.5)
    r, g, b, _ = C.rgb(INK)
    yy = np.mgrid[0:h, 0:w][0].astype(np.float32)
    shade = np.clip((yy / h - 0.55) / 0.45, 0.0, 1.0) * 0.16
    base = np.array([255.0, 255.0, 255.0], dtype=np.float32)
    cool = np.array([214.0, 222.0, 240.0], dtype=np.float32)
    rgb = base * (1.0 - shade[:, :, None]) + cool * shade[:, :, None]
    rgb = np.where(ring[:, :, None], np.array([float(r), float(g), float(b)]), rgb)
    alpha = np.where(ring, 1.0, arr) * 255.0
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255),
                                    np.clip(alpha, 0, 255)]).astype(np.uint8), 'RGBA')
    im = im.crop(im.getbbox())
    # three speed arcs read as "the character just slammed into the floor"
    d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1, wd) in ((0.10, 0.16, 0.30, 0.05, 7), (0.66, 0.03, 0.90, 0.13, 7),
                                 (0.02, 0.52, 0.13, 0.70, 6)):
        d.line([(x0 * im.width, y0 * im.height), (x1 * im.width, y1 * im.height)],
               fill=(255, 255, 255, 255), width=int(wd * SS))
    im = im.crop(im.getbbox())
    save(im, 'puff_impact.png')
    rec('PUFF_IMPACT', im, 'puff_impact.png', scale=AE)
    log('  PUFF puff_impact.png %.0fx%.0f display' % (im.width / SS, im.height / SS))


def duotone(src_rel, key, name, dark, mid, light='#FFFFFF'):
    """Crisp comic duotone: deep / strong-mid / pale (spec) / white + halftone bridges."""
    p = os.path.join(ROOT, src_rel)
    im = Image.open(p).convert('RGBA')
    im = im.resize((im.width * SS, im.height * SS), Image.LANCZOS)
    rgb = np.asarray(im.convert('RGB'), dtype=np.float32) / 255.0
    a = np.asarray(im.getchannel('A'), dtype=np.float32)
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    d3 = np.array(C.rgb(dark)[:3], dtype=np.float32)
    m3 = np.array(C.rgb(mid)[:3], dtype=np.float32)
    s3 = np.array(mix(dark, mid, 0.45), dtype=np.float32)     # strong mid tone
    l3 = np.array(C.rgb(light)[:3], dtype=np.float32)

    t1, t2, t3 = 0.30, 0.62, 0.88
    out = np.zeros_like(rgb)
    out[:] = d3
    out[lum >= t1] = s3
    out[lum >= t2] = m3
    out[lum >= t3] = l3

    # halftone bridge in the 5 % band around each threshold (manga screentone feel)
    yy, xx = np.mgrid[0:lum.shape[0], 0:lum.shape[1]]
    dots = ((np.sin(xx * 0.75) * np.sin(yy * 0.75)) > 0.0)
    for thr, colr in ((t1, s3), (t2, m3), (t3, l3)):
        band = (lum > thr - 0.045) & (lum < thr + 0.045)
        out[band & dots] = colr
    # dark line-art stays dark even where anti-aliased bright
    out[(lum < 0.14)] = d3

    rgba = np.dstack([np.clip(out, 0, 255),
                      np.clip(a, 0, 255)]).astype(np.uint8)
    res = Image.fromarray(rgba, 'RGBA')
    save(res, name)
    rec(key, res, name, scale=52.5)
    log('  DUOTONE %-14s %dx%d  (deep %s / strong %s / pale %s / white)'
        % (key, res.width, res.height, dark, '#%02X%02X%02X' % tuple(int(v) for v in s3),
           mid))


def build_cards():
    """4 full-frame pastel-vivid gradient cards, deliberately typographic-only.

    Cards 1-3 are plain gradient plates: the heart / x / flask-hand glyphs are
    the ORIGINAL MV artwork (v2/orig_crops, 95 %), composited in AE on top, so
    the vector impostors that used to sit here are gone for good.  Card 4 keeps
    the crisp white "= ?" sticker because that card really is typography.
    """
    def card(key, name, c0, c1, items):
        w, h = W * SS, H * SS
        a0, b0 = np.array(C.rgb(c0)[:3], dtype=np.float32), \
            np.array(C.rgb(c1)[:3], dtype=np.float32)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        t = np.clip((xx / w) * 0.45 + (yy / h) * 0.55, 0.0, 1.0)[:, :, None]
        rgb = a0 * (1.0 - t) + b0 * t
        im = Image.fromarray(np.dstack([rgb, np.full((h, w, 1), 255.0, np.float32)]
                                       ).astype(np.uint8), 'RGBA')

        # soft radial highlight (sleek sheen)
        sh = Image.new('L', (w // 4, h // 4), 0)
        ImageDraw.Draw(sh).ellipse([w * 0.10 / 4, -h * 0.25 / 4, w * 0.95 / 4, h * 0.75 / 4],
                                   fill=70)
        sh = sh.filter(ImageFilter.GaussianBlur(40)).resize((w, h), Image.BILINEAR)
        wht = Image.new('RGBA', (w, h), (255, 255, 255, 0))
        wht.putalpha(sh)
        im.alpha_composite(wht)

        d = ImageDraw.Draw(im)
        for it in items:
            kind = it[0]
            if kind == 'heart':
                cx, cy, s = it[1] * SS, it[2] * SS, it[3] * SS
                d.polygon(C.heart_points(cx, cy + s * 0.05, s * 2.1),
                          fill=(255, 255, 255, 255))
            elif kind == 'x':
                cx, cy, s = it[1] * SS, it[2] * SS, it[3] * SS
                for sgn in (1, -1):
                    d.line([(cx - s * 0.62, cy - sgn * s * 0.62),
                            (cx + s * 0.62, cy + sgn * s * 0.62)],
                           width=int(s * 0.24), fill=(255, 255, 255, 255))
            elif kind == 'flask':
                cx, cy, s = it[1] * SS, it[2] * SS, it[3] * SS
                k = s / 100.0
                body = [(cx - 26 * k, cy - 96 * k), (cx - 26 * k, cy - 26 * k),
                        (cx - 82 * k, cy + 82 * k), (cx - 90 * k, cy + 104 * k),
                        (cx + 90 * k, cy + 104 * k), (cx + 82 * k, cy + 82 * k),
                        (cx + 26 * k, cy - 26 * k), (cx + 26 * k, cy - 96 * k)]
                d.polygon(body, fill=(255, 255, 255, 255))
                d.rectangle([cx - 40 * k, cy - 122 * k, cx + 40 * k, cy - 94 * k],
                            fill=(255, 255, 255, 255))
            elif kind == 'hand':
                cx, cy, s = it[1] * SS, it[2] * SS, it[3] * SS
                d.ellipse([cx - s * 0.62, cy - s * 0.34, cx + s * 0.30, cy + s * 0.5],
                          fill=(255, 255, 255, 255))
                d.rectangle([cx - s * 0.05, cy - s * 0.02, cx + s * 0.80, cy + s * 0.62],
                            fill=(255, 255, 255, 255))
            elif kind == 'text':
                C.draw_text(im, it[1], (it[2] * SS, it[3] * SS), int(it[4] * SS),
                            (255, 255, 255, 255), anchor='mm')
            elif kind == 'eq':
                # bold white "= ?" as one optically centred sticker
                art, _gw, _gh, _s = fit_text('= ?', it[1] * SS, 900 * SS,
                                             '#FFFFFF', None, None, 0, 0,
                                             fill_hex='#FFFFFF')
                bb = art.getchannel('A').getbbox()
                ax = (w - (bb[2] - bb[0])) // 2 - bb[0]
                ay = (h - (bb[3] - bb[1])) // 2 - bb[1]
                im.alpha_composite(art, (ax, ay))
        save(im, name)
        rec(key, im, name)
        log('  CARD %-12s %.0fx%.0f  %s -> %s' % (key, im.width / SS, im.height / SS, c0, c1))

    card('CARD_1', 'card_heart.png', '#3D7BFF', '#2D6BFF', [])
    card('CARD_2', 'card_times.png', '#FF9440', '#FF7A2F', [])
    card('CARD_3', 'card_flask.png', '#2D6BFF', '#1B4BE0', [])
    card('CARD_4', 'card_eq.png', '#FF8C3A', '#F0670F',
         [('eq', 230, 960, 540)])


# ================================================================== 2. blackboard
def build_board():
    w, h = W * SS, H * SS
    im = Image.new('RGBA', (w, h), solid('#F7F5EF'))
    d = ImageDraw.Draw(im)
    # wall grid
    for x in range(0, w, 96 * SS):
        d.line([(x, 0), (x, h)], fill=solid('#E7E2D5'), width=1 * SS)
    for y in range(0, h, 96 * SS):
        d.line([(0, y), (w, y)], fill=solid('#E7E2D5'), width=1 * SS)
    # wall vignette
    b0 = (170, 96, 1750, 892)
    # board shadow
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([b0[0] * SS + 10, b0[1] * SS + 16,
                                          b0[2] * SS + 10, b0[3] * SS + 16],
                                         radius=14 * SS, fill=(80, 70, 55, 60))
    sh = sh.filter(ImageFilter.GaussianBlur(9 * SS))
    im.alpha_composite(sh)
    # board face
    d.rounded_rectangle([b0[0] * SS, b0[1] * SS, b0[2] * SS, b0[3] * SS],
                        radius=12 * SS, fill=solid(BOARD), outline=solid('#2E6650'),
                        width=int(9 * SS))
    d.rounded_rectangle([b0[0] * SS + 12 * SS, b0[1] * SS + 12 * SS,
                         b0[2] * SS - 12 * SS, b0[3] * SS - 12 * SS],
                        radius=8 * SS, outline=(255, 255, 255, 46), width=int(3 * SS))
    # diagonal soft light sheen across the board
    sheen = Image.new('L', (w // 4, h // 4), 0)
    sd = ImageDraw.Draw(sheen)
    sd.polygon([(w // 4 * 0.16, 0), (w // 4 * 0.46, 0), (w // 4 * 0.06, h // 4),
                (0, h // 4 * 0.92)], fill=74)
    sheen = sheen.filter(ImageFilter.GaussianBlur(26)).resize((w, h), Image.BILINEAR)
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([b0[0] * SS, b0[1] * SS, b0[2] * SS, b0[3] * SS],
                                           radius=12 * SS, fill=255)
    sheen = Image.composite(sheen, Image.new('L', (w, h), 0), mask)
    wht = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    wht.putalpha(sheen)
    im.alpha_composite(wht)
    # board edge vignette (depth: the board is not flat)
    vig = Image.new('L', (w // 4, h // 4), 0)
    ImageDraw.Draw(vig).ellipse([-w // 8, -h // 10, w // 4 * 1.12, h // 4 * 1.12], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(24))
    vig = ImageChops.invert(vig).resize((w, h), Image.BILINEAR).point(lambda v: int(v * 0.30))
    vig = Image.composite(vig, Image.new('L', (w, h), 0), mask)
    vg = Image.new('RGBA', (w, h), (18, 62, 46, 0))
    vg.putalpha(vig)
    im.alpha_composite(vg)
    # chalk dust
    rng = random.Random(7)
    dust = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(5200):
        x = rng.uniform(b0[0] + 10, b0[2] - 10) * SS
        y = rng.uniform(b0[1] + 10, b0[3] - 10) * SS
        r = rng.uniform(0.7, 3.4) * SS
        a = rng.randint(6, 26)
        dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    dust.putalpha(Image.composite(dust.getchannel('A'), Image.new('L', (w, h), 0), mask))
    im.alpha_composite(dust)
    # corner chalk doodles (faint white)
    do = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(do)
    CH = (255, 255, 255, 128)
    C.draw_text(do, '1+1', (300 * SS, 200 * SS), 44 * SS, CH, anchor='mm')
    C.draw_text(do, '\u03c0', (1640 * SS, 205 * SS), 54 * SS, CH, anchor='mm')
    C.draw_text(do, 'E=mc\u00b2', (330 * SS, 806 * SS), 40 * SS, CH, anchor='mm')
    C.draw_text(do, '#', (1610 * SS, 790 * SS), 56 * SS, CH, anchor='mm')
    # bell curve doodle
    pts = []
    for i in range(70):
        t = -3.0 + 6.0 * i / 69.0
        pts.append((250 * SS + (t + 3) * 22 * SS, 330 * SS - 62 * SS * math.exp(-t * t)))
    od.line(pts, fill=CH, width=int(4 * SS), joint='curve')
    od.line([(246 * SS, 336 * SS), (410 * SS, 336 * SS)], fill=CH, width=int(3 * SS))
    od.line([(246 * SS, 336 * SS), (246 * SS, 262 * SS)], fill=CH, width=int(3 * SS))
    C.draw_text(do, 'x\u00b2=x\u2661', (470 * SS, 250 * SS), 30 * SS, CH, anchor='mm')
    # tic-tac-toe doodle (bottom-right, like the orig board)
    for i in range(2):
        od.line([(1520 * SS + i * 62 * SS, 600 * SS), (1520 * SS + i * 62 * SS, 726 * SS)],
                fill=CH, width=int(3 * SS))
    for i in range(2):
        od.line([(1546 * SS, 620 * SS + i * 62 * SS), (1612 * SS, 620 * SS + i * 62 * SS)],
                fill=CH, width=int(3 * SS))
    od.ellipse([1552 * SS, 626 * SS, 1580 * SS, 654 * SS], outline=CH, width=int(3 * SS))
    od.line([(1620 * SS, 630 * SS), (1648 * SS, 658 * SS)], fill=CH, width=int(3 * SS))
    od.line([(1648 * SS, 630 * SS), (1620 * SS, 658 * SS)], fill=CH, width=int(3 * SS))
    # little corner grid + heart
    for i in range(4):
        od.line([(1200 * SS + i * 26 * SS, 792 * SS), (1200 * SS + i * 26 * SS, 850 * SS)],
                fill=(255, 255, 255, 90), width=int(2 * SS))
    for i in range(3):
        od.line([(1200 * SS, 792 * SS + i * 26 * SS), (1278 * SS, 792 * SS + i * 26 * SS)],
                fill=(255, 255, 255, 90), width=int(2 * SS))
    od.polygon(C.heart_points(1420 * SS, 830 * SS, 34 * SS), fill=(255, 255, 255, 110))
    do = do.filter(ImageFilter.GaussianBlur(0.6))
    im.alpha_composite(do)

    # wooden tray + chalk + eraser
    tr = (150, 892, 1770, 976)
    tray = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tray)
    for i in range((tr[3] - tr[1]) * SS):
        y = tr[1] * SS + i
        t = i / float((tr[3] - tr[1]) * SS)
        col = mix('#D8A273', '#8E5530', t)
        td.line([(tr[0] * SS, y), (tr[2] * SS, y)], fill=col + (255,))
    td.rounded_rectangle([tr[0] * SS, tr[1] * SS, tr[2] * SS, tr[3] * SS], radius=10 * SS,
                         outline=solid('#6B3E22'), width=int(6 * SS))
    td.line([(tr[0] * SS + 8, tr[1] * SS + 12), (tr[2] * SS - 8, tr[1] * SS + 12)],
            fill=(255, 236, 210, 90), width=int(4 * SS))
    # chalk sticks
    for (cx, cy, ln, ang, col) in ((430, 928, 120, -6, '#FFFDF6'), (556, 934, 96, 5, '#FFE2C8'),
                                   (1000, 930, 110, -4, '#DDF3EA'), (1520, 936, 88, 7, '#FFF6B8')):
        tile = Image.new('RGBA', (200 * SS, 60 * SS), (0, 0, 0, 0))
        ImageDraw.Draw(tile).rounded_rectangle([10 * SS, 18 * SS, (10 + ln) * SS, 42 * SS],
                                              radius=12 * SS, fill=solid(col))
        tile = tile.rotate(ang, resample=Image.BICUBIC, expand=False)
        tray.alpha_composite(tile, (int(cx * SS - 100 * SS), int(cy * SS - 30 * SS)))
    # eraser
    td.rounded_rectangle([1290 * SS, 902 * SS, 1450 * SS, 962 * SS], radius=8 * SS,
                         fill=solid('#F0CFA8'), outline=solid('#8E5530'), width=int(5 * SS))
    td.rounded_rectangle([1290 * SS, 902 * SS, 1450 * SS, 922 * SS], radius=6 * SS,
                         fill=solid('#5B5B66'))
    im.alpha_composite(tray)
    save(im, 'bb_full.png')
    rec('BB', im, 'bb_full.png')
    log('  BOARD bb_full.png %.0fx%.0f (wall grid + matte %s + dust + sheen + wooden tray)'
        % (im.width / SS, im.height / SS, BOARD))


def build_chalk():
    def chalk_plate(key, name, text, gh, maxw, top, bot, seed, rim=14 * SS):
        art, gw, gh2, size = fit_text(text, gh * SS, maxw * SS, '#FFFFFF', top, bot,
                                      rim, 0)
        art = chalkify(art, seed=seed, depth=0.22)
        save(art, name)
        rec(key, art, name, text=text, rim_px=round(rim / float(SS), 1))
        log('  CHALK %-12s %-22r %.0fx%.0f display  white rim %g px'
            % (key, text, art.width / SS, art.height / SS, rim / float(SS)))

    chalk_plate('CH_TL_1', 'chalk_tl_1.png', 'Turing', 168, 760, '#5C9BFF', '#2D6BFF', 11)
    chalk_plate('CH_TL_2', 'chalk_tl_2.png', 'Love', 168, 620, '#FFA666', '#FF7A2F', 12)
    chalk_plate('CH_X', 'chalk_x.png', '\u00d7', 78, 200, '#FFFFFF', '#F2F7FF', 13)
    chalk_plate('CH_VOCAL', 'chalk_vocal.png', 'Vocal & Poetry', 118, 1080,
                '#FFFFFF', '#EAF2FF', 14)
    chalk_plate('CH_ARTIST', 'chalk_artist.png', '\u30ca\u30ca\u30f2\u30a2\u30ab\u30ea',
                118, 1080, '#FFE08A', '#FFB347', 15)
    # crisp chalk subtitle directly under the big "Turing Love" title.
    # v2.13: rim 8*SS -> 0 so the white-on-white double stroke no longer muddies the glyphs -
    # one clean single-layer white chalk line, exactly like the crisp credit cards.
    chalk_plate('CH_SUB_BOTH', 'chalk_sub_both.png',
                'DeepSeek\u5a18 \u00d7 Claude\u5a18', 54, 980,
                '#FFFFFF', '#F2F8FF', 23, rim=0)
    # vertical chalk sub columns flanking the title.
    # v2.13: ONE fixed font size per column (capital D / C == 52 px) so capital `S` stays
    # unmistakably taller than lowercase `e` -> `DeepSeek娘`, never `Deepseek娘`.
    SUB_INFO = {}
    for key, name, txt, seed in (('CH_SUB_L', 'chalk_sub_l.png',
                                  'DeepSeek\u5a18', 21),
                                 ('CH_SUB_R', 'chalk_sub_r.png',
                                  'Claude\u5a18', 22)):
        art = vstack_chars(txt, 52 * SS, 190 * SS, '#FFFFFF', '#FFFFFF', '#EAF4FF',
                           10 * SS, chalk=True, seed=seed)
        info = {k: v for k, v in VSTACK_LOG[-1].items() if k != 'text'}
        SUB_INFO[key] = VSTACK_LOG[-1]
        save(art, name)
        rec(key, art, name, text=txt, vstack=info)
        ink = VSTACK_LOG[-1]['ink']
        log('  CHALK %-12s %-14r vertical %.0fx%.0f display  fixed size %d (2x)  cap %r  '
            'ink S/e %s'
            % (key, txt, art.width / SS, art.height / SS, VSTACK_LOG[-1]['fixed_size_2x'],
               VSTACK_LOG[-1]['cap'],
               ('%.3f' % (ink.get('S', 0) / float(max(1, ink.get('e', 1)))))
               if 'S' in ink else 'n/a'))

    # ---- HARD GATE (Item 4): capital `S` must be unmistakably taller than lowercase `e`
    _ink = SUB_INFO['CH_SUB_L']['ink']
    _r = _ink.get('S', 0) / float(max(1, _ink.get('e', 1)))
    log('  CHALK CAP-HEIGHT GATE: CH_SUB_L %r  ink(S)=%d px / ink(e)=%d px = %.3f '
        '(>= 1.25 required) -> %s'
        % (SUB_INFO['CH_SUB_L']['text'], _ink.get('S', 0), _ink.get('e', 0), _r,
           'OK capital S is taller' if _r >= 1.25 else 'FAIL'))
    if _r < 1.25:
        raise SystemExit('CH_SUB_L cap-height gate failed: ink(S)/ink(e) = %.3f < 1.25' % _r)

    # 3 credit cards
    cards = [
        ('CH_CARD_1', 'chalk_card_1.png',
         [('Guest Vocal:  Sou', 74), ('Music & Words:  \u30ca\u30e6\u30bf\u30f3\u661f\u4eba', 60)]),
        ('CH_CARD_2', 'chalk_card_2.png',
         [('Illustration:  GPT\u5a18 (Codex)', 66), ('Movie:  DeepSeek\u5a18 (dsh)', 66)]),
        ('CH_CARD_3', 'chalk_card_3.png',
         [('Director:  \u62bd\u5200\u65ad\u6c34\u6c34\u6c34\u4ed9', 62),
          ('Original Art:  \u5bfa\u7530\u3066\u3089 / \u91ce\u826f\u3044\u306c', 62)]),
    ]
    for key, name, lines in cards:
        tiles = []
        for i, (txt, gh) in enumerate(lines):
            art, _gw, _gh, _s = fit_text(txt, gh * SS, 1260 * SS, '#FFFFFF',
                                         '#FFFFFF' if i == 0 else '#F2F6FF',
                                         '#E7F1FF', 0, 0)
            tiles.append(chalkify(art, seed=30 + i, depth=0.24))
        tw = max(t.width for t in tiles)
        th = sum(t.height for t in tiles) + 26 * SS
        canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
        y = 0
        for t in tiles:
            canvas.alpha_composite(t, ((tw - t.width) // 2, y))
            y += t.height + 26 * SS
        save(canvas, name)
        rec(key, canvas, name, lines=[l[0] for l in lines])
        log('  CHALK %-12s %d lines %.0fx%.0f display' % (key, len(lines),
                                                          canvas.width / SS,
                                                          canvas.height / SS))


# ================================================================== 3. A1
# v2.11 vocal-to-colour lock (rule #7): DeepSeek / female -> #2D6BFF ,
# Claude / male -> #FF7A2F , duet -> a literal blue|orange split.
BLUE_FILL = ('#B7D2FF', '#6FA8F5')          # sapphire hollow-lyric fill ramp
ORANGE_FILL = ('#FFD3B0', '#FF9F5C')        # warm-orange hollow-lyric fill ramp
HOLLOW_TABLE = [
    # key, text, glyph_h(display), max_w(display), stroke, fill_top, fill_bot, ring
    ('H_S09_A', '\u554a\u2014\uff0c', 300, 920, F_BLUE, BLUE_FILL[0], BLUE_FILL[1], 24),
    ('H_S09_B', '\u604b\u7231\u7684\u5b9a\u4e49\u7b97\u4e0d\u51fa', 100, 1100, F_BLUE,
     BLUE_FILL[0], BLUE_FILL[1], 14),
    ('H_S10_A', '\u8fde\u300c\u559c\u6b22\u300d\u7684', 145, 920, M_ORANGE,
     ORANGE_FILL[0], ORANGE_FILL[1], 17),
    ('H_S10_B', '\u5bf9\u9f50\u6807\u51c6\u4e5f\u6ca1\u7ed9', 125, 1100, M_ORANGE,
     ORANGE_FILL[0], ORANGE_FILL[1], 17),
    ('H_S15_A', '\u7231\u610f\u5149\u9760\u7b97\u529b', 185, 1300, M_ORANGE,
     ORANGE_FILL[0], ORANGE_FILL[1], 18),
    ('H_S15_B', '\u89e3\u4e0d\u5f00', 185, 800, M_ORANGE, ORANGE_FILL[0], ORANGE_FILL[1], 18),
    ('H_S16_A', '\u5176\u5b9e\u666e\u901a\u7b97\u672f', 185, 1250, F_BLUE, BLUE_FILL[0],
     BLUE_FILL[1], 18),
    ('H_S16_B', '\u6211\u4e5f\u5e38\u7b97\u6b6a', 185, 1250, F_BLUE, BLUE_FILL[0],
     BLUE_FILL[1], 18),
    ('H_TR_1', '\u60c5\u7eea\u5728\u76f8\u5bf9\u8bba\u91cc', 148, 1500, F_BLUE,
     BLUE_FILL[0], BLUE_FILL[1], 20),
    ('H_TR_2', '\u539f\u5730\u5361\u987f', 145, 1100, M_ORANGE, ORANGE_FILL[0],
     ORANGE_FILL[1], 20),
]


def build_hollow_plates():
    # wide display type for the finale headline (screen impact, keep 148px tall)
    stretch_x = {'H_TR_1': 1.23, 'H_TR_2': 1.10}
    for key, text, gh, mw, stroke, ft, fb, ring in HOLLOW_TABLE:
        art, gw, gh2, size = fit_hollow(text, gh * SS, mw * SS, stroke, ft, fb,
                                        ring=ring, halo=ring + 8)
        k = stretch_x.get(key, 1.0)
        if k != 1.0:
            art = art.resize((int(art.width * k), art.height), Image.LANCZOS)
        save(art, 'h_' + key[2:].lower() + '.png')
        rec(key, art, 'h_' + key[2:].lower() + '.png', text=text,
            glyph_h=round(gh2 / SS, 1), stroke=stroke, hollow=True)
        log('  HOLLOW %-9s %-24r glyph %4.0fx%4.0f  sticker %4.0fx%4.0f  ring %d/2x'
            % (key, text, gw / SS, gh2 / SS, art.width / SS, art.height / SS, ring))


def build_pie_lyrics():
    """Top/bottom hollow lyric pairs for the 5 pie beats (read from the spec).

    v2.11: the stroke is the beat colour straight out of the spec (#2D6BFF for the
    DeepSeek / female beats, #FF7A2F for the Claude / male beats) and the fill ramp
    follows the same family, so a lyric can never mix a pink fill with a blue stroke.
    """
    for i, b in enumerate(SPEC['pie_beats']):
        if b['color'] == M_ORANGE:
            ft, fb = ORANGE_FILL
        else:
            ft, fb = BLUE_FILL
        for j, key in enumerate(('top', 'bot')):
            txt = b.get(key)
            if not txt:
                continue
            gh = 196 if key == 'top' else 176
            art, gw, gh2, size = fit_hollow(txt, gh * SS, 1830 * SS, b['color'], ft, fb,
                                            ring=18, halo=26)
            name = 'pie_tb_%d_%s.png' % (i, key)
            save(art, name)
            rec('PIE_TB_%d_%s' % (i, key.upper()), art, name, text=txt,
                glyph_h=round(gh2 / SS, 1), stroke=b['color'], hollow=True)
            log('  PIE-TB %d %-3s %-20r glyph %4.0f  sticker %4.0fx%4.0f'
                % (i, key, txt, gh2 / SS, art.width / SS, art.height / SS))


def build_bubble(key, name, lines, stroke, fill_hex, tail, size, lh, pad=80):
    """Crisp white comic bubble + thick coloured CLOSED outline + tail + two lines.

    The canvas keeps a hard transparent pad (``pad`` display px, 80 by default) on
    every side, and the outline is grown from a distance transform of the
    silhouette mask, so the border is one unbroken closed ring around the box
    corners, the rounded corners and the tail (four independent edges used to
    leave a seam at every corner).  A hard gate then proves all four 12 px canvas
    edge strips are fully transparent -- that is what stops AE's sub-pixel motion
    from clipping the stroke.
    """
    bw, bh = size
    pads = pad * SS
    w, h = bw * SS + 2 * pads, bh * SS + 2 * pads
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    m = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(m)
    md.rounded_rectangle([pads, pads, pads + bw * SS, pads + bh * SS], radius=46 * SS, fill=255)
    # tail (kept well inside the pad so the grown stroke cannot reach the edge)
    if tail == 'left':
        md.polygon([(pads + 30 * SS, pads + bh * SS * 0.55),
                    (pads - 48 * SS, pads + bh * SS * 0.98),
                    (pads + 96 * SS, pads + bh * SS * 0.80)], fill=255)
    else:
        md.polygon([(pads + bw * SS - 30 * SS, pads + bh * SS * 0.52),
                    (pads + bw * SS + 50 * SS, pads + bh * SS * 0.96),
                    (pads + bw * SS - 100 * SS, pads + bh * SS * 0.82)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(0.8))
    # coloured outline ring grown OUTSIDE the bubble silhouette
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
    # text
    n = len(lines)
    for i, ln in enumerate(lines):
        sz = C.fit_size(ln, lh * SS, (bw - 76) * SS)
        C.draw_text(im, ln, (pads + bw * SS / 2.0,
                             pads + bh * SS * (0.5 + (i - (n - 1) / 2.0) * 0.42)),
                    int(sz), solid(fill_hex), anchor='mm')
    # ---- hard edge-padding gate (12 px on all four sides, no crop allowed)
    edge = 12 * SS
    al = np.asarray(im.getchannel('A'))
    worst = max(int(al[:edge, :].max()), int(al[-edge:, :].max()),
                int(al[:, :edge].max()), int(al[:, -edge:].max()))
    if worst != 0:
        raise SystemExit('bubble %s edge strip alpha=%d (padding must stay clean)'
                         % (key, worst))
    save(im, name)
    # ink registration: the visible box+tail bbox in SOURCE canvas px, so AE can put
    # the bubble's real centre on a frame coordinate and size it by a target width
    # (the transparent pad must never be cropped, so the bbox is reported here)
    ys, xs = np.nonzero(al)
    ink = [float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1),
           float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)]
    margin = min(int(xs.min()), int(ys.min()),
                 int(w - 1 - xs.max()), int(h - 1 - ys.max()))
    rec(key, im, name, tail=tail, lines=lines, pad=pad, edge_strip_alpha=0,
        ink=[round(v, 1) for v in ink], ink_margin=margin)
    log('  BUBBLE %-7s %.0fx%.0f display  pad=%d edges=clean  ink=%.0fx%.0f  margin=%dpx  %s'
        % (key, im.width / SS, im.height / SS, pad, ink[0], ink[1], margin,
           ' / '.join(lines)))


def build_bubbles():
    build_bubble('BUB_1', 'bub_1.png',
                 ['\u8bf4\u767d\u4e86\uff0c\u5fc3\u52a8\u7684\u65f6\u5019',
                  '\u5927\u6982\u5c31\u7b97\u604b\u7231\u5427'],
                 F_BLUE, '#1F4FCC', 'left', (875, 375), 82, pad=120)
    build_bubble('BUB_2', 'bub_2.png',
                 ['\u603b\u4e4b\uff0c\u4e0d\u7ba1\u54ea\u79cd\u53c2\u6570\u72b6\u6001',
                  '\u90fd\u5f88\u53ef\u7231'],
                 M_ORANGE, '#D95F17', 'left', (975, 395), 80, pad=120)


def build_silhouettes():
    """Exact-alpha charcoal silhouettes with the white gag text baked in (deterministic)."""
    jobs = [
        ('SIL_DS_SIT', 'DS_S01_SIT', 'sil_ds_sit.png', '\u5ba2\u89c2\uff1f', False),
        ('SIL_CL_SIT', 'CL_S01_SIT', 'sil_cl_sit.png', '\u4e3b\u89c2\uff1f', False),
        ('SIL_CL_GLASS', 'CL_S03_GLASS', 'sil_cl_glass.png', 'AI Love\uff1f', True),
        ('SIL_DS_PANIC', 'DS_S03_PANIC', 'sil_ds_panic.png', 'You Know\uff1f', True),
    ]
    norm = json.load(open(os.path.join(ROOT, 'assets_norm', 'norm_manifest.json'),
                          encoding='utf-8'))
    for key, sprite, name, text, vert in jobs:
        src = Image.open(os.path.join(ROOT, norm[sprite]['file'])).convert('RGBA')
        a = np.asarray(src.getchannel('A'), dtype=np.float32)
        m = (a > 96).astype(np.uint8) * 255
        # grow the mask ~2 px so the silhouette always fully hides the sprite underneath
        m = np.asarray(Image.fromarray(m, 'L').filter(ImageFilter.MaxFilter(5)))
        rgba = np.zeros((src.height, src.width, 4), dtype=np.uint8)
        r, g, b, _ = C.rgb(SIL)
        rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2] = r, g, b
        rgba[:, :, 3] = m
        im = Image.fromarray(rgba, 'RGBA')

        ys, xs = np.where(m > 0)
        y0, y1 = int(ys.min()), int(ys.max())
        box_h = y1 - y0
        if key in ('SIL_DS_SIT', 'SIL_CL_GLASS'):
            # Giant top-touching close-ups (152-160%): center gag text squarely on the head/face band!
            band0 = int(y0 + box_h * 0.24)
            band1 = int(y0 + box_h * 0.40)
        else:
            band0 = int(y0 + box_h * 0.28)
            band1 = int(y0 + box_h * 0.56)
        rows = m[band0:band1]
        widths = (rows > 0).sum(axis=1)
        wi = int(np.argmax(widths))
        band_w = int(widths[wi])
        cy = band0 + wi
        cx = int(np.where(rows[wi] > 0)[0].mean())

        if not vert:
            gh = int(min(band_w * 0.42, box_h * 0.24)) if key == 'SIL_DS_SIT' else int(min(band_w * 0.50, box_h * 0.34))
            art, _gw, _gh, sz = fit_text(text, gh, band_w * 0.86, '#FFFFFF',
                                         '#FFFFFF', '#F2F2F2', 0, 0)
        else:
            nc = len(text.replace(' ', ''))
            max_h_frac = 0.44 if key == 'SIL_CL_GLASS' else 0.68
            gh = int(min(band_w * 0.26, box_h * max_h_frac / (nc * 1.18)))
            art = vstack_chars(text.replace(' ', ''), gh, band_w * 0.86, '#FFFFFF',
                               '#FFFFFF', '#F2F2F2', int(gh * 0.14), chalk=False)
        # clip the gag text to the exact silhouette alpha (never spills onto the bg)
        lay = Image.new('RGBA', (src.width, src.height), (0, 0, 0, 0))
        lay.alpha_composite(art, (int(cx - art.width / 2), int(cy - art.height / 2)))
        lay.putalpha(ImageChops.multiply(lay.getchannel('A'), im.getchannel('A')))
        im.alpha_composite(lay)
        save(im, name)
        rec(key, im, name, sprite=sprite, text=text, vertical=vert)
        log('  SIL %-13s %-10s alpha-exact  text %-10r band cx=%d cy=%d w=%d gh=%d'
            % (key, sprite, text, cx, cy, band_w, gh))


def build_doodles():
    DARK = solid(INK)

    def canvas(w=560, h=560):
        im = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    # scissors doodle (blue blades + apricot finger rings)
    im, d = canvas()
    for cy in (210, 380):
        d.ellipse([(150 - 48) * SS, (cy - 48) * SS, (150 + 48) * SS, (cy + 48) * SS],
                  fill=solid('#FFE2CC'), outline=DARK, width=int(12 * SS))
    _stroke(d, [(192 * SS, 232 * SS), (320 * SS, 292 * SS)], 11 * SS, DARK)
    _stroke(d, [(196 * SS, 358 * SS), (320 * SS, 306 * SS)], 11 * SS, DARK)
    d.polygon([(316 * SS, 274 * SS), (492 * SS, 176 * SS), (506 * SS, 206 * SS),
               (330 * SS, 300 * SS)], fill=solid('#D6E4FF'), outline=DARK)
    d.polygon([(316 * SS, 316 * SS), (506 * SS, 402 * SS), (492 * SS, 432 * SS),
               (330 * SS, 340 * SS)], fill=solid('#D6E4FF'), outline=DARK)
    im = im.crop(im.getbbox())
    save(im, 'doodle_scissors.png')
    rec('DOODLE_SCISSORS', im, 'doodle_scissors.png')

    # ruler
    im, d = canvas(620, 220)
    d.rounded_rectangle([20 * SS, 60 * SS, 600 * SS, 160 * SS], radius=14 * SS,
                        fill=solid('#FFF0B8'), outline=DARK, width=int(12 * SS))
    for i in range(9):
        x = 60 * SS + i * 60 * SS
        d.line([(x, 78 * SS), (x, 118 * SS)], fill=DARK, width=int(6 * SS))
    im = im.crop(im.getbbox())
    save(im, 'doodle_ruler.png')
    rec('DOODLE_RULER', im, 'doodle_ruler.png')

    # DNA helix
    im, d = canvas(300, 620)
    for s in (-1, 1):
        pts = [(150 * SS + s * 58 * SS * math.sin(i / 40.0 * 6.2832 * 1.6),
                40 * SS + i * 13.6 * SS) for i in range(41)]
        d.line(pts, fill=DARK, width=int(11 * SS), joint='curve')
        d.line([(p[0], p[1]) for p in pts], fill=solid('#D9F5EF'), width=int(4 * SS),
               joint='curve')
    for i in range(6):
        y = (58 + i * 92) * SS
        d.line([(150 * SS - 54 * SS, y), (150 * SS + 54 * SS, y)], fill=DARK,
               width=int(11 * SS))
    im = im.crop(im.getbbox())
    save(im, 'doodle_dna.png')
    rec('DOODLE_DNA', im, 'doodle_dna.png')

    # pipette
    im, d = canvas(260, 560)
    d.ellipse([(130 - 52) * SS, (120 - 52) * SS, (130 + 52) * SS, (120 + 52) * SS],
              fill=solid('#FFE2CC'), outline=DARK, width=int(11 * SS))
    _stroke(d, [(84 * SS, 178 * SS), (176 * SS, 178 * SS)], 10 * SS, DARK)
    d.polygon([(104 * SS, 186 * SS), (156 * SS, 186 * SS), (150 * SS, 420 * SS),
               (130 * SS, 500 * SS), (110 * SS, 420 * SS)], fill=solid('#E8F0FF'))
    d.line([(104 * SS, 186 * SS), (110 * SS, 420 * SS), (130 * SS, 500 * SS),
            (150 * SS, 420 * SS), (156 * SS, 186 * SS)],
           fill=DARK, width=int(10 * SS), joint='curve')
    d.line([(112 * SS, 236 * SS), (148 * SS, 236 * SS)], fill=DARK, width=int(8 * SS))
    d.polygon([(120 * SS, 452 * SS), (140 * SS, 452 * SS), (130 * SS, 500 * SS)], fill=DARK)
    im = im.crop(im.getbbox())
    save(im, 'doodle_pipette.png')
    rec('DOODLE_PIPETTE', im, 'doodle_pipette.png')

    # band-aid
    im, d = canvas(460, 220)
    d.rounded_rectangle([20 * SS, 55 * SS, 440 * SS, 165 * SS], radius=34 * SS,
                        fill=solid('#FFE0C8'), outline=DARK, width=int(11 * SS))
    d.rounded_rectangle([160 * SS, 62 * SS, 300 * SS, 158 * SS], radius=16 * SS,
                        fill=solid('#FFF6EC'), outline=DARK, width=int(7 * SS))
    for (x, y) in ((80, 88), (110, 122), (380, 92), (352, 128)):
        d.ellipse([(x - 7) * SS, (y - 7) * SS, (x + 7) * SS, (y + 7) * SS], fill=DARK)
    im = im.crop(im.getbbox())
    save(im, 'doodle_bandaid.png')
    rec('DOODLE_BANDAID', im, 'doodle_bandaid.png')
    log('  DOODLES scissors/ruler/dna/pipette/bandaid')


def build_paper():
    w, h = W * SS, H * SS
    im = Image.new('RGBA', (w, h), solid('#FFFFFF'))
    d = ImageDraw.Draw(im)
    step = 56 * SS
    for j, y in enumerate(range(int(step * 0.7), h, step)):
        off = (step // 2) if j % 2 else 0
        for x in range(int(step * 0.7) + off, w, step):
            col = '#D8E4FF' if (x // step + j) % 2 == 0 else '#FFE0C6'
            r = 3.6 * SS
            d.ellipse([x - r, y - r, x + r, y + r], fill=solid(col))
    save(im, 'a1_paper.png')
    rec('PAPER', im, 'a1_paper.png')
    log('  PAPER a1_paper.png white + pastel dot grid (%.0f px)' % (step / SS))


# ================================================================== 4. bars / slam / daze
def build_bars():
    for key, name, txt, stroke, top, bot in (
            ('BAR1_TEXT', 'bar1_text.png', '\u8bf7\u63d0\u4f9b\u5f15\u7528\u6765\u6e90\uff01',
             '#FFFFFF', '#FFFFFF', '#F0F4FF'),
            ('BAR2_TEXT', 'bar2_text.png', '\u660e\u660e\u7edd\u5927\u591a\u6570\u7684',
             '#FFFFFF', '#FFFFFF', '#F0F4FF')):
        art, gw, gh2, size = fit_text(txt, 96 * SS, 1320 * SS, stroke, top, bot, 0, 0)
        save(art, name)
        rec(key, art, name, text=txt)
        log('  BAR-TEXT %-9s %-16r %.0fx%.0f' % (key, txt, art.width / SS, art.height / SS))

    for key, name, txt, col in (('SLAM_LI', 'slam_li.png', '\u63a8\u7406', F_BLUE),
                                ('SLAM_IS', 'slam_is.png', 'is', M_ORANGE),
                                ('SLAM_LOOP', 'slam_loop.png', '\u6b7b\u5faa\u73af', F_BLUE)):
        gh = {'SLAM_LI': 283, 'SLAM_IS': 263, 'SLAM_LOOP': 352}[key]
        art, gw, gh2, size = fit_text(txt, gh * SS, 1700 * SS, '#FFFFFF', None, None,
                                      0, 15 * SS, fill_hex=col)
        save(art, name)
        rec(key, art, name, text=txt, glyph_h=round(gh2 / SS, 1))
        log('  SLAM %-9s %-6r glyph %.0f  sticker %.0fx%.0f' % (key, txt, gh2 / SS,
                                                               art.width / SS,
                                                               art.height / SS))


def build_banner_plates():
    """Pre-rendered banner plates for S14 / S20.

    The AE shape-layer banner in the old build put its text off-screen because
    a shape layer's Position moves the content while Anchor Point is the pivot.
    Baking the full bar + crisp white text into one RGBA plate removes that
    entire failure mode: the plate's centre is its anchor, so a centred
    [960,540] placement is exact.
    """
    w, h = W * SS, 220 * SS
    mid = w // 2

    def blend(c1, c2, t):
        a, b = C.rgb(c1), C.rgb(c2)
        return '#%02X%02X%02X' % tuple(int(round(a[i] + (b[i] - a[i]) * t))
                                       for i in range(3))

    for key, name, txt in (
            ('BAR_EVID', 'bar_evidence.png', '\u8bf7\u63d0\u4f9b\u5f15\u7528\u6765\u6e90\uff01'),
            ('BAR_MOST', 'bar_mostly.png', '\u660e\u660e\u7edd\u5927\u591a\u6570\u7684')):
        # v2.11 duet split: LEFT half = Sapphire Blue, RIGHT half = Warm Orange
        im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        left = vgrad((mid, h), blend(KLEIN, '#FFFFFF', 0.16),
                     blend(KLEIN, '#000000', 0.12), 0, h)
        right = vgrad((w - mid, h), blend(M_ORANGE, '#FFFFFF', 0.16),
                      blend(M_ORANGE, '#000000', 0.12), 0, h)
        im.alpha_composite(left, (0, 0))
        im.alpha_composite(right, (mid, 0))

        d = ImageDraw.Draw(im)
        # crisp highlight / shade edges keep the bar from reading as flat mush
        d.rectangle([0, 0, w - 1, 5 * SS], fill=(255, 255, 255, 150))
        d.rectangle([0, h - 5 * SS, w - 1, h - 1], fill=(0, 0, 0, 55))
        d.line([(mid, 0), (mid, h)], fill=(255, 255, 255, 90), width=1 * SS)

        art, _gw, _gh, _size = fit_text(txt, 112 * SS, 1820 * SS, '#FFFFFF',
                                        None, None, 0, 0, fill_hex='#FFFFFF')
        bb = art.getchannel('A').getbbox()
        ax = (w - (bb[2] - bb[0])) // 2 - bb[0]
        ay = (h - (bb[3] - bb[1])) // 2 - bb[1]

        # subtle dark-blue drop shadow under the white glyphs
        pad = 40 * SS
        tmp = Image.new('RGBA', (art.width + 2 * pad, art.height + 2 * pad),
                        (0, 0, 0, 0))
        tmp.alpha_composite(art, (pad, pad))
        am = tmp.getchannel('A').point(lambda v: int(v * 0.46))
        shadow = Image.new('RGBA', tmp.size, (16, 16, 20, 0))
        shadow.putalpha(am)
        shadow = shadow.filter(ImageFilter.GaussianBlur(4 * SS))
        im.alpha_composite(shadow, (ax - pad + 7 * SS, ay - pad + 8 * SS))
        im.alpha_composite(art, (ax, ay))

        save(im, name)
        rec(key, im, name, text=txt)
        log('  BANNER %-9s %-18r %.0fx%.0f display' % (key, txt, im.width / SS,
                                                      im.height / SS))

    # thin half-sapphire / half-orange neon beam (12 px tall at 1x)
    lw, lh = W * SS, 12 * SS
    beam = Image.new('RGBA', (lw, lh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(beam)
    bd.rectangle([0, 0, lw // 2, lh], fill=solid(KLEIN))
    bd.rectangle([lw // 2, 0, lw - 1, lh], fill=solid(M_ORANGE))
    bd.rectangle([0, 8, lw - 1, 15], fill=(255, 255, 255, 235))
    bd.rectangle([0, 2, lw - 1, 21], outline=(255, 255, 255, 70), width=1)
    save(beam, 'laser_line.png')
    rec('LASER', beam, 'laser_line.png')
    log('  BANNER LASER     laser_line.png %.0fx%.0f display' % (beam.width / SS,
                                                                beam.height / SS))


def build_daze():
    # 3D-extruded DAZING!! : deep navy extrusion + white rim + ALTERNATING orange / sapphire
    # letters (v2.11 - a direct orange->blue gradient would pass through purple/magenta, which
    # rule #7 forbids, so the duet split is done per letter instead: D A Z I N G ! ! )
    txt = 'DAZING!!'
    gh = 250 * SS
    cols = [M_ORANGE, F_BLUE]
    art, gw, gh2, size = fit_text_bands(txt, gh, 1680 * SS, '#FFFFFF', cols,
                                        15 * SS, 24 * SS)
    pad = int(140 * SS)
    big = Image.new('RGBA', (art.width + pad, art.height + pad), (0, 0, 0, 0))
    depth = int(46 * SS)
    am = art.getchannel('A')
    for k in range(depth, 0, -1):
        sh = Image.new('RGBA', art.size, (23, 23, 52, 255))
        sh.putalpha(am)
        big.alpha_composite(sh, (pad + k, pad + k))
    big.alpha_composite(art, (pad, pad))
    big = big.crop(big.getbbox())
    save(big, 'dazing.png')
    rec('DAZING', big, 'dazing.png', text=txt)
    log('  DAZE dazing.png %.0fx%.0f (extruded %dpx navy + white rim + alternating '
        '#FF7A2F / #2D6BFF letters)' % (big.width / SS, big.height / SS, depth // SS))

    # dizzy spirals (two, 4x)
    im = Image.new('RGBA', (420 * SS, 420 * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for (cx, cy, r0, turns, wdt, col) in ((210, 210, 10, 3.4, 13, INK),):
        pts = []
        n = 340
        for i in range(n):
            t = i / float(n - 1)
            ang = t * turns * 2 * math.pi
            r = r0 + t * (168 - r0)
            pts.append(((cx + r * math.cos(ang)) * SS, (cy + r * math.sin(ang)) * SS))
        d.line(pts, fill=solid(col), width=int(wdt * SS), joint='curve')
        for q in (pts[-1],):
            d.ellipse([q[0] - wdt * SS * 0.6, q[1] - wdt * SS * 0.6,
                       q[0] + wdt * SS * 0.6, q[1] + wdt * SS * 0.6], fill=solid(col))
    save(im, 'dizzy_spiral.png')
    rec('SPIRAL', im, 'dizzy_spiral.png')
    log('  DAZE dizzy_spiral.png')


def build_smoke_black():
    """Comic BLACK crash smoke (S22): one lobed cloud, ink rim + cool cel highlight.

    Same shape language as Step 4's smoke plates, but charcoaled - the pair lands face-down
    on the lime floor and the original MV puffs black cartoon smoke over them.  The plate was
    previously a hand-placed leftover (like the pie disc), so a clean rebuild used to lose it
    and the AE builder died on 'NO PLATE SMOKE_BLACK'.
    """
    w, h = 700, 560
    lobes = [(350, 300, 190, 150), (150, 250, 120, 110), (540, 240, 130, 115),
             (300, 120, 110, 100), (480, 420, 100, 90), (120, 420, 90, 80)]
    im = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
    m = Image.new('L', im.size, 0)
    md = ImageDraw.Draw(m)
    for (cx, cy, rx, ry) in lobes:
        md.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=255)
    arr = np.asarray(m, dtype=np.float32) / 255.0
    dist_in = distance_transform_edt(arr >= 0.5).astype(np.float32)
    rgb = np.zeros((im.height, im.width, 3), dtype=np.float32)
    rgb[:] = np.array(C.rgb('#1B1B24')[:3], dtype=np.float32)
    ink = (arr >= 0.5) & (dist_in <= 7 * SS)
    rgb[ink] = np.array(C.rgb('#0B0B10')[:3], dtype=np.float32)
    yy = np.mgrid[0:im.height, 0:im.width][0].astype(np.float32) / im.height
    lit = (arr >= 0.5) & (yy < 0.45) & (dist_in > 14 * SS)
    rgb[lit] = rgb[lit] * 0.55 + 255 * 0.45
    alpha = np.clip(arr * 1.5, 0, 1)
    out = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha * 255, 0, 255)]).astype(np.uint8)
    o = Image.fromarray(out, 'RGBA')
    d = ImageDraw.Draw(o)
    for (x0, y0, x1, y1) in ((0.18, 0.30, 0.34, 0.52), (0.56, 0.22, 0.72, 0.44)):
        d.arc([min(x0, x1) * o.width, min(y0, y1) * o.height,
               max(x0, x1) * o.width, max(y0, y1) * o.height],
              150, 300, fill=(255, 255, 255, 220), width=int(6 * SS))
    o = o.crop(o.getbbox())
    save(o, 'smoke_black.png')
    rec('SMOKE_BLACK', o, 'smoke_black.png', color='#1B1B24')
    log('  SMOKE SMOKE_BLACK     %.0fx%.0f display  #1B1B24 comic crash cloud'
        % (o.width / SS, o.height / SS))


def build_duotone_all():
    duotone('assets_norm/CL_MANGA_01.png', 'MANGA_CL_ORANGE', 'manga_cl_orange.png',
            M_ORANGE, '#FFE2C8')
    duotone('assets_norm/DS_MANGA_01.png', 'MANGA_DS_BLUE', 'manga_ds_blue.png',
            F_BLUE, '#CBDCFF')


# ------------------------------------------------ v2.11 Codex 5-slice pie disc (S21)
def build_pie_disc():
    """Codex's hand-drawn 5-slice stepped disc, de-pinked onto the locked palette.

    The plate was previously copied in from a one-off REPL run, so a clean rebuild of
    this file used to LOSE it (the build wipes v2/step2_assets/*.png first) and the AE
    builder then died on 'NO PLATE PIE_DISC_5SLICE'.  It is forged here instead:

      * crop to the ink bbox (1536x1024 source -> 1325x521), then LANCZOS down to
        1240x488 and centre it on the 1400x760 stage (the exact geometry the manifest's
        ``pos`` / ``ds_foot`` / ``cl_foot`` were measured against),
      * HSV-remap every red / pink / magenta / violet pixel into the locked five-colour
        set (Warm Orange #FF7A2F, Soft Apricot #FFA666, Sapphire Blue #2D6BFF, Sky Blue
        #66B2FF, Warm Cream-Gold #FFE08A) while KEEPING each pixel's value, so the
        hand-drawn shading and the extrusion gradients survive intact.
    """
    src_path = os.path.join(ROOT, 'assets', 'special', 'pie_disc_5slice_codex.png')
    if not os.path.exists(src_path):
        raise SystemExit('missing %s' % src_path)
    src = Image.open(src_path).convert('RGBA')
    bb = src.getchannel('A').getbbox()
    if bb is None:
        raise SystemExit('pie disc source has no ink')
    crop = src.crop(bb)
    before = PG.hot_px(crop)
    fit = crop.copy()
    fit.thumbnail((1240, 488), Image.LANCZOS)
    canvas = Image.new('RGBA', (PIE_DISC_W, PIE_DISC_H), (0, 0, 0, 0))
    canvas.alpha_composite(fit, ((PIE_DISC_W - fit.width) // 2,
                                 (PIE_DISC_H - fit.height) // 2))
    im = PG.remap_hot_to_locked(canvas)
    after = PG.hot_px(im)
    if after:
        raise SystemExit('pie disc still has %d pink/red/purple px' % after)
    save(im, 'pie_disc_5slice.png')
    rec('PIE_DISC_5SLICE', im, 'pie_disc_5slice.png', scale=100.0,
        pos=PIE_DISC_POS, ds_foot=PIE_DISC_DS_FOOT, cl_foot=PIE_DISC_CL_FOOT,
        pink_before=before, pink_after=after, source='assets/special/pie_disc_5slice_codex.png')
    log('  PIE DISC pie_disc_5slice.png %dx%d  source %dx%d -> crop %dx%d -> fit %dx%d  '
        'pink/red/purple %d -> %d px  (5 locked hues only)'
        % (im.width, im.height, src.width, src.height, crop.width, crop.height,
           fit.width, fit.height, before, after))


# ================================================================== 5. pie sequence
PIE_W, PIE_H = 1400, 760
PSS = 2                        # supersample factor (Lanczos back down)
PCX, PCY = 700.0, 380.0         # comp centre = AE anchor point of the pie layer
CY_BASE = 560.0                 # shared base plane of all three slabs
PRX, PRY = 520.0, 175.0         # footprint radii
PIE_LW = 4.0                    # comic outline width @1080p
JUMP = 18.0                     # extra comic jolt on the SPLIT_JOLT beat
PIE_POS = [960.0, 740.0]        # AE stage position of the pie comp (Fix 8: fall null)
PIE_ANCHOR = [PCX, PCY]
FPS = 24.0
PIE_F0, PIE_F1 = 831, 1077
DS_X, CL_X = 640.0, 1280.0      # stage-space stand points (director notes)

# draw order = back to front: left orange, right sapphire, front cream-gold (nearest last).
# Every slab is extruded by its OWN thickness, so the three top faces sit at
# three heights and the pie visibly undulates; all three share one base plane.
# v2.11: the three pink / purple / mint wedges are gone.  The pie is now built from the
# locked five-colour set - Warm Orange #FF7A2F, Soft Apricot #FFA666, Sapphire Blue
# #2D6BFF, Sky Blue #66B2FF, Warm Cream-Gold #FFE08A - with zero pink/red/purple.
WEDGES = [
    dict(name='orange',   top=M_ORANGE, side=M_ORANGE_DEEP, a0=125.0, a1=260.0,
         h_base=170.0, h_amp=34.0, h_ph=0.0),
    dict(name='sapphire', top=F_BLUE,   side=F_BLUE_DEEP,   a0=260.0, a1=385.0,
         h_base=185.0, h_amp=34.0, h_ph=4.188),
    dict(name='gold',     top=GOLD,     side=GOLD_DEEP,     a0=25.0,  a1=125.0,
         h_base=135.0, h_amp=28.0, h_ph=2.094),
]


def _ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) ** 3


def pie_heights(lf):
    """Per-slab extrusion thickness for local frame lf (orange, sapphire, gold)."""
    u = 0.15 + 0.85 * _ease_out(min(1.0, lf / 10.0))
    out = []
    for wd in WEDGES:
        hh = u * (wd['h_base']
                  + wd['h_amp'] * math.sin(2.0 * math.pi * lf / 56.0 + wd['h_ph']))
        if 81 <= lf <= 86:
            hh += JUMP * (1.0 - (lf - 81) / 6.0)
        out.append(hh)
    return out


def pie_anchor_for(lf):
    """Screen-space [ds_x, ds_y, cl_x, cl_y] where the two pairs of feet land."""
    hs = pie_heights(lf)
    top_y = PIE_POS[1] - PIE_ANCHOR[1]
    return [DS_X, top_y + (CY_BASE - 18.0 - hs[0]),
            CL_X, top_y + (CY_BASE - 18.0 - hs[1])]


def _h_surface(deg, hs):
    """Continuous top-surface thickness as a function of the footprint angle."""
    hm, hp, hu = hs[2], hs[0], hs[1]           # mint / pink / purple control keys
    d = np.where(deg < 75.0, deg + 360.0, deg)
    lo = d < 192.5
    mid = d < 322.5
    a0 = np.where(lo, 75.0, np.where(mid, 192.5, 322.5))
    a1 = np.where(lo, 192.5, np.where(mid, 322.5, 435.0))
    h0 = np.where(lo, hm, np.where(mid, hp, hu))
    h1 = np.where(lo, hp, np.where(mid, hu, hm))
    t = 0.5 - 0.5 * np.cos(np.pi * (d - a0) / (a1 - a0))
    return h0 + (h1 - h0) * t


def render_pie_frame(lf):
    """One frame of the undulating pseudo-3D pie (no turntable spin, ever).

    The three slabs share one base plane and one continuous wavy top surface:
    the extrusion thickness is a smooth periodic function of the footprint angle
    through the three per-wedge control values, so the top rim visibly undulates
    while the pastel wedges tile without a single seam gap.
    """
    import scipy.ndimage as _nd
    w, h = PIE_W * PSS, PIE_H * PSS
    hs = pie_heights(lf)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    X = xx / PSS
    Y = yy / PSS
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    alpha = np.zeros((h, w), dtype=np.float32)

    ex = (X - PCX) / PRX
    ey0 = (Y - CY_BASE) / PRY
    ang0 = (np.degrees(np.arctan2(ey0, ex)) + 360.0) % 360.0
    hh = _h_surface(ang0, hs)                  # surface height at this pixel
    ey1 = (Y + hh - CY_BASE) / PRY             # same pixel lifted onto that plane
    ang1 = (np.degrees(np.arctan2(ey1, ex)) + 360.0) % 360.0
    hh = _h_surface(ang1, hs)                  # fixed point: 2 iterations is plenty
    ey2 = (Y + hh - CY_BASE) / PRY
    rr2 = ex * ex + ey2 * ey2
    top = rr2 <= 1.0
    if not top.any():
        return Image.new('RGBA', (PIE_W, PIE_H), (0, 0, 0, 0))

    exc = np.clip(ex, -1.0, 1.0)
    ybot = CY_BASE + PRY * np.sqrt(np.maximum(0.0, 1.0 - exc * exc))
    col_has = top.any(axis=0)
    front = np.where(top, Y, -1.0).max(axis=0)
    wall = col_has[None, :] & (Y > front[None, :]) & (Y <= ybot)

    # --- extruded side wall (one continuous band along the front half)
    ex_col = ex[0]
    thick = np.maximum(1.0, ybot[0] - front)
    kk = np.clip((Y - front[None, :]) / thick[None, :], 0.0, 1.0)
    angf = (np.degrees(np.arctan2(np.sqrt(np.maximum(0.0, 1.0 - ex_col * ex_col)),
                                  ex_col)) + 360.0) % 360.0
    for wd in WEDGES:
        span = wd['a1'] - wd['a0']
        sec = (((angf - wd['a0']) % 360.0) <= span)[None, :]
        m = wall & sec
        if not m.any():
            continue
        base = np.array(C.rgb(wd['side'])[:3], dtype=np.float32)
        shade = 1.0 - 0.24 * kk
        for c in range(3):
            rgb[:, :, c] = np.where(m, np.clip(base[c] * shade, 0, 255), rgb[:, :, c])
        alpha = np.where(m, 1.0, alpha)

    # --- lit top faces, one pastel per wedge
    for wd in WEDGES:
        span = wd['a1'] - wd['a0']
        sec = ((ang1 - wd['a0']) % 360.0) <= span
        m = top & sec
        if not m.any():
            continue
        base = np.array(C.rgb(wd['top'])[:3], dtype=np.float32)
        lit = (1.0 + 0.10 * np.clip(1.0 - rr2, 0.0, 1.0)
               - 0.05 * np.clip(ey2 * 0.5, 0.0, 1.0))
        for c in range(3):
            rgb[:, :, c] = np.where(m, np.clip(base[c] * lit, 0, 255), rgb[:, :, c])
        alpha = np.where(m, 1.0, alpha)

    # --- crisp dark-plum comic outlines: wavy rim, base arc, three radial seams
    LW = PIE_LW * 0.5                          # radius in 1080p px
    solid = top | wall
    ink = top & ~_nd.binary_erosion(top, structure=np.ones((3, 3), dtype=bool),
                                    iterations=int(PIE_LW * PSS / 2))
    ink |= (np.abs(Y - ybot) <= LW) & wall
    for ang_s in (125.0, 260.0, 25.0):
        h_s = float(_h_surface(np.array([ang_s], dtype=np.float32), hs)[0])
        dxv, dyv = math.cos(math.radians(ang_s)), math.sin(math.radians(ang_s))
        px, py = PRX * dxv, PRY * dyv
        ln = math.hypot(px, py) + 1e-6
        ux, uy = px / ln, py / ln
        exx, eyy = X - PCX, Y - (CY_BASE - h_s)
        t = np.clip(exx * ux + eyy * uy, 0.0, ln)
        ink |= (np.hypot(exx - ux * t, eyy - uy * t) <= LW * 0.9) & solid
        if dyv > 0.05:                        # seam crossing the visible front wall
            ink |= (np.abs(X - (PCX + PRX * dxv)) <= LW * 0.9) & wall
    ink &= _nd.maximum_filter(solid, size=9)
    ink_rgb = np.array(C.rgb(INK)[:3], dtype=np.float32)
    for c in range(3):
        rgb[:, :, c] = np.where(ink, ink_rgb[c], rgb[:, :, c])
    alpha = np.where(ink, 1.0, alpha)

    out = np.dstack([np.clip(rgb, 0, 255),
                     np.clip(alpha * 255.0, 0, 255)]).astype(np.uint8)
    return Image.fromarray(out, 'RGBA').resize((PIE_W, PIE_H), Image.LANCZOS)


def verify_pie(n=247, anchors=None):
    """Alpha / content / foot-contact gate for the whole sequence."""
    frames = sorted(f for f in os.listdir(PIE) if f.lower().endswith('.png'))
    if len(frames) != n:
        raise SystemExit('pie sequence incomplete: %d/%d' % (len(frames), n))
    first = np.asarray(Image.open(os.path.join(PIE, frames[0])).getchannel('A'))
    mid = np.asarray(Image.open(os.path.join(PIE, frames[n // 2])).getchannel('A'))
    last = np.asarray(Image.open(os.path.join(PIE, frames[-1])).getchannel('A'))
    if first.max() < 180 or mid.max() < 200 or last.max() < 200:
        raise SystemExit('pie alpha gate failed: %d / %d / %d'
                         % (first.max(), mid.max(), last.max()))
    if int((first > 8).sum()) > int((mid > 8).sum()) * 0.75:
        raise SystemExit('pie unfold gate failed: frame 0 is not smaller than mid')
    # --- both pairs of feet must land ON the pie at f=880 and f=930
    if anchors is not None:
        for f in (880, 930):
            lf = f - PIE_F0
            arr = np.asarray(Image.open(os.path.join(PIE, 'pie_%04d.png' % lf))
                             .getchannel('A'))
            out = []
            for tag, sx, sy in (('DS', anchors[lf][0], anchors[lf][1]),
                                ('CL', anchors[lf][2], anchors[lf][3])):
                lx = int(round(sx - PIE_POS[0] + PIE_ANCHOR[0]))
                ly = int(round(sy - PIE_POS[1] + PIE_ANCHOR[1]))
                hit = int(arr[max(0, ly):ly + 18, lx - 4:lx + 5].max())
                if hit == 0:
                    raise SystemExit('pie foot gate failed: f=%d %s at (%d,%d) has no pie'
                                     % (f, tag, lx, ly))
                out.append('%s(%d,%d)=%d' % (tag, lx, ly, hit))
            log('  PIE foot gate OK: f=%d  %s  f=%d  %s'
                % (f, ' '.join(out), f, ' '.join(out)))
    log('  PIE sequence OK: %d frames %dx%d @ %d fps  f0-ink=%d mid-ink=%d last-ink=%d'
        % (n, PIE_W, PIE_H, FPS, int((first > 8).sum()), int((mid > 8).sum()),
           int((last > 8).sum())))


def build_pie():
    os.makedirs(PIE, exist_ok=True)
    # The sequence is pinned to PIE_F0..PIE_F1 (831..1077 = 247 frames, the 24 fps length the
    # AE builder asserts).  The S21 section window (831..1072) is 5 frames shorter because the
    # disc has already crashed out of frame by then - it must NOT drive the frame count.
    n = PIE_F1 - PIE_F0 + 1
    assert n == 247, n
    anchors = []
    for lf in range(n):
        im = render_pie_frame(lf)
        # v2.11: the anti-aliased SEAM between the Warm Orange and the Sapphire wedge blends
        # the two fills through a desaturated violet (hue ~250).  Re-map those handful of
        # edge pixels onto the locked palette so every pie frame is provably 0 px pink.
        im = PG.remap_hot_to_locked(im)
        im.save(os.path.join(PIE, 'pie_%04d.png' % lf), compress_level=6)
        anchors.append([round(v, 2) for v in pie_anchor_for(lf)])
        if lf % 20 == 0 or lf == n - 1:
            hs = pie_heights(lf)
            log('  PIE frame %3d/%d  h=%.0f/%.0f/%.0f  feet y=%.0f/%.0f'
                % (lf + 1, n, hs[0], hs[2], hs[1], anchors[-1][1], anchors[-1][3]))
    verify_pie(n, anchors)
    return anchors


def pie_meta(anchors=None):
    """Manifest block for the pie: geometry + per-frame foot anchors (screen space)."""
    if anchors is None:
        anchors = [[round(v, 2) for v in pie_anchor_for(lf)] for lf in range(247)]
    return dict(dir='v2/step2_assets/pie_seq', pattern='pie_%04d.png', count=247,
                w=PIE_W, h=PIE_H, fps=24, f0=PIE_F0, f1=PIE_F1,
                file='v2/step2_assets/pie_seq/pie_%04d.png',
                pos=PIE_POS, anchor=PIE_ANCHOR, cy_base=CY_BASE, rx=PRX, ry=PRY,
                feet_dy=CY_BASE - 18.0 - PIE_ANCHOR[1], anchors=anchors)


# ================================================================== main
def zero_pink_gate(pngs, pie_pngs):
    """v2.11 hard gate: not ONE red / pink / magenta / violet pixel in any Step 2 plate.

    The canonical character sprites (assets_norm) are NOT forged here - the pink in their
    canonical art (cheeks, the mandated magenta hair accent stripes) is untouched by this
    gate.  Everything this file draws, and the whole 247-frame pie, must be 0 px.
    """
    bad = []
    worst = []
    for f in list(pngs) + [os.path.join('pie_seq', f) for f in pie_pngs]:
        im = Image.open(os.path.join(OUT, f)).convert('RGBA')
        n = PG.hot_px(im)
        if n:
            bad.append((f, n))
        worst.append((n, f))
    worst.sort(reverse=True)
    log('  ZERO-PINK GATE: %d plates + %d pie frames scanned, %s'
        % (len(pngs), len(pie_pngs),
           'all clean (0 red/pink/magenta/violet px)' if not bad else repr(bad[:6])))
    log('  ZERO-PINK GATE window: hue >= 285 or <= 15 (sat>=0.28, val>=0.22) plus violet '
        '250..285 (sat>=0.45, val>=0.30); worst offenders %s'
        % ', '.join('%s=%d' % (f, n) for n, f in worst[:3]))
    if bad:
        raise SystemExit('ZERO-PINK GATE FAIL: %r' % (bad[:8],))
    return 0


def main():
    pie_only = '--pie-only' in sys.argv
    plates_only = '--plates-only' in sys.argv
    pie_verify = '--pie-verify' in sys.argv
    skip_pie = '--skip-pie-if-exists' in sys.argv
    os.makedirs(OUT, exist_ok=True)

    if pie_verify:
        verify_pie(247)
        man = json.load(open(MANIFEST, encoding='utf-8'))
        man['pie'] = pie_meta()
        with open(MANIFEST, 'w', encoding='utf-8') as f:
            json.dump(man, f, ensure_ascii=False, indent=2)
        log('MANIFEST pie block refreshed -> %s' % MANIFEST)
        return 0

    if '--sil-only' in sys.argv:
        build_silhouettes()
        man = json.load(open(MANIFEST, encoding='utf-8'))
        man['plates'].update(PLATES)
        with open(MANIFEST, 'w', encoding='utf-8') as f:
            json.dump(man, f, ensure_ascii=False, indent=2)
        log('MANIFEST silhouette block refreshed -> %s' % MANIFEST)
        return 0

    if not pie_only:
        for f in sorted(os.listdir(OUT)):
            if f.lower().endswith('.png'):
                os.remove(os.path.join(OUT, f))
        log('building 2x plates -> v2/step2_assets/  (AE scale %g%%)' % AE)

        all_text = [t[1] for t in HOLLOW_TABLE]
        all_text += ['Turing', 'Love', '\u00d7', 'Vocal & Poetry',
                     '\u30ca\u30ca\u30f2\u30a2\u30ab\u30ea', 'DAZING!!', 'is', '= ?',
                     '\u63a8\u7406', '\u6b7b\u5faa\u73af',
                     '\u8bf7\u63d0\u4f9b\u5f15\u7528\u6765\u6e90\uff01',
                     '\u660e\u660e\u7edd\u5927\u591a\u6570\u7684']
        for b in SPEC['pie_beats']:
            for k in ('top', 'bot'):
                if b.get(k):
                    all_text.append(b[k])
        for key, _n, lines in (('1', 0, ['Guest Vocal:  Sou',
                                        'Music & Words:  \u30ca\u30e6\u30bf\u30f3\u661f\u4eba']),
                               ('2', 0, ['Illustration:  GPT\u5a18 (Codex)',
                                         'Movie:  DeepSeek\u5a18 (dsh)']),
                               ('3', 0, ['Director & Script:  Gemini\u5a18',
                                         'Original Art:  \u5bfa\u7530\u3066\u3089 / \u91ce\u826f\u3044\u306c'])):
            all_text += lines
        all_text += ['\u5ba2\u89c2\uff1f', '\u4e3b\u89c2\uff1f', 'AI Love\uff1f', 'You Know\uff1f',
                     'DeepSeek\u5a18 \u00d7 Claude\u5a18']
        missing = C.audit_text(all_text, 'step2 v2 typography')
        log('FONT COVERAGE: %d strings, missing glyphs = %d' % (len(all_text), len(missing)))
        log('')

        build_clouds()
        build_icons()
        build_duotone_all()
        build_cards()
        build_board()
        build_chalk()
        build_hollow_plates()
        build_pie_lyrics()
        build_orig_crops()
        build_shadows()
        build_bubbles()
        build_silhouettes()
        build_doodles()
        build_paper()
        build_bars()
        build_banner_plates()
        build_pie_disc()
        build_smoke_black()
        build_daze()
        build_puff()

    pie_anchors = None
    if not plates_only:
        have_pie = sorted(f for f in os.listdir(PIE)
                          if f.lower().endswith('.png')) if os.path.isdir(PIE) else []
        if skip_pie and len(have_pie) == 247:
            log('')
            log('PIE SEQ SKIP: all 247 frames already exist -> verify only')
            verify_pie(247)
        else:
            log('')
            log('rendering 247-frame 24 fps pseudo-3D undulating pie (2x -> LANCZOS) ...')
            pie_anchors = build_pie()

    if pie_only or plates_only:
        # keep the existing manifest intact, only refresh the pie block
        if os.path.exists(MANIFEST):
            man = json.load(open(MANIFEST, encoding='utf-8'))
        else:
            man = {'meta': {}, 'plates': {}}
        man['pie'] = pie_meta(pie_anchors)
        if pie_only:
            man['plates'] = man.get('plates') or PLATES
        else:
            man['plates'] = PLATES
        with open(MANIFEST, 'w', encoding='utf-8') as f:
            json.dump(man, f, ensure_ascii=False, indent=2)
        log('MANIFEST -> v2/step2_assets_manifest.json')
        return 0

    pngs = sorted(f for f in os.listdir(OUT) if f.lower().endswith('.png'))
    bad = []
    for f in pngs:
        im = Image.open(os.path.join(OUT, f))
        if im.mode != 'RGBA':
            bad.append((f, im.mode))
            continue
        if im.getbbox() is None:
            bad.append((f, 'empty'))
            continue
        mx = im.getchannel('A').getextrema()[1]
        # shadow plates are tinted-alpha crops on purpose (a=90/95), so they are held
        # to a translucent band instead of the opaque-ink rule used by every other plate
        if f.lower().startswith('sh_'):
            if not (40 <= mx <= 200):
                bad.append((f, 'shadow alpha %d' % mx))
        elif mx < 200:
            bad.append((f, 'max alpha %d' % mx))
    pie_pngs = sorted(os.listdir(PIE))
    log('')
    log('FILE GATE: %d plates + %d pie frames, %s'
        % (len(pngs), len(pie_pngs),
           'OK (RGBA, ink present)' if not bad else repr(bad)))
    if bad:
        raise SystemExit('asset gate failed: %r' % (bad,))
    if len(pie_pngs) != 247:
        raise SystemExit('pie sequence incomplete: %d' % len(pie_pngs))
    zero_pink_gate(pngs, pie_pngs)

    man = {
        'meta': dict(slice='step2_v2', ss=SS, ae_scale=AE, fps=META['fps'],
                     total_frames=META['total_frames'], width=W, height=H,
                     generated=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                     font_sc=C.FONT_SC, font_jp=C.FONT_JP, weight=C.WEIGHT,
                     pie='pseudo-3D undulating 3-wedge pie, 247 frames @24fps, 2x LANCZOS'),
        'plates': PLATES,
        'pie': pie_meta(pie_anchors),
    }
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    log('MANIFEST -> v2/step2_assets_manifest.json (%d bytes, %d plates)'
        % (os.path.getsize(MANIFEST), len(PLATES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
