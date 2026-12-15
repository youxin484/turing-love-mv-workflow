#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Step 5 audio picture-lock QA.

For every delivered slice:
  * decodes the slice audio and the matching raw window out of source/audio.wav
  * cross-correlates them and reports the residual sample offset (must be 0)
  * reports the RMS of both so the audio is provably the right window (not silence)
Then writes a boundary strip for the Chorus 2 in/out points.

usage: python -X utf8 v2/qa_audio.py
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FFMPEG = (r'<USER_HOME>\AppData\Local\Microsoft\WinGet\Packages\yt-dlp.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe'
          r'\ffmpeg-N-126374-g089a48eb36-win64-gpl\bin\ffmpeg.exe')
SR = 48000
REPORT = []

SLICES = [
    ('slice_chorus2_v2.mp4', 149.625, 26.875),
    ('slice_outro_v2.mp4', 190.25, 30.541667),
]


def log(s):
    print(s)
    REPORT.append(s)


def pcm(args):
    r = subprocess.run([FFMPEG, '-v', 'error'] + args + ['-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                       capture_output=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


log('STEP 5 AUDIO PICTURE-LOCK QA (%d Hz mono)' % SR)
ok = True
for name, start, dur in SLICES:
    mp4 = os.path.join(ROOT, 'out', name)
    if not os.path.exists(mp4):
        log('MISSING ' + name)
        ok = False
        continue
    a = pcm(['-i', mp4, '-vn'])
    b = pcm(['-ss', '%.6f' % start, '-t', '%.6f' % dur, '-i',
             os.path.join(ROOT, 'source', 'audio.wav')])
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    # residual lag via cross-correlation, searched over +-2048 samples
    win = min(n, SR * 6)
    seg_a, seg_b = a[:win], b[:win]
    lags = range(-2048, 2049, 1)
    best, bestlag = -2.0, 0
    fa = np.fft.rfft(seg_a - seg_a.mean(), 2 * win)
    fb = np.fft.rfft(seg_b - seg_b.mean(), 2 * win)
    cc = np.fft.irfft(fa * np.conj(fb))
    cc = np.concatenate([cc[-2048:], cc[:2049]])
    k = int(np.argmax(np.abs(cc)))
    bestlag = k - 2048
    rms_a = float(np.sqrt((a ** 2).mean()))
    rms_b = float(np.sqrt((b ** 2).mean()))
    corr = float((a * b).mean() / max(1e-9, rms_a * rms_b))
    log('%-24s samples=%d (%.3f s)  rms mp4=%.5f  rms wav-window=%.5f  corr=%.5f  '
        'residual lag=%d samples (%.3f ms)'
        % (name, n, n / SR, rms_a, rms_b, corr, bestlag, 1000.0 * bestlag / SR))
    if abs(bestlag) > 1:
        log('   FAIL residual offset is not zero')
        ok = False
    # AAC 192k is lossy (high band trimmed) so a few % RMS delta is expected; the proof of
    # picture lock is the zero lag plus a sample-aligned correlation of ~1.0
    if corr < 0.97:
        log('   FAIL audio window does not match the source (corr %.4f < 0.97)' % corr)
        ok = False
log('')
log('AUDIO RESULT: %s' % ('PASS (both slices sample-locked to source/audio.wav)' if ok else 'FAIL'))

# ---- boundary strip for the Chorus 2 in/out points
ORIG = os.path.join(ROOT, 'source', 'turing_love_orig.mp4')
TMP = os.path.join(ROOT, 'v2', 'step5_probe', 'bound')


def grab(src, frame, dst):
    if not os.path.exists(dst):
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', src, '-vf',
                        "select='eq(n\\,%d)'" % frame, '-frames:v', '1', dst], check=True)
    return Image.open(dst).convert('RGB')


os.makedirs(TMP, exist_ok=True)
C2 = os.path.join(ROOT, 'out', 'slice_chorus2_v2.mp4')
items = [('orig g=3590 (step4 out)', ORIG, 3590), ('orig g=3591 (chorus2 in)', ORIG, 3591),
         ('v2 chorus2 lf=0', C2, 0), ('orig g=4235 (chorus2 out)', ORIG, 4235),
         ('v2 chorus2 lf=644', C2, 644), ('orig g=4236 (step3B in)', ORIG, 4236)]
TW, TH = 480, 270
sheet = Image.new('RGB', (3 * TW, 2 * (TH + 22)), (20, 20, 22))
d = ImageDraw.Draw(sheet)
f = ImageFont.truetype(r'C:\Windows\Fonts\consola.ttf', 15)
for i, (lab, src, fr) in enumerate(items):
    p = os.path.join(TMP, '%s_%d.png' % (os.path.basename(src), fr))
    im = grab(src, fr, p).resize((TW, TH), Image.LANCZOS)
    x, y = (i % 3) * TW, (i // 3) * (TH + 22)
    sheet.paste(im, (x, y + 22))
    d.text((x + 6, y + 3), lab, font=f, fill=(240, 240, 120))
sheet.save(os.path.join(ROOT, 'v2', 'step5_boundary_strip.jpg'), quality=93)
log('boundary strip -> v2/step5_boundary_strip.jpg')

with open(os.path.join(ROOT, 'v2', 'step5_audio_qa.txt'), 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(REPORT) + '\n')
sys.exit(0 if ok else 1)
