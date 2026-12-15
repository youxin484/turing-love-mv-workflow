#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - NATIVE 4:3 1440x1080 Bilibili cover (Claude-niang x DeepSeek-niang).

Recomposition (NOT a crop) of the verified 16:9 `out/turing_love_v2_cover_1080p.*` cover.
Same visual system: #FAFBFD canvas, pastel gradient disc, left diagonal triangle, top-left
periwinkle block, -45 deg sapphire hatch band, two white geodesic wireframe lattices, the
5 px two-tone inset frame (orange | sapphire split at x = 720), the vertical 图灵之恋 glyph
column (orange / amber / sapphire / orange, pure-white inner rim + sapphire outer outline),
and the same canonical chibi sprites pushed through pinkgate.

  1440 x 1080 display, forged at 2x (2880 x 2160) then LANCZOS -> 1440 x 1080.

Layout for the narrower 4:3 stage
  * title  : x = 720.0, ink 64 .. 1016, font 200 display, white rim 10, sapphire outline 5
  * Claude : left zone, scale 0.965, ink ~302 +- 294  (no canvas clipping, full torso)
  * DeepSeek: right zone, scale 0.948, ink ~1138 +- 294
  * eyes both land on y = 442.0 (one horizontal line)

Outputs
    out/turing_love_v2_cover_4x3.png   1440x1080 lossless RGB
    out/turing_love_v2_cover_4x3.jpg   1440x1080 q95 4:4:4
    v2/_cover_4x3_audit.jpg            guide overlay for the visual check

Gates
    pinkgate.pink_px(png) == 0 and pinkgate.pink_px(jpg) == 0
    title x character overlap == 0 px          (measured on the 2x composite)
    |eye_y_CL - eye_y_DS| <= 1.0 px  and  430 <= eye_y <= 465
    title/character clearance >= 12 px on BOTH sides
    title ink 64..1016, column centred on x = 720, no character edge clipping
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
OUT_PNG = os.path.join(ROOT, 'out', 'turing_love_v2_cover_4x3.png')
OUT_JPG = os.path.join(ROOT, 'out', 'turing_love_v2_cover_4x3.jpg')
AUDIT_JPG = os.path.join(_HERE, '_cover_4x3_audit.jpg')
LOG_PATH = os.path.join(_HERE, 'make_cover_4x3_v2_log.txt')
MANI_PATH = os.path.join(_HERE, 'cover_4x3_v2_manifest.json')

CL_SRC = os.path.join(ROOT, 'assets_norm', 'CL_Q01_WINK.png')
DS_SRC = os.path.join(ROOT, 'assets_norm', 'DS_Q01_WINK.png')

# --------------------------------------------------------------------------- rule
W, H = 1440, 1080
SS = 2                            # forge scale -> 2880 x 2160, LANCZOS down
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
FRAME = dict(x0=40, y0=26, x1=1400, y1=1054, w=5)
CIRCLE = dict(cx=1020.0, cy=440.0, r=450.0)
TRI = [(0.0, 120.0), (742.0, 520.0), (140.0, 1080.0)]
BLOCK = dict(x0=0.0, y0=80.0, x1=238.0, y1=370.0,
             stops=[(0.0, PERIWINKLE), (1.0, '#B4C8FF')])
BAND = dict(x0=764.0, y0=96.0, x1=1440.0, y1=436.0, period=34.0, line=7.0)
CUBE_A = dict(cx=588.0, cy=174.0, r=148.0, alpha=0.58, tint=(255, 255, 255))
CUBE_B = dict(cx=1162.0, cy=192.0, r=170.0, alpha=0.95, tint=(255, 255, 255))

TITLE = dict(x=720.0, top=64.0, bottom=1016.0)
TITLE_CHARS = [('图', ORANGE), ('灵', GOLD), ('之', SAPPHIRE), ('恋', ORANGE)]
TITLE_WHITE_W = 10.0              # display px, pure white inner rim
TITLE_BLUE_W = 5.0                # display px, sapphire outer outline
TITLE_FONT = 400                  # 2x font -> 200 display

EYE_Y = 442.0                     # both eye lines land here (spec 430..465)
#                 tag  file     xc       s      eye-row in the 1280 src
SPRITES = [dict(tag='CL', src=CL_SRC, xc=299.7, s=0.958, eye_row=462.0),
           dict(tag='DS', src=DS_SRC, xc=1140.0, s=0.942, eye_row=440.0)]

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
    """signed distance (display px, + inside) -> analytic 1/2-pixel coverage"""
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

    # ---- 1. big pastel disc, right of the title column -------------------------
    c = CIRCLE
    box = box_pts([(c['cx'] - c['r'], c['cy'] - c['r']), (c['cx'] + c['r'], c['cy'] + c['r'])], 4)
    cov = cov_circle(box, c['cx'], c['cy'], c['r'])
    paint(out, box, cov, alpha=0.66,
          stops=[(0.0, SKY), (0.46, AQUA), (1.0, APRICOT)],
          p0=(c['cx'] - 440.0, -90.0), p1=(c['cx'] + 560.0, 960.0))

    # ---- 2. left diagonal pastel triangle -------------------------------------
    box = box_pts(TRI, 4)
    cov = cov_poly(box, TRI)
    paint(out, box, cov, alpha=0.58,
          stops=[(0.0, TRI_APRICOT), (1.0, TRI_SKY)],
          p0=(90.0, 120.0), p1=(400.0, 1040.0))

    # ---- 3. periwinkle block, top-left ----------------------------------------
    b = BLOCK
    box = box_pts([(b['x0'], b['y0']), (b['x1'], b['y1'])], 4)
    cov = cov_rect(box, b['x0'], b['y0'], b['x1'], b['y1'])
    paint(out, box, cov, alpha=0.70, stops=b['stops'],
          p0=(0.0, 0.0), p1=(b['x1'], b['y1']))

    # ---- 4. -45 deg hatch band, upper right half ------------------------------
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

    Identical treatment to the verified 16:9 cover: the pinkgate window itself plus the
    deep crimson shadow inside DeepSeek-niang's open mouth (which sits just outside the
    gate at hue ~354 and would otherwise drift over the 350 deg edge after q95 4:4:4).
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
    for sp in SPRITES:
        src = Image.open(sp['src']).convert('RGBA')
        side = max(src.width, src.height)
        new = int(round(side * sp['s'] * SS))
        big = src.resize((new, new), Image.LANCZOS)
        big, npink = de_pink(big, sp['tag'])
        s = sp['s']
        oy = EYE_Y - sp['eye_row'] * s              # anchored by the eye line only
        ox = sp['xc'] - (side * 0.5) * s
        px, py = int(round(ox * SS)), int(round(oy * SS))
        sp['ox'], sp['oy'] = ox, oy
        sp['paste'] = (px, py)
        sp['img'] = big
        sp['pink_removed'] = npink
        bb = big.getbbox()
        sp['disp_bbox'] = (round(ox + bb[0] / SS, 1), round(oy + bb[1] / SS, 1),
                           round(ox + bb[2] / SS, 1), round(oy + bb[3] / SS, 1))
        sp['eye_y'] = oy + sp['eye_row'] * s
        log('  sprite %-2s  scale %.3f  paste %s  -> display x %.1f..%.1f  y %.1f..%.1f  '
            'eye %.1f  pink remapped %d px'
            % (sp['tag'], s, sp['paste'], sp['disp_bbox'][0], sp['disp_bbox'][2],
               sp['disp_bbox'][1], sp['disp_bbox'][3], sp['eye_y'], npink))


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
    """vertical 图灵之恋 column, ink 64..1016, x centred on 720."""
    C.audit_text([t for t, _ in TITLE_CHARS], 'cover title 4x3')
    span = TITLE['bottom'] - TITLE['top']
    n = len(TITLE_CHARS)
    F = TITLE_FONT

    hs = []
    for ch, _ in TITLE_CHARS:
        _, bb = render_glyph(ch, F, ORANGE, TITLE_WHITE_W * SS, TITLE_BLUE_W * SS)
        hs.append((bb[3] - bb[1]) / SS)
    gap = (span - sum(hs)) / (n - 1)
    gap = round(gap, 2)
    log('  title font %d (2x) = %.1f display | ink heights %s | gap %.2f'
        % (F, F / SS, ['%.1f' % h for h in hs], gap))

    plate = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    y = TITLE['top']
    boxes = []
    for (ch, fill), h in zip(TITLE_CHARS, hs):
        tile, bb = render_glyph(ch, F, fill, TITLE_WHITE_W * SS, TITLE_BLUE_W * SS)
        ink_cx_2x = (bb[0] + bb[2]) * 0.5
        dx = TITLE['x'] * SS - ink_cx_2x
        dy = y * SS - bb[1]
        plate.alpha_composite(tile, (int(round(dx)), int(round(dy))))
        boxes.append(dict(ch=ch, fill=fill, y_top=round(y, 1), y_bot=round(y + h, 1)))
        y += h + gap
    log('  title ink %.1f..%.1f  (4 glyphs, gap %.1f)' % (TITLE['top'], y - gap, gap))
    return plate, boxes, gap


def clean_pink(im, tag='plate'):
    """final 1440-level touch-up: pull the whole rose/red edge of the wheel onto warm orange."""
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
    log('=== Turing Love v2 - native 4:3 (1440x1080) Bilibili cover ===')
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
    title, boxes, gap = build_title()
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
    log('  title column centre x = %.1f' % ((tb[0] + tb[2]) * 0.5))
    log('  GATE title x character overlap pixels : %d' % overlap)

    # --- downsample
    cover = img.convert('RGB').resize((W, H), Image.LANCZOS)
    cover, npink_fix = clean_pink(cover, 'cover 1440')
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
    cl, ds = SPRITES[0], SPRITES[1]
    eye_cl, eye_ds = cl['eye_y'], ds['eye_y']
    log('  eyes CL -> display y %.2f | DS -> display y %.2f' % (eye_cl, eye_ds))
    clr_l = tb[0] - cl['disp_bbox'][2]
    clr_r = ds['disp_bbox'][0] - tb[2]
    log('  clearance  CL right %.1f | title left %.1f  = %.1f px'
        % (cl['disp_bbox'][2], tb[0], clr_l))
    log('  clearance  title right %.1f | DS left %.1f  = %.1f px'
        % (tb[2], ds['disp_bbox'][0], clr_r))
    log('  character ink span  CL x %.1f..%.1f  DS x %.1f..%.1f  (canvas 0..%d)'
        % (cl['disp_bbox'][0], cl['disp_bbox'][2], ds['disp_bbox'][0], ds['disp_bbox'][2], W))
    log('  head/ahoge tops     CL y %.1f  DS y %.1f  (top frame line y=%d)'
        % (cl['disp_bbox'][1], ds['disp_bbox'][1], FRAME['y0']))

    # --- hard gates
    gates = []
    if overlap:
        gates.append('title x character overlap = %d px (must be 0)' % overlap)
    if abs(eye_cl - eye_ds) > 1.0:
        gates.append('eye lines %.2f / %.2f are not aligned' % (eye_cl, eye_ds))
    for tag, y in (('CL', eye_cl), ('DS', eye_ds)):
        if not 430.0 <= y <= 465.0:
            gates.append('%s eye line %.1f outside 430..465' % (tag, y))
    if min(clr_l, clr_r) < 12.0:
        gates.append('title/character breathing space %.1f / %.1f px < 12 px' % (clr_l, clr_r))
    if abs((tb[0] + tb[2]) * 0.5 - 720.0) > 2.0:
        gates.append('title column drifted off x=720: centre %.1f' % ((tb[0] + tb[2]) * 0.5))
    if abs(TITLE['top'] - 64.0) > 3 or abs(boxes[-1]['y_bot'] - 1016.0) > 3:
        gates.append('title ink span %.1f..%.1f (spec 64..1016)'
                     % (TITLE['top'], boxes[-1]['y_bot']))
    for sp, lo, hi in ((cl, 0.0, 610.0), (ds, 830.0, float(W))):
        b = sp['disp_bbox']
        if b[0] < lo + 4.0 or b[2] > hi - 4.0:
            gates.append('%s ink %.1f..%.1f breaks its half zone %.0f..%.0f'
                         % (sp['tag'], b[0], b[2], lo, hi))
    if gates:
        raise SystemExit('COVER GATE FAILED: ' + ' | '.join(gates))
    log('  ALL GEOMETRY GATES PASS')

    make_audit(cover, tb, boxes)

    # --- manifest
    mani = dict(
        generated=t0.isoformat(timespec='seconds'),
        outputs=dict(png=os.path.relpath(OUT_PNG, ROOT).replace('\\', '/'),
                     jpg=os.path.relpath(OUT_JPG, ROOT).replace('\\', '/'),
                     audit=os.path.relpath(AUDIT_JPG, ROOT).replace('\\', '/')),
        canvas=dict(w=W, h=H, ss=SS, forge=[CW, CH]),
        palette=dict(bg=BG, sapphire=SAPPHIRE, orange=ORANGE, amber=AMBER, gold=GOLD,
                     sky=SKY, aqua=AQUA, apricot=APRICOT),
        layout=dict(frame=FRAME, circle=CIRCLE, triangle=TRI, block=BLOCK, band=BAND,
                    title=TITLE, eye_y=EYE_Y, title_gap=gap),
        sprites=[dict(tag=s['tag'], scale=round(s['s'], 4), xc=s['xc'],
                      eye_y=round(s['eye_y'], 2),
                      bbox=[round(v, 1) for v in s['disp_bbox']],
                      pink_remapped=s['pink_removed']) for s in SPRITES],
        title=dict(glyphs=boxes, bbox=[round(v, 1) for v in tb],
                   white_rim=TITLE_WHITE_W, blue_outline=TITLE_BLUE_W,
                   center_x=round((tb[0] + tb[2]) * 0.5, 2)),
        gates=dict(pink_px_png=pink_png, pink_px_jpg=pink_jpg, hot_px_png=hot_png,
                   pink_touchup_px=npink_fix, title_char_overlap_px=overlap,
                   clearance_left=round(clr_l, 2), clearance_right=round(clr_r, 2),
                   eye_delta=round(abs(eye_cl - eye_ds), 3)),
    )
    with open(MANI_PATH, 'w', encoding='utf-8') as f:
        json.dump(mani, f, ensure_ascii=False, indent=2)

    with open(LOG_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(REPORT) + '\n')
    log('  LOG %s' % LOG_PATH)
    log('DONE in %.1fs' % (datetime.now() - t0).total_seconds())


def make_audit(cover, tb, boxes):
    a = cover.copy()
    d = ImageDraw.Draw(a)
    for x, lab, col in ((FRAME['x0'], 'frame', (255, 0, 0)),
                        (FRAME['x1'], 'frame', (255, 0, 0)),
                        (tb[0], 'title L', (0, 160, 0)), (tb[2], 'title R', (0, 160, 0)),
                        (SPRITES[0]['disp_bbox'][2], 'CL R', (200, 0, 200)),
                        (SPRITES[1]['disp_bbox'][0], 'DS L', (200, 0, 200)),
                        (720, 'x=720', (0, 0, 255))):
        d.line([(x, 0), (x, H)], fill=col, width=1)
        d.text((x + 3, 4), lab, fill=col)
    for y, lab, col in ((FRAME['y0'], 'frame top', (255, 0, 0)),
                        (EYE_Y, 'EYE LINE 442', (0, 0, 255)),
                        (TITLE['top'], 'title top', (0, 160, 0)),
                        (TITLE['bottom'], 'title bottom', (0, 160, 0))):
        d.line([(0, y), (W, y)], fill=col, width=1)
        d.text((60, y + 2), lab, fill=col)
    a.save(AUDIT_JPG, quality=92)
    log('  OUTPUT audit %dx%d %d B' % (a.width, a.height, os.path.getsize(AUDIT_JPG)))


if __name__ == '__main__':
    main()
