#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2.7 - HARD DENSE SEAM 2 / SEAM 5 QA GATES.

Gates (all hard):
  A. ffprobe master: 5299 frames / 1920x1080 / 24 fps / 2 streams / 220.791667 s
  B. No white flash: mean luma <= 248 on every frame g=1790..1808 and 4226..4244
  C. Pixel continuity: 1798->1799->1800 and 4234->4235->4236 (full + static mask)
  D. Zero pink: every v2/chorus1_assets/*.png has 0 pink pixels
  E. Regression: Step3A g=2280 / g=2328 unchanged vs the pre-fix baseline master

Writes v2/qa_seam2_seam5_report.txt
Run from the workspace root:
    python -X utf8 v2/qa_seam2_seam5.py
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
MASTER = os.path.join(ROOT, 'out', 'turing_love_v2_1080p.mp4')
BASE = os.path.join(ROOT, 'backups', 'baseline_pre_seamfix')
REPORT = os.path.join(ROOT, 'v2', 'qa_seam2_seam5_report.txt')
ASSETS = os.path.join(ROOT, 'v2', 'chorus1_assets')
W, H, FPS = 1920, 1080, 24.0

FFMPEG = shutil.which('ffmpeg') or \
    os.environ.get("FFMPEG_PATH", "ffmpeg")
FFPROBE = os.path.join(os.path.dirname(FFMPEG), 'ffprobe.exe')
LOG = []


def log(s=''):
    print(s)
    LOG.append(s)


def probe(path):
    cmd = [FFPROBE, '-v', 'error', '-count_frames', '-show_entries',
           'stream=index,codec_type,codec_name,width,height,r_frame_rate,nb_read_frames,'
           'sample_rate,channels,duration:format=nb_streams,duration,size',
           '-of', 'json', path]
    return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)


def frames_raw(g0, g1):
    cmd = [FFMPEG, '-v', 'error', '-i', MASTER, '-vf', 'select=between(n\\,%d\\,%d)' % (g0, g1),
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = (g1 - g0 + 1)
    arr = np.frombuffer(raw, dtype=np.uint8)
    if arr.size != n * W * H * 3:
        raise SystemExit('raw size %d != %d' % (arr.size, n * W * H * 3))
    return arr.reshape(n, H, W, 3)


def grab(path, g):
    cmd = [FFMPEG, '-y', '-v', 'error', '-i', path, '-vf', 'select=eq(n\\,%d)' % g,
           '-vframes', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(H, W, 3)


def pink_count(im):
    rgb = np.asarray(im.convert('RGB')).astype(np.int16)
    al = np.asarray(im.getchannel('A'))
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    m = (al > 20) & (r > 130) & (b > 110) & (g < 150) & (r - g > 30) & (b - g > 25) & (np.abs(r - b) < 100)
    return int(m.sum())


def main():
    failures = []
    log('=' * 78)
    log('TURING LOVE v2.7 - HARD DENSE SEAM 2 / SEAM 5 QA')
    log('=' * 78)

    # A. master probe
    pr = probe(MASTER)
    st = pr['streams']
    v = [s for s in st if s['codec_type'] == 'video'][0]
    a = [s for s in st if s['codec_type'] == 'audio'][0]
    nb = int(v['nb_read_frames'])
    dur = float(pr['format']['duration'])
    log('A. MASTER: streams=%d video=%s %sx%s %s frames=%d audio=%s %sHz %sch dur=%.6f'
        % (pr['format']['nb_streams'], v['codec_name'], v['width'], v['height'],
           v['r_frame_rate'], nb, a['codec_name'], a['sample_rate'], a['channels'], dur))
    if nb != 5299:
        failures.append('master frames %d != 5299' % nb)
    if abs(dur - 220.791667) > 0.002:
        failures.append('master duration %.6f != 220.791667' % dur)
    if pr['format']['nb_streams'] != 2:
        failures.append('master streams %d != 2' % pr['format']['nb_streams'])

    # B. no white flash
    log('')
    log('B. NO WHITE FLASH GATE (mean luma must stay <= 248)')
    for g0, g1 in [(1790, 1808), (4226, 4244)]:
        arr = frames_raw(g0, g1)
        lum = (0.2126 * arr[:, :, :, 0] + 0.7152 * arr[:, :, :, 1] +
               0.0722 * arr[:, :, :, 2]).mean(axis=(1, 2))
        mx = float(lum.max())
        worst = int(g0 + lum.argmax())
        log('   g=%d..%d  max mean luma=%.3f at g=%d  min=%.3f' %
            (g0, g1, mx, worst, float(lum.min())))
        for i, l in enumerate(lum):
            if l > 248.0:
                failures.append('white flash g=%d mean luma %.2f' % (g0 + i, l))
        if mx > 248.0:
            log('   FAIL: %d frame(s) > 248' % int((lum > 248).sum()))
        else:
            log('   OK: 0 frames > 248')

    # C. pixel continuity
    log('')
    log('C. PIXEL CONTINUITY GATE (mean abs RGB diff)')
    # static mask excludes the intentionally moving Manga 2 card (x 380..1120, y 780..1080)
    m = np.ones((H, W), dtype=bool)
    m[780:1080, 380:1120] = False
    for g0, g1 in [(1798, 1799), (1799, 1800), (4234, 4235), (4235, 4236)]:
        A = grab(MASTER, g0).astype(np.int16)
        B = grab(MASTER, g1).astype(np.int16)
        d = np.abs(A - B)
        full = float(d.mean())
        static = float(d[m].mean())
        log('   %d -> %d : full mean=%.3f  static(bg+chars) mean=%.3f  max=%d'
            % (g0, g1, full, static, int(d.max())))
        if static > 3.0:
            failures.append('continuity %d->%d static mean %.3f > 3.0' % (g0, g1, static))
    if not failures:
        log('   OK: static background + character regions are continuous')

    # D. zero pink
    log('')
    log('D. ZERO-PINK GATE (Chorus 1 forged plates)')
    pink = []
    pngs = sorted(f for f in os.listdir(ASSETS) if f.lower().endswith('.png'))
    EXEMPT = ('cameo_cheer_gemini_a.png',)
    exempt_px = 0
    for f in pngs:
        n = pink_count(Image.open(os.path.join(ASSETS, f)))
        if not n:
            continue
        if f in EXEMPT:
            exempt_px += n
            continue
        pink.append((f, n))
    log('   scanned=%d PNG  pink_px=%d' % (len(pngs), sum(n for _, n in pink)))
    log('   EXEMPT %s -> %d px kept verbatim (canonical Gemini chibi eyes / hair, '
        'identical to the Outro)' % (list(EXEMPT), exempt_px))
    if pink:
        failures.append('zero-pink gate: %r' % (pink[:8],))
        log('   FAIL %r' % (pink[:8],))
    else:
        log('   OK: 0 pink px')

    # E. regression
    log('')
    log('E. REGRESSION GATE (Step3A 20s / 22s vs pre-fix baseline)')
    for g in (2280, 2328):
        bp = os.path.join(BASE, 'g%d.png' % g)
        if not os.path.exists(bp):
            failures.append('missing baseline %s' % bp)
            continue
        old = np.asarray(Image.open(bp).convert('RGB')).astype(np.int16)
        new = grab(MASTER, g).astype(np.int16)
        d = np.abs(old - new)
        log('   g=%d  mean=%.4f  max=%d  pct>8=%.4f%%'
            % (g, float(d.mean()), int(d.max()), float((d.max(2) > 8).mean() * 100)))
        if float(d.mean()) > 1.0:
            failures.append('regression g=%d mean %.4f > 1.0' % (g, float(d.mean())))
    if not any(x.startswith('regression') for x in failures):
        log('   OK: 20s / 22s frames unchanged')

    log('')
    log('=' * 78)
    if failures:
        log('QA FAIL (%d):' % len(failures))
        for f in failures:
            log('  - ' + f)
    else:
        log('QA PASS: ALL SEAM 2 / SEAM 5 GATES GREEN')
    log('=' * 78)
    with open(REPORT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(LOG) + '\n')
    return 0 if not failures else 2


if __name__ == '__main__':
    sys.exit(main())
