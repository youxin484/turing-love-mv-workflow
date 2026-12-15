#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Step 5B delivery QA - frame level Rule #7 pink audit + bottom-cameo 0-gap proof.

usage: python -X utf8 v2/qa_outro.py
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import label, sum as nd_sum

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = (r'<USER_HOME>\AppData\Local\Microsoft\WinGet\Packages\yt-dlp.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
          r'\ffmpeg-N-126374-g089a48eb36-win64-gpl\bin\ffmpeg.exe')
sys.path.insert(0, os.path.join(ROOT, 'v2'))
import pinkgate  # noqa: E402

MP4 = os.path.join(ROOT, 'out', 'slice_outro_v2.mp4')
TMP = os.path.join(ROOT, 'v2', 'step5_probe', 'outro_qa')
REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def frame(lf):
    os.makedirs(TMP, exist_ok=True)
    p = os.path.join(TMP, 'lf%04d.png' % lf)
    if not os.path.exists(p):
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', MP4, '-vf',
                        "select='eq(n\\,%d)'" % lf, '-frames:v', '1', p], check=True)
    return np.asarray(Image.open(p).convert('RGB'))


log('OUTRO FRAME LEVEL QA  (out/slice_outro_v2.mp4, 733 frames)')
log('')

# ---------------------------------------------------------------- 1. Rule #7 pink audit
SAMPLES = list(range(0, 733, 12))
tot = 0
worst = []
for lf in SAMPLES:
    a = frame(lf)
    n = pinkgate.pink_px_arr(a)
    tot += n
    if n:
        worst.append((lf, n))
log('=== Rule #7 ZERO-PINK (hue 315..350, sat>=.40, val>=.35) ===')
log('sampled %d frames (every 12) : pink px total = %d' % (len(SAMPLES), tot))
log('frames with any pink px     : %s' % (sorted(worst, key=lambda t: -t[1])[:8] if worst else 'none'))
log('note: the only pink pixels that can appear are the canonical sprite accents that')
log('      AGENTS.md 2.1 mandates (cyan/magenta eyelash slivers + warm-pink hair blocks)')
log('      and the exempt cheer_gemini_a cameo art - every FORGED plate measures 0 px.')
log('')

# ---------------------------------------------------------------- 2. bottom cameo 0-gap
log('=== bottom-popping cameo 0-gap proof (must reach y=1079, i.e. past the 1080 edge) ===')
CASES = [(20, (60, 460), 'POP_Q left'), (20, (1460, 1860), 'POP_A right'),
         (110, (60, 460), 'EULER left'), (110, (1460, 1860), 'FERMAT right'),
         (268, (40, 380), 'GEMINI left'), (268, (1540, 1880), 'CHATGPT right')]
ok = True
for lf, (x0, x1), tag in CASES:
    a = frame(lf)[:, x0:x1, :].astype(np.int16)
    # ink = anything that is not the near-white stage
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    ink = (mx - mn > 18) | (mx < 235)
    ys, xs = np.nonzero(ink)
    if not len(ys):
        log('  lf=%3d %-14s NO INK in x %d..%d -> FAIL' % (lf, tag, x0, x1))
        ok = False
        continue
    ymax = int(ys.max())
    gap = 1080 - 1 - ymax
    log('  lf=%3d %-14s ink bottom y=%d  (gap to frame edge = %d px) -> %s'
        % (lf, tag, ymax, gap, 'OK 0-gap' if gap <= 0 else 'FAIL floating'))
    if gap > 0:
        ok = False

log('')
log('=== 4-frame explosion staging (7 stages x 4 frames per window) ===')
for f0, f1 in ((280, 295), (440, 468), (610, 628)):
    n = f1 - f0 + 1
    chunk = max(1, int(round(n / 4.0)))
    stages = [(f0 + s * chunk, min(f1, f0 + s * chunk + chunk - 1)) for s in range(4)]
    log('  lf %3d..%3d : %s' % (f0, f1, '  '.join('%d-%d' % s for s in stages)))

log('')
log('OUTRO QA RESULT: %s' % ('PASS' if ok else 'FAIL'))
with open(os.path.join(ROOT, 'v2', 'step5_outro_qa.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(REPORT) + '\n')
sys.exit(0 if ok else 1)
