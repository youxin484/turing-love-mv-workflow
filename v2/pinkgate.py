"""Rule #7 pink / magenta counter (hue based, so desaturated purple blends are NOT counted).

pink window = HSV hue in [315, 350] deg  AND sat >= 0.40 AND val >= 0.35
(#FF5FA2 is hue 334.9 / sat 0.63 -> counted;  a muted (147,104,150) blend is sat 0.31 -> not)

Shared by the Outro asset forge, the picture-lock audits and the compare-sheet QA.
"""
import numpy as np
from PIL import Image


def _hsv(rgb):
    a = rgb.astype(np.float32) / 255.0
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    d = mx - mn
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    h = np.zeros_like(mx)
    m = d > 1e-6
    idx = m & (mx == r)
    h[idx] = (60.0 * ((g[idx] - b[idx]) / d[idx])) % 360.0
    idx = m & (mx == g)
    h[idx] = 60.0 * ((b[idx] - r[idx]) / d[idx]) + 120.0
    idx = m & (mx == b)
    h[idx] = 60.0 * ((r[idx] - g[idx]) / d[idx]) + 240.0
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def pink_mask(rgb, alpha=None, hue_lo=315.0, hue_hi=350.0, sat_min=0.40, val_min=0.35):
    h, s, v = _hsv(rgb)
    m = (h >= hue_lo) & (h <= hue_hi) & (s >= sat_min) & (v >= val_min)
    if alpha is not None:
        m &= alpha > 20
    return m


def pink_px(im):
    """pink pixel count of a PIL image (RGBA honours alpha, RGB ignores it)."""
    rgb = np.asarray(im.convert('RGB'))
    al = np.asarray(im.convert('RGBA').getchannel('A')) if im.mode == 'RGBA' else None
    return int(pink_mask(rgb, al).sum())


def pink_px_arr(arr, alpha=None):
    return int(pink_mask(arr, alpha).sum())


# ---------------------------------------------------------------------------- v2.11
# The v2.11 rule is stricter than "no candy pink": Step 2 must read as 100 %
# Sapphire Blue #2D6BFF x Warm Orange #FF7A2F, so RED (hue <= 15), MAGENTA / PINK
# (hue >= 285) and VIOLET / PURPLE (hue 265..285) are all forbidden.  Warm Orange
# #FF7A2F sits at hue 21.6 deg and Warm Cream-Gold #FFE08A at 44 deg, so the window
# can stay wide and still never clip the palette it is protecting.
#   pink window   = hue >= 285 or hue <= 15   (sat >= 0.28, val >= 0.22)
#   purple window = hue 250..285               (sat >= 0.45, val >= 0.30)
# (#7D5AD8 "purple" measures hue 264.4 / sat 0.59, so the violet edge has to start at
#  250 - Sapphire Blue #2D6BFF is hue 221 and Sky Blue #66B2FF is hue 210, no clash.)
LOCKED_PALETTE = ('#FF7A2F', '#FFA666', '#2D6BFF', '#66B2FF', '#FFE08A')


def hot_mask(rgb, alpha=None, sat_min=0.28):
    """True where a pixel is red / pink / magenta / violet (the v2.11 forbidden band).

    ``sat_min`` exists for RENDERED frames only: h264 4:2:0 chroma plus the anti-aliased
    45 deg matte edge blends Warm Orange into the white card and leaves DUSTY rose pixels
    at saturation ~0.29, while every forged palette colour sits at saturation >= 0.46 and a
    real candy pink (#F0368A) at 0.78.  The art rule is about saturated pink, so the render
    check raises the floor (0.70) and the plate check stays at the strict 0.28.
    """
    h, s, v = _hsv(rgb)
    m = ((s >= sat_min) & (v >= 0.22)
         & ((h >= 285.0) | (h <= 15.0)
            | ((h > 250.0) & (h < 285.0) & (s >= max(sat_min, 0.45)) & (v >= 0.30))))
    if alpha is not None:
        m &= alpha > 32
    return m


def hot_px(im, sat_min=0.28):
    """red/pink/magenta/violet pixel count of a PIL image (RGBA honours alpha)."""
    im = im.convert('RGBA')
    return int(hot_mask(np.asarray(im)[:, :, :3],
                        np.asarray(im.getchannel('A')), sat_min=sat_min).sum())


def remap_hot_to_locked(im, keep_alpha=True):
    """HSV-remap every red/pink/magenta/violet pixel into the locked five-colour set.

    Hue is replaced by the target hue, saturation by the target saturation and the
    VALUE IS KEPT, so the hand-drawn shading, the extrusion gradients and the ink
    line-art silhouette all survive: a dark rose shadow becomes a dark orange
    shadow, a bright magenta highlight becomes a bright orange highlight.
    """
    import colorsys

    def _tgt(hexs):
        r, g, b = (int(hexs[1:3], 16) / 255.0, int(hexs[3:5], 16) / 255.0,
                   int(hexs[5:7], 16) / 255.0)
        hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
        return hh * 360.0, ss

    ORANGE, APRICOT, SAPPHIRE, SKY, GOLD = [_tgt(c) for c in LOCKED_PALETTE]

    arr = np.asarray(im.convert('RGBA')).astype(np.float32)
    a = arr[:, :, 3]
    h, s, v = _hsv(arr[:, :, :3].astype(np.uint8))
    m = hot_mask(arr[:, :, :3].astype(np.uint8), a)

    # band -> target (checked in this order);  250..285 violet, 285..320 magenta,
    # 320..360 rose/pink, 0..15 red.  26..70 is genuine gold and only normalised
    # onto the locked cream-gold so no stray yellow-gold slice survives.
    out_h = h.copy()
    out_s = s.copy()
    bands = [((250.0, 285.0), SAPPHIRE), ((285.0, 320.0), APRICOT),
             ((320.0, 361.0), ORANGE), ((0.0, 16.0), ORANGE)]
    for (lo, hi), (th, ts) in bands:
        sel = (h >= lo) & (h < hi) & (s >= 0.20) & (v >= 0.10)
        out_h[sel] = th
        out_s[sel] = ts
    gold = (s >= 0.25) & (v >= 0.35) & (h >= 26.0) & (h < 70.0)
    out_h[gold] = GOLD[0]
    out_s[gold] = GOLD[1]

    new = np.zeros_like(arr)
    # vectorised HSV -> RGB (faster than colorsys per pixel)
    hh = out_h / 60.0
    i = np.floor(hh).astype(np.int32) % 6
    f = hh - np.floor(hh)
    p = v * (1.0 - out_s)
    q = v * (1.0 - out_s * f)
    t = v * (1.0 - out_s * (1.0 - f))
    r = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [v, q, p, p, t, v])
    g = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [t, v, v, q, p, p])
    b = np.select([i == 0, i == 1, i == 2, i == 3, i == 4, i == 5], [p, p, t, v, v, q])
    touch = m | gold
    for c, ch in enumerate((r, g, b)):
        new[:, :, c] = np.where(touch, ch * 255.0, arr[:, :, c])
    new[:, :, 3] = a if keep_alpha else 255.0
    return Image.fromarray(np.clip(new, 0, 255).astype(np.uint8), 'RGBA')
