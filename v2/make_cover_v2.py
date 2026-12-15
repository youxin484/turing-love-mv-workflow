#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - 1920x1080 official-style MV cover (Claude-niang x DeepSeek-niang).

Recreates the exact composition of the YouTube thumbnail `orig_yt_cover.jpg` with our two
canonical chibi sprites and the LOCKED Sapphire Blue #2D6BFF x Warm Orange #FF7A2F x Warm
Amber #FFB338 palette (ZERO PINK).

  * Base      : #FAFBFD, forged at 3840x2160 (SS=2) then LANCZOS -> 1920x1080
  * Geometry  : big pastel circle (1340,440,r510), left diagonal triangle, top-left blue
                block, -45 deg sapphire hatch band (x 1000..1920 / y 460..740) and two white
                geodesic "molecule" lattices (subtle 700,180 / crisp 1215,800)
  * Frame     : thin inset 5px frame, two-tone split at x=960 (orange on Claude's side,
                sapphire on DeepSeek's side) - drawn UNDER the characters so the ahoge pops
                in front of the top border line, exactly like the reference.
  * Characters: assets_norm/CL_Q01_WINK.png + DS_Q01_WINK.png, giant close-up crops with the
                eyes on one horizontal line (y = 418), cropped by the canvas at the waist.
  * Title     : vertical 图灵之恋, 4 glyphs, alternating orange / amber / sapphire / orange,
                each with a pure-white 12px inner rim and a sapphire 6px outer outline.

Outputs
    out/turing_love_v2_cover_1080p.png   1920x1080 lossless
    out/turing_love_v2_cover_1080p.jpg   1920x1080 q95 4:4:4
    v2/compare_cover_v2_vs_orig.jpg      orig 960x540 | v2 960x540

Gates
    pinkgate.pink_px(cover) == 0 ;  title/character overlap == 0 ;  eye alignment == 0 px
"""
import json
import math
import os
import sys
from datetime import datetime

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, _HERE)

import numpy as np                                                  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter                        # noqa: E402

import common as C                                                   # noqa: E402
import pinkgate                                                      # noqa: E402

# --------------------------------------------------------------------------- paths
ORIG = (r'<USER_HOME>\.gemini\antigravity\brain'
        r'\a92bdd96-c4cc-47c5-a605-91831bb27eaf\scratch\orig_yt_cover.jpg')
OUT_PNG = os.path.join(ROOT, 'out', 'turing_love_v2_cover_1080p.png')
OUT_JPG = os.path.join(ROOT, 'out', 'turing_love_v2_cover_1080p.jpg')
CMP_JPG = os.path.join(_HERE, 'compare_cover_v2_vs_orig.jpg')
AUDIT_JPG = os.path.join(_HERE, '_cover_v2_audit.jpg')
LOG_PATH = os.path.join(_HERE, 'make_cover_v2_log.txt')
MANI_PATH = os.path.join(_HERE, 'cover_v2_manifest.json')

CL_SRC = os.path.join(ROOT, 'assets_norm', 'CL_Q01_WINK.png')
DS_SRC = os.path.join(ROOT, 'assets_norm', 'DS_Q01_WINK.png')

# --------------------------------------------------------------------------- rule
W, H = 1920, 1080
SS = 2                            # forge scale -> 3840 x 2160, LANCZOS down
CW, CH = W * SS, H * SS

BG = '#FAFBFD'
SKY = '#5BB8FF'
AQUA = '#7CD4E8'
APRICOT = '#FFD0A8'
TRI_APRICOT = '#FFD4B0'
TRI_SKY = '#BFD8FF'
PERIWINKLE = '#9BB8FF'
HATCH = '#6FA0FF'
SAPPHIRE = '#2D6BFF'
ORANGE = '#FF7A2F'
AMBER = '#FFB338'
GOLD = '#FFB02E'
WHITE = '#FFFFFF'

# --------------------------------------------------------------------------- layout
FRAME = dict(x0=54, y0=26, x1=1866, y1=1054, w=5)
CIRCLE = dict(cx=1340.0, cy=440.0, r=510.0)
TRI = [(0.0, 120.0), (960.0, 520.0), (180.0, 1080.0)]
BLOCK = dict(x0=0.0, y0=80.0, x1=310.0, y1=370.0,
             stops=[(0.0, PERIWINKLE), (1.0, '#B4C8FF')])
BAND = dict(x0=1000.0, y0=460.0, x1=1920.0, y1=740.0, period=34.0, line=7.0)
CUBE_A = dict(cx=690.0, cy=185.0, r=168.0, alpha=0.58, tint=(255, 255, 255))
CUBE_B = dict(cx=1218.0, cy=800.0, r=205.0, alpha=0.95, tint=(255, 255, 255))

TITLE = dict(x=960.0, top=60.0, bottom=1020.0, gap=44.0)
TITLE_CHARS = [('图', ORANGE), ('灵', GOLD), ('之', SAPPHIRE), ('恋', ORANGE)]
TITLE_WHITE_W = 12.0              # display px, pure white inner rim
TITLE_BLUE_W = 6.0                # display px, sapphire outer outline

EYE_Y = 418.0                     # both eye lines land here (spec 410..440)
#                file          xc     s      top-ink-row  eye-row  anchor
SPRITES = [dict(tag='CL', src=CL_SRC, xc=416.0, s=1.284, top_row=180.0, eye_row=462.0,
                head_y=56.0),
           dict(tag='DS', src=DS_SRC, xc=1484.0, s=1.210, top_row=115.0, eye_row=440.0,
                head_y=None)]

REPORT = []


def log(s=''):
    print(s)
    REPORT.append(s)


# =============================================================== colour / coverage
def rgb01(h):
    h = h.lstrip('#')
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], np.float32) / 255.0


def mix_stops(t, stops):
    t = np.clip(t, 0.0, 1.0)
    ps = [float(s[0]) for s in stops]
    cols = [rgb01(s[1]) for s in stops]
    out = np.empty(t.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(t, ps, [v[c] for v in cols])
    return out


def grids(x0, y0, x1, y1):
    """pixel-centre coordinates in DISPLAY units"""
    xs = ((np.arange(x0, x1, dtype=np.float32) + 0.5) / SS)[None, :]
    ys = ((np.arange(y0, y1, dtype=np.float32) + 0.5) / SS)[:, None]
    return xs, ys


def cov_step(d):
    """signed distance (display px, + inside) -> analytic 1/2x-pixel coverage"""
    return np.clip(d * SS + 0.5, 0.0, 1.0)


def box_pts(pts, pad=6.0):
    """polygon in DISPLAY coords -> 2x pixel box"""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = int(math.floor((min(xs) - pad) * SS))
    y0 = int(math.floor((min(ys) - pad) * SS))
    x1 = int(math.ceil((max(xs) + pad) * SS))
    y1 = int(math.ceil((max(ys) + pad) * SS))
    return (max(0, x0), max(0, y0), min(CW, x1), min(CH, y1))


def paint(out, box, cov, alpha=1.0, hexcol=None, stops=None, p0=None, p1=None):
    x0, y0, x1, y1 = box
    if x1 <= x0 or y1 <= y0:
        return
    a = np.clip(cov * alpha, 0.0, 1.0)[..., None]
    if stops is None:
        col = np.asarray(rgb01(hexcol), np.float32)
    else:
        xs, ys = grids(x0, y0, x1, y1)
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        den = float(dx * dx + dy * dy)
        t = ((xs - p0[0]) * dx + (ys - p0[1]) * dy) / den
        col = mix_stops(t, stops)
    reg = out[y0:y1, x0:x1]
    out[y0:y1, x0:x1] = reg * (1.0 - a) + col * a


def cov_circle(box, cx, cy, r):
    x0, y0, x1, y1 = box
    xs, ys = grids(x0, y0, x1, y1)
    d = r - np.hypot(xs - cx, ys - cy)
    return cov_step(d)


def cov_rect(box, x0, y0, x1, y1):
    bx0, by0, bx1, by1 = box
    xs, ys = grids(bx0, by0, bx1, by1)
    return cov_step(np.minimum(xs - x0, x1 - xs)) * cov_step(np.minimum(ys - y0, y1 - ys))


def cov_poly(box, pts):
    """convex polygon, signed inside distance"""
    bx0, by0, bx1, by1 = box
    xs, ys = grids(bx0, by0, bx1, by1)
    area = 0.0
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        area += ax * by - bx * ay
    area *= 0.5
    d = None
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        ln = math.hypot(ex, ey)
        # outward normal
        nx, ny = (ey, -ex) if area > 0 else (-ey, ex)
        dist = ((xs - ax) * nx + (ys - ay) * ny) / ln
        dd = -dist
        d = dd if d is None else np.minimum(d, dd)
    return cov_step(d)


def cov_stripes(box, period, width, phase=0.0):
    """-45 deg lines (constant x+y), clipped to box"""
    bx0, by0, bx1, by1 = box
    xs, ys = grids(bx0, by0, bx1, by1)
    u = xs + ys
    frac = np.mod(u - phase + period * 0.5, period) - period * 0.5
    return cov_step(width * 0.5 - np.abs(frac))


# =============================================================== geodesic lattice
def geodesic(subdiv=1):
    t = (1.0 + 5.0 ** 0.5) / 2.0
    base = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
            (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
             (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
             (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    verts = [np.array(p, np.float64) / np.linalg.norm(p) for p in base]
    for _ in range(subdiv):
        cache = {}

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k in cache:
                return cache[k]
            m = verts[a] + verts[b]
            m = m / np.linalg.norm(m)
            verts.append(m)
            cache[k] = len(verts) - 1
            return cache[k]

        nf = []
        for (a, b, c) in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    edges = set()
    for (a, b, c) in faces:
        for e in ((a, b), (b, c), (c, a)):
            edges.add((min(e), max(e)))
    return verts, sorted(edges)


def rot_matrix(rx, ry, rz):
    ax, ay, az = [math.radians(v) for v in (rx, ry, rz)]
    Rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
    Ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
    Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def lattice_plate(cube, rot=(16.0, -26.0, -10.0), subdiv=1):
    """white geodesic 'molecule' ball -> RGBA plate (2x)"""
    verts, edges = geodesic(subdiv)
    M = rot_matrix(*rot)
    p3 = [M @ v for v in verts]
    R, alpha, tint = cube['r'], cube['alpha'], cube['tint']
    size = int(round(2.0 * R * SS * 1.10))
    plate = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(plate)
    c2 = size / 2.0
    sc = R * SS * 0.90

    def proj(p):
        f = 1.0 / (1.0 - 0.10 * p[2])
        return (c2 + p[0] * sc * f, c2 - p[1] * sc * f)

    seg = []
    for (a, b) in edges:
        z = (p3[a][2] + p3[b][2]) * 0.5
        seg.append((z, a, b))
    seg.sort(key=lambda s: s[0])
    w_line = 10.5 * SS
    for (z, a, b) in seg:
        k = (z + 1.0) * 0.5                 # 0 back .. 1 front
        aa = int(round(255 * alpha * (0.28 + 0.72 * k)))
        if aa <= 3:
            continue
        pa, pb = proj(p3[a]), proj(p3[b])
        wd = w_line * (0.62 + 0.38 * k)
        d.line([pa, pb], fill=tint + (aa,), width=int(round(wd)))
        r = wd * 0.5
        for p in (pa, pb):
            d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=tint + (aa,))
    for i, p in enumerate(p3):
        k = (p[2] + 1.0) * 0.5
        aa = int(round(255 * alpha * (0.30 + 0.70 * k)))
        if aa <= 3:
            continue
        px, py = proj(p)
        r = (6.0 + 4.0 * k) * SS
        d.ellipse([px - r, py - r, px + r, py + r], fill=tint + (aa,))
    plate = plate.filter(ImageFilter.GaussianBlur(1.1))
    return plate


# =============================================================== background
def build_background():
    out = np.empty((CH, CW, 3), np.float32)
    out[:] = rgb01(BG)

    # ---- 1. big pastel circle -------------------------------------------------
    c = CIRCLE
    box = box_pts([(c['cx'] - c['r'], c['cy'] - c['r']), (c['cx'] + c['r'], c['cy'] + c['r'])], 4)
    cov = cov_circle(box, c['cx'], c['cy'], c['r'])
    paint(out, box, cov, alpha=0.66,
          stops=[(0.0, SKY), (0.46, AQUA), (1.0, APRICOT)],
          p0=(900.0, -90.0), p1=(1900.0, 960.0))

    # ---- 2. left diagonal triangle -------------------------------------------
    box = box_pts(TRI, 4)
    cov = cov_poly(box, TRI)
    paint(out, box, cov, alpha=0.58,
          stops=[(0.0, TRI_APRICOT), (1.0, TRI_SKY)],
          p0=(90.0, 120.0), p1=(400.0, 1040.0))

    # ---- 3. periwinkle block, top-left ---------------------------------------
    b = BLOCK
    box = box_pts([(b['x0'], b['y0']), (b['x1'], b['y1'])], 4)
    cov = cov_rect(box, b['x0'], b['y0'], b['x1'], b['y1'])
    paint(out, box, cov, alpha=0.70, stops=b['stops'],
          p0=(0.0, 0.0), p1=(b['x1'], b['y1']))

    # ---- 4. -45 deg hatch band ------------------------------------------------
    bd = BAND
    box = box_pts([(bd['x0'], bd['y0']), (bd['x1'], bd['y1'])], 4)
    cov = cov_stripes(box, bd['period'], bd['line'], phase=0.0)
    cov = cov * cov_rect(box, bd['x0'], bd['y0'], bd['x1'], bd['y1'])
    paint(out, box, cov, alpha=0.55, hexcol=HATCH)
    return out


# =============================================================== frame
def build_frame():
    x0, y0, x1, y1, w = FRAME['x0'], FRAME['y0'], FRAME['x1'], FRAME['y1'], FRAME['w']
    full = (0, 0, CW, CH)
    cov = np.clip(cov_rect(full, x0, y0, x1, y1)
                  - cov_rect(full, x0 + w, y0 + w, x1 - w, y1 - w), 0.0, 1.0)
    plate = np.zeros((CH, CW, 3), np.float32)
    plate[:] = rgb01(ORANGE)
    xs = ((np.arange(CW, dtype=np.float32) + 0.5) / SS)[None, :, None]
    plate = np.where(xs >= TITLE['x'], rgb01(SAPPHIRE), plate)
    rgba = np.dstack([plate, cov[..., None]]).astype(np.float32)
    return Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA')


# =============================================================== characters
def hsv2rgb(h, s, v):
    hh = np.mod(h, 360.0) / 60.0
    i = np.floor(hh).astype(np.int32) % 6
    f = hh - np.floor(hh)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [v, q, p, p, t, v])
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [t, v, v, q, p, p])
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [p, p, t, v, v, q])
    return np.dstack([r, g, b])


def de_pink(im, tag):
    """hue-shift the pink/magenta band AND the dark red shadows onto warm orange, keep V.

    Two windows are remapped on the sprite itself (before it is ever composited):
      * pinkgate.pink_mask  - the exact v2/pinkgate.py gate window (hue 315..350, sat >= .40);
        on the canonical chibi this only catches the anti-aliased edge of Claude-niang's warm
        pink hair-highlight block (AGENTS.md 2.1), never its body - verified 1:1, no fringe.
      * dark red / crimson  - hue >= 340 or <= 14, 0.28 <= V < 0.62, opaque only: the deep
        shadow inside DeepSeek-niang's open mouth.  That pixel sits *outside* the gate at hue
        353.9, but q95 4:2:0 chroma noise tipped it over the 350 deg edge (measured 3 px), so
        it is pulled onto the locked orange up-front and the JPG re-check stays at 0.
    """
    arr = np.asarray(im.convert('RGBA')).astype(np.float32) / 255.0
    rgb, al = arr[:, :, :3], arr[:, :, 3]
    rgb8 = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, s, v = pinkgate._hsv(rgb8)
    m1 = pinkgate.pink_mask(rgb8, (al * 255).astype(np.uint8))
    m2 = ((s >= 0.35) & (v >= 0.28) & (v < 0.62) & ((h >= 340.0) | (h <= 14.0))
          & (al > 0.85))
    m = m1 | m2
    n1, n2 = int(m1.sum()), int(m2.sum())
    n = int(m.sum())
    if n:
        th = 21.6
        h = np.where(m, th, h)
        s = np.where(m, np.maximum(s, 0.58), s)
        rgb = np.where(m[..., None], hsv2rgb(h, s, v), rgb)
    out = np.dstack([np.clip(rgb, 0, 1), al])
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), 'RGBA'), n1 + n2


def build_characters():
    imgs = []
    for sp in SPRITES:
        src = Image.open(sp['src']).convert('RGBA')
        side = max(src.width, src.height)
        new = int(round(side * sp['s'] * SS))
        big = src.resize((new, new), Image.LANCZOS)
        big, npink = de_pink(big, sp['tag'])
        s = sp['s']
        if sp['head_y'] is None:                       # anchor by the eye line only
            oy = EYE_Y - sp['eye_row'] * s
        else:
            oy = sp['head_y'] - sp['top_row'] * s
        ox = sp['xc'] - (side * 0.5) * s
        px, py = int(round(ox * SS)), int(round(oy * SS))
        sp['ox'], sp['oy'] = ox, oy
        sp['paste'] = (px, py)
        sp['img'] = big
        sp['pink_removed'] = npink
        bb = big.getbbox()
        sp['disp_bbox'] = (round(ox + bb[0] / SS, 1), round(oy + bb[1] / SS, 1),
                           round(ox + bb[2] / SS, 1), round(oy + bb[3] / SS, 1))
        imgs.append(big)
        log('  sprite %-2s  scale %.3f  paste %s  -> display x %.1f..%.1f  y %.1f..%.1f  '
            'pink remapped %d px'
            % (sp['tag'], s, sp['paste'], sp['disp_bbox'][0], sp['disp_bbox'][2],
               sp['disp_bbox'][1], sp['disp_bbox'][3], npink))
    return imgs


# =============================================================== title
def render_glyph(ch, F, fill, white_w, blue_w):
    pad = int(F * 1.15)
    size = pad * 2
    tile = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    f = C.font(C.fam_for(ch), F)
    c = pad
    d.text((c, c), ch, font=f, anchor='mm', fill=fill,
           stroke_width=int(round(blue_w + white_w)), stroke_fill=SAPPHIRE)
    d.text((c, c), ch, font=f, anchor='mm', fill=WHITE,
           stroke_width=int(round(white_w)), stroke_fill=WHITE)
    d.text((c, c), ch, font=f, anchor='mm', fill=fill)
    ink = Image.new('L', (size, size), 0)
    ImageDraw.Draw(ink).text((c, c), ch, font=f, anchor='mm', fill=255, stroke_width=0)
    return tile, ink.getbbox()


def build_title():
    """vertical 图灵之恋 column, ink from y=60 to 1020, x centred on 960."""
    C.audit_text([t for t, _ in TITLE_CHARS], 'cover title')
    gap = TITLE['gap']
    span = TITLE['bottom'] - TITLE['top']
    n = len(TITLE_CHARS)

    def heights(F):
        hh = []
        for ch, _ in TITLE_CHARS:
            _, bb = render_glyph(ch, int(F), ORANGE, TITLE_WHITE_W * SS, TITLE_BLUE_W * SS)
            hh.append((bb[3] - bb[1]) / SS)
        return hh

    lo, hi = 260.0, 780.0
    for _ in range(28):
        mid = (lo + hi) * 0.5
        tot = sum(heights(int(mid))) + gap * (n - 1)
        if tot > span:
            hi = mid
        else:
            lo = mid
    F = int(round(lo))
    hs = heights(F)
    tot = sum(hs) + gap * (n - 1)
    log('  title font %d (2x) = %.1f display | ink heights %s | stack %.1f px '
        '(target %.1f)' % (F, F / SS, ['%.1f' % h for h in hs], tot, span))

    plate = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    y = TITLE['top']
    boxes = []
    for (ch, fill), h in zip(TITLE_CHARS, hs):
        tile, bb = render_glyph(ch, F, fill, TITLE_WHITE_W * SS, TITLE_BLUE_W * SS)
        ink_h = (bb[3] - bb[1]) / SS
        ink_cx_2x = (bb[0] + bb[2]) * 0.5
        # ink top -> y ; ink centre x -> 960
        dx = TITLE['x'] * SS - ink_cx_2x
        dy = y * SS - bb[1]
        plate.alpha_composite(tile, (int(round(dx)), int(round(dy))))
        boxes.append(dict(ch=ch, fill=fill, y_top=round(y, 1), y_bot=round(y + ink_h, 1)))
        y += ink_h + gap
    log('  title ink %.1f..%.1f  (4 glyphs, gap %.0f)' % (TITLE['top'], y - gap, gap))
    return plate, boxes


def clean_pink(im, tag='plate'):
    """final 1920-level touch-up: pull the whole rose/red edge of the wheel onto warm orange.

    The window is deliberately WIDER than pinkgate.pink_mask (315..350) - it also covers
    350..360 so that JPEG chroma noise cannot nudge a warm shadow pixel back over the
    hue-350 boundary of the gate (that is exactly what happened with the deep shadow inside
    DeepSeek-niang's mouth at hue 353.9 -> 350.0 after q95 encoding).
    """
    rgb = np.asarray(im.convert('RGB')).astype(np.float32) / 255.0
    rgb8 = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, s, v = pinkgate._hsv(rgb8)
    m = (h >= 315.0) & (h < 360.5) & (s >= 0.45) & (v >= 0.12)
    n = int(m.sum())
    if n:
        ys, xs = np.nonzero(m)
        log('  pink cleanup (%s): %d px e.g. %s'
            % (tag, n, list(zip(xs[:6].tolist(), ys[:6].tolist()))))
        h = np.where(m, 21.6, h)
        s = np.where(m, np.maximum(s, 0.58), s)
        rgb = np.where(m[..., None], hsv2rgb(h, s, v), rgb)
    return Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB'), n


# =============================================================== main
def main():
    t0 = datetime.now()
    log('=== Turing Love v2 - 1080p official MV cover ===')
    log('  forge %dx%d (SS=%d) -> %dx%d LANCZOS' % (CW, CH, SS, W, H))

    bg = build_background()
    img = Image.fromarray((np.clip(bg, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB').convert('RGBA')
    del bg

    for cube, rot, name in ((CUBE_A, (16.0, -26.0, -10.0), 'A subtle'),
                            (CUBE_B, (12.0, 34.0, 18.0), 'B crisp')):
        pl = lattice_plate(cube, rot=rot)
        px = int(round(cube['cx'] * SS - pl.width / 2.0))
        py = int(round(cube['cy'] * SS - pl.height / 2.0))
        img.alpha_composite(pl, (px, py))
        log('  lattice %s  centre (%.0f,%.0f) r=%.0f  plate %dx%d @ %s'
            % (name, cube['cx'], cube['cy'], cube['r'], pl.width, pl.height, (px, py)))

    frame = build_frame()
    img.alpha_composite(frame)
    log('  frame %d..%d x %d..%d  stroke %d  split at x=%.0f (orange|sapphire)'
        % (FRAME['x0'], FRAME['x1'], FRAME['y0'], FRAME['y1'], FRAME['w'], TITLE['x']))

    # --- characters
    build_characters()
    for sp in SPRITES:
        img.alpha_composite(sp['img'], sp['paste'])

    # --- title
    title, boxes = build_title()
    img.alpha_composite(title)

    # --- gates on the 2x composite
    char_mask = Image.new('L', (CW, CH), 0)
    for sp in SPRITES:
        layer = Image.new('L', (CW, CH), 0)
        layer.paste(sp['img'].getchannel('A'), sp['paste'])
        char_mask = Image.fromarray(np.maximum(np.asarray(char_mask), np.asarray(layer)))
    tm = np.asarray(title.getchannel('A'))
    cm = np.asarray(char_mask)
    overlap = int(((tm > 32) & (cm > 32)).sum())
    tmask_rows = np.nonzero((tm > 32).any(axis=1))[0]
    tmask_cols = np.nonzero((tm > 32).any(axis=0))[0]
    tb = (tmask_cols.min() / SS, tmask_rows.min() / SS, tmask_cols.max() / SS, tmask_rows.max() / SS)
    log('  title bbox (with rims)  x %.1f..%.1f  y %.1f..%.1f'
        % (tb[0], tb[2], tb[1], tb[3]))
    log('  GATE title x character overlap pixels : %d' % overlap)

    # --- downsample
    cover = img.convert('RGB').resize((W, H), Image.LANCZOS)
    cover, npink_fix = clean_pink(cover, 'cover 1920')
    os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
    cover.save(OUT_PNG, optimize=True)
    cover.save(OUT_JPG, quality=95, subsampling=0, optimize=True)

    # --- gates on the delivered plate
    png = Image.open(OUT_PNG)
    jpg = Image.open(OUT_JPG)
    pink_png = pinkgate.pink_px(png)
    pink_jpg = pinkgate.pink_px(jpg)
    hot_png = pinkgate.hot_px(png)
    log('  OUTPUT png %dx%d %d B' % (png.width, png.height, os.path.getsize(OUT_PNG)))
    log('  OUTPUT jpg %dx%d q95 4:4:4 %d B' % (jpg.width, jpg.height, os.path.getsize(OUT_JPG)))
    log('  GATE pinkgate.pink_px(png) = %d   pink_px(jpg) = %d   (hot_px png = %d)'
        % (pink_png, pink_jpg, hot_png))
    if pink_png or pink_jpg:
        raise SystemExit('PINK GATE FAILED')

    # --- eye alignment / clearances
    eye = {}
    for sp in SPRITES:
        eye[sp['tag']] = sp['oy'] + sp['eye_row'] * sp['s']
        log('  eyes %-2s -> display y %.1f' % (sp['tag'], eye[sp['tag']]))
    clr_l = tb[0] - SPRITES[0]['disp_bbox'][2]
    clr_r = SPRITES[1]['disp_bbox'][0] - tb[2]
    log('  clearance  CL right %.1f | title left %.1f  = %.1f px'
        % (SPRITES[0]['disp_bbox'][2], tb[0], clr_l))
    log('  clearance  title right %.1f | DS left %.1f  = %.1f px'
        % (tb[2], SPRITES[1]['disp_bbox'][0], clr_r))

    # --- hard gates
    gates = []
    if overlap:
        gates.append('title x character overlap = %d px (must be 0)' % overlap)
    if abs(eye['CL'] - eye['DS']) > 1.0:
        gates.append('eye lines %.2f / %.2f are not aligned' % (eye['CL'], eye['DS']))
    for tag, y in eye.items():
        if not 410.0 <= y <= 440.0:
            gates.append('%s eye line %.1f outside 410..440' % (tag, y))
    if min(clr_l, clr_r) < 10.0:
        gates.append('title/character breathing space %.1f / %.1f px < 10 px' % (clr_l, clr_r))
    if not (abs(tb[0] - 836.5) < 12 and abs(tb[2] - 1083.5) < 12):
        gates.append('title column drifted off x=960: %r' % (tb,))
    if abs(TITLE['top'] - 60.0) > 3 or abs(boxes[-1]['y_bot'] - 1020.0) > 3:
        gates.append('title ink span %.1f..%.1f (spec 60..1020)'
                     % (TITLE['top'], boxes[-1]['y_bot']))
    if gates:
        raise SystemExit('COVER GATE FAILED: ' + ' | '.join(gates))
    log('  ALL GEOMETRY GATES PASS')

    make_compare()
    make_audit(cover, tb, boxes)

    # --- manifest
    mani = dict(
        generated=t0.isoformat(timespec='seconds'),
        outputs=dict(png=os.path.relpath(OUT_PNG, ROOT).replace('\\', '/'),
                     jpg=os.path.relpath(OUT_JPG, ROOT).replace('\\', '/'),
                     compare=os.path.relpath(CMP_JPG, ROOT).replace('\\', '/')),
        palette=dict(bg=BG, sapphire=SAPPHIRE, orange=ORANGE, amber=AMBER, gold=GOLD,
                     sky=SKY, aqua=AQUA, apricot=APRICOT),
        layout=dict(frame=FRAME, circle=CIRCLE, triangle=TRI, block=BLOCK, band=BAND,
                    title=TITLE, eye_y=EYE_Y),
        sprites=[dict(tag=s['tag'], scale=round(s['s'], 4), xc=s['xc'],
                      eye_y=round(s['oy'] + s['eye_row'] * s['s'], 1),
                      bbox=[round(v, 1) for v in s['disp_bbox']],
                      pink_remapped=s['pink_removed']) for s in SPRITES],
        title=dict(glyphs=boxes, bbox=[round(v, 1) for v in tb],
                   white_rim=TITLE_WHITE_W, blue_outline=TITLE_BLUE_W),
        gates=dict(pink_px_png=pink_png, pink_px_jpg=pink_jpg, hot_px_png=hot_png,
                   pink_touchup_px=npink_fix, title_char_overlap_px=overlap),
    )
    with open(MANI_PATH, 'w', encoding='utf-8') as f:
        json.dump(mani, f, ensure_ascii=False, indent=2)

    log('  LOG %s' % LOG_PATH)
    with open(LOG_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(REPORT) + '\n')
    log('DONE in %.1fs' % (datetime.now() - t0).total_seconds())


def make_compare():
    orig = Image.open(ORIG).convert('RGB').resize((960, 540), Image.LANCZOS)
    ours = Image.open(OUT_JPG).convert('RGB').resize((960, 540), Image.LANCZOS)
    sheet = Image.new('RGB', (1920, 540), (255, 255, 255))
    sheet.paste(orig, (0, 0))
    sheet.paste(ours, (960, 0))
    ImageDraw.Draw(sheet).line([(959, 0), (959, 539)], fill=(24, 24, 30), width=2)
    sheet.save(CMP_JPG, quality=95, subsampling=0, optimize=True)
    log('  OUTPUT compare %dx%d %d B (orig 960x540 | v2 960x540)'
        % (sheet.width, sheet.height, os.path.getsize(CMP_JPG)))


def make_audit(cover, tb, boxes):
    a = cover.copy()
    d = ImageDraw.Draw(a)
    for x, lab, col in ((FRAME['x0'], 'frame', (255, 0, 0)),
                        (FRAME['x1'], 'frame', (255, 0, 0)),
                        (tb[0], 'title L', (0, 160, 0)), (tb[2], 'title R', (0, 160, 0)),
                        (SPRITES[0]['disp_bbox'][2], 'CL R', (200, 0, 200)),
                        (SPRITES[1]['disp_bbox'][0], 'DS L', (200, 0, 200)),
                        (960, 'x=960', (0, 0, 255))):
        d.line([(x, 0), (x, H)], fill=col, width=1)
        d.text((x + 3, 4), lab, fill=col)
    for y, lab, col in ((FRAME['y0'], 'frame top', (255, 0, 0)),
                        (EYE_Y, 'EYE LINE 418', (0, 0, 255)),
                        (TITLE['top'], 'title top', (0, 160, 0)),
                        (TITLE['bottom'], 'title bottom', (0, 160, 0))):
        d.line([(0, y), (W, y)], fill=col, width=1)
        d.text((60, y + 2), lab, fill=col)
    a.save(AUDIT_JPG, quality=92)


if __name__ == '__main__':
    main()
