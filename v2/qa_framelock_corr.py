#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2.9 - FRAME-LOCK CORRELATION between our rendered Chorus 1 / Chorus 2
and the original MV's own picture.

Method (no eyeballing, all measured):
  1. decode source/turing_love_orig.mp4 at g=1155..1799 (Chorus 1) and g=3591..4235
     (Chorus 2) to 320x180 grey, and the same for out/slice_chorus1_v2.mp4 /
     out/slice_chorus2_v2.mp4 (lf 0..644).
  2. build the per-frame DIFF CURVE d[i] = mean |frame i - frame i-1| (0..255).  A cel
     swap or a pose change shows up as a spike; an original-MV pause/hold shows up as a
     trough.  If our choreography is frame-locked to the MV, the two curves must rise and
     fall TOGETHER.
  3. Pearson r at lag 0 and the best lag in -8..+8 (positive lag = our curve late),
     plus the hold-mask agreement (both curves in a pause on the same frame).

Also cross-checks the -2 frame Chorus 2 shift (orig C2 vs orig C1 must peak at +2) and
prints the per-beat spike positions so the pause/transition rhythm can be read directly.

Writes v2/qa_framelock_corr_report.txt (+ a small JSON next to it).
Run from the workspace root:
    python -X utf8 v2/qa_framelock_corr.py
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
ORIG = os.path.join(ROOT, 'source', 'turing_love_orig.mp4')
SLICES = {1: os.path.join(ROOT, 'out', 'slice_chorus1_v2.mp4'),
          2: os.path.join(ROOT, 'out', 'slice_chorus2_v2.mp4')}
G0 = {1: 1155, 2: 3591}
FPS = 24.0
NF = 645
DUR = NF / FPS
W, H = 320, 180
REPORT = os.path.join(_HERE, 'qa_framelock_corr_report.txt')
JSONOUT = os.path.join(_HERE, 'qa_framelock_corr.json')

FFMPEG = shutil.which('ffmpeg') or \
    os.environ.get("FFMPEG_PATH", "ffmpeg")
LOG = []


def log(s=''):
    print(s)
    LOG.append(s)


def decode(path, ss=None, n=NF):
    vf = 'scale=%d:%d,format=gray' % (W, H)
    cmd = [FFMPEG, '-v', 'error']
    if ss is not None:
        cmd += ['-ss', '%.6f' % ss]
    cmd += ['-i', path, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    arr = np.frombuffer(raw, dtype=np.uint8)
    k = arr.size // (W * H)
    arr = arr[:k * W * H].reshape(k, H, W).astype(np.int16)
    if k < n:
        raise SystemExit('%s: decoded only %d frames (need %d)' % (path, k, n))
    return arr[:n]


def diff_curve(a):
    """per-frame mean abs diff between consecutive frames, len = n-1"""
    return np.abs(np.diff(a, axis=0)).mean(axis=(1, 2))


def pearson(x, y):
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x = x - x.mean()
    y = y - y.mean()
    d = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d else 0.0


def lag_scan(a, b, max_lag=8):
    """r between a[i] and b[i+lag] for every lag; positive lag = b is late."""
    out = {}
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            x, y = a[:len(a) - lag], b[lag:]
        else:
            x, y = a[-lag:], b[:len(b) + lag]
        out[lag] = pearson(x, y)
    best = max(out, key=lambda k: out[k])
    return out, best, out[best]


def hold_mask(d):
    """1 = the picture is holding (a pause) on that frame, 0 = it is moving."""
    thr = 0.34 * float(np.median(d))
    return d < thr


def char_mask():
    """the two character zones on screen (only 320x180 working resolution)."""
    m = np.zeros((H, W), dtype=bool)
    m[80:180, 10:127] = True       # DeepSeek / left figure
    m[80:180, 193:310] = True      # Claude / right figure
    return m


def masked_curve(a, mask):
    return np.abs(np.diff(a, axis=0))[:, mask].mean(axis=1)


def main():
    failures = []
    log('=' * 78)
    log('TURING LOVE v2.9 - CHORUS 1 / CHORUS 2 FRAME-LOCK CORRELATION')
    log('=' * 78)

    cm = char_mask()
    curves, holds, stats, charcurves = {}, {}, {}, {}
    for sl in (1, 2):
        ours = decode(SLICES[sl])
        orig = decode(ORIG, ss=G0[sl] / FPS)
        d_ours, d_orig = diff_curve(ours), diff_curve(orig)
        charcurves[sl] = (masked_curve(ours, cm), masked_curve(orig, cm))
        del ours, orig
        curves[sl] = (d_ours, d_orig)
        holds[sl] = (hold_mask(d_ours), hold_mask(d_orig))
        scan, best, rbest = lag_scan(d_ours, d_orig)
        r0 = scan[0]
        ho, hr = holds[sl]
        agree = float((ho == hr).mean() * 100.0)
        iou = float((ho & hr).sum()) / max(1, int((ho | hr).sum())) * 100.0
        stats[sl] = dict(r_lag0=r0, best_lag=best, r_best=rbest,
                         scan={str(k): round(v, 4) for k, v in scan.items()},
                         hold_agree_pct=agree, hold_iou_pct=iou,
                         hold_frac_ours=float(ho.mean()), hold_frac_orig=float(hr.mean()),
                         mean_diff_ours=float(d_ours.mean()),
                         mean_diff_orig=float(d_orig.mean()),
                         spikes_ours=[int(i) + 1 for i in np.argsort(d_ours)[::-1][:12]],
                         spikes_orig=[int(i) + 1 for i in np.argsort(d_orig)[::-1][:12]])
        log('')
        log('CHORUS %d  (ours = out/slice_chorus%d_v2.mp4 lf 0..644, orig = g %d..%d)'
            % (sl, sl, G0[sl], G0[sl] + NF - 1))
        log('  diff curve mean : ours=%.3f  orig=%.3f   (per-frame mean abs grey diff)'
            % (d_ours.mean(), d_orig.mean()))
        log('  Pearson r       : lag 0 = %+.4f   best lag = %+d frame(s) -> r = %+.4f'
            % (r0, best, rbest))
        log('  hold agreement  : %d/%d frames both holding = %.1f%%   hold-mask IoU = %.1f%%'
            % (int((ho & hr).sum()), NF - 1, agree, iou))
        log('  hold fraction   : ours=%.1f%%  orig=%.1f%%'
            % (ho.mean() * 100.0, hr.mean() * 100.0))
        log('  biggest swaps   : ours %s' % (sorted(stats[sl]['spikes_ours'])[:12],))
        log('  biggest swaps   : orig %s' % (sorted(stats[sl]['spikes_orig'])[:12],))
        if abs(best) > 6:
            failures.append('chorus %d frame lock off by %d frames (r=%.3f)'
                            % (sl, best, rbest))
        if rbest < 0.35:
            failures.append('chorus %d diff-curve r=%.3f < 0.35 (not frame locked)'
                            % (sl, rbest))

    # --- the -2 frame relationship between the two originals, re-measured here
    log('')
    log('ORIGINAL-MV C1 vs C2 SHIFT CHECK (the -2 frame law)')
    o1 = curves[1][1]
    o2 = curves[2][1]
    scan, best, rbest = lag_scan(o1, o2)
    log('  orig C2 vs orig C1: best lag = %+d  r = %+.4f   (r(lag 0) = %+.4f)'
        % (best, rbest, scan[0]))
    sc2, b2, r2 = lag_scan(curves[1][0], curves[2][0])
    log('  our  C2 vs our  C1: best lag = %+d  r = %+.4f' % (b2, r2))
    if best != -2:
        failures.append('orig C1/C2 best lag %+d != -2' % best)
    if b2 != -2:
        failures.append('our C1/C2 best lag %+d != -2' % b2)

    # --- every cel-swap boundary of our locked table must land on an original-MV change
    log('')
    log('CEL-SWAP BOUNDARY ALIGNMENT (our 99 segment boundaries vs the original MV)')
    bounds = {}
    for sl in (1, 2):
        spec_path = os.path.join(_HERE, 'chorus%d_v2_spec.json' % sl)
        with open(spec_path, encoding='utf-8') as f:
            spec = json.load(f)
        bl = [s['lf1'] for s in spec['choreography'][:-1]]
        d_orig = curves[sl][1]
        p70 = float(np.percentile(d_orig, 70))
        local = strong = 0
        for f in bl:
            w = d_orig[max(0, f - 2):min(len(d_orig) - 1, f + 3)]
            if len(w) and d_orig[f] == w.max():
                local += 1
            if len(w) and w.max() >= p70:
                strong += 1
        bounds[sl] = dict(n=len(bl), local_max=local, strong=strong, p70=p70)
        log('  CHORUS %d: %d boundaries -> orig is a LOCAL max on the boundary frame %d '
            '(%.1f%%) / orig shows a top-30%% picture change within +-2 frames %d (%.1f%%)'
            % (sl, len(bl), local, 100.0 * local / len(bl), strong,
               100.0 * strong / len(bl)))
        if strong < 0.80 * len(bl):
            failures.append('chorus %d: only %d/%d cel swaps land on an orig picture change'
                            % (sl, strong, len(bl)))

    # --- render-level PAUSE FREEZE proof: inside every locked hold the character zones
    #     must be far calmer than on a cel-swap frame (the background keeps animating by
    #     design: beat-pulsing circles, the wireframe cube, hearts, lyric plates, ripples).
    #     v2.10: a hold's FIRST 2 and LAST 2 frames are excluded, because the approved
    #     original-MV settle dips deliberately live there (+45 -> +39 on the landing frame,
    #     +36 -> +48 on the exit frame).  The hold INTERIOR must still be dead flat.
    log('')
    log('RENDER-LEVEL PAUSE FREEZE (character zones only; hold interior = first/last 2f '
        'excluded so the approved settle dips are not counted as wobble)')
    freeze = {}
    for sl in (1, 2):
        spec_path = os.path.join(_HERE, 'chorus%d_v2_spec.json' % sl)
        with open(spec_path, encoding='utf-8') as f:
            spec = json.load(f)
        ch = spec['choreography']
        d_char = charcurves[sl][0]
        punch = set()
        for s in ch:
            if s.get('punch'):
                punch.update(range(s['lf0'], min(NF - 1, s['lf0'] + 8)))
        vals, worst = [], []
        for s in ch:
            dur = s['lf1'] - s['lf0'] + 1
            if dur < 8:
                continue
            idx = [f for f in range(s['lf0'] + 2, s['lf1'] - 1) if f not in punch]
            if idx:
                vals.append(float(np.mean([d_char[f] for f in idx])))
                worst.append(float(max(d_char[f] for f in idx)))
        v = np.asarray(vals)
        w = np.asarray(worst)
        whole = float(d_char.mean())
        freeze[sl] = dict(holds=len(v), mean_in_hold=float(v.mean()),
                          p90_in_hold=float(np.percentile(v, 90)),
                          worst_in_hold=float(w.max()), whole_mean=whole,
                          calm_ratio=whole / float(v.mean()),
                          interior='lf0+2 .. lf1-2, punch frames excluded')
        log('  CHORUS %d: %d pause holds -> interior character diff mean=%.2f  p90=%.2f  '
            'worst hold=%.2f  (whole-slice mean %.2f -> %.1fx calmer)'
            % (sl, len(v), v.mean(), np.percentile(v, 90), w.max(), whole,
               whole / v.mean()))
        if whole / v.mean() < 2.0:
            failures.append('chorus %d: pause holds are not calmer than the rest (%.2fx)'
                            % (sl, whole / v.mean()))

    json.dump(dict(stats=stats,
                   orig_c1_c2=dict(best_lag=best, r=rbest,
                                   scan={str(k): round(v, 4) for k, v in scan.items()}),
                   boundary_alignment=bounds,
                   pause_freeze=freeze,
                   frozen_shift_expected=2),
              open(JSONOUT, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)

    log('')
    log('=' * 78)
    if failures:
        log('FRAME-LOCK QA FAIL (%d):' % len(failures))
        for f in failures:
            log('  - ' + f)
    else:
        log('FRAME-LOCK QA PASS: our Chorus 1 / Chorus 2 diff curves follow the original '
            'MV at the best lag')
    log('=' * 78)
    with open(REPORT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(LOG) + '\n')
    return 0 if not failures else 2


if __name__ == '__main__':
    sys.exit(main())
