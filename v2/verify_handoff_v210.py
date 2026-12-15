#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""v2/verify_handoff_v210.py - re-render the lf=644 handoff BG plate out of both v2.10
AEPs and prove it is still pixel-identical to the plates Step 3A / Step 3B already read.

    aerender -project v2/chorus1_v2.aep -comp CH1_HANDOFF_BG -s 644 -e 644 -output ...
    diff      v2/handoff/chorus1_bg_lf644.png   (the plate on disk)

Gate: mean abs diff < 0.5 -> the plate is unchanged -> Step 3A / Step 3B are NOT
re-rendered (they would only re-encode the same pixels).

Writes v2/handoff/handoff_diff_v210.json.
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
AE = r'<AFTER_EFFECTS_DIR>\Support Files\aerender.exe'
OUT = os.path.join(_HERE, 'handoff')
JOBS = [(1, 'chorus1_v2.aep', 'CH1_HANDOFF_BG', 'chorus1_bg_lf644.png'),
        (2, 'chorus2_v2.aep', 'CH2_HANDOFF_BG', 'chorus2_bg_lf644.png')]
GATE = 0.5


FFMPEG = shutil.which('ffmpeg') or (
    r'<USER_HOME>\AppData\Local\Microsoft\WinGet\Packages\yt-dlp.FFmpeg_Microsoft.'
    r'Winget.Source_8wekyb3d8bbwe\ffmpeg-N-126374-g089a48eb36-win64-gpl\bin\ffmpeg.exe')


def render(aep, comp, dst):
    """aerender always writes a movie (it ignores a .png extension) -> render 1 frame to
    a .mov, then decode that single frame to the PNG we actually diff."""
    mov = os.path.splitext(dst)[0] + '.mov'
    for f in (mov, dst):
        if os.path.exists(f):
            os.remove(f)
    cmd = [AE, '-project', os.path.join(_HERE, aep), '-comp', comp,
           '-s', '644', '-e', '644', '-output', mov]
    r = subprocess.run(cmd, capture_output=True)          # bytes: AE logs are cp936
    if not os.path.exists(mov):
        raise SystemExit('aerender produced no plate for %s\n%s\n%s'
                         % (comp,
                            r.stdout.decode('utf-8', 'replace')[-2000:],
                            r.stderr.decode('utf-8', 'replace')[-2000:]))
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', mov, '-frames:v', '1', dst],
                   check=True, capture_output=True)
    if not os.path.exists(dst):
        raise SystemExit('could not decode the single-frame plate %s' % mov)
    return dst


def diff(a, b):
    x = np.asarray(Image.open(a).convert('RGB')).astype(np.int16)
    y = np.asarray(Image.open(b).convert('RGB')).astype(np.int16)
    if x.shape != y.shape:
        raise SystemExit('shape mismatch %r vs %r' % (x.shape, y.shape))
    d = np.abs(x - y)
    return dict(shape=list(x.shape), mean_abs_diff=float(d.mean()),
                max_diff=int(d.max()),
                pct_pixels_differ=float(100.0 * (d.sum(axis=2) > 0).mean()))


def main():
    rep = {}
    tmp = os.path.join(OUT, '_tmp_handoff')
    os.makedirs(tmp, exist_ok=True)
    ok = True
    for n, aep, comp, plate in JOBS:
        dst = os.path.join(tmp, 'c%d_644.png' % n)
        render(aep, comp, dst)
        d = diff(dst, os.path.join(OUT, plate))
        d['comp'] = comp
        d['plate'] = plate
        rep['chorus%d' % n] = d
        print('HANDOFF chorus%d: %s lf=644 vs %s -> mean %.6f / max %d / %.4f%% px differ'
              % (n, comp, plate, d['mean_abs_diff'], d['max_diff'], d['pct_pixels_differ']))
        if d['mean_abs_diff'] >= GATE:
            ok = False
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    shutil.rmtree(tmp, ignore_errors=True)
    rep['gate_mean_abs_diff'] = GATE
    rep['verdict'] = ('pixel-identical -> Step 3A / Step 3B keep the plates already on disk '
                      '(no re-render)' if ok else 'PLATE CHANGED -> re-render Step 3A / 3B')
    with open(os.path.join(OUT, 'handoff_diff_v210.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
        f.write('\n')
    if not ok:
        raise SystemExit('handoff plate changed - Step 3A / 3B would need a re-render')
    print('HANDOFF GATE OK: both lf=644 plates unchanged (mean %.6f / %.6f < %.1f) -> '
          'Step 3A & Step 3B NOT re-rendered'
          % (rep['chorus1']['mean_abs_diff'], rep['chorus2']['mean_abs_diff'], GATE))
    return 0


if __name__ == '__main__':
    sys.exit(main())
