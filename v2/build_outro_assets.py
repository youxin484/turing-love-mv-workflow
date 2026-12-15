#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - Step 5B OUTRO asset forge.

Reads  v2/outro_v2_spec.json          (authoritative frame-locked outro spec)
       assets/special/*.png           (cameos / chibi pops / cheer sprites / 4-frame booms)
       assets_norm/*.png              (the two iris face-centre probes)
       v2/step4_assets/board4.png     (the exact Step 4 wooden-framed green chalkboard)
Writes v2/outro_assets/*.png  +  v2/outro_assets_manifest.json

Everything is forged at 2x and placed at 50 % inside AE (the proven Norainu crisp-sticker
pipeline of build_step4_assets.py, imported as a module so the glyph stack, the tofu gate,
chalkify and the sticker engine are byte-identical).

ZERO-PINK GATE (Rule #7) uses the HUE window of v2/pinkgate.py (315..350 deg, sat >= .40,
val >= .35) so desaturated purple blend pixels never raise a false alarm.  Every FORGED plate
must be 0.  Two classes of imported sprite are explicitly exempt and are never butchered:
  * cheer_gemini_a.png            - canonical Gemini chibi art (cute pink/purple iris + hair)
  * assets_norm/CL_* chibi sprites - AGENTS.md 2.1 mandates the cyan/magenta eye slivers and
    the warm-pink hair highlight blocks (<= 309 px per sprite)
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

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import common as C  # noqa: E402
import build_step4_assets as S4  # noqa: E402   (chalkify / sticker / gradient / heart_points)
import pinkgate  # noqa: E402

SPEC_PATH = os.path.join(_HERE, 'outro_v2_spec.json')
OUT = os.path.join(_HERE, 'outro_assets')
MANIFEST = os.path.join(_HERE, 'outro_assets_manifest.json')
LOG_PATH = os.path.join(_HERE, 'build_outro_assets_log.txt')
NORM_MANIFEST = os.path.join(ROOT, 'assets_norm', 'norm_manifest.json')

SS = 2
AE = 50.0

with open(SPEC_PATH, encoding='utf-8') as _f:
    SPEC = json.load(_f)
with open(NORM_MANIFEST, encoding='utf-8') as _f:
    NORM = json.load(_f)
PAL = SPEC['palette']
BLUE, ORANGE = PAL['blue'], PAL['orange']
DEEP_ORANGE = PAL['orange_deep']
W, H = SPEC['meta']['width'], SPEC['meta']['height']

REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def solid(h, a=255):
    return C.rgb(h, a)


def save(im, name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    if im.mode != 'RGBA':
        im = im.convert('RGBA')
    im.save(p, optimize=False, compress_level=6)
    return p


PLATES = {}


def rec(key, im, name, scale=AE, **extra):
    d = dict(file='v2/outro_assets/' + name, w=im.width, h=im.height,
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


# ================================================================ rule #7 de-pink (hue based)
def de_pink_hue(im, target=DEEP_ORANGE, mix=0.72, hue_lo=313.0, hue_hi=352.0):
    """Pull every pink/magenta pixel onto the warm-orange track (hue window of pinkgate)."""
    a = np.asarray(im.convert('RGBA'))
    rgb = a[:, :, :3].astype(np.float32)
    al = a[:, :, 3]
    m = pinkgate.pink_mask(rgb.astype(np.uint8), al, hue_lo=hue_lo, hue_hi=hue_hi)
    n = int(m.sum())
    if not n:
        return im, 0
    tgt = np.array(C.rgb(target)[:3], dtype=np.float32)
    out = rgb.copy()
    out[m] = (1.0 - mix) * rgb[m] + mix * tgt
    o = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    o.putalpha(im.getchannel('A'))
    return o, n


# ================================================================ 1. solid sticker text
def build_lyric(key, text, glyph_h, stroke, fill, max_w=1720):
    if isinstance(stroke, list):
        art, gw, gh, size = S4.fit_sticker(text, glyph_h * SS, max_w * SS, tuple(stroke),
                                           13 * SS, '#FFFFFF', 9 * SS, fill_split=tuple(fill))
        face = tuple(stroke)
    else:
        art, gw, gh, size = S4.fit_sticker(text, glyph_h * SS, max_w * SS, stroke, 13 * SS,
                                           '#FFFFFF', 9 * SS, fill=fill)
        face = stroke
    art = trim(art, pad=6)
    name = 'ly_%s.png' % key.lower().replace('ly_', '')
    save(art, name)
    rec(key, art, name, text=text, glyph_h=round(gh / SS, 1), glyph_w=round(gw / SS, 1),
        stroke=stroke)
    log('  LY   %-6s %-12s glyph %5.1fx%5.1f  sticker %5.1fx%5.1f  (%s)'
        % (key, text, gw / SS, gh / SS, art.width / SS, art.height / SS,
           'duet split' if isinstance(stroke, list) else stroke))
    return art


def build_proof():
    T = SPEC['giant']['text']
    gh_target = SPEC['giant']['glyph_h']
    for key, col, fill in (('proof_o', ORANGE, '#FFD9BE'), ('proof_b', BLUE, '#D6E4FF')):
        art, gw, gh, size = S4.fit_sticker(T, gh_target * SS, 1760 * SS, col, 15 * SS,
                                           '#FFFFFF', 9 * SS, fill=fill)
        art = trim(art, pad=6)
        save(art, key + '.png')
        rec(key.upper(), art, key + '.png', text=T, glyph_h=round(gh / SS, 1),
            glyph_w=round(gw / SS, 1), stroke=col)
        log('  GNT  %-10s %s glyph %5.1f  sticker %5.1fx%5.1f'
            % (key, T, gh / SS, art.width / SS, art.height / SS))

    for key, split, fill in (('proof_bo', (BLUE, ORANGE), ('#D6E4FF', '#FFD9BE')),
                             ('proof_ob', (ORANGE, BLUE), ('#FFD9BE', '#D6E4FF'))):
        art, gw, gh, size = S4.fit_sticker(T, gh_target * SS, 1760 * SS, split, 15 * SS,
                                           '#FFFFFF', 9 * SS, fill_split=fill)
        art = trim(art, pad=6)
        save(art, key + '.png')
        rec(key.upper(), art, key + '.png', text=T, glyph_h=round(gh / SS, 1),
            glyph_w=round(gw / SS, 1), stroke=list(split))
        log('  GNT  %-10s %s  split %s | %s' % (key, T, split[0], split[1]))

    # small slanted corner callouts:  \ 证明吧！ /
    for key, col in (('callout_o', ORANGE), ('callout_b', BLUE)):
        txt = '\\ ' + T + ' /'
        art, gw, gh, size = S4.fit_sticker(txt, 62 * SS, 640 * SS, col, 7 * SS, '#FFFFFF',
                                           6 * SS, fill='#FFFFFF')
        art = trim(art, pad=4)
        save(art, key + '.png')
        rec(key.upper(), art, key + '.png', text=txt, glyph_h=round(gh / SS, 1))
        log('  CAL  %-10s %-14r sticker %5.1fx%5.1f' % (key, txt, art.width / SS,
                                                        art.height / SS))


# ================================================================ 2. hearts + sparkles
def build_heart(key, c_top, c_bot, stroke, dia=150, rim=9, sw=10):
    pad = int((rim + sw) * SS + dia * SS * 0.10 + 8)
    side = int(dia * SS * 1.35 + 2 * pad)
    tile = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)

    def pts(scale):
        return C.heart_points(side / 2.0, side / 2.0 + dia * SS * 0.05, dia * SS * scale)

    d.polygon(pts(1.0 + (rim + sw) * 2.0 / dia), fill=solid('#FFFFFF'))
    d.polygon(pts(1.0 + sw * 2.0 / dia), fill=solid(stroke))
    fm = Image.new('L', (side, side), 0)
    ImageDraw.Draw(fm).polygon(pts(1.0), fill=255)
    grad = C.gradient((side, side), [(0.0, c_top), (1.0, c_bot)], angle=90).convert('RGBA')
    grad.putalpha(fm)
    tile.alpha_composite(grad)
    tile = tile.crop(tile.getbbox())
    name = 'heart_%s.png' % key
    save(tile, name)
    rec('HEART_' + key.upper(), tile, name)
    log('  HRT  %-6s sticker %.0fx%.0f display' % (key, tile.width / SS, tile.height / SS))
    return tile


def build_spark():
    for key, col in (('gold', PAL['gold']), ('white', '#FFFFFF')):
        side = 240 * SS
        im = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        cx = cy = side / 2.0
        r_out, r_in = 118 * SS, 22 * SS
        pts = []
        for i in range(8):
            a = math.pi * 2 * i / 8.0 - math.pi / 2
            r = r_out if i % 2 == 0 else r_in
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=solid(col))
        save(im, 'spark_%s.png' % key)
        rec('SPARK_' + key.upper(), im, 'spark_%s.png' % key)
        log('  SPK  %-6s %.0fx%.0f display' % (key, im.width / SS, im.height / SS))


def build_hero_heart():
    """GIANT HERO dual-colour heart (Fix 3): left half Sapphire #2D6BFF, right half Warm
    Orange #FF7A2F (HARD split, no blend -> no purple midpoint), crisp white rim + two white
    specular highlights, ZERO PINK.  Forged at 2x and placed at 50 % -> ~540x490 px display,
    i.e. the same giant centre punch as the original MV's heart at f=4876 / f=5206."""
    disp_w = 540.0
    squash = 1.0                         # this parametric heart is 1.11x wider than tall, so
                                         # the natural 540 px width already lands at ~490 px
    size = disp_w * SS                   # heart full width in 2x plate px
    rim = 13 * SS                        # white rim thickness (2x px) -> 13 px display
    pad = int(30 * SS)
    pw = int(size + 2 * pad)
    ph = int(size * 1.19 * squash + 2 * pad)
    cx, cy = pw / 2.0, ph / 2.0

    def pts(k):
        return [(cx + x, cy + y * squash) for x, y in C.heart_points(0.0, 0.0, size * k)]

    body_m = Image.new('L', (pw, ph), 0)
    ImageDraw.Draw(body_m).polygon(pts(1.0), fill=255)

    im = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon(pts(1.0 + 2.0 * rim / size), fill=solid('#FFFFFF'))     # crisp white rim
    # hard vertical split: left sapphire / right warm orange
    split = Image.new('RGB', (pw, ph), C.rgb(BLUE)[:3])
    ImageDraw.Draw(split).rectangle((int(round(cx)), 0, pw, ph), fill=C.rgb(ORANGE)[:3])
    body = split.convert('RGBA')
    body.putalpha(body_m)
    im.alpha_composite(body)

    # two crisp white specular highlights, clipped to the heart body
    def blob(rx, ry, angle, bx, by):
        L = int(2 * max(rx, ry)) + 10
        tile = Image.new('L', (L, L), 0)
        ImageDraw.Draw(tile).ellipse([L / 2.0 - rx, L / 2.0 - ry, L / 2.0 + rx, L / 2.0 + ry],
                                     fill=255)
        tile = tile.rotate(angle, resample=Image.BICUBIC)
        out = Image.new('L', (pw, ph), 0)
        out.paste(tile, (int(round(bx - L / 2.0)), int(round(by - L / 2.0))))
        return out

    h1 = blob(0.115 * size, 0.042 * size, 34,
              cx - 0.205 * size, cy - 0.255 * size * squash)
    h2 = blob(0.042 * size, 0.028 * size, 26,
              cx + 0.105 * size, cy - 0.300 * size * squash)
    from PIL import ImageChops
    hl = ImageChops.multiply(ImageChops.lighter(h1, h2), body_m)
    white = Image.new('RGBA', (pw, ph), (255, 255, 255, 255))
    white.putalpha(hl)
    im.alpha_composite(white)

    im = trim(im, pad=3)
    save(im, 'hero_heart.png')
    rec('HERO_HEART', im, 'hero_heart.png', note='left #2D6BFF | right #FF7A2F hard split')
    log('  HRT  hero   %.0fx%.0f display (left %s | right %s, white rim %d px, 2 speculars, '
        'ZERO PINK)' % (im.width / SS, im.height / SS, BLUE, ORANGE, rim / SS))


# ================================================================ 3. chalkboard + chalk
def copy_board():
    src = os.path.join(_HERE, 'step4_assets', 'board4.png')
    im = Image.open(src).convert('RGBA')
    save(im, 'board5.png')
    rec('BOARD5', im, 'board5.png', bw=SPEC['board']['w'], bh=SPEC['board']['h'])
    log('  BRD  board5.png %dx%d (2x) -> %.0fx%.0f display (exact Step 4 wooden-framed green '
        'chalkboard: tray + chalk sticks + eraser + corner doodles)'
        % (im.width, im.height, im.width / SS, im.height / SS))


def _glyph_ink(ch, size):
    """tight FILL ink box (2x px) of one glyph rendered at EXACTLY `size` - no stroke."""
    _tile, gbox = S4.sticker(ch, size, None, 0, None, 0, fill='#FFFFFF')
    return gbox[3] - gbox[1], gbox[2] - gbox[0]


def _fixed_size_for_cap(cap_ch, cap_h_2x):
    """ONE fixed font size whose capital `cap_ch` has a FILL ink height of cap_h_2x."""
    size = float(cap_h_2x) * 1.36
    for _ in range(16):
        h, _w = _glyph_ink(cap_ch, int(round(size)))
        k = cap_h_2x / max(1.0, float(h))
        if abs(k - 1.0) < 0.004:
            break
        size = max(12.0, size * k)
    return int(round(size))


def build_vertical_chalk_credit(txt, cap_h_2x, col, stroke_2x=7, rim_2x=5, gap_2x=14):
    """v2.13 fixed-font-size vertical chalk credit.

    ONE single font size for the WHOLE string (fitted so the capital S / D / C ink height is
    exactly cap_h_2x), then every glyph - uppercase, lowercase and CJK alike - is rendered at
    that EXACT same size, cropped to its tight ink box and stacked into one crisp column.
    (v2.12 called fit_sticker() per character, which inflated lowercase `e` to the same height
    as capital `S` -> `Deepseek娘`.)

    Returns (canvas, info dict).
    """
    caps = [c for c in txt if c in 'DSC']
    cap_ch = caps[0] if caps else txt[0]
    size = _fixed_size_for_cap(cap_ch, cap_h_2x)
    pad = stroke_2x + rim_2x + 2
    glyphs = []
    for ch in txt:
        tile, gbox = S4.sticker(ch, size, col, stroke_2x, '#FFFFFF', rim_2x, fill='#FFFFFF')
        bb = tile.getbbox()
        art = tile.crop(bb)
        fill_x = (gbox[0] + gbox[2]) / 2.0 - bb[0]
        fill_y = gbox[1] - bb[1]
        fill_h = gbox[3] - gbox[1]
        fill_w = gbox[2] - gbox[0]
        glyphs.append(dict(ch=ch, art=art, cx=fill_x, top=fill_y, h=fill_h, w=fill_w))
    tw = max(g['art'].width for g in glyphs) + 2 * pad
    th = sum(g['h'] for g in glyphs) + gap_2x * (len(glyphs) - 1) + 2 * pad
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    y = pad
    for g in glyphs:
        canvas.alpha_composite(g['art'], (int(round(tw / 2.0 - g['cx'])),
                                          int(round(y - g['top']))))
        y += g['h'] + gap_2x
    canvas = S4.chalkify(canvas, seed=80 + (ord(txt[0]) % 7), depth=0.28, holes=0.02)

    h_s, _w_s = _glyph_ink('S', size) if 'S' in txt else (0, 0)
    h_e, _w_e = _glyph_ink('e', size) if 'e' in txt else (0, 0)
    ratio = (h_s / float(h_e)) if h_e else 0.0
    info = dict(text=txt, font_size_2x=size, font_size_display=round(size / float(SS), 1),
                cap_2x=int(round(h_s if h_s else _glyph_ink(cap_ch, size)[0])),
                ink_S_2x=h_s, ink_e_2x=h_e, ink_ratio_S_over_e=round(ratio, 3),
                stroke_2x=stroke_2x, rim_2x=rim_2x, gap_2x=gap_2x,
                col=col, glyphs=len(glyphs))
    return canvas, info


def build_chalk():
    # ---- title: ONE bold vertical CHINESE chalk column 图灵之爱 (chalk white fill with a
    #      subtle Blue|Orange dual rim).  No stacked single English letters any more.
    #      Geometry is measured off the original MV's チューリングラブ (f=4950): the title
    #      column is 144 px wide and 794 px tall (y 86..879), centred at x = 992, i.e. right
    #      in the free gap between the two characters on the board.
    TITLE = '\u56fe\u7075\u4e4b\u7231'                     # 图灵之爱
    gh, gap = 320, 52                                      # 2x plate px -> 160 / 26 display
    tiles = []
    for ch in TITLE:
        a, _sw, _sh, _s = S4.fit_sticker(ch, gh, 420, (BLUE, ORANGE), 14,
                                         '#FFFFFF', 10, fill='#FFFFFF')
        tiles.append(trim(a.crop(a.getbbox()), pad=2))
    tw = max(t.width for t in tiles)
    th = sum(t.height for t in tiles) + gap * (len(tiles) - 1)
    canvas = Image.new('RGBA', (tw, th), (0, 0, 0, 0))
    y = 0
    for t in tiles:
        canvas.alpha_composite(t, ((tw - t.width) // 2, y))
        y += t.height + gap
    canvas = S4.chalkify(canvas, seed=71, depth=0.30, holes=0.02)
    save(canvas, 'chalk_title.png')
    rec('CHALK_TITLE', canvas, 'chalk_title.png', text=TITLE, stroke=[BLUE, ORANGE])
    log('  CHK  title col  %-12r %.0fx%.0f display (ONE vertical column, blue|orange rim, '
        'orig チューリングラブ column = 144x794 @ x 992)'
        % (TITLE, canvas.width / SS, canvas.height / SS))

    # ---- two vertical CHALK CREDITS, staggered exactly like the original's
    #      ナナヲアカリ (left, y 87..490) / feat.'sou (right, y 489..852).
    #      v2.13: DeepSeek娘 (sapphire rim) / Claude娘 (orange rim) - ONLY `图灵之爱` and `娘`
    #      are Chinese on the whole chalkboard.  ONE fixed font size per column so the capital
    #      D / S / C are unmistakably UPPERCASE (v2.12 fitted every character separately, which
    #      blew the lowercase `e` up to capital height -> `Deepseek娘`).
    CREDIT_RATIO = {}
    for key, txt, col, cap in (('l', '\u0044eepSeek\u5a18', BLUE, 84),      # DeepSeek娘
                               ('r', 'Claude\u5a18', ORANGE, 92)):           # Claude娘
        canvas, info = build_vertical_chalk_credit(txt, cap, col)
        name = 'chalk_v_%s.png' % key
        save(canvas, name)
        rec('CHALK_V_' + key.upper(), canvas, name, stroke=col, **info)
        CREDIT_RATIO[key] = info
        log('  CHK  vertical   %-12r %.0fx%.0f display  ONE fixed size %d (2x) = %.1f px '
            'display  ink S/e %s  %s rim' %
            (txt, canvas.width / SS, canvas.height / SS, info['font_size_2x'],
             info['font_size_display'],
             ('%.3f' % info['ink_ratio_S_over_e']) if info['ink_S_2x'] else 'n/a', col))

    # ---- HARD GATE (Item 3): capital `S` must be unmistakably taller than lowercase `e`
    r = CREDIT_RATIO['l']['ink_ratio_S_over_e']
    log('  CHK  CAP-HEIGHT GATE: DeepSeek娘  ink_height(S)=%d px / ink_height(e)=%d px = '
        '%.3f  (>= 1.25 required) -> %s'
        % (CREDIT_RATIO['l']['ink_S_2x'], CREDIT_RATIO['l']['ink_e_2x'], r,
           'OK capital S is taller' if r >= 1.25 else 'FAIL'))
    if r < 1.25:
        raise SystemExit('cap-height gate failed: ink(S)/ink(e) = %.3f < 1.25' % r)
    for key, info in CREDIT_RATIO.items():
        only_nie = not any('\u4e00' <= c <= '\u9fff' and c != '\u5a18' for c in info['text'])
        log('  CHK  credit %s  %-12r font %d (2x)  column %.0f px display  CJK: %s'
            % (key.upper(), info['text'], info['font_size_2x'],
               PLATES['CHALK_V_' + key.upper()]['display_h'],
               'only 娘' if only_nie else 'FAIL (non-娘 Chinese character)'))
        assert only_nie, 'credit %r contains Chinese characters other than 娘' % info['text']

    def heart_fn(d, s):
        d.polygon(C.heart_points(s / 2.0, s / 2.0 + s * 0.05, s * 0.86), fill=(255, 255, 255, 255))

    def x_fn(d, s):
        wd = int(s * 0.13)
        m = s * 0.24
        d.line([(m, m), (s - m, s - m)], fill=(255, 255, 255, 255), width=wd)
        d.line([(s - m, m), (m, s - m)], fill=(255, 255, 255, 255), width=wd)
        for (cx, cy) in ((m, m), (s - m, s - m), (s - m, m), (m, s - m)):
            d.ellipse([cx - wd / 2.0, cy - wd / 2.0, cx + wd / 2.0, cy + wd / 2.0],
                      fill=(255, 255, 255, 255))

    def flask_fn(d, s):
        wd = int(s * 0.075)
        cx = s * 0.50
        top, neck_b, body_b = s * 0.10, s * 0.34, s * 0.90
        hn, hb = s * 0.085, s * 0.34
        pts = [(cx - hn, top), (cx + hn, top), (cx + hn, neck_b), (cx + hb, body_b),
               (cx - hb, body_b), (cx - hn, neck_b)]
        d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=wd, joint='curve')
        d.line([(cx - hn * 1.5, top), (cx + hn * 1.5, top)], fill=(255, 255, 255, 255), width=wd)
        d.line([(cx - hb * 0.62, body_b - s * 0.12), (cx + hb * 0.62, body_b - s * 0.12)],
               fill=(255, 255, 255, 255), width=int(wd * 0.8))
        for (bx, by, br) in ((-0.10, -0.24, 0.045), (0.02, -0.33, 0.032), (0.14, -0.22, 0.038),
                             (-0.02, -0.16, 0.026)):
            ccx, ccy, r = cx + bx * s, body_b + by * s, br * s
            d.ellipse([ccx - r, ccy - r, ccx + r, ccy + r], outline=(255, 255, 255, 255),
                      width=int(wd * 0.75))

    for key, fn, seed in (('heart', heart_fn, 91), ('x', x_fn, 92), ('flask', flask_fn, 93)):
        im = Image.new('RGBA', (520 * SS, 520 * SS), (0, 0, 0, 0))
        fn(ImageDraw.Draw(im), 520 * SS)
        im = S4.chalkify(im, seed=seed, depth=0.26, holes=0.018)
        im = trim(im, pad=8)
        save(im, 'chalk_%s.png' % key)
        rec('CHALK_' + key.upper(), im, 'chalk_%s.png' % key)
        log('  CHK  %-8s %.0fx%.0f display (hand-drawn white chalk)'
            % (key, im.width / SS, im.height / SS))


# ================================================================ 4. imported sprites
def import_sprite(key, rel, pink_ok=False, note=''):
    src = os.path.join(ROOT, rel.replace('/', os.sep))
    if not os.path.exists(src):
        raise SystemExit('missing ' + src)
    im = Image.open(src).convert('RGBA')
    a = im.getchannel('A').point(lambda v: 0 if v < 12 else int(round((v - 12) * 255.0 / 243.0)))
    im.putalpha(a)
    im = im.crop(im.getbbox())
    before = pinkgate.pink_px(im)
    fixed = 0
    if not pink_ok:
        im, fixed = de_pink_hue(im)
    after = pinkgate.pink_px(im)
    name = os.path.basename(rel)
    save(im, name)
    rec(key, im, name, pink_ok=pink_ok, note=note, pink_before=before, pink_after=after)
    log('  IMP  %-24s %4dx%-4d pink %6d -> %-6d%s'
        % (name, im.width, im.height, before, after,
           '  [EXEMPT canonical sprite]' if pink_ok else ('  (de-pinked %d px)' % fixed if fixed
                                                         else '')))
    return im


def probe_face(rel):
    """Largest warm-skin blob inside the top 55 % of a normalised chibi sprite -> face centre."""
    im = Image.open(os.path.join(ROOT, rel.replace('/', os.sep))).convert('RGBA')
    a = np.asarray(im).astype(np.int16)
    r, g, b, al = a[:, :, 0], a[:, :, 1], a[:, :, 2], a[:, :, 3]
    ys_all = np.nonzero((al > 8).any(axis=1))[0]
    y0, y1 = int(ys_all.min()), int(ys_all.max())
    lim = y0 + int((y1 - y0) * 0.55)
    m = (al > 200) & (r > 228) & (g > 190) & (g < 246) & (b > 160) & (b < 230) & ((r - b) > 22)
    m[lim:, :] = False
    from scipy.ndimage import label, sum as nd_sum
    lab, n = label(m)
    if not n:
        return None
    sizes = nd_sum(m, lab, range(1, n + 1))
    i = int(np.argmax(sizes))
    ys, xs = np.nonzero(lab == (i + 1))
    return dict(cx=round(float(xs.mean()), 2), cy=round(float(ys.mean()), 2),
                w=int(xs.max() - xs.min() + 1), h=int(ys.max() - ys.min() + 1),
                px=int(sizes[i]))


# ================================================================ 4b. solid-core gate
CAMEOS = ('CHEER_GEMINI', 'CHEER_CHATGPT', 'CAMEO_EULER', 'CAMEO_FERMAT',
          'CAMEO_PYTH', 'CAMEO_RIEM')
CORE_FRAC = 0.12          # half-window: centre 24 % x 24 % of the plate


def center_transparent_pct(im, frac=CORE_FRAC):
    """%% of fully transparent pixels inside the centre (2*frac) x (2*frac) window.

    A solid chibi plate scores 0.00 %; the old hollow letter cut-outs scored 22-72 %.
    """
    a = np.asarray(im.convert('RGBA'))[:, :, 3]
    h, w = a.shape
    y0, y1 = int(h * (0.5 - frac)), int(h * (0.5 + frac))
    x0, x1 = int(w * (0.5 - frac)), int(w * (0.5 + frac))
    c = a[y0:y1, x0:x1]
    return round(float(100.0 * (c < 8).mean()), 2), int(c.size)


def solid_core_gate():
    """Every cameo plate must be a SOLID opaque sprite - ZERO hollow cut-out."""
    out = {}
    bad = []
    for k in CAMEOS:
        p = PLATES.get(k)
        if not p:
            bad.append((k, 'plate missing'))
            continue
        im = Image.open(os.path.join(OUT, os.path.basename(p['file'])))
        pct, n = center_transparent_pct(im)
        out[k] = dict(center_transparent_pct=pct, window_px=n, w=im.width, h=im.height)
        PLATES[k]['center_transparent_pct'] = pct
        log('  CORE %-14s %4dx%-4d centre window %5d px -> transparent %5.2f %%  %s'
            % (k, im.width, im.height, n, pct,
               'OK (solid)' if pct == 0.0 else 'FAIL (HOLLOW CUT-OUT)'))
        if pct != 0.0:
            bad.append((k, pct))
    leftovers = sorted(f for f in os.listdir(OUT)
                       if f.lower().startswith('chibi_pop') or f.lower().startswith('pop_'))
    if leftovers:
        bad.append(('hollow sprites', leftovers))
    if 'POP_Q' in PLATES or 'POP_A' in PLATES:
        bad.append(('plate keys', [k for k in PLATES if k.startswith('POP_')]))
    log('  SOLID-CORE GATE: %d/%d cameo plates 100 %% opaque core | hollow Q/A sprites in '
        'outro_assets = %d | POP_Q/POP_A plate keys = %d -> %s'
        % (len(CAMEOS) - len([b for b in bad if b[0] in CAMEOS]), len(CAMEOS),
           len(leftovers), len([k for k in PLATES if k.startswith('POP_')]),
           'OK (ZERO hollow)' if not bad else 'FAIL %r' % (bad,)))
    if bad:
        raise SystemExit('solid-core gate failed: %r' % (bad,))
    return out


# ================================================================ main
def main():
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(OUT)):
        if f.lower().endswith('.png'):
            os.remove(os.path.join(OUT, f))

    texts = [e['text'] for e in SPEC['lyrics']] + [SPEC['giant']['text']]
    credit_texts = [c['text'] for c in SPEC['chalk']['credits']]
    missing = C.audit_text(texts + ['\u56fe\u7075\u4e4b\u7231'] + credit_texts,
                           'outro v2 typography')
    log('FONT COVERAGE: %d strings, missing glyphs = %d'
        % (len(texts) + 1 + len(credit_texts), len(missing)))
    if missing:
        raise SystemExit('missing glyphs: %r' % (missing,))

    log('')
    log('=== 1. lyrics / giant 证明吧！ / slanted callouts (2x, placed at %g%%)' % AE)
    for e in SPEC['lyrics']:
        build_lyric(e['key'], e['text'], e['glyph_h'], e['stroke'], e['fill'])
    build_proof()

    log('')
    log('=== 2. hearts + 4-point sparkles + GIANT HERO dual-colour heart')
    build_heart('orange', '#FFD2A8', ORANGE, DEEP_ORANGE)
    build_heart('blue', '#BFD2FF', BLUE, '#1E4FCC')
    build_spark()
    build_hero_heart()

    log('')
    log('=== 3. green chalkboard + chalk typography / chalk formula symbols')
    copy_board()
    build_chalk()

    log('')
    log('=== 4. imported sprites (SOLID cameos / cheer / 4-frame booms)')
    # v2.12: the hollow `POP_Q` / `POP_A` letter sprites are GONE - beat 1, beat 3 and
    # beat 4 all use the SOLID full-colour Gemini / ChatGPT chibi plates instead.
    import_sprite('CAMEO_EULER', 'assets/special/cameo_euler.png')
    import_sprite('CAMEO_FERMAT', 'assets/special/cameo_fermat.png')
    import_sprite('CAMEO_PYTH', 'assets/special/cameo_pythagoras.png')
    import_sprite('CAMEO_RIEM', 'assets/special/cameo_riemann.png')
    import_sprite('CHEER_CHATGPT', 'assets/special/cheer_chatgpt_a.png')
    import_sprite('CHEER_GEMINI', 'assets/special/cheer_gemini_a.png', pink_ok=True,
                  note='canonical Gemini chibi art - zero-pink gate exempt (never butcher eyes)')
    for i in (1, 2, 3, 4):
        import_sprite('BOOM_DS_%d' % i, 'assets/special/booms/deepseek_boom_%d.png' % i)
        import_sprite('BOOM_CL_%d' % i, 'assets/special/booms/claude_boom_%d.png' % i)

    # ---- v2.12 SOLID-CORE GATE: no hollow Q / A, no hollow cut-out anywhere
    log('')
    log('=== 4b. SOLID-CORE GATE (centre 24% x 24% window must be 100% opaque ink)')
    core = solid_core_gate()

    # ---- iris face-centre probe (recorded in the manifest, used by build_outro_v2.jsx)
    log('')
    log('=== 5. iris face-centre probe (sprite px, largest skin blob in the top 55 %)')
    faces = {}
    for side, key in SPEC['iris']['face_sprite_keys'].items():
        rel = NORM[key]['file']
        f = probe_face(rel)
        if not f:
            raise SystemExit('iris face probe failed for ' + key)
        faces[key] = dict(file=rel, anchor=NORM[key]['anchor'], **f)
        log('  FACE %-16s %-34s centre (%.1f, %.1f)  w=%d h=%d'
            % (side, rel, f['cx'], f['cy'], f['w'], f['h']))

    # ---- gates
    pngs = sorted(f for f in os.listdir(OUT) if f.lower().endswith('.png'))
    bad = []
    for f in pngs:
        im = Image.open(os.path.join(OUT, f))
        if im.mode != 'RGBA':
            bad.append((f, 'mode ' + im.mode))
        elif im.getbbox() is None:
            bad.append((f, 'empty alpha'))
        elif im.getchannel('A').getextrema()[1] < 200:
            bad.append((f, 'max alpha %d' % im.getchannel('A').getextrema()[1]))

    exempt_files = {PLATES[k]['file'].split('/')[-1] for k, v in PLATES.items() if v.get('pink_ok')}
    scan, pink = {}, []
    for f in pngs:
        n = pinkgate.pink_px(Image.open(os.path.join(OUT, f)))
        scan[f] = n
        if n and f not in exempt_files:
            pink.append((f, n))

    log('')
    log('FILE GATE: %d PNG, %.1f MB, %s'
        % (len(pngs), sum(os.path.getsize(os.path.join(OUT, f)) for f in pngs) / 1e6,
           'OK (all RGBA, ink present, opaque cores)' if not bad else repr(bad)))
    log('ZERO-PINK GATE (hue 313..352, sat>=.40): %d forged plates scanned -> %s | exempt: %s'
        % (len(pngs) - len(exempt_files), 'OK (0 px)' if not pink else 'FAIL %r' % (pink,),
           ', '.join(sorted(exempt_files))))
    if bad:
        raise SystemExit('file gate failed: %r' % (bad,))
    if pink:
        raise SystemExit('zero-pink gate failed: %r' % (pink,))

    man = dict(meta=dict(slice='outro_v2', ss=SS, ae_scale=AE, fps=SPEC['meta']['fps'],
                         total_frames=SPEC['meta']['total_frames'],
                         duration=SPEC['meta']['duration'],
                         audio_start=SPEC['meta']['audio_start'],
                         global_f0=SPEC['meta']['global_f0'],
                         global_f1=SPEC['meta']['global_f1'],
                         width=W, height=H,
                         generated=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                         font_sc=C.FONT_SC, font_jp=C.FONT_JP, weight=C.WEIGHT,
                         palette_rule='Rule #7 Blue #2D6BFF x Orange #FF7A2F, ZERO PINK',
                         pink_gate=dict(plates=len(pngs) - len(exempt_files), pink_px=0,
                                        window='HSV hue 313..352, sat>=0.40, val>=0.35',
                                        exempt=sorted(exempt_files))),
              plates=PLATES,
              iris_faces=faces,
              solid_core=core,
              pink_scan=scan)
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    log('MANIFEST -> v2/outro_assets_manifest.json (%d plates, %d bytes)'
        % (len(PLATES), os.path.getsize(MANIFEST)))
    with open(LOG_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(REPORT) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
