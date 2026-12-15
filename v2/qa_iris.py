#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Step 5B iris QA - proves the native AE vector double-circle iris is dead-centre on both
faces, holds the twin face vignettes, and closes to pure #000000.

Reads   out/slice_outro_v2.mp4   +   v2/outro_assets_manifest.json (iris_faces)
Writes  v2/step5_iris_qa.txt  +  v2/step5_iris_sheet.jpg

For every probe frame it decodes the exact frame, splits the non-black region into blobs and
reports each blob's centroid + equivalent radius, then compares against the two expected
face centres (tolerance 8 px) and asserts the black hold is really black.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import label, sum as nd_sum

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = (r'<USER_HOME>\AppData\Local\Microsoft\WinGet\Packages\yt-dlp.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
          r'\ffmpeg-N-126374-g089a48eb36-win64-gpl\bin\ffmpeg.exe')
MP4 = os.path.join(ROOT, 'out', 'slice_outro_v2.mp4')
MAN = json.load(open(os.path.join(ROOT, 'v2', 'outro_assets_manifest.json'), encoding='utf-8'))
SPEC = json.load(open(os.path.join(ROOT, 'v2', 'outro_v2_spec.json'), encoding='utf-8'))
NORM = json.load(open(os.path.join(ROOT, 'assets_norm', 'norm_manifest.json'), encoding='utf-8'))
TMP = os.path.join(ROOT, 'v2', 'step5_probe', 'iris_qa')

CAST = {c['key']: c for c in SPEC['cast']}
EXPECT = {}
for side, key in (('ds', 'B2D_DS_OPEN'), ('cl', 'B2D_CL_OPEN')):
    c = CAST[key]
    f = MAN['iris_faces'][c['sprite']]
    n = NORM[c['sprite']]
    k = c['scale'] / 100.0
    EXPECT[side] = (c['pos'][0] + (f['cx'] - n['anchor'][0]) * k,
                    c['pos'][1] + (f['cy'] - n['anchor'][1]) * k)

PROBE = [660, 668, 674, 680, 686, 692, 699, 706, 720, 732]
REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def grab(lf):
    os.makedirs(TMP, exist_ok=True)
    dst = os.path.join(TMP, 'lf%03d.png' % lf)
    if not os.path.exists(dst):
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', MP4, '-vf',
                        "select='eq(n\\,%d)'" % lf, '-frames:v', '1', dst], check=True)
    return np.asarray(Image.open(dst).convert('RGB')).astype(np.int16)


def blobs(img, thr=6):
    """thr is deliberately tiny: the overlay is pure #000000, the ART inside the circles is
    never that dark, so luma > 6 isolates exactly the two iris discs."""
    luma = img.mean(axis=2)
    m = luma > thr
    lab, n = label(m)
    out = []
    if not n:
        return out, luma
    sizes = nd_sum(m, lab, range(1, n + 1))
    for i in np.argsort(sizes)[::-1]:
        if sizes[i] < 200:
            break
        ys, xs = np.nonzero(lab == (i + 1))
        out.append(dict(px=int(sizes[i]), cx=float(xs.mean()), cy=float(ys.mean()),
                        w=int(xs.max() - xs.min() + 1), h=int(ys.max() - ys.min() + 1),
                        r=math.sqrt(sizes[i] / math.pi)))
    return out, luma


log('OUTRO IRIS QA  (out/slice_outro_v2.mp4)')
log('expected face centres from the manifest probe:')
for s in ('ds', 'cl'):
    log('   %s = [%.1f, %.1f]' % (s, EXPECT[s][0], EXPECT[s][1]))
log('')
log('spec radius keys: %s' % (SPEC['iris']['r_keys'],))
ok = True
tiles = []
for lf in PROBE:
    img = grab(lf)
    bl, luma = blobs(img)
    blackfrac = 100.0 * (luma <= 8).mean()
    line = 'lf=%3d  black %6.2f%% of the frame  non-black blobs=%d' % (lf, blackfrac, len(bl))
    log(line)
    for b in bl[:3]:
        log('        blob %7d px  centre (%7.1f, %7.1f)  bbox %dx%d  equiv radius %6.1f'
            % (b['px'], b['cx'], b['cy'], b['w'], b['h'], b['r']))
    if 680 <= lf <= 692:
        if len(bl) != 2:
            log('        FAIL expected exactly 2 circles, got %d' % len(bl))
            ok = False
        else:
            got = sorted(bl, key=lambda d: d['cx'])
            for b, side in zip(got, ('ds', 'cl')):
                ex, ey = EXPECT[side]
                d = math.hypot(b['cx'] - ex, b['cy'] - ey)
                good = d <= 8.0 and abs(b['r'] - 195) <= 10
                log('        %s centre error %.2f px, radius %.1f (expect 195) -> %s'
                    % (side, d, b['r'], 'OK' if good else 'FAIL'))
                ok = ok and good
    if lf >= 706:
        if blackfrac < 99.9:
            log('        FAIL black hold is only %.2f%% black' % blackfrac)
            ok = False
        else:
            log('        black hold OK (%.2f%% #000000)' % blackfrac)
    im = Image.open(os.path.join(TMP, 'lf%03d.png' % lf)).convert('RGB').resize((480, 270),
                                                                               Image.LANCZOS)
    tiles.append((lf, im))

sheet = Image.new('RGB', (480 * 5, 270 * 2), (20, 20, 20))
d = ImageDraw.Draw(sheet)
for i, (lf, im) in enumerate(tiles):
    x, y = (i % 5) * 480, (i // 5) * 270
    sheet.paste(im, (x, y))
    d.text((x + 6, y + 4), 'lf=%d' % lf, fill=(120, 255, 120))
sheet.save(os.path.join(ROOT, 'v2', 'step5_iris_sheet.jpg'), quality=92)
log('')
log('IRIS QA RESULT: %s' % ('PASS' if ok else 'FAIL'))
log('sheet -> v2/step5_iris_sheet.jpg')
with open(os.path.join(ROOT, 'v2', 'step5_iris_qa.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(REPORT) + '\n')
sys.exit(0 if ok else 1)
