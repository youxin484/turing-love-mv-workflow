#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - STEP 3 asset forge (two slices, one pipeline).

Slice 3A  global frames 1800..2530  (731 frames @ 24 fps, 30.458333 s)
Slice 3B  global frames 4236..4565  (330 frames @ 24 fps, 13.750000 s)

Everything is forged at 2x and placed at 50 % in After Effects 2022, EXCEPT the
native-resolution cameo / prop art and the orig frame crops, which carry a
per-plate scale so AE receives one honest display size either way.

What this builds
    stage     #FFFDFE manga paper (sparkle dots + orange/blue page frame),
              solid Claude-orange CL silhouette / sapphire-blue DS silhouette,
              4-point golden-orange diamond star, cyan-blue heart, BADGE_Q + BADGE_A
    panels    9 pastel manga panels: a 22 px tinted border plate with a fully
              transparent window (so AE can matte a portrait inside it with
              TrackMatteType.ALPHA) + the matching interior wash plate
    bubbles   9 comic speech bubbles with a closed coloured outline, a tail
              that always points at the speaker, and a hard 80 px transparent
              pad on every side
    type      ~22 sticker text plates (SFX, slams, rocket lyrics, chunky
              A S A P ! letters, 6 flat Q.E.D. glyph plates, editorial strip)
    props     explosion puffs, radial shock lines, manga corner ribbons,
              diagonal stripe band, blue-ink magnet doodle, teardrop,
              sapphire corner triangles TRI_TL_BLUE / TRI_BR_BLUE (v2.5)
    cameos    euler / fermat / pythagoras / riemann (alpha cleaned + cropped)
    orig      the 3 authentic orig science doodles reused as step-3 doodles
    portraits v2.5: the 2 user-approved Codex manga portraits keyed with an
              EDGE-CONNECTED flood fill (border-seeded, never a global white threshold)
              -> assets/special/nomouth/CL_MANGA_02_NOMOUTH.png
                 assets/special/CL_MANGA_SHY.png

Reads (read-only)
    v2/step3_v2_spec.json, assets_norm/norm_manifest.json,
    assets_norm/*.png, assets/special/*.png, v2/orig_crops/*.png

Writes
    v2/step3_assets/*.png
    v2/step3_assets_manifest.json

Run from the workspace root:
    python -X utf8 v2/build_step3_assets.py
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
from scipy.ndimage import distance_transform_edt, label as _nd_label  # noqa: E402
from scipy import ndimage  # noqa: E402

import common as C  # noqa: E402  (proven font stack + tofu gate)

SS = 2
AE = 50.0

SPEC_PATH = os.path.join(ROOT, 'v2', 'step3_v2_spec.json')
OUT = os.path.join(ROOT, 'v2', 'step3_assets')
MANIFEST = os.path.join(ROOT, 'v2', 'step3_assets_manifest.json')
NORM_DIR = os.path.join(ROOT, 'assets_norm')
SPECIAL = os.path.join(ROOT, 'assets', 'special')
ORIG = os.path.join(ROOT, 'v2', 'orig_crops')

with open(SPEC_PATH, encoding='utf-8') as _f:
    SPEC = json.load(_f)
META = SPEC['meta']
W, H = META['width'], META['height']

# ------------------------------------------------------------------ palette
PAPER = '#FFFDFE'
PINK = '#FF7A2F'          # legacy token, now Claude warm orange
PINKD = '#FF6A1A'
PINKL = '#FF9442'
BLUE = '#2D6BFF'          # DeepSeek sapphire
BLUED = '#2058E8'
BLUEL = '#A8DCFF'
INK = '#2C2240'
STAR = '#FFB830'
MINT = '#C8EEFF'
LAV = '#FFECD0'
SKY = '#B6DCFF'
CREAM = '#FFE7C2'
CORAL = '#CBE9FF'
YELL = '#FFE9C6'
WARM = '#FFD59E'
GREY = '#C9CED8'

REPORT = []
PLATES = {}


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


def save(im, name):
    p = os.path.join(OUT, name)
    im.save(p, optimize=True)
    return 'v2/step3_assets/' + name


def rec(key, im, name, scale=AE, path=None, **extra):
    d = dict(file=path or ('v2/step3_assets/' + name), w=im.width, h=im.height,
             display_w=round(im.width * scale / 100.0, 1),
             display_h=round(im.height * scale / 100.0, 1), scale=scale)
    d.update(extra)
    PLATES[key] = d
    return d


def rec_w(key, im, name, target_w, **extra):
    """Register native art by the display width AE should give it."""
    return rec(key, im, name, scale=round(100.0 * target_w / im.width, 2), **extra)


def rec_file(key, rel, target_w, **extra):
    """Register an existing PNG in place (no re-save) at a given display width."""
    with Image.open(os.path.join(ROOT, rel.replace('/', os.sep))) as im:
        return rec_w(key, im, os.path.basename(rel), target_w, path=rel, **extra)


def canvas(w, h):
    im = Image.new('RGBA', (int(w * SS), int(h * SS)), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def trim(im, pad=4):
    bb = im.getbbox()
    if bb is None:
        raise SystemExit('empty plate')
    out = Image.new('RGBA', (bb[2] - bb[0] + pad * SS, bb[3] - bb[1] + pad * SS), (0, 0, 0, 0))
    out.alpha_composite(im.crop(bb), (pad * SS // 2, pad * SS // 2))
    return out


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


def sticker(key, name, text, gh, maxw, fill=None, top='#FFFFFF', bot='#E8EFFF',
            stroke=INK, rim=8, spx=9):
    """gh / maxw / rim / spx are DISPLAY px; the render happens at 2x."""
    size = float(gh) * SS * 1.32
    art = None
    for _ in range(8):
        art, gw, gh2 = render_text(text, size, stroke, top, bot, rim * SS,
                                       spx * SS, fill_hex=fill)
        ring = 2 * (rim * SS + spx * SS)
        k = min((gh * SS) / max(1.0, gh2 - ring),
                (maxw * SS) / float(gw) if gw > maxw * SS else 9.0)
        if abs(k - 1.0) < 0.012:
            break
        size = max(12.0, size * k)
    save(art, name)
    rec(key, art, name, text=text, glyph_h=round(art.height / SS, 1))
    log('  TYPE %-11s %-20r %.0fx%.0f display' % (key, text, art.width / SS, art.height / SS))
    return art


def flat_text(text, size, fill_hex, maxw=None, halo=0, halo_hex='#FFFFFF',
              pad=10, font_scale=1.0):
    """Flat ultra-bold type.  No black outline, optional white halo only."""
    size = max(8, int(round(size)))
    adv = sum(C.advance(ch, size) for ch in text)
    tw = int(adv + size * 0.60) + 2 * pad * SS
    th = int(size * 1.34) + 2 * pad * SS
    x0 = (tw - adv) / 2.0
    ymid = th / 2.0
    im = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if halo > 0.5:
        run(d, text, x0, ymid, size, (0, 0, 0, 0), stroke_w=halo,
            stroke_fill=solid(halo_hex))
    run(d, text, x0, ymid, size, solid(fill_hex))
    bb = im.getbbox()
    if bb is None:
        raise SystemExit('empty flat text %r' % text)
    return im.crop(bb)


def flat_sticker(key, name, text, gh, maxw, fill_hex, halo=0):
    """Fit one flat line to a target glyph height and max display width."""
    size = float(gh) * SS * 1.18
    art = None
    for _ in range(10):
        art = flat_text(text, size, fill_hex, halo=halo * SS)
        k = min((gh * SS) / max(1.0, art.height - 2 * halo * SS),
                (maxw * SS) / float(art.width))
        if abs(k - 1.0) < 0.010:
            break
        size = max(12.0, size * k)
    save(art, name)
    rec(key, art, name, text=text, glyph_h=round(art.height / SS, 1), flat=True,
        halo_px=halo)
    log('  FLAT %-11s %-22r %.0fx%.0f display' % (key, text, art.width / SS,
                                                  art.height / SS))
    return art


def flat_glyph(key, name, ch, gh, fill_hex, maxw=None, halo=0):
    return flat_sticker(key, name, ch, gh, maxw or gh * 1.4, fill_hex, halo)


def rotated_plate(key, name, text, gh, maxw, fill_hex, angle, halo=0, canvas_pad=24):
    art = flat_text(text, gh * SS, fill_hex, halo=halo * SS,
                    pad=canvas_pad)
    rot = art.rotate(angle, resample=Image.BICUBIC, expand=True)
    bb = rot.getbbox()
    if bb is None:
        raise SystemExit('empty rotated plate %r' % text)
    rot = rot.crop(bb)
    save(rot, name)
    rec(key, rot, name, text=text, baked_rotation=angle, halo_px=halo)
    log('  ROT  %-11s %-22r %+d deg %.0fx%.0f display'
        % (key, text, angle, rot.width / SS, rot.height / SS))
    return rot


def glyph_tile(ch, size, fill_hex, stroke=INK, rim=6, spx=8):
    """One glyph with a white rim outside a coloured stroke, cropped to ink."""
    size = max(8, int(size))
    tw = max(16, int(size * 2.4))
    th = max(16, int(size * 2.2))
    tile = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    f = C.font(C.fam_for(ch), size)
    xm, ym = tw / 2.0, th / 2.0
    if rim > 0.5:
        d.text((xm, ym), ch, font=f, fill=(0, 0, 0, 0), anchor='mm',
               stroke_width=int(rim + spx), stroke_fill=solid('#FFFFFF'))
    if spx > 0.5:
        d.text((xm, ym), ch, font=f, fill=(0, 0, 0, 0), anchor='mm',
               stroke_width=int(spx), stroke_fill=solid(stroke))
    d.text((xm, ym), ch, font=f, fill=solid(fill_hex), anchor='mm')
    bb = tile.getbbox()
    if bb is None:
        raise SystemExit('empty glyph %r' % ch)
    return tile.crop(bb)


def vstack(key, name, chars, gh, gap=1.04, fills=None, stroke=INK, rim=6, spx=8,
           small_tokens=()):
    """One character per row, top to bottom (manga vertical lettering)."""
    size = int(round(gh * SS))
    adv = int(round(size * gap))
    n = len(chars)
    fills = fills or [INK]
    tiles = []
    for i, ch in enumerate(chars):
        sz = size if ch not in small_tokens else int(size * 0.42)
        tiles.append(glyph_tile(ch, sz, fills[i % len(fills)], stroke, rim, spx))
    tw = max(t.width for t in tiles) + int(size * 0.24)
    th = adv * n + int(size * 0.9)
    im = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    y0 = th / 2.0 - (n - 1) * adv / 2.0
    for i, t in enumerate(tiles):
        im.alpha_composite(t, (int(tw / 2.0 - t.width / 2.0),
                               int(y0 + i * adv - t.height / 2.0)))
    im = trim(im)
    save(im, name)
    rec(key, im, name, text=''.join(chars), glyph_h=round(gh, 1))
    log('  VSTACK %-9s %-18r %.0fx%.0f display' % (key, ''.join(chars),
                                                  im.width / SS, im.height / SS))
    return im


# ================================================================== 0. stage
def star4(d, cx, cy, r, col, ink=None, inkw=0):
    pts = []
    for i in range(4):
        a = math.radians(90 * i)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        a2 = math.radians(90 * i + 45)
        pts.append((cx + r * 0.17 * math.cos(a2), cy + r * 0.17 * math.sin(a2)))
    if ink is not None and inkw:
        d.polygon(pts, fill=ink, outline=ink)
        d.line(pts + [pts[0]], fill=ink, width=int(inkw))
    d.polygon(pts, fill=col)
    if ink is not None and inkw:
        d.line(pts + [pts[0]], fill=ink, width=int(inkw))


def build_paper():
    """#FFFDFE manga page: sparkle dots + thin orange/blue inset page frame."""
    w, h = W * SS, H * SS
    im = Image.new('RGBA', (w, h), solid(PAPER))

    # very soft warm vignette so a 4:2:0 encode never bands on flat white
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx / w - 0.5) * 1.1) ** 2 + ((yy / h - 0.5) * 0.8) ** 2)
    glow = (np.clip(1.0 - r / 0.62, 0, 1) ** 2 * 10).astype(np.uint8)
    g = Image.new('RGBA', (w, h), (255, 246, 238, 0))
    g.putalpha(Image.fromarray(glow, 'L'))
    im = Image.alpha_composite(im, g)
    d = ImageDraw.Draw(im)

    rnd = random.Random(1204)
    for _ in range(38):
        cx = rnd.uniform(0.05, 0.95) * w
        cy = rnd.uniform(0.05, 0.95) * h
        r2 = rnd.uniform(9, 22) * SS
        col = [solid('#FFD59E'), solid('#A8DCFF'), solid('#FFE7C2')][rnd.randint(0, 2)]
        col = (col[0], col[1], col[2], rnd.randint(120, 190))
        star4(d, cx, cy, r2, col)
    for _ in range(52):
        cx = rnd.uniform(0.03, 0.97) * w
        cy = rnd.uniform(0.03, 0.97) * h
        r2 = rnd.uniform(2.0, 5.2) * SS
        col = [solid('#FF9442'), solid('#47A8FF'), solid('#FFB830')][rnd.randint(0, 2)]
        d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2],
                  fill=(col[0], col[1], col[2], rnd.randint(90, 150)))

    # page frame: single crisp 4 px orange rule over a 2 px blue rule, inset 14 px
    i1, i2 = 14 * SS, 22 * SS
    d.rectangle([i1, i1, w - i1, h - i1], outline=solid('#FF7A2F'), width=int(4 * SS))
    d.rectangle([i2, i2, w - i2, h - i2], outline=solid('#47A8FF'), width=int(2 * SS))
    save(im, 'paper_stage.png')
    rec('PAPER3', im, 'paper_stage.png')
    log('  PAPER paper_stage.png #FFFDFE + sparkle field + 4px orange/2px blue frame (inset 14)')


def _sil(key, name, src_rel, hex_col, target_h):
    im = Image.open(src_rel).convert('RGBA')
    r, g, b, _ = C.rgb(hex_col)
    a = np.asarray(im.getchannel('A'))
    out = np.zeros((im.height, im.width, 4), dtype=np.uint8)
    out[:, :, 0], out[:, :, 1], out[:, :, 2] = r, g, b
    out[:, :, 3] = a
    im = Image.fromarray(out, 'RGBA').crop(Image.fromarray(a, 'L').getbbox())
    save(im, name)
    d = rec_w(key, im, name, round(target_h * im.width / im.height, 1), tint=hex_col)
    log('  SIL   %-11s %-18s %dx%d display %.0fx%.0f' % (key, hex_col, im.width, im.height,
                                                        d['display_w'], d['display_h']))
    return im


def _sil_full(key, name, src_rel, hex_col, anchor):
    """Alpha-exact solid silhouette on the ORIGINAL sprite canvas.

    No bbox crop: the chorus sprite anchor [640,1160] must remain pixel-aligned
    with the full-colour character so the Venetian-blinds reveal is seamless.
    """
    im = Image.open(src_rel).convert('RGBA')
    r, g, b, _ = C.rgb(hex_col)
    a = np.asarray(im.getchannel('A'))
    out = np.zeros((im.height, im.width, 4), dtype=np.uint8)
    out[:, :, 0], out[:, :, 1], out[:, :, 2] = r, g, b
    out[:, :, 3] = a
    im = Image.fromarray(out, 'RGBA')
    save(im, name)
    rec(key, im, name, scale=100.0, anchor=list(anchor), tint=hex_col)
    log('  SIL   %-13s %-20s %dx%d full-canvas anchor %s'
        % (key, hex_col, im.width, im.height, anchor))
    return im


def build_stage():
    _sil('SIL_CL_WINK', 'sil_cl_orange.png', os.path.join(NORM_DIR, 'CL_Q01_WINK.png'),
         '#FF7A2F', 960)
    _sil('SIL_DS_WINK', 'sil_ds_blue.png', os.path.join(NORM_DIR, 'DS_Q01_WINK.png'),
         '#2D6BFF', 960)
    # chorus continuity silhouettes: full 1280x1280 canvas, anchor [640,1160]
    _sil_full('SIL_CL_SHY_ORG', 'sil_cl_shy_orange.png',
              os.path.join(NORM_DIR, 'CL_Q11_TURN_SHY.png'), '#FF7A2F', [640, 1160])
    _sil_full('SIL_DS_SHY_BLU', 'sil_ds_shy_blue.png',
              os.path.join(NORM_DIR, 'DS_Q11_TURN_SHY.png'), '#2D6BFF', [640, 1160])

    im, d = canvas(78, 78)
    c = 39 * SS
    star4(d, c, c, 34 * SS, solid(STAR), solid(INK), 4 * SS)
    star4(d, c, c, 14 * SS, solid('#FFFFFF'))
    im = trim(im, pad=2)
    save(im, 'star4_orange.png')
    rec('STAR4', im, 'star4_orange.png')
    log('  STAGE star4_orange.png 64 px 4-point golden-orange diamond star')

    for key, name, hx in (('HEART', 'heart_blue.png', '#47B5FF'),
                          ('HEART_ORG', 'heart_orange.png', '#FF8A3D')):
        im, d = canvas(80, 76)
        cx, cy = 40 * SS, 38 * SS
        raw = C.heart_points(0, 0, 108)
        xs = [p[0] for p in raw]
        ys = [p[1] for p in raw]
        mx, my = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
        sx = 60.0 * SS / max(1.0, (max(xs) - min(xs)))
        sy = 56.0 * SS / max(1.0, (max(ys) - min(ys)))
        pts = [(cx + (x - mx) * sx, cy + (y - my) * sy) for x, y in raw]
        d.polygon(pts, fill=solid('#FFFFFF'))
        d.line(pts + [pts[0]], fill=solid(INK), width=int(4 * SS))
        d.polygon(pts, fill=solid(hx))
        d.line(pts + [pts[0]], fill=solid(INK), width=int(2 * SS))
        d.ellipse([cx - 14 * SS, cy - 18 * SS, cx - 3 * SS, cy - 7 * SS],
                  fill=(255, 255, 255, 215))
        im = trim(im, pad=2)
        save(im, name)
        rec(key, im, name)
        log('  STAGE %-18s 64 px glossy %s heart' % (name, hx))

    # ------------------------------------------------------------------ header / easter eggs
    sticker('HDR_MANGA', 'hdr_manga.png',
            '\u2606\u9006\u4f5c\u753b\u5d29\u574f\uff01\u56fe\u7075\u4e4b\u604b\u00b7'
            '\u5355\u7bc7\u6f2b\u753b\uff01',
            34, 680, fill=None, top=BLUE, bot=PINK, stroke=INK, rim=2, spx=4)
    flat_sticker('EDGE_CLIFF', 'edge_cliff.png',
                 '\u6df1\u5ea6\u601d\u8003\u7ed3\u679c\u5982\u4f55 \u656c\u8bf7\u671f\u5f85\uff01',
                 46, 500, '#FFFFFF', halo=0)
    # orange editorial tab behind the white headline
    src = Image.open(os.path.join(OUT, 'edge_cliff.png')).convert('RGBA')
    tw, th = 520 * SS, 66 * SS
    tab = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    td = ImageDraw.Draw(tab)
    td.polygon([(12 * SS, 8 * SS), (tw - 2 * SS, 2 * SS), (tw - 12 * SS, th - 8 * SS),
                (2 * SS, th - 2 * SS)], fill=solid('#FF7A2F'))
    td.line([(12 * SS, 8 * SS), (tw - 2 * SS, 2 * SS), (tw - 12 * SS, th - 8 * SS),
             (2 * SS, th - 2 * SS), (12 * SS, 8 * SS)], fill=solid('#FFFFFF'),
            width=int(3 * SS))
    if src.height > th - 8 * SS:
        src = src.resize((int(src.width * (th - 8 * SS) / src.height), th - 8 * SS),
                         Image.LANCZOS)
    tab.alpha_composite(src, (int((tw - src.width) / 2.0), int((th - src.height) / 2.0)))
    save(tab, 'edge_cliff.png')
    rec('EDGE_CLIFF', tab, 'edge_cliff.png',
        text='\u6df1\u5ea6\u601d\u8003\u7ed3\u679c\u5982\u4f55 \u656c\u8bf7\u671f\u5f85\uff01',
        display=[520, 66])
    log('  STAGE edge_cliff.png 520x66 warm-orange editorial tab')

    rotated_plate('SHOUT_L', 'shout_l.png',
                  '\uff3c\u6765\u8bc1\u660e\u5427\uff01\uff0f', 54, 620,
                  '#222238', -16, halo=8, canvas_pad=26)
    rotated_plate('SHOUT_R', 'shout_r.png',
                  '\uff3c\u6765\u8bc1\u660e\u5427\uff01\uff0f', 54, 620,
                  '#222238', 16, halo=8, canvas_pad=26)


# ================================================================== 1. panels
PANEL_SPEC = {
    'CORAL': ('PF_CORAL', 660, 1040, ('#CBE9FF', '#9AD4FF')),
    'YELLOW': ('PF_YELLOW', 660, 1040, ('#FFE9C6', '#FFD08A')),
    'PEACH': ('PF_PEACH', 580, 920, ('#FFFFFF', '#FFD9B8')),
    'SKY': ('PF_SKY', 1120, 580, ('#DDEEFF', '#B6DCFF')),
    'MINT': ('PF_MINT', 660, 1040, ('#C8EEFF', '#92D8FF')),
    'LAV': ('PF_LAV', 660, 1040, ('#FFECD0', '#FFD394')),
    'WARM': ('PF_WARM', 660, 1040, ('#FFE7C2', '#FFD59E')),
    'SMALL': ('PF_SMALL', 340, 500, ('#FFF1DC', '#FFF1DC')),
}
BORDER = 5


def _dot_field(size, spacing, radius, col, alpha):
    w, h = size
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    step = int(spacing)
    for j, y in enumerate(range(int(step / 2), h, step)):
        off = int(step / 2) if j % 2 else 0
        for x in range(int(step / 2) + off, w, step):
            d.ellipse([x - radius, y - radius, x + radius, y + radius],
                      fill=(col[0], col[1], col[2], alpha))
    return im


def _wash_img(ww, wh, wash):
    iw, ih = ww * SS, wh * SS
    if isinstance(wash, (tuple, list)):
        return vgrad((iw, ih), wash[0], wash[1], 0, ih)
    return Image.new('RGBA', (iw, ih), solid(wash))


def _flat_wash(key, name, ww, wh, wash, dots=True):
    iw, ih = ww * SS, wh * SS
    ins = _wash_img(ww, wh, wash)
    if dots:
        ins = Image.alpha_composite(ins, _dot_field((iw, ih), 26 * SS, 2.6 * SS,
                                                    C.rgb('#FFFFFF'), 46))
    save(ins, name)
    rec(key, ins, name, window=[ww, wh], flat=True)
    log('  WASH  %-11s %dx%d display  %s' % (key, ww, wh, wash))
    return ins


def _sharp_panel(tint, fkey, pw, ph, wash, stroke=None, border=5):
    w, h = pw * SS, ph * SS
    outer0, outer1 = 0, 0
    win = (border * SS, border * SS, (pw - border) * SS, (ph - border) * SS)
    band = Image.new('L', (w, h), 255)
    hole = Image.new('L', (w, h), 0)
    ImageDraw.Draw(hole).rectangle(win, fill=255)
    band = ImageChops.subtract(band, hole)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    fill = _wash_img(pw, ph, wash)
    fill.putalpha(band)
    im.alpha_composite(fill)
    dots = _dot_field((w, h), 24 * SS, 2.8 * SS, C.rgb('#FFFFFF'), 52)
    dots.putalpha(ImageChops.multiply(dots.getchannel('A'), band))
    im.alpha_composite(dots)
    d = ImageDraw.Draw(im)
    if isinstance(stroke, (tuple, list)):
        # DUET panel border (PF_SKY / S25): left half orange (Claude-left), right half
        # blue (DeepSeek-right), with a crisp white divider across the top/bottom bands.
        half = w // 2
        left = (np.arange(w) < half)[None, :, None]
        lc = np.array(C.rgb(stroke[0])[:3], dtype=np.uint8)[None, None, :]
        rc = np.array(C.rgb(stroke[1])[:3], dtype=np.uint8)[None, None, :]
        st = np.zeros((h, w, 4), dtype=np.uint8)
        st[:, :, :3] = np.broadcast_to(np.where(left, lc, rc), (h, w, 3))
        st[:, :, 3] = np.asarray(band)
        im.alpha_composite(Image.fromarray(st, 'RGBA'))
        lw = int(2 * SS)
        for half_cols, hx in ((0, stroke[0]), (1, stroke[1])):
            x0, x1 = (0, half) if half_cols == 0 else (half, w - 1)
            d.line([(x0, win[1]), (x1, win[1])], fill=solid(hx), width=lw)
            d.line([(x0, win[3]), (x1, win[3])], fill=solid(hx), width=lw)
            if half_cols == 0:
                d.line([(win[0], win[1]), (win[0], win[3])], fill=solid(hx), width=lw)
            else:
                d.line([(win[2], win[1]), (win[2], win[3])], fill=solid(hx), width=lw)
        dw = int(4 * SS)
        d.line([(half, 0), (half, win[1])], fill=solid('#FFFFFF'), width=dw)
        d.line([(half, win[3]), (half, h - 1)], fill=solid('#FFFFFF'), width=dw)
    else:
        d.rectangle([outer0, outer1, w - 1, h - 1], outline=solid(stroke or INK),
                    width=int(border * SS))
        d.rectangle([win[0], win[1], win[2], win[3]], outline=solid(stroke or INK),
                    width=int(2 * SS))
    save(im, 'panel_%s.png' % tint.lower())
    rec(fkey, im, 'panel_%s.png' % tint.lower(),
        window=[pw - 2 * border, ph - 2 * border], panel=[pw, ph], border=border,
        tint=wash, sharp=True)
    _flat_wash('I' + fkey[1:], 'panel_in_%s.png' % tint.lower(),
               pw - 2 * border, ph - 2 * border, wash)
    al = np.asarray(im.getchannel('A'))
    if int(al[h // 2, w // 2]) != 0 or al[h // 2, border * SS + 8] != 0:
        raise SystemExit('panel %s window not transparent' % fkey)
    log('  PANEL %-9s %dx%d  window %dx%d  radius 0  5px stroke  %s'
        % (fkey, pw, ph, pw - 2 * border, ph - 2 * border, wash))


def _poly_pts(poly):
    return [(x * SS, y * SS) for x, y in poly]


def _poly_panel(tint, fkey, basekey, pw, ph, poly, wash, hollow=False):
    w, h = pw * SS, ph * SS
    pts = _poly_pts(poly)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    # flat / vertical-gradient wash inside the polygon
    mask = Image.new('L', (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    if not hollow:
        washim = _wash_img(pw, ph, wash)
        washim.putalpha(mask)
        im = Image.alpha_composite(im, washim)
        dots = _dot_field((w, h), 25 * SS, 2.8 * SS, C.rgb('#FFFFFF'), 44)
        dots.putalpha(ImageChops.multiply(dots.getchannel('A'), mask))
        im = Image.alpha_composite(im, dots)
    # hard 6 px display (12 px source) ink OUTLINE only; hollow frames keep a
    # fully transparent interior so ART_MAGNET / SP_DS_MAGNET_NOMOUTH stay visible
    ImageDraw.Draw(im).line(pts + [pts[0]], fill=solid(INK), width=int(6 * SS), joint='curve')
    if hollow:
        center_a = int(np.asarray(im.getchannel('A'))[h // 2, w // 2])
        if bool(mask.getpixel((w // 2, h // 2))) and center_a != 0:
            raise SystemExit('%s hollow polygon still filled (center_a=%d)' % (fkey, center_a))
    save(im, 'panel_%s.png' % tint.lower())
    rec(fkey, im, 'panel_%s.png' % tint.lower(), polygon=poly, panel=[pw, ph],
        tint=wash, sharp=True)
    # matching alpha matte + interior wash, both on the same polygon
    mk = Image.new('RGBA', (w, h), (255, 255, 255, 255))
    mk.putalpha(mask)
    save(mk, 'mask_%s.png' % tint.lower())
    rec(basekey + '_MASK', mk, 'mask_%s.png' % tint.lower(), polygon=poly)
    washim = _wash_img(pw, ph, wash)
    washim.putalpha(mask)
    save(washim, 'panel_in_%s.png' % tint.lower())
    rec('I' + fkey[1:], washim, 'panel_in_%s.png' % tint.lower(), polygon=poly, flat=True)
    log('  POLY  %-9s %dx%d  %d-gon  %s  wash %s  + matte'
        % (fkey, pw, ph, len(poly), 'HOLLOW frame' if hollow else 'filled', wash))


def build_panels():
    for tint, (fkey, pw, ph, wash) in PANEL_SPEC.items():
        # PF_SKY frames the S25 duet (Claude left / DeepSeek right) -> orange|blue split border
        stroke = DUET_STROKE if tint == 'SKY' else INK
        _sharp_panel(tint, fkey, pw, ph, wash, stroke=stroke)
    with Image.open(os.path.join(OUT, 'panel_sky.png')) as _sk:
        _al = np.asarray(_sk.getchannel('A'))
        _h, _w = _al.shape
        _b = int(BORDER * SS) // 2
        _lc = _sk.getpixel((_b, _h // 2))[:3]
        _rc = _sk.getpixel((_w - 1 - _b, _h // 2))[:3]
        if _lc != C.rgb('#FF7A2F')[:3] or _rc != C.rgb('#2D6BFF')[:3]:
            raise SystemExit('PF_SKY split border colours wrong: %r %r' % (_lc, _rc))
    log('  PANEL PF_SKY duet border: left #FF7A2F | white divider | right #2D6BFF OK')
    # PF_DIAG / PF_HERO / PF_SLICE are HOLLOW: 12 px source ink outline only, alpha 0
    # inside, so ART_MAGNET (S45A/S45D) and SP_DS_MAGNET_NOMOUTH (S45B) show through.
    # The pastel interiors live in separate IF_DIAG / IF_HERO / IF_SLICE washes.
    _poly_panel('DIAG', 'PF_DIAG', 'DIAG', 920, 960,
                [(180, 30), (700, 30), (890, 930), (390, 930)], ('#D2F0FF', '#9BD8FF'),
                hollow=True)
    _poly_panel('HERO', 'PF_HERO', 'HERO', 760, 1040,
                [(20, 20), (600, 20), (740, 1020), (20, 1020)], ('#FFF0C8', '#FFD88C'),
                hollow=True)
    _poly_panel('SLICE', 'PF_SLICE', 'SLICE', 380, 360,
                [(40, 20), (370, 60), (340, 340), (20, 300)], ('#D2F0FF', '#9BD8FF'),
                hollow=True)
    for _k in ('PF_DIAG', 'PF_HERO', 'PF_SLICE'):
        with Image.open(os.path.join(OUT, os.path.basename(PLATES[_k]['file']))) as _im:
            assert _im.getpixel((_im.width // 2, _im.height // 2))[3] == 0, _k + ' center_a != 0'
    log('  HOLLOW OK: PF_DIAG / PF_HERO / PF_SLICE center_a == 0')


# ================================================================== 2. bubbles
def build_bubble(key, name, lines, stroke, txt_hex, tail, size, lh, vertical=False, pad=145):
    bw, bh = size
    pads = pad * SS
    w, h = bw * SS + 2 * pads, bh * SS + 2 * pads
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    m = Image.new('L', (w, h), 0)
    md = ImageDraw.Draw(m)
    md.rounded_rectangle([pads, pads, pads + bw * SS, pads + bh * SS],
                         radius=32 * SS, fill=255)
    if tail == 'left':
        md.polygon([(pads + 26 * SS, pads + bh * SS * 0.58),
                    (pads - 56 * SS, pads + bh * SS * 0.94),
                    (pads + 84 * SS, pads + bh * SS * 0.80)], fill=255)
    else:
        md.polygon([(pads + bw * SS - 26 * SS, pads + bh * SS * 0.54),
                    (pads + bw * SS + 58 * SS, pads + bh * SS * 0.92),
                    (pads + bw * SS - 88 * SS, pads + bh * SS * 0.80)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(0.8))
    arr = np.asarray(m, dtype=np.float32) / 255.0
    dist_out = distance_transform_edt(arr <= 0.5).astype(np.float32)
    ring = ((dist_out <= 5 * SS) & (arr <= 0.5)).astype(np.float32) * 255
    st = np.zeros((h, w, 4), dtype=np.uint8)
    if isinstance(stroke, (tuple, list)):
        # DUET bubble: left half of the outline = speaker on the left (Claude, orange),
        # right half = speaker on the right (DeepSeek, blue), split at x = w // 2.
        left = (np.arange(w) < w // 2)[None, :, None]
        lc = np.array(C.rgb(stroke[0])[:3], dtype=np.uint8)[None, None, :]
        rc = np.array(C.rgb(stroke[1])[:3], dtype=np.uint8)[None, None, :]
        st[:, :, :3] = np.broadcast_to(np.where(left, lc, rc), (h, w, 3))
    else:
        r, g, b, _ = C.rgb(stroke)
        st[:, :, 0], st[:, :, 1], st[:, :, 2] = r, g, b
    st[:, :, 3] = np.clip(ring, 0, 255).astype(np.uint8)
    im.alpha_composite(Image.fromarray(st, 'RGBA'))
    fills = list(txt_hex) if isinstance(txt_hex, (tuple, list)) else [txt_hex]
    white = Image.new('RGBA', (w, h), (255, 255, 255, 255))
    white.putalpha(Image.fromarray((arr * 255).astype(np.uint8), 'L'))
    im.alpha_composite(white)
    if vertical:
        txt = lines[0]
        n = len(txt)
        adv = (bh * SS * 0.84) / float(n)
        cx = pads + bw * SS / 2.0
        cy0 = pads + bh * SS / 2.0 - (n - 1) * adv / 2.0
        for i, ch in enumerate(txt):
            sz = C.fit_size(ch, adv * 0.94, bw * SS * 0.80)
            C.draw_text(im, ch, (cx, cy0 + i * adv), int(sz), solid(fills[i % len(fills)]),
                        anchor='mm')
    else:
        n = len(lines)
        for i, ln in enumerate(lines):
            sz = C.fit_size(ln, lh * SS, (bw - 74) * SS)
            C.draw_text(im, ln, (pads + bw * SS / 2.0,
                                 pads + bh * SS * (0.5 + (i - (n - 1) / 2.0) * 0.44)),
                        int(sz), solid(fills[i % len(fills)]), anchor='mm')
    edge = 12 * SS
    al = np.asarray(im.getchannel('A'))
    worst = max(int(al[:edge, :].max()), int(al[-edge:, :].max()),
                int(al[:, :edge].max()), int(al[:, -edge:].max()))
    if worst != 0:
        raise SystemExit('bubble %s edge strip alpha=%d' % (key, worst))
    save(im, name)
    ys, xs = np.nonzero(al)
    ink = [float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1),
           float((xs.min() + xs.max()) / 2.0), float((ys.min() + ys.max()) / 2.0)]
    margin = min(int(xs.min()), int(ys.min()), int(w - 1 - xs.max()),
                 int(h - 1 - ys.max()))
    rec(key, im, name, tail=tail, lines=lines, pad=pad, edge_strip_alpha=0,
        ink=[round(v, 1) for v in ink], ink_margin=margin, vertical=bool(vertical),
        stroke=[stroke] if not isinstance(stroke, (tuple, list)) else list(stroke),
        text_fills=[f if isinstance(f, str) else str(f) for f in fills])
    log('  BUBBLE %-7s %-6s %-30r %dx%d display  ink margin %d px  stroke %s text %s'
        % (key, tail, '|'.join(lines), bw, bh, margin,
           '|'.join(stroke) if isinstance(stroke, (tuple, list)) else stroke,
           '/'.join(fills)))
    return im


# vocal-to-colour lock: female (DeepSeek) = sapphire BLUE, male (Claude) = warm ORANGE,
# duet = orange|blue half-and-half.  Text ink is the darker shade of the outline hue.
FEM_STROKE, FEM_TEXT = '#2D6BFF', '#17378A'
MAL_STROKE, MAL_TEXT = '#FF7A2F', '#B84208'
DUET_STROKE = ('#FF7A2F', '#2D6BFF')          # left orange (Claude-left) | right blue (DeepSeek-right)
DUET_TEXT = ['#FF7A2F', '#FF7A2F', '#2C2240', '#2D6BFF', '#2D6BFF']   # 那 就 证 明 吧


def build_bubbles():
    # v2.6 Fix 3: EVERY speech bubble is enlarged ~1.30x to the bold, prominent manga
    # proportions of source/turing_love_orig.mp4.  pad stays 145 display px, so the
    # transparent edge strip (>= 80 display px) is untouched -> edge_strip_alpha == 0.
    L1 = '为了绝不出现幻觉'
    L2 = '把这份感情全量载入'
    L3 = '如果存在标准答案'
    build_bubble('BUB_A1', 'bub_a1.png', [L1], FEM_STROKE, FEM_TEXT, 'right', (285, 720), 0,
                 vertical=True)                                   # female DeepSeek -> blue
    build_bubble('BUB_A2', 'bub_a2.png', [L2], MAL_STROKE, MAL_TEXT, 'left', (285, 720), 0,
                 vertical=True)                                   # male Claude -> orange
    build_bubble('BUB_A3', 'bub_a3.png', [L3], FEM_STROKE, FEM_TEXT, 'right', (290, 720), 0,
                 vertical=True)                                   # female DeepSeek -> blue
    build_bubble('BUB_A4', 'bub_a4.png', ['那就证明吧'], DUET_STROKE, DUET_TEXT, 'left',
                 (290, 720), 0, vertical=True)                    # DUET -> orange | blue
    build_bubble('BUB_B1', 'bub_b1.png', [L1], FEM_STROKE, FEM_TEXT, 'left', (285, 720), 0,
                 vertical=True)                                   # female DeepSeek -> blue
    build_bubble('BUB_B2', 'bub_b2.png', [L2], MAL_STROKE, MAL_TEXT, 'right', (285, 720), 0,
                 vertical=True)                                   # male Claude -> orange
    build_bubble('BUB_B3', 'bub_b3.png', ['喏，粘在头发上啦'], MAL_STROKE, MAL_TEXT, 'right',
                 (290, 720), 0, vertical=True)                    # male Claude -> orange
    build_bubble('BUB_B4', 'bub_b4.png', [L3], FEM_STROKE, FEM_TEXT,
                 'left', (285, 720), 0, vertical=True)            # female DeepSeek -> blue
    # v2.6 Fix 5: tail flipped to 'right' so it points STRAIGHT at Claude in S45C (x=1515)
    build_bubble('BUB_B5', 'bub_b5.png', ['超、超厉害…'], MAL_STROKE, MAL_TEXT, 'right',
                 (255, 560), 0, vertical=True)                    # male Claude -> orange
    assert L3 == '如果存在标准答案'


# ================================================================== 3. lettering
def vcols(key, name, cols, gh, gap=1.06, fills=None, stroke=INK, rim=5, spx=7, small=()):
    """Vertical columns, first entry = RIGHT-most column (CJK reading order)."""
    size = int(round(gh * SS))
    adv = int(round(size * gap))
    n = len(cols)
    rows = max(len(c) for c in cols)
    fills = fills or [INK]
    tiles = []
    for ci, col in enumerate(cols):
        row = []
        for i, ch in enumerate(col):
            sz = size if ch not in small else int(size * 0.40)
            h = fills[(ci + i) % len(fills)] if len(fills) > 1 else fills[0]
            row.append(glyph_tile(ch, sz, h, stroke, rim, spx))
        tiles.append(row)
    tw = adv * n + int(size * 0.7)
    th = adv * rows + int(size * 0.9)
    im = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    for ci, row in enumerate(tiles):
        cx = tw - adv / 2.0 - int(size * 0.35) - ci * adv
        y0 = th / 2.0 - (len(row) - 1) * adv / 2.0
        for i, t in enumerate(row):
            im.alpha_composite(t, (int(cx - t.width / 2.0),
                                   int(y0 + i * adv - t.height / 2.0)))
    im = trim(im)
    save(im, name)
    rec(key, im, name, text='/'.join(cols), glyph_h=round(gh, 1))
    log('  VCOLS %-11s %-22r %.0fx%.0f display' % (key, '/'.join(cols),
                                                   im.width / SS, im.height / SS))


def build_type():
    # every interlude glyph is flat: zero black outline, no white rim.
    # Vocal lock: female lines BLUE #2D6BFF, male lines ORANGE #FF7A2F, duet alternating.
    sticker('SFX_TICK', 'sfx_tick.png', '滴答…', 118, 640, fill=BLUE,
            stroke=INK, rim=3, spx=5)                                   # female DeepSeek tick -> blue
    # v2.6 Fix 9: crisp 18 display px WHITE halo so Q. keeps razor-sharp contrast both on
    # the white paper (lf476..485) and sitting on top of the #2D6BFF TL triangle (lf488..730).
    flat_sticker('L_QDOT', 'l_qdot.png', 'Q.', 760, 900, '#FF7A2F', halo=18)  # male Sou -> orange
    flat_sticker('TX_ROCKET', 'tx_rocket.png', '今天一定要证明给你看！', 168, 1660, '#2D6BFF')  # female -> blue
    flat_sticker('TX_PROVE', 'tx_prove.png', '\\证明吧！/', 116, 720, '#FF7A2F')        # male Sou -> orange
    flat_sticker('TX_DEEP', 'tx_deep.png', '深度思考中…', 106, 940, '#2D6BFF')         # female -> blue
    flat_sticker('TX_HARD', 'tx_hard.png', '把这道超纲难题', 106, 1020, '#FF7A2F')     # male Sou -> orange
    # v2.5 vocal alternation (A=female BLUE, S=male ORANGE, A=BLUE, P=ORANGE, !=BLUE)
    flat_sticker('L_A', 'l_a.png', 'A', 340, 400, '#2D6BFF')             # female -> blue
    flat_sticker('L_S', 'l_s.png', 'S', 340, 400, '#FF7A2F')             # male -> orange
    flat_sticker('L_A2', 'l_a2.png', 'A', 340, 400, '#2D6BFF')           # female -> blue
    flat_sticker('L_P', 'l_p.png', 'P', 340, 400, '#FF7A2F')             # male -> orange
    flat_sticker('L_EX', 'l_ex.png', '!', 340, 220, '#2D6BFF')           # female -> blue
    flat_sticker('TX_WANT1', 'tx_want1.png', '好想推导出来', 174, 1180, '#2D6BFF')     # female -> blue
    flat_sticker('TX_WANT2', 'tx_want2.png', '好想抵达彼岸', 174, 1180, '#FF7A2F')     # male Sou -> orange
    flat_sticker('TX_BUMP1A', 'tx_bump1a.png', '哪怕思考', 194, 1050, '#2D6BFF')       # female -> blue
    flat_sticker('TX_BUMP1B', 'tx_bump1b.png', '空转多少回', 194, 1050, '#2D6BFF')     # female -> blue
    flat_sticker('TX_BUMP2A', 'tx_bump2a.png', '哪怕输出', 194, 1050, '#FF7A2F')      # male Sou -> orange
    flat_sticker('TX_BUMP2B', 'tx_bump2b.png', '反复碰壁', 194, 1050, '#FF7A2F')      # male Sou -> orange
    flat_sticker('SFX_SOU', 'sfx_sou.png', '嗖地一下', 104, 540, '#47A8FF')
    flat_sticker('SFX_MAG', 'sfx_mag.png', '磁·铁☆', 84, 470, '#2D6BFF')
    flat_sticker('SFX_KA', 'sfx_ka.png', '咔嚓☆', 118, 640, '#FF6A1A')
    flat_sticker('SFX_BONK', 'sfx_bonk.png', '碰！', 130, 460, '#FFB830')

    # v2.5 Upgrade 4: 6 individual crisp flat Q.E.D. glyph plates (alternating blue/orange)
    # for the left/right two-column pop-in -> horizontal snap-merge choreography in AE.
    _qed_glyphs()
    _race_box('BOX_RACE', 'box_race.png', '奔向最优解')
    _ribbon('RIBBON', 'ribbon_cliff.png', ['实验走向如何！？', '终于迎来高潮！！'])


def _qed_glyphs():
    """QED_0..QED_5: 简 单 的 Q. E. D.  (glyph_h = 108 display, flat, zero outline)."""
    spec = (('QED_0', 'qed_0.png', '简', '#2D6BFF'), ('QED_1', 'qed_1.png', '单', '#FF7A2F'),
            ('QED_2', 'qed_2.png', '的', '#2D6BFF'), ('QED_3', 'qed_3.png', 'Q.', '#FF7A2F'),
            ('QED_4', 'qed_4.png', 'E.', '#2D6BFF'), ('QED_5', 'qed_5.png', 'D.', '#FF7A2F'))
    for key, name, ch, hx in spec:
        flat_glyph(key, name, ch, 108, hx, maxw=240)


def _flat_stack(key, name, chars, fills, gh):
    tiles = []
    for ch, hx in zip(chars, fills):
        sz = gh * SS * 0.44 if ch == '.' else gh * SS
        tiles.append(flat_text(ch, sz, hx, pad=3))
    adv = gh * SS * 0.96
    steps = [adv if t.height > gh * SS * 0.6 else adv * 0.52 for t in tiles]
    tw = max(t.width for t in tiles) + 8 * SS
    th = sum(steps[:-1]) + max(t.height for t in tiles) + 8 * SS
    im = Image.new('RGBA', (int(tw), int(th)), (0, 0, 0, 0))
    y = 4 * SS
    for i, t in enumerate(tiles):
        im.alpha_composite(t, (int((tw - t.width) / 2.0), int(y)))
        y += steps[i]
    im = trim(im, pad=2)
    save(im, name)
    rec(key, im, name, text=''.join(chars), flat=True)
    log('  FLAT %-11s %-22r %.0fx%.0f display' % (key, ''.join(chars),
                                                  im.width / SS, im.height / SS))


def _race_box(key, name, text):
    bw, bh = 1760, 380
    im, d = canvas(bw, bh)
    half = bw * SS // 2
    d.rectangle([0, 0, half, bh * SS], fill=solid('#FF7A2F'))       # Claude-left = orange
    d.rectangle([half, 0, bw * SS, bh * SS], fill=solid('#2D6BFF'))  # DeepSeek-right = blue
    d.line([(half, 0), (half, bh * SS)], fill=solid('#FFFFFF'), width=int(5 * SS))
    art = flat_text(text, int(210 * SS), '#FFFFFF', pad=4)
    if art.width > (bw - 70) * SS:
        art = art.resize((int((bw - 70) * SS), int(art.height * (bw - 70) * SS / art.width)),
                         Image.LANCZOS)
    im.alpha_composite(art, (int((bw * SS - art.width) / 2.0),
                             int((bh * SS - art.height) / 2.0)))
    save(im, name)
    rec(key, im, name, text=text, panel=[bw, bh], flat=True)
    log('  BOX   %-11s %-16r %.0fx%.0f display (solid orange|blue split, crisp white divider, flat white)'
        % (key, text, bw, bh))


def _ribbon(key, name, lines):
    bw, bh = 560, 118
    im, d = canvas(bw, bh)
    skew = 18 * SS
    poly = [(skew, 2 * SS), (bw * SS - 2 * SS, 2 * SS),
            (bw * SS - skew, bh * SS - 2 * SS), (2 * SS, bh * SS - 2 * SS)]
    d.polygon(poly, fill=solid('#FFFFFF'))
    d.line([(skew, 10 * SS), (bw * SS - 10 * SS, 6 * SS)],
           fill=solid('#FF7A2F'), width=int(6 * SS))
    d.line([(skew, 10 * SS), (2 * SS, bh * SS - 8 * SS), (bw * SS - skew, bh * SS - 8 * SS),
            (bw * SS - 2 * SS, 6 * SS)], fill=solid('#2D6BFF'), width=int(3 * SS))
    for i, ln in enumerate(lines):
        col = '#FF7A2F' if i == 0 else '#2D6BFF'
        art = flat_text(ln, int(44 * SS), col, pad=2)
        if art.width > (bw - 70) * SS:
            art = art.resize((int((bw - 70) * SS), int(art.height * (bw - 70) * SS / art.width)),
                             Image.LANCZOS)
        im.alpha_composite(art, (int((bw * SS - art.width) / 2.0),
                                 int(bh * SS * (0.30 if i == 0 else 0.73) - art.height / 2.0)))
    save(im, name)
    rec(key, im, name, text='|'.join(lines), flat=True, panel=[bw, bh])
    log('  RIBBON %-10s %-28r %.0fx%.0f display' % (key, '|'.join(lines), bw, bh))


# ================================================================== 4. props
def _band_mask(w, h, y0, y1, radius, ramp):
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, y0 * SS, w, y1 * SS], radius=radius * SS,
                                        fill=255)
    arr = np.asarray(m, dtype=np.float32)
    x = np.arange(w, dtype=np.float32)
    r = ramp * SS
    up = np.clip((x - 0) / max(1.0, r), 0, 1)[None, :]
    dn = np.clip((w - x) / max(1.0, r), 0, 1)[None, :]
    arr = arr * (up ** 1.6) * (dn ** 1.6)
    return Image.fromarray(arr.astype(np.uint8), 'L')


def _stripes(w, h, mask, ang, period, hexA, hexB, ink=INK, inkw=12):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)
    cx, cy = w / 2.0, h / 2.0
    per = max(6.0, float(period) * SS)
    L = int(math.hypot(w, h)) + int(per * 2)
    k = 0
    off = -L / 2.0
    while off <= L / 2.0:
        ox, oy = -sa * off, ca * off
        p0 = (cx + ox - ca * L, cy + oy - sa * L)
        p1 = (cx + ox + ca * L, cy + oy + sa * L)
        d.line([p0, p1], fill=solid(ink), width=int(per + inkw * SS))
        d.line([p0, p1], fill=solid(hexA if k % 2 == 0 else hexB), width=int(per))
        k += 1
        off += per
    im.putalpha(ImageChops.multiply(im.getchannel('A'), mask))
    return im


def build_props():
    bw, bh = 3000, 760
    w, h = bw * SS, bh * SS
    mask = _band_mask(w, h, 78, 682, 64, 520)
    im = _stripes(w, h, mask, 38, 118, '#FF7A2F', '#2D6BFF', INK, 11)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 78 * SS, w - 1, 682 * SS], radius=64 * SS,
                        outline=solid(INK), width=int(4 * SS))
    im.putalpha(ImageChops.multiply(im.getchannel('A'), mask))
    save(im, 'slash_stripes.png')
    rec('SLASH_STRIPES', im, 'slash_stripes.png', display=[bw, bh])
    log('  PROP  slash_stripes.png %dx%d display (38 deg, orange/blue, soft ends)'
        % (bw, bh))

    for key, name, corner in (('CORNER_ORANGE', 'corner_orange.png', 'tl'),
                              ('CORNER_BLUE', 'corner_blue.png', 'br')):
        cw, ch = 1050, 760
        w2, h2 = cw * SS, ch * SS
        m = Image.new('L', (w2, h2), 0)
        if corner == 'tl':
            ImageDraw.Draw(m).polygon([(0, 0), (w2, 0), (0, h2)], fill=255)
        else:
            ImageDraw.Draw(m).polygon([(w2, 0), (w2, h2), (0, h2)], fill=255)
        arr = np.asarray(m, dtype=np.float32) / 255.0
        yy, xx = np.mgrid[0:h2, 0:w2].astype(np.float32)
        if corner == 'tl':
            rad = np.sqrt((xx / w2) ** 2 + (yy / h2) ** 2)
        else:
            rad = np.sqrt(((w2 - 1 - xx) / w2) ** 2 + ((h2 - 1 - yy) / h2) ** 2)
        arr = arr * np.clip(1.0 - rad / 0.92, 0, 1) ** 1.4
        m = Image.fromarray((arr * 255).astype(np.uint8), 'L')
        hexA, hexB = ('#FF7A2F', '#FFE7C2') if corner == 'tl' else ('#2D6BFF', '#DDEEFF')
        im2 = _stripes(w2, h2, m, 54, 116, hexA, hexB, INK, 10)
        save(im2, name)
        rec(key, im2, name, display=[cw, ch])
        log('  PROP  %-18s %dx%d display (%s corner, 54 deg stripes)'
            % (name, cw, ch, corner))

    # v2.5 Upgrade 8: two crisp sapphire right triangles for the 20 s interlude corners
    for key, name, corner in (('TRI_TL_BLUE', 'tri_tl_blue.png', 'tl'),
                              ('TRI_BR_BLUE', 'tri_br_blue.png', 'br')):
        cw, ch = 440, 300
        w2, h2 = cw * SS, ch * SS
        im2 = Image.new('RGBA', (w2, h2), (0, 0, 0, 0))
        d2 = ImageDraw.Draw(im2)
        if corner == 'tl':
            d2.polygon([(0, 0), (400 * SS, 0), (0, 260 * SS)], fill=solid(BLUE))
            # 5 px light-blue accent line parallel to the hypotenuse, 18 px outside it
            a0 = (400 * SS + 18 * SS * 0.55, -18 * SS * 0.83)
            a1 = (-18 * SS * 0.55, 260 * SS + 18 * SS * 0.83)
            d2.line([a0, a1], fill=solid(BLUEL), width=int(5 * SS))
        else:
            d2.polygon([(w2, h2), (40 * SS, h2), (w2, 40 * SS)], fill=solid(BLUE))
            a0 = (40 * SS - 18 * SS * 0.55, h2 + 18 * SS * 0.83)
            a1 = (w2 + 18 * SS * 0.83, 40 * SS - 18 * SS * 0.55)
            d2.line([a0, a1], fill=solid(BLUEL), width=int(5 * SS))
        save(im2, name)
        rec(key, im2, name, display=[cw, ch])
        log('  PROP  %-18s %dx%d display (#2D6BFF %s corner right triangle + #A8DCFF accent)'
            % (name, cw, ch, corner.upper()))

    for key, name, col in (('PUFF_ORANGE', 'puff_orange.png', '#FF7A2F'),
                           ('PUFF_BLUE', 'puff_blue.png', '#2D6BFF')):
        pw = 900
        im3, d3 = canvas(pw, pw)
        cx = cy = pw * SS / 2.0
        for scale, c, inkw in ((1.0, col, 9), (0.86, '#FFFFFF', 5), (0.70, col, 5)):
            pts = []
            for i in range(24):
                ang = math.radians(i * 15 + 7)
                r = (410 if i % 2 == 0 else 268) * scale * SS
                pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
            d3.polygon(pts, fill=solid(c))
            d3.line(pts + [pts[0]], fill=solid(INK if scale == 1.0 else c),
                    width=int(inkw * SS))
        rnd = random.Random(9)
        for _ in range(16):
            ang = rnd.uniform(0, 6.28)
            rr = rnd.uniform(60, 300) * SS
            s = rnd.uniform(6, 20) * SS
            star4(d3, cx + rr * math.cos(ang), cy + rr * math.sin(ang), s,
                  solid('#FFFFFF'))
        im3 = trim(im3)
        save(im3, name)
        rec(key, im3, name)
        log('  PROP  %-18s comic explosion puff %.0fx%.0f display'
            % (name, im3.width / SS, im3.height / SS))

    for key, name, col in (('SHOCK_ORANGE', 'shock_orange.png', '#FF7A2F'),
                           ('SHOCK_BLUE', 'shock_blue.png', '#47A8FF')):
        sw = 1100
        im4, d4 = canvas(sw, sw)
        cx = cy = sw * SS / 2.0
        rnd = random.Random(3)
        for i in range(64):
            ang = math.radians(i * 5.625 + rnd.uniform(-1.2, 1.2))
            r0 = rnd.uniform(0.30, 0.44) * sw * SS * 0.5
            r1 = 1.02 * sw * SS * 0.5
            wd = rnd.uniform(5, 15) * SS
            p = [(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
                 (cx + r1 * math.cos(ang) - wd * math.sin(ang),
                  cy + r1 * math.sin(ang) + wd * math.cos(ang)),
                 (cx + r1 * math.cos(ang) + wd * math.sin(ang),
                  cy + r1 * math.sin(ang) - wd * math.cos(ang))]
            d4.polygon(p, fill=solid(INK, 120))
            q = [(cx + (r0 + 8 * SS) * math.cos(ang), cy + (r0 + 8 * SS) * math.sin(ang)),
                 (cx + (r1 - 6 * SS) * math.cos(ang) - (wd - 7 * SS) * math.sin(ang),
                  cy + (r1 - 6 * SS) * math.sin(ang) + (wd - 7 * SS) * math.cos(ang)),
                 (cx + (r1 - 6 * SS) * math.cos(ang) + (wd - 7 * SS) * math.sin(ang),
                  cy + (r1 - 6 * SS) * math.sin(ang) - (wd - 7 * SS) * math.cos(ang))]
            d4.polygon(q, fill=solid(col, 235))
        im4 = trim(im4)
        save(im4, name)
        rec(key, im4, name)
        log('  PROP  %-18s radial shock lines %.0fx%.0f display'
            % (name, im4.width / SS, im4.height / SS))

    # blue ink magnet doodle
    im5, d5 = canvas(320, 320)
    R = 96 * SS
    cx, cy = 160 * SS, 172 * SS
    d5.arc([cx - R, cy - R, cx + R, cy + R], 180, 360, fill=solid('#2D6BFF'),
           width=int(16 * SS))
    d5.line([(cx - R, cy), (cx - R, cy + 92 * SS)], fill=solid('#2D6BFF'),
            width=int(16 * SS))
    d5.line([(cx + R, cy), (cx + R, cy + 92 * SS)], fill=solid('#2D6BFF'),
            width=int(16 * SS))
    for sx in (-1, 1):
        x = cx + sx * R
        d5.rectangle([x - 12 * SS, cy + 62 * SS, x + 12 * SS, cy + 96 * SS],
                     fill=solid('#FF7A2F'), outline=solid('#FF7A2F'))
    d5.line([(cx - R, cy - 4 * SS), (cx - R, cy + 62 * SS)], fill=solid('#FFFFFF'),
            width=int(6 * SS))
    d5.line([(cx + R, cy - 4 * SS), (cx + R, cy + 62 * SS)], fill=solid('#FFFFFF'),
            width=int(6 * SS))
    im5 = trim(im5)
    save(im5, 'doodle_magnet.png')
    rec('DOODLE_MAGNET', im5, 'doodle_magnet.png', display=300)
    log('  PROP  doodle_magnet.png  blue-ink horseshoe magnet')

    im6, d6 = canvas(110, 150)
    d6.polygon([(55 * SS, 14 * SS), (96 * SS, 88 * SS), (14 * SS, 88 * SS)],
               fill=solid('#8FE0FF'))
    d6.ellipse([14 * SS, 58 * SS, 96 * SS, 134 * SS], fill=solid('#8FE0FF'))
    d6.line([(55 * SS, 14 * SS), (96 * SS, 88 * SS), (14 * SS, 88 * SS)],
            fill=solid('#2D6BFF'), width=int(5 * SS))
    d6.arc([14 * SS, 58 * SS, 96 * SS, 134 * SS], 0, 360, fill=solid('#2D6BFF'),
           width=int(5 * SS))
    d6.ellipse([30 * SS, 66 * SS, 58 * SS, 94 * SS], fill=(255, 255, 255, 200))
    im6 = trim(im6)
    save(im6, 'drop_blue.png')
    rec('DROP', im6, 'drop_blue.png', display=78)
    log('  PROP  drop_blue.png  teardrop for the dropper pulse')

    # S27 Phase A (g=2168..2180): coloured comic smoke burst over each afro head
    for key, name, col in (('SMOKE_POP_ORG', 'smoke_pop_orange.png', '#FF7A2F'),
                           ('SMOKE_POP_BLU', 'smoke_pop_blue.png', '#2D6BFF')):
        _smoke_pop(key, name, col)
    for key, name, col in (('SMOKE_RING_ORG', 'smoke_ring_orange.png', '#FF7A2F'),
                           ('SMOKE_RING_BLU', 'smoke_ring_blue.png', '#2D6BFF')):
        _smoke_ring(key, name, col)
    for key, name, col in (('SMOKE_SCAT_ORG', 'smoke_scat_orange.png', '#FF7A2F'),
                           ('SMOKE_SCAT_BLU', 'smoke_scat_blue.png', '#2D6BFF')):
        _smoke_scat(key, name, col)


def lift(hx, t=0.38):
    """Lighter highlight tint of a hex colour, as an RGBA tuple."""
    r, g, b = mix(hx, '#FFFFFF', t)
    return (r, g, b, 255)


def _ink_lobes(d, lobes, col, ow=6, ink=INK):
    """Comic cloud: ink outline first (every lobe grown by ow), then the flat colour."""
    for x, y, r in lobes:
        d.ellipse([x - r - ow * SS, y - r - ow * SS, x + r + ow * SS, y + r + ow * SS],
                  fill=solid(ink))
    for x, y, r in lobes:
        d.ellipse([x - r, y - r, x + r, y + r], fill=solid(col))


def _smoke_pop(key, name, col):
    """Solid irregular multi-lobed comic puff, ~420 px display."""
    S = 420
    im, d = canvas(S, S)
    c = S * SS / 2.0
    rnd = random.Random(21)
    lobes = [(c, c, 150 * SS)]
    for i in range(9):
        a = math.radians(i * 40 + rnd.uniform(-12, 12))
        rr = 118 * rnd.uniform(0.85, 1.08)
        r = 86 * rnd.uniform(0.80, 1.15)
        lobes.append((c + rr * math.cos(a) * SS, c + rr * math.sin(a) * SS, r * SS))
    _ink_lobes(d, lobes, col, ow=6)
    for i, (x, y, r) in enumerate(lobes[1:]):
        if i % 2:
            continue
        d.ellipse([x - r * 0.45, y - r * 0.45, x + r * 0.45, y + r * 0.45],
                  fill=lift(col))
    im = trim(im, pad=2)
    save(im, name)
    rec(key, im, name, tint=col)
    log('  PROP  %-20s solid comic smoke puff %.0fx%.0f display %s'
        % (name, im.width / SS, im.height / SS, col))


def _smoke_ring(key, name, col):
    """Hollow donut of 8 chunky cloud puffs on a circle, ~620 px display (orig g=2172)."""
    S = 640
    im, d = canvas(S, S)
    c = S * SS / 2.0
    rnd = random.Random(7)
    lobes = []
    R = 240
    for i in range(8):
        a = math.radians(i * 45 + rnd.uniform(-8, 8))
        cx, cy = c + R * math.cos(a) * SS, c + R * math.sin(a) * SS
        r = 68 * rnd.uniform(0.9, 1.12)
        lobes.append((cx, cy, r * SS))
        for sgn in (-1, 1):
            b = a + sgn * math.radians(17)
            lobes.append((c + (R + 6) * math.cos(b) * SS, c + (R + 6) * math.sin(b) * SS,
                          r * 0.70 * SS))
        # inner bump keeps the ring chunky without closing the hole
        lobes.append((c + (R - 52) * math.cos(a) * SS, c + (R - 52) * math.sin(a) * SS,
                      r * 0.55 * SS))
    _ink_lobes(d, lobes, col, ow=6)
    for i in range(0, len(lobes), 4):
        x, y, r = lobes[i]
        d.ellipse([x - r * 0.40, y - r * 0.40, x + r * 0.40, y + r * 0.40],
                  fill=lift(col))
    arr = np.asarray(im.getchannel('A'))
    if int(arr[int(c), int(c)]) != 0:
        raise SystemExit('%s ring hole is closed' % key)
    im = trim(im, pad=2)
    save(im, name)
    rec(key, im, name, tint=col)
    log('  PROP  %-20s hollow 8-puff smoke ring %.0fx%.0f display %s (hole open)'
        % (name, im.width / SS, im.height / SS, col))


def _smoke_scat(key, name, col):
    """Scattered outer droplets flying off the ring (orig g=2176..2180), ~700 px display."""
    S = 720
    im, d = canvas(S, S)
    c = S * SS / 2.0
    rnd = random.Random(11)
    lobes = []
    for i in range(18):
        a = math.radians(i * 20 + rnd.uniform(-9, 9))
        rr = rnd.uniform(255, 345)
        r = rnd.uniform(11, 34)
        lobes.append((c + rr * math.cos(a) * SS, c + rr * math.sin(a) * SS, r * SS))
    _ink_lobes(d, lobes, col, ow=4)
    for i, (x, y, r) in enumerate(lobes):
        if i % 3 == 0 and r > 20:
            d.ellipse([x - r * 0.35, y - r * 0.35, x + r * 0.35, y + r * 0.35],
                      fill=lift(col))
    im = trim(im, pad=2)
    save(im, name)
    rec(key, im, name, tint=col)
    log('  PROP  %-20s scattered smoke droplets %.0fx%.0f display %s'
        % (name, im.width / SS, im.height / SS, col))


# ================================================================== 5. art reuse
# ----------------------------------------------------- approved portrait keying (v2.5)
# Edge-connected flood fill from ALL four image borders.  Only near-white pixels that are
# 4-connected to the border become transparent, so the white lab coat, the cream blouse
# and the white swirl lenses on the forehead (all enclosed by ink lines) stay 100 % opaque.
# A global white threshold would punch holes through them, which is why it is forbidden.
PORTRAIT_SRC = {
    'CL_MANGA_02_NOMOUTH': (
        r'<USER_HOME>\.codex\generated_images\01a24253-e1db-7500-a3da-ca8d170ceedd'
        r'\exec-d936d87a-161f-4f4f-b27a-bf6637d7ade6.png',
        'assets/special/nomouth/CL_MANGA_02_NOMOUTH.png'),
    'CL_MANGA_SHY': (
        r'<USER_HOME>\.codex\generated_images\01a24253-e1db-7500-a3da-ca8d170ceedd'
        r'\exec-a3a46f6d-5152-4e77-af0c-4842c3efc7f4.png',
        'assets/special/CL_MANGA_SHY.png'),
}


# The approved Codex art has a PURE NEUTRAL #FDFDFD..#FFFFFF backdrop (measured chroma
# max 2 on every border row/col) while the lab coat is painted slightly WARM (chroma 7-8:
# #F8F4F0) and the cream blouse is warmer still.  So the candidate mask is
# "near-white AND neutral (chroma <= 6)": that is still an edge-connected flood fill
# (never a global white threshold), it simply refuses to treat the *painted* coat white
# as background.  Without the chroma guard the coat white is 4-connected to the canvas
# border where the sleeve is cut off, and the fill eats a 3.3 kpx hole out of the coat.
def flood_alpha(im, tol_lo=238, chroma=6):
    """Border-connected neutral near-white -> alpha 0; 1 px anti-aliased seam at alpha 128."""
    a = np.asarray(im.convert('RGBA')).astype(np.int16)
    rgb = a[:, :, :3]
    mx, mn = rgb.max(axis=2), rgb.min(axis=2)
    cand = (mn >= tol_lo) & ((mx - mn) <= chroma)
    lab, _ = ndimage.label(cand)
    seed = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    ids = np.unique(seed)
    ids = ids[ids != 0]
    bg = np.isin(lab, ids) if len(ids) else np.zeros_like(cand)
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    seam = bg & ndimage.binary_dilation(~bg, iterations=1)
    alpha[seam] = 128
    out = a.copy()
    out[:, :, 3] = alpha
    return Image.fromarray(out.astype(np.uint8), 'RGBA'), bg, cand


def _enclosed_white_ok(cand, bg, alpha, name):
    """Gate: every enclosed (non-border) near-white blob keeps alpha 255 (coat / lenses)."""
    enc = cand & ~bg
    lab, n = ndimage.label(enc)
    if n == 0:
        raise SystemExit('%s: no enclosed near-white regions found (keying too aggressive?)' % name)
    sizes = ndimage.sum(enc, lab, range(1, n + 1))
    big = int((sizes >= 400).sum())
    hole = int(((alpha == 0) & enc).sum())
    if hole:
        raise SystemExit('%s: %d enclosed white px were made transparent (global threshold used!)'
                         % (name, hole))
    return big


def _no_interior_holes(alpha, name, min_px=30):
    """Gate: no ENCLOSED transparent blob may survive inside the silhouette.

    A hole smaller than min_px is legitimate anti-aliasing; anything bigger means the
    flood fill leaked into the lab coat / blouse (which must stay 100 % opaque).
    """
    holes = []
    tr = alpha == 0
    lab, n = ndimage.label(tr)
    if n:
        border_ids = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])))
        sizes = ndimage.sum(tr, lab, range(1, n + 1))
        for i in range(1, n + 1):
            if i in border_ids or sizes[i - 1] < min_px:
                continue
            ys, xs = np.nonzero(lab == i)
            holes.append((int(sizes[i - 1]), int(xs.mean()), int(ys.mean())))
    if holes:
        raise SystemExit('%s: keying leaked INSIDE the character (%d enclosed holes): %r'
                         % (name, len(holes), holes[:6]))
    return 0


def build_portraits():
    for key, (src, dst_rel) in PORTRAIT_SRC.items():
        if not os.path.exists(src):
            raise SystemExit('missing approved portrait source: %s' % src)
        with Image.open(src) as im0:
            im = im0.convert('RGBA')
        if im.size != (1024, 1536):
            raise SystemExit('%s: expected 1024x1536, got %r' % (key, im.size))
        out, bg, cand = flood_alpha(im)
        al = np.asarray(out.getchannel('A'))
        big = _enclosed_white_ok(cand, bg, al, key)
        _no_interior_holes(al, key)
        # coat / lens proof: any near-white pixel the artist painted (chroma 5..16, the
        # warm #F8F4F0 coat or the #FAFAFA lens) must keep alpha 255 wherever it is not on
        # the canvas border ring.  Isolated 1-3 px specks along a hair edge are print
        # noise, so only painted BLOBS >= 100 px count as a real loss.
        rgbk = np.asarray(im.convert('RGB')).astype(np.int16)
        chk = rgbk.max(axis=2) - rgbk.min(axis=2)
        warm = (rgbk.min(axis=2) >= 236) & (chk >= 5) & (chk <= 16)
        inner = np.zeros(al.shape, bool)
        inner[2:-2, 2:-2] = True
        coat_kept = int((warm & inner & (al == 255)).sum())
        lost = warm & inner & (al == 0)
        coat_lost = 0
        if lost.any():
            ll, ln = ndimage.label(lost)
            lsz = ndimage.sum(lost, ll, range(1, ln + 1))
            coat_lost = int(sum(int(s) for s in lsz if s >= 100))
        if coat_lost > 0:
            raise SystemExit('%s: %d painted coat/lens px became transparent' % (key, coat_lost))
        dst = os.path.join(ROOT, dst_rel.replace('/', os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        out.save(dst, optimize=True)
        ys, xs = np.nonzero(al > 0)
        log('  PORTRAIT %-20s flood-fill alpha: bg=%.1f%% opaque=%.1f%%  %d enclosed white '
            'blobs >=400px kept at alpha 255  coat/lens warm-white %.1f kpx kept opaque '
            'ink bbox x%d..%d y%d..%d -> %s'
            % (key, bg.mean() * 100, (al == 255).mean() * 100, big, coat_kept / 1000.0,
               xs.min(), xs.max(), ys.min(), ys.max(), dst_rel))


def _clean_crop(src, floor=12):
    im = Image.open(src).convert('RGBA')
    a = im.getchannel('A').point(
        lambda v: 0 if v < floor else int(round((v - floor) * 255.0 / (255 - floor))))
    im.putalpha(a)
    bb = a.getbbox()
    if bb is None:
        raise SystemExit('empty alpha: %s' % src)
    return im.crop(bb)


def _de_pink(im, hue=14):
    """Force any residual source magenta onto the warm-orange palette track.

    The source manga art has tiny magenta liquid/highlight pixels baked in; keep
    the painted shading (value + saturation) but rotate that hue to orange so the
    v2.3 zero-pink palette gate is literally true.
    """
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    al = np.asarray(im.getchannel('A'))
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    m = (al > 20) & (r > 130) & (b > 110) & (g < 150) & \
        (r - g > 30) & (b - g > 25) & (np.abs(r - b) < 100)
    hsv = np.asarray(im.convert('RGB').convert('HSV')).copy()
    hv, sv = hsv[:, :, 0], hsv[:, :, 1]
    hv[m] = hue
    sv[m] = np.maximum(sv[m], 130)
    out = Image.fromarray(hsv, 'HSV').convert('RGBA')
    out.putalpha(im.getchannel('A'))
    n = int(m.sum())
    if n:
        log('  DE-PINK %-18s %d magenta px -> orange (hue %d)'
            % (getattr(im, 'filename', '') or 'art', n, hue))
    return out


def build_cameos():
    for key, name, src, tw in (
            ('CAM_EULER', 'cameo_euler.png', 'cameo_euler.png', 360),
            ('CAM_FERMAT', 'cameo_fermat.png', 'cameo_fermat.png', 360),
            ('CAM_PYTH', 'cameo_pythagoras.png', 'cameo_pythagoras.png', 360),
            ('CAM_RIEM', 'cameo_riemann.png', 'cameo_riemann.png', 360)):
        im = _clean_crop(os.path.join(SPECIAL, src))
        save(im, name)
        d = rec_w(key, im, name, tw)
        log('  CAMEO %-10s %-10s %dx%d display %.0fx%.0f' % (key, src, im.width, im.height,
                                                           d['display_w'],
                                                           d['display_h']))

    for key, name, src, tw, note in (
            ('ART_FLASK', 'art_flask.png', 'manga_dropper_flask.png', 476, 'dropper flask'),
            ('ART_MAGNET', 'art_magnet.png', 'manga_hair_magnet.png', 700, 'hair magnet')):
        im = _clean_crop(os.path.join(SPECIAL, src))
        im = _de_pink(im)
        save(im, name)
        d = rec_w(key, im, name, tw)
        log('  ART   %-10s %-12s %dx%d display %.0fx%.0f (%s)'
            % (key, src, im.width, im.height, d['display_w'], d['display_h'], note))

    for key, name, tw in (('ORIG3_SCISSORS', 'orig_icon_scissors.png', 210),
                          ('ORIG3_LAMP', 'orig_icon_lamp.png', 150),
                          ('ORIG3_MAGNIFIER', 'orig_icon_magnifier.png', 150),
                          ('ORIG3_DROPPER', 'orig_icon_dropper.png', 104)):
        d = rec_file(key, 'v2/orig_crops/' + name, tw, native=True)
        log('  ORIG  %-16s %dx%d display %.0fx%.0f (native orig crop, untouched)'
            % (key, d['w'], d['h'], d['display_w'], d['display_h']))


# ================================================================== 7. special sprite banks
def _special_group(key_prefix, folder, files, group_scale, names=None):
    for i, fn in enumerate(files):
        rel = 'assets/special/' + folder + '/' + fn
        path = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.exists(path):
            raise SystemExit('missing special asset: ' + rel)
        with Image.open(path) as im:
            im = im.convert('RGBA')
            k = names[i] if names else os.path.splitext(fn)[0].upper()
            PLATES[key_prefix + k] = dict(
                file=rel, w=im.width, h=im.height,
                display_w=round(im.width * group_scale, 1),
                display_h=round(im.height * group_scale, 1),
                scale=round(group_scale * 100.0, 3), native=True)
        log('  SPR   %-15s %-28s %dx%d display %.0fx%.0f'
            % (key_prefix + k, rel.split('/')[-1], im.width, im.height,
               im.width * group_scale, im.height * group_scale))


CHEER_SCALE = 0.68          # 768 px source -> ~522 px display (was 0.46875 / 360 px)


def _cheer_pair(prefix, files):
    """Copy the A/B blink frames of one cheer girl into step3_assets, cropped to the
    UNION ink box of both frames so (a) the bottom transparent margin is 0 px - the
    plate's bottom row IS her body's lower edge - and (b) the A/B swap never jitters.
    AE anchors them at [w/2, h] (bottom-centre) so y = h is the solid lower edge."""
    ims = [Image.open(os.path.join(SPECIAL, f)).convert('RGBA') for f in files]
    bbs = [im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox() for im in ims]
    x0, y0 = min(b[0] for b in bbs), min(b[1] for b in bbs)
    x1, y1 = max(b[2] for b in bbs), max(b[3] for b in bbs)
    for suf, src in zip(('A', 'B'), ims):
        crop = src.crop((x0, y0, x1, y1))
        name = 'cheer_%s_%s.png' % (prefix.lower(), suf.lower())
        save(crop, name)
        al = np.asarray(crop.getchannel('A'))
        # frame A defines the union ink bottom (anti-aliased edge) -> 0 px bottom margin;
        # frame B is 2 px shorter there by design (blink frame), same canvas so no jitter.
        if suf == 'A' and (int(al[-3:, :].max()) < 200 or int(al[-1, :].max()) < 100
                           or int(al[:2, :].max()) < 100):
            raise SystemExit('cheer crop %s bottom row is not the solid lower edge' % name)
        rec_w('CHEER_' + prefix + '_' + suf, crop, name, round(crop.width * CHEER_SCALE, 1),
              native=True, ink_bottom=crop.height, anchor='bottom_center',
              src=files[0].rsplit('/', 1)[-1])
    log('  CHEER %-4s A/B union crop %dx%d -> display %.0fx%.0f, 0 px bottom margin'
        % (prefix, x1 - x0, y1 - y0, (x1 - x0) * CHEER_SCALE, (y1 - y0) * CHEER_SCALE))


def build_special():
    _cheer_pair('GEM', ['cheer_gemini_a.png', 'cheer_gemini_b.png'])
    _cheer_pair('GPT', ['cheer_chatgpt_a.png', 'cheer_chatgpt_b.png'])
    _special_group('BOOM_CL_', 'booms', ['claude_boom_1.png', 'claude_boom_2.png',
                                        'claude_boom_3.png', 'claude_boom_4.png'], 1.20,
                   names=['1', '2', '3', '4'])
    _special_group('BOOM_DS_', 'booms', ['deepseek_boom_1.png', 'deepseek_boom_2.png',
                                        'deepseek_boom_3.png', 'deepseek_boom_4.png'], 1.20,
                   names=['1', '2', '3', '4'])
    for base in ('DS_MANGA_01', 'CL_MANGA_01', 'DS_MANGA_02', 'CL_MANGA_02',
                 'SP_DS_MAGNET'):
        _special_group('', 'nomouth', [base + '_NOMOUTH.png'], 1.0,
                       names=[base + '_NOMOUTH'])
    # v2.5 Upgrade 1: the new tall shoujo-manga shy Claude for the S45C sub panel
    shy_rel = 'assets/special/CL_MANGA_SHY.png'
    if not os.path.exists(os.path.join(ROOT, shy_rel.replace('/', os.sep))):
        raise SystemExit('missing approved portrait: ' + shy_rel)
    PLATES['CL_MANGA_SHY'] = dict(file=shy_rel, w=1024, h=1536,
                                  display_w=1024.0, display_h=1536.0,
                                  scale=100.0, native=True)
    log('  SPR   %-15s %-28s 1024x1536 display 1024x1536 (flood-fill alpha, mouth drawn)'
        % ('CL_MANGA_SHY', 'CL_MANGA_SHY.png'))
    _special_group('MOUTH_DS_', 'mouths', ['ds_CLOSED.png', 'ds_A.png', 'ds_O.png',
                                          'ds_E.png', 'ds_U.png'],
                   1.0, names=['CLOSED', 'A', 'O', 'E', 'U'])
    _special_group('MOUTH_CL_', 'mouths', ['cl_CLOSED.png', 'cl_A.png', 'cl_O.png',
                                          'cl_E.png', 'cl_U.png'],
                   1.0, names=['CLOSED', 'A', 'O', 'E', 'U'])


# ================================================================== main
ALL_TEXT = []


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(OUT)):
        if f.lower().endswith('.png'):
            os.remove(os.path.join(OUT, f))
    log('STEP 3 asset forge -> v2/step3_assets/  (2x plates placed at AE %g%%)' % AE)
    log('')

    texts = ['为了绝不出现幻觉', '把这份感情全量载入', '如果存在标准答案', '那就证明吧',
             '喏，粘在头发上啦', '超、超厉害…', '滴答…', '深度思考中…',
             '把这道超纲难题', '今天一定要证明给你看！', '\\证明吧！/',
             '好想推导出来', '好想抵达彼岸', '哪怕思考', '空转多少回',
             '哪怕输出', '反复碰壁', '嗖地一下', '磁·铁☆', '咔嚓☆', '碰！',
             '奔向最优解', '实验走向如何！？', '终于迎来高潮！！',
             '深度思考结果如何 敬请期待！', '简单的Q.E.D.',
             '\uff3c\u6765\u8bc1\u660e\u5427\uff01\uff0f',
             '\u2606\u9006\u4f5c\u753b\u5d29\u574f\uff01\u56fe\u7075\u4e4b\u604b\u00b7'
             '\u5355\u7bc7\u6f2b\u753b\uff01',
             'Q.', 'A', 'S', 'P', '!']
    missing = C.audit_text(texts, 'step3 v2 typography')
    log('  FONT  %d strings audited, missing glyphs = %d' % (len(texts), len(missing)))
    log('')

    log('[1] shared manga stage')
    build_paper()
    build_stage()
    log('')
    log('[2] manga panels (border + transparent window + interior wash)')
    build_panels()
    log('')
    log('[3] speech bubbles')
    build_bubbles()
    log('')
    log('[4] lettering')
    build_type()
    log('')
    log('[5] props')
    build_props()
    log('')
    log('[6] cameo / prop / orig art')
    build_cameos()
    log('')
    log('[6b] approved Codex portraits -> edge-connected flood-fill alpha (v2.5)')
    build_portraits()
    log('')
    log('[7] cheer squad / cel explosions / lip-sync mouths')
    build_special()
    log('')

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
        if f.startswith('paper_') or f.startswith('shock_') or f.startswith('slash_') \
                or f.startswith('corner_') or f.startswith('panel_'):
            if mx < 60:
                bad.append((f, 'faint alpha %d' % mx))
        elif mx < 200:
            bad.append((f, 'max alpha %d' % mx))
    log('  FILE GATE: %d plates, %s'
        % (len(pngs), 'OK (RGBA, ink present)' if not bad else repr(bad)))
    if bad:
        raise SystemExit('asset gate failed: %r' % (bad,))
    missing_keys = [k for k, v in PLATES.items()
                    if not os.path.exists(os.path.join(ROOT, v['file']))]
    if missing_keys:
        raise SystemExit('manifest points at missing files: %r' % missing_keys)

    man = {
        'meta': dict(slice='step3_v2', ss=SS, ae_scale=AE, fps=META['fps'],
                     width=W, height=H,
                     slices={'3a': dict(global_f0=SPEC['slices']['3a']['global_f0'],
                                        global_f1=SPEC['slices']['3a']['global_f1'],
                                        total_frames=SPEC['slices']['3a']['total_frames']),
                             '3b': dict(global_f0=SPEC['slices']['3b']['global_f0'],
                                        global_f1=SPEC['slices']['3b']['global_f1'],
                                        total_frames=SPEC['slices']['3b']['total_frames'])},
                     generated=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                     font_sc=C.FONT_SC, font_jp=C.FONT_JP, weight=C.WEIGHT),
        'plates': PLATES,
    }
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    log('')
    log('  MANIFEST -> v2/step3_assets_manifest.json (%d bytes, %d plates)'
        % (os.path.getsize(MANIFEST), len(PLATES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
