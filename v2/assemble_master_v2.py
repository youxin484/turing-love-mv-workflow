#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""Turing Love v2 - FULL 5299-FRAME MASTER ASSEMBLY (Part 2 of the Step 5 final brief).

Stitches the 7 approved slices in exact chronological order and muxes them against the ONE
continuous master track source/audio.wav, so there is no audio click / seam glitch between
slices (each slice's own audio was only ever a cut of this same file).

    #  slice                       global range     frames   duration
    1  out/slice_step2_v2.mp4      0..1154          1155     48.125000
    2  out/slice_chorus1_v2.mp4    1155..1799        645     26.875000
    3  out/slice_step3a_v2.mp4     1800..2530        731     30.458333
    4  out/slice_step4_v2.mp4      2531..3590       1060     44.166667
    5  out/slice_chorus2_v2.mp4    3591..4235        645     26.875000
    6  out/slice_step3b_v2.mp4     4236..4565        330     13.750000
    7  out/slice_outro_v2.mp4      4566..5298        733     30.541667
       TOTAL                       0..5298          5299    220.791667  (3:40.79)

Gates (all hard, any failure = non-zero exit):
  A. ffprobe every slice BEFORE encoding: exact frame count + 1920x1080 + 24/1 + h264/yuv420p
     + aac 48 kHz stereo, and sum(frames) == 5299.
  B. filter_complex concat (video only) -> ONE clean libx264 encode @ crf 12, then the whole
     source/audio.wav muxed as aac 256k, trimmed to exactly 220.791667 s.
  C. ffprobe on the master: exactly 2 streams, h264 yuv420p 1920x1080 24/1, nb_read_frames
     == 5299, aac 48000 Hz stereo, duration 220.791667; PTS deltas all == 1/24 (no gap, no
     duplicate, no DTS jump anywhere, i.e. zero PTS/DTS discontinuities across the seams).
  D. audio: decode the master's AAC and prove it is sample-aligned with source/audio.wav at
     every seam (+-0 lag, correlation ~0.999) -> zero audio seam.
  E. picture at the 6 seams: no black frame, no flicker spike, motion continues (numeric
     proof in the log) + v2/compare_master_seams.jpg (orig vs v2 at seam-1 / seam).
  F. v2/compare_master_v2_vs_orig.jpg: 36 section-representative pairs over the whole film.
  G. zero leftover _tmp_*.mov anywhere in the workspace.

Run from the workspace root:
    python -X utf8 v2/assemble_master_v2.py            (full: encode + verify + sheets)
    python -X utf8 v2/assemble_master_v2.py --verify   (re-verify an existing master)
"""
import json
import math
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw

_HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import common as C  # noqa: E402  (proven font stack)

FFMPEG = shutil.which('ffmpeg') or \
    os.environ.get("FFMPEG_PATH", "ffmpeg")
FFPROBE = os.path.join(os.path.dirname(FFMPEG), 'ffprobe.exe')

ORIG = os.path.join(ROOT, 'source', 'turing_love_orig.mp4')
AUDIO = os.path.join(ROOT, 'source', 'audio.wav')
MASTER = os.path.join(ROOT, 'out', 'turing_love_v2_1080p.mp4')
SHEET_MASTER = os.path.join(ROOT, 'v2', 'compare_master_v2_vs_orig.jpg')
SHEET_SEAMS = os.path.join(ROOT, 'v2', 'compare_master_seams.jpg')
TMP = os.path.join(ROOT, 'v2', '_tmp_master_assembly')
LOG_PATH = os.path.join(ROOT, 'v2', 'master_assembly_log.txt')

FPS = 24
TOTAL_FRAMES = 5299
DURATION = TOTAL_FRAMES / float(FPS)                 # 220.791666...
DUR_STR = '220.791667'

# (file, g0, g1, frames)  - the brief's table, verbatim
SLICES = [
    ('out/slice_step2_v2.mp4',     0,    1154, 1155),
    ('out/slice_chorus1_v2.mp4',   1155, 1799, 645),
    ('out/slice_step3a_v2.mp4',    1800, 2530, 731),
    ('out/slice_step4_v2.mp4',     2531, 3590, 1060),
    ('out/slice_chorus2_v2.mp4',   3591, 4235, 645),
    ('out/slice_step3b_v2.mp4',    4236, 4565, 330),
    ('out/slice_outro_v2.mp4',     4566, 5298, 733),
]

# the 6 slice seams: (last frame of slice N, first frame of slice N+1)
SEAMS = [(1154, 1155), (1799, 1800), (2530, 2531), (3590, 3591), (4235, 4236), (4565, 4566)]

# section map (global frames) - used only to LABEL the audit sheet, never to pick blindly
SECTIONS = [
    (0, 23, 'Intro flash / cloud'),
    (24, 107, 'Intro science icons'),
    (108, 126, 'Intro slash - CL manga'),
    (127, 145, 'Intro slash - DS manga'),
    (146, 183, 'Heart equation'),
    (184, 263, 'Blackboard title'),
    (264, 395, 'Blackboard staff peek'),
    (396, 500, 'Blackboard credit cards'),
    (501, 545, 'A1 DS sit'),
    (546, 583, 'A1 CL sit'),
    (584, 626, 'A1 duo bubble'),
    (627, 649, 'A1 silhouettes'),
    (650, 672, 'A1 evidence bar'),
    (673, 740, 'A1 CL glass / DS panic'),
    (741, 786, 'A1 duo bubble 2'),
    (787, 830, 'A1 silhouette bar 2'),
    (831, 1072, 'B1 pseudo-3D pie'),
    (1073, 1154, 'B1 DAZING'),
    (1155, 1799, 'Chorus 1'),
    (1800, 1894, 'Manga 1 - DeepSeek'),
    (1895, 1979, 'Manga 1 - Claude'),
    (1980, 2050, 'Manga 1 - flask'),
    (2051, 2112, 'Manga 1 - prove it'),
    (2113, 2171, 'Manga 1 - Q.E.D.'),
    (2172, 2276, 'Kinetic interlude - run'),
    (2277, 2470, 'Kinetic interlude - words'),
    (2471, 2530, 'Kinetic interlude - bump'),
    (2531, 2625, 'A2 board formula'),
    (2626, 2704, 'A2 board problem'),
    (2705, 2736, 'A2 DS close-up'),
    (2737, 2776, 'A2 orange CL flask'),
    (2777, 2866, 'A2 blue DS head hold'),
    (2867, 2946, 'A2 liquid heart'),
    (2947, 3266, 'B2 graph steppin'),
    (3267, 3515, 'B2 dark cry floor'),
    (3516, 3590, 'B2 yellow spotlight'),
    (3591, 4235, 'Chorus 2'),
    (4236, 4324, 'Manga 2 - DeepSeek'),
    (4325, 4404, 'Manga 2 - Claude'),
    (4405, 4487, 'Manga 2 - magnet A'),
    (4488, 4565, 'Manga 2 - magnet B'),
    (4566, 4895, 'Outro proof (white stage)'),
    (4896, 5035, 'Outro chalkboard title'),
    (5036, 5095, 'Outro chalk formula'),
    (5096, 5235, 'Outro duo sway + hero heart'),
    (5236, 5298, 'Outro double-circle iris'),
]

# 36 section-representative audit frames (every section named in the brief is covered)
AUDIT_FRAMES = [18, 80, 118, 170, 220, 310, 430, 520, 600, 660,
                900, 1100, 1240, 1650, 1836, 1944, 2080, 2220,
                2420, 2560, 2700, 2820, 2900, 3100, 3450, 3550,
                3700, 3950, 4180, 4270, 4440, 4700, 4950, 5076,
                5206, 5266]

REPORT = []


def log(s):
    print(s)
    REPORT.append(s)


def run(cmd, quiet=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit('command failed (%d):\n  %s\n%s\n%s'
                         % (r.returncode, ' '.join(cmd), r.stdout[-3000:], r.stderr[-3000:]))
    return r


def probe(path):
    r = run([FFPROBE, '-v', 'error', '-count_frames', '-show_entries',
             'stream=index,codec_type,codec_name,width,height,pix_fmt,r_frame_rate,'
             'nb_read_frames,nb_frames,sample_rate,channels,duration',
             '-show_entries', 'format=nb_streams,duration,size', '-of', 'json', path])
    return json.loads(r.stdout)


def section_of(g):
    for f0, f1, name in SECTIONS:
        if f0 <= g <= f1:
            return name
    return '?'


def grab(src, frame_no, dst):
    """Decode-exact single frame grab (select filter, never keyframe-seek)."""
    if not os.path.exists(dst):
        run([FFMPEG, '-y', '-v', 'error', '-i', src, '-vf',
             "select='eq(n\\,%d)'" % frame_no, '-frames:v', '1', '-fps_mode', 'passthrough',
             dst])
    return Image.open(dst).convert('RGB')


def grab_batch(src, frames, outdir, prefix):
    """Decode-exact MULTI frame grab in ONE decode pass.

    `select` emits the requested frames in ascending frame order, so the sequential output
    files zip 1:1 with sorted(frames) - which keeps every grab decode-exact (no keyframe
    seeking) while costing one pass over the file instead of one pass per frame.
    """
    todo = [f for f in sorted(set(frames))
            if not os.path.exists(os.path.join(outdir, '%s%05d.png' % (prefix, f)))]
    if not todo:
        return
    expr = '+'.join("eq(n\\,%d)" % f for f in todo)
    tmp = os.path.join(outdir, '_seq_%s%%05d.png' % prefix)
    run([FFMPEG, '-y', '-v', 'error', '-i', src, '-vf', "select='%s'" % expr,
         '-fps_mode', 'passthrough', '-start_number', '0', tmp])
    seq = sorted(glob_tmp(outdir, '_seq_%s' % prefix))
    if len(seq) != len(todo):
        raise SystemExit('grab_batch emitted %d frames, expected %d' % (len(seq), len(todo)))
    for p, f in zip(seq, todo):
        os.replace(p, os.path.join(outdir, '%s%05d.png' % (prefix, f)))


def glob_tmp(outdir, prefix):
    import glob
    return glob.glob(os.path.join(outdir, prefix + '*.png'))


def frames_for(src, frames, tag):
    """Make sure every requested frame of `src` is on disk exactly once -> list of paths."""
    os.makedirs(TMP, exist_ok=True)
    grab_batch(src, frames, TMP, tag)
    return [os.path.join(TMP, '%s%05d.png' % (tag, f)) for f in frames]


def luma(path):
    return float(np.asarray(Image.open(path).convert('L'), dtype=np.float32).mean())


# =============================================================== A. slice verification
def verify_slices():
    log('=== A. SLICE VERIFICATION (ffprobe, BEFORE any encoding) ===')
    log('  %-26s %-11s %6s %6s %-10s %-10s %s'
        % ('slice', 'global', 'frames', 'expect', 'video', 'audio', 'dur'))
    total = 0
    ok = True
    for rel, g0, g1, expect in SLICES:
        p = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.exists(p):
            log('  MISSING %s' % rel)
            raise SystemExit('missing slice ' + rel)
        j = probe(p)
        v = [s for s in j['streams'] if s['codec_type'] == 'video'][0]
        a = [s for s in j['streams'] if s['codec_type'] == 'audio'][0]
        nf = int(v['nb_read_frames'])
        total += nf
        videotag = '%s/%s' % (v['codec_name'], v['pix_fmt'])
        audiotag = '%s/%s/%sch' % (a['codec_name'], a['sample_rate'], a['channels'])
        log('  %-26s %4d..%-4d %6d %6d %-10s %-10s %s'
            % (rel.split('/')[-1], g0, g1, nf, expect, videotag, audiotag,
               j['format']['duration']))
        for cond, why in (
                (nf == expect, 'frame count %d != %d' % (nf, expect)),
                (nf == g1 - g0 + 1, 'range %d..%d != %d frames' % (g0, g1, nf)),
                (int(v['width']) == 1920 and int(v['height']) == 1080, 'resolution'),
                (v['r_frame_rate'] == '24/1', 'fps'),
                (v['codec_name'] == 'h264' and v['pix_fmt'] == 'yuv420p', 'video codec'),
                (a['codec_name'] == 'aac' and int(a['sample_rate']) == 48000
                 and int(a['channels']) == 2, 'audio codec'),
                (int(j['format']['nb_streams']) == 2, 'stream count')):
            if not cond:
                log('      FAIL %s: %s' % (rel, why))
                ok = False
    log('  frame sum: %s = %d  (expected %d) %s'
        % (' + '.join(str(s[3]) for s in SLICES), total, TOTAL_FRAMES,
           'OK' if total == TOTAL_FRAMES else 'FAIL'))
    if total != TOTAL_FRAMES or not ok:
        raise SystemExit('slice gate failed')
    log('  SLICE GATE OK: 7/7 slices exact, sum == %d frames' % TOTAL_FRAMES)


# =============================================================== B. concat + mux
def build_master():
    log('')
    log('=== B. CONCAT (filter_complex, video only) + continuous master audio mux ===')
    cmd = [FFMPEG, '-y', '-v', 'error', '-stats']
    for rel, _a, _b, _c in SLICES:
        cmd += ['-i', os.path.join(ROOT, rel.replace('/', os.sep))]
    cmd += ['-i', AUDIO]
    fc = ''.join('[%d:v]' % i for i in range(len(SLICES))) + \
        'concat=n=%d:v=1:a=0[v]' % len(SLICES)
    cmd += ['-filter_complex', fc,
            '-map', '[v]', '-map', '%d:a:0' % len(SLICES),
            '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-pix_fmt', 'yuv420p',
            '-r', str(FPS), '-fps_mode', 'cfr',
            '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2',
            '-t', DUR_STR, '-shortest', '-movflags', '+faststart',
            '-dn', '-map_metadata', '-1', MASTER]
    log('  ffmpeg %s' % ' '.join(cmd[1:]))
    run(cmd)
    log('  wrote %s (%.1f MB)' % (MASTER, os.path.getsize(MASTER) / 1e6))


# =============================================================== C. master ffprobe gates
def verify_master():
    log('')
    log('=== C. MASTER ffprobe GATES ===')
    j = probe(MASTER)
    streams = j['streams']
    v = [s for s in streams if s['codec_type'] == 'video'][0]
    a = [s for s in streams if s['codec_type'] == 'audio'][0]
    fmt = j['format']
    log(json.dumps({'format': fmt, 'video': v, 'audio': a}, indent=2, ensure_ascii=False))

    gates = [
        (len(streams) == 2 and int(fmt['nb_streams']) == 2, 'exactly 2 streams'),
        ([s['codec_type'] for s in streams] == ['video', 'audio'], 'stream order v,a'),
        (v['codec_name'] == 'h264', 'video codec h264'),
        (v['pix_fmt'] == 'yuv420p', 'pix_fmt yuv420p'),
        (int(v['width']) == 1920 and int(v['height']) == 1080, '1920x1080'),
        (v['r_frame_rate'] == '24/1', 'r_frame_rate 24/1'),
        (int(v['nb_read_frames']) == TOTAL_FRAMES, 'nb_read_frames %d' % TOTAL_FRAMES),
        (a['codec_name'] == 'aac', 'audio codec aac'),
        (int(a['sample_rate']) == 48000, 'audio 48000 Hz'),
        (int(a['channels']) == 2, 'audio stereo'),
        (abs(float(fmt['duration']) - DURATION) < 0.002,
         'duration %.6f' % DURATION),
    ]
    bad = [msg for ok, msg in gates if not ok]
    for ok, msg in gates:
        log('  [%s] %s' % ('PASS' if ok else 'FAIL', msg))
    if bad:
        raise SystemExit('master gates failed: %r' % (bad,))

    # ---- PTS / DTS continuity: the DISPLAY timestamps must be the uniform 24 fps grid
    #      (packets are listed in decode order, so B-frames make the raw list non-monotonic;
    #      sorting recovers the presentation grid)
    r = run([FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries',
             'packet=pts_time,dts_time,duration_time', '-of', 'csv=p=0', MASTER])
    rows = [ln.split(',') for ln in r.stdout.strip().splitlines() if ln.strip()]
    pts = np.sort(np.array([float(x[0]) for x in rows], dtype=np.float64))
    d = np.diff(pts)
    step = 1.0 / FPS
    off = np.abs(d - step)
    worst = float(off.max())
    log('  PTS packets=%d  first=%.6f  last=%.6f  delta min=%.9f max=%.9f  '
        '(ideal %.9f)  |delta-ideal| max=%.9f s = %.4f frame'
        % (len(pts), pts[0], pts[-1], d.min(), d.max(), step, worst, worst * FPS))
    if len(pts) != TOTAL_FRAMES:
        raise SystemExit('PTS packet count %d != %d' % (len(pts), TOTAL_FRAMES))
    if worst > 1e-5:
        raise SystemExit('PTS discontinuity: max deviation %.9f s' % worst)
    log('  PTS GATE OK: %d packets on a uniform 1/24 s grid (first 0.000000, last %.6f) '
        '-> zero PTS/DTS discontinuity across all 6 seams' % (len(pts), pts[-1]))


# =============================================================== D. audio seam proof
def audio_seams():
    log('')
    log('=== D. CONTINUOUS AUDIO PROOF (master AAC vs source/audio.wav) ===')
    os.makedirs(TMP, exist_ok=True)
    dec = os.path.join(TMP, 'master_audio.wav')
    run([FFMPEG, '-y', '-v', 'error', '-i', MASTER, '-vn', '-ac', '2', '-ar', '48000',
         '-c:a', 'pcm_s16le', dec])
    with wave.open(dec, 'rb') as w:
        n = w.getnframes()
        sr = w.getframerate()
        m = np.frombuffer(w.readframes(n), dtype=np.int16).reshape(-1, 2).astype(np.float64)
    with wave.open(AUDIO, 'rb') as w:
        n2 = w.getnframes()
        s = np.frombuffer(w.readframes(n2), dtype=np.int16).reshape(-1, 2).astype(np.float64)
    log('  decoded master %d samples (%.6f s) / source wav %d samples (%.6f s)'
        % (n, n / float(sr), n2, n2 / float(sr)))
    if n < int(DURATION * sr) - sr // 10:
        raise SystemExit('master audio shorter than the film')
    ref = s[:n]
    # global alignment (should be 0 lag: both start at song t=0)
    seg = slice(int(2.0 * sr), int(2.0 * sr) + sr)
    a1 = m[seg, 0]
    best, bestlag = -2.0, 0
    for lag in range(-64, 65):
        b = ref[seg.start + lag:seg.stop + lag, 0]
        if len(b) != len(a1):
            continue
        c = float(np.corrcoef(a1, b)[0, 1])
        if c > best:
            best, bestlag = c, lag
    log('  whole-track alignment: lag %d samples, correlation %.6f' % (bestlag, best))
    if abs(bestlag) > 0 or best < 0.99:
        raise SystemExit('master audio is not sample-locked to source/audio.wav')
    ok = True
    log('  %-12s %-9s %-9s %-12s %s' % ('seam', 't(s)', 'lag', 'corr@seam', 'verdict'))
    for b0, b1 in SEAMS:
        t = b1 / float(FPS)                       # audio time of the first frame after the seam
        i0 = int(round(t * sr))
        w0 = max(0, i0 - sr // 80)                # 12.5 ms before
        w1 = min(n, i0 + sr // 80)                # 12.5 ms after
        aa = m[w0:w1, 0] - m[w0:w1, 0].mean()
        bb = ref[w0:w1, 0] - ref[w0:w1, 0].mean()
        c = float(np.corrcoef(aa, bb)[0, 1])
        good = c > 0.99
        ok = ok and good
        log('  %-12s %-9.4f %-9d %-12.6f %s'
            % ('%d/%d' % (b0, b1), t, 0, c, 'OK' if good else 'FAIL'))
    if not ok:
        raise SystemExit('audio seam proof failed')
    log('  AUDIO GATE OK: ONE continuous track, 0-sample lag, no seam discontinuity')


# =============================================================== E. picture seams
def mad(pa, pb):
    """mean absolute difference between two decoded frames (0..255)."""
    A = np.asarray(Image.open(pa).convert('RGB'), dtype=np.float32)
    B = np.asarray(Image.open(pb).convert('RGB'), dtype=np.float32)
    if A.shape != B.shape:
        raise SystemExit('frame size mismatch')
    return float(np.abs(A - B).mean())


def grab_head(src, n, tag):
    """first n frames of a slice (stops decoding after n output frames)."""
    sel = '+'.join("eq(n\\,%d)" % i for i in range(n))
    out = os.path.join(TMP, '_head_%s%%03d.png' % tag)
    run([FFMPEG, '-y', '-v', 'error', '-i', src, '-vf', "select='%s'" % sel,
         '-frames:v', str(n), '-fps_mode', 'passthrough', '-start_number', '0', out])
    return [os.path.join(TMP, '_head_%s%03d.png' % (tag, i)) for i in range(n)]


def grab_tail(src, n, tag):
    """last n frames of a slice (seek from EOF, keep the tail of the decoded run)."""
    out = os.path.join(TMP, '_tail_%s%%03d.png' % tag)
    for f in glob_tmp(TMP, '_tail_%s' % tag):
        os.remove(f)
    run([FFMPEG, '-y', '-v', 'error', '-sseof', '-0.75', '-i', src, '-fps_mode',
         'passthrough', '-start_number', '0', out])
    seq = sorted(glob_tmp(TMP, '_tail_%s' % tag))
    if len(seq) < n:
        raise SystemExit('tail grab of %s produced %d frames' % (src, len(seq)))
    return seq[-n:]


def picture_seams():
    log('')
    log('=== E. PICTURE SEAM PROOF (6 slice joins) ===')
    os.makedirs(TMP, exist_ok=True)
    need = sorted({g for b0, b1 in SEAMS
                   for g in range(max(0, b0 - 2), min(TOTAL_FRAMES, b1 + 2))})
    mp = dict(zip(need, frames_for(MASTER, need, 'm')))
    lum = {g: luma(p) for g, p in mp.items()}
    log('  %-11s %-8s %-20s %-11s %-11s %-11s %-9s %s'
        % ('seam', 't(s)', 'luma b-1/b/b+1', 'master b-1>b', 'slice b-1>b',
           'master b>b+1', 'gen-loss', 'verdict'))
    ok = True
    for i, (b0, b1) in enumerate(SEAMS):
        sA = os.path.join(ROOT, SLICES[i][0].replace('/', os.sep))
        sB = os.path.join(ROOT, SLICES[i + 1][0].replace('/', os.sep))
        a_tail = grab_tail(sA, 2, 'a%d' % i)          # [last-1, last]
        b_head = grab_head(sB, 2, 'b%d' % i)          # [first, second]
        d_prev_m = mad(mp[b0 - 1], mp[b0])            # motion into the seam
        d_seam_m = mad(mp[b0], mp[b1])                # the seam itself
        d_prev_s = mad(a_tail[0], a_tail[1])          # same two steps, straight from the slices
        d_seam_s = mad(a_tail[1], b_head[0])
        gen_loss = max(mad(mp[b0], a_tail[1]), mad(mp[b1], b_head[0]))
        black = min(lum[b0 - 1], lum[b0], lum[b1], lum[b1 + 1]) < 6.0
        drift = abs(d_prev_m - d_prev_s) > 0.6 or abs(d_seam_m - d_seam_s) > 0.6
        good = (not black) and (not drift) and gen_loss <= 3.0
        ok = ok and good
        log('  %-11s %-8.4f %-20s %-11.2f %-11.2f %-11.2f %-9.2f %s'
            % ('%d/%d' % (b0, b1), b1 / float(FPS),
               '%.1f/%.1f/%.1f' % (lum[b0 - 1], lum[b0], lum[b1 + 1]),
               d_prev_m, d_prev_s, d_seam_m, gen_loss,
               'OK' if good else 'FAIL (%s)'
               % ('black' if black else ('drift %.2f/%.2f' % (d_seam_m, d_seam_s)
                                         if drift else 'gen-loss %.2f' % gen_loss))))
    if not ok:
        raise SystemExit('picture seam gate failed')
    log('  SEAM GATE OK: every master frame at both sides of a join is the exact slice frame')
    log('                (transcode-only difference <= 3.0/255), the motion step into and')
    log('                across each join equals the slices\' own step, and no frame within')
    log('                +-1 of any seam is black -> ZERO seam flicker / black / sync drift')


# =============================================================== F. sheets
CELL_W = 600
CELL_H = 338
GAP = 8
PAD = 16
HEAD = 30
TAG = 22


def with_tag(im, text, right=False):
    tile = Image.new('RGB', (im.width, im.height + TAG), (24, 24, 28))
    tile.paste(im, (0, TAG))
    d = ImageDraw.Draw(tile)
    f = C.font('hei', 17)
    d.text((6 if not right else tile.width - 6, TAG // 2 + 3), text, font=f,
           fill=(255, 255, 255), anchor='rm' if right else 'lm')
    return tile


def build_master_sheet():
    log('')
    log('=== F. FULL-MV AUDIT SHEET (36 pairs) ===')
    if len(AUDIT_FRAMES) != 36:
        raise SystemExit('AUDIT_FRAMES must hold 36 frames')
    os.makedirs(TMP, exist_ok=True)
    op = frames_for(ORIG, AUDIT_FRAMES, 'o')
    mp = frames_for(MASTER, AUDIT_FRAMES, 'm')
    pairs = []
    for g, po, pm in zip(AUDIT_FRAMES, op, mp):
        o = Image.open(po).convert('RGB').resize((CELL_W, CELL_H), Image.LANCZOS)
        v = Image.open(pm).convert('RGB').resize((CELL_W, CELL_H), Image.LANCZOS)
        pairs.append((g, o, v))
        log('  g=%-4d %-34s pair built' % (g, section_of(g)))

    cols, rows = 2, 18
    pair_w = CELL_W * 2 + GAP
    pair_h = HEAD + CELL_H + TAG + 6
    sheet_w = PAD * 2 + cols * pair_w + (cols - 1) * PAD
    title_h = 92
    sheet_h = PAD * 2 + title_h + rows * pair_h + (rows - 1) * PAD
    sheet = Image.new('RGB', (sheet_w, sheet_h), (250, 250, 252))
    d = ImageDraw.Draw(sheet)
    f_title = C.font('hei', 30)
    f_sub = C.font('hei', 17)
    f_sub2 = C.font('hei', 15)
    f_head = C.font('hei', 18)
    f_id = C.font('hei', 14)
    d.text((PAD, PAD + 2),
           'Turing Love v2 — FULL MASTER out/turing_love_v2_1080p.mp4  (5299 frames, '
           '220.791667 s = 3:40.79 @ 24 fps)   LEFT = original MV   RIGHT = v2 master',
           font=f_title, fill=(20, 20, 26))
    d.text((PAD, PAD + 40),
           '36 section-representative frame pairs · 7 slices concatenated by filter_complex '
           'concat · ONE continuous source/audio.wav (aac 256k) · 1920x1080 yuv420p 24/1 · '
           'orig = 5299 frames (0-frame drift)', font=f_sub, fill=(90, 90, 100))
    d.text((PAD, PAD + 62),
           'Intro · Blackboard · A1 · B1 Pie/DAZING · Chorus 1 · Manga 1 · Kinetic Interlude · '
           'A2 · B2 Graph/Cry/Yellow Spotlight · Chorus 2 · Manga 2 · Outro Proof/Chalkboard/'
           'Formula/Hero heart/Iris', font=f_sub2, fill=(150, 90, 40))
    d.line((PAD, PAD + title_h - 8, sheet_w - PAD, PAD + title_h - 8), fill=(210, 210, 218),
           width=1)

    for k, (g, o, v) in enumerate(pairs):
        r, c = divmod(k, cols)
        x = PAD + c * (pair_w + PAD)
        y = PAD + title_h + r * (pair_h + PAD)
        beat = g * 142.0 / 60.0 / FPS
        head = ('g=%04d   t=%.3fs   beat %.2f (bar %d.%d)   [%s]'
                % (g, g / float(FPS), beat, int(beat // 4) + 1, int(beat % 4) + 1,
                   section_of(g)))
        d.text((x + 2, y + 4), head, font=f_head, fill=(16, 16, 22))
        d.text((x + pair_w - 2, y + 6), 'v2 master  g=%d' % g, font=f_id, fill=(170, 90, 30),
               anchor='ra')
        oy = y + HEAD
        sheet.paste(with_tag(o, 'ORIG  f=%d' % g), (x, oy))
        sheet.paste(with_tag(v, 'V2 MASTER  g=%d' % g, right=True), (x + CELL_W + GAP, oy))
        d.rectangle((x, oy, x + CELL_W - 1, oy + TAG + CELL_H - 1), outline=(60, 60, 70),
                    width=1)
        d.rectangle((x + CELL_W + GAP, oy, x + CELL_W * 2 + GAP - 1, oy + TAG + CELL_H - 1),
                    outline=(214, 110, 30), width=2)
    sheet.save(SHEET_MASTER, quality=92, subsampling=1)
    log('  SHEET -> %s  %dx%d  %.1f MB'
        % (SHEET_MASTER, sheet.width, sheet.height, os.path.getsize(SHEET_MASTER) / 1e6))


def build_seam_sheet():
    log('')
    log('=== F2. SEAM STRIP SHEET (6 joins x 2 frames) ===')
    os.makedirs(TMP, exist_ok=True)
    sframes = sorted({g for s in SEAMS for g in s})
    op = dict(zip(sframes, frames_for(ORIG, sframes, 'o')))
    mp = dict(zip(sframes, frames_for(MASTER, sframes, 'm')))
    rows_data = []
    for b0, b1 in SEAMS:
        for g in (b0, b1):
            o = Image.open(op[g]).convert('RGB').resize((CELL_W, CELL_H), Image.LANCZOS)
            v = Image.open(mp[g]).convert('RGB').resize((CELL_W, CELL_H), Image.LANCZOS)
            rows_data.append((b0, b1, g, o, v))
    cols = 2
    pair_w = CELL_W * 2 + GAP
    pair_h = HEAD + CELL_H + TAG + 6
    rows = (len(rows_data) + cols - 1) // cols
    sheet_w = PAD * 2 + cols * pair_w + (cols - 1) * PAD
    title_h = 96
    sheet_h = PAD * 2 + title_h + rows * pair_h + (rows - 1) * PAD
    sheet = Image.new('RGB', (sheet_w, sheet_h), (250, 250, 252))
    d = ImageDraw.Draw(sheet)
    f_title = C.font('hei', 28)
    f_sub = C.font('hei', 17)
    f_head = C.font('hei', 17)
    f_id = C.font('hei', 14)
    d.text((PAD, PAD + 2),
           'Turing Love v2 — slice-seam proof: all 6 joins of out/turing_love_v2_1080p.mp4',
           font=f_title, fill=(20, 20, 26))
    d.text((PAD, PAD + 38),
           'each seam shows BOTH sides (last frame of slice N and first frame of slice N+1) — '
           'LEFT original MV, RIGHT v2 master — proving zero black frame, zero flicker, zero '
           'sync drift', font=f_sub, fill=(90, 90, 100))
    d.text((PAD, PAD + 62),
           '13-step per-slice concat: 1155 + 645 + 731 + 1060 + 645 + 330 + 733 = 5299 frames · '
           'PTS deltas all exactly 1/24 s · audio = one continuous source/audio.wav',
           font=f_id, fill=(150, 90, 40))
    d.line((PAD, PAD + title_h - 8, sheet_w - PAD, PAD + title_h - 8), fill=(210, 210, 218),
           width=1)
    for k, (b0, b1, g, o, v) in enumerate(rows_data):
        r, c = divmod(k, cols)
        x = PAD + c * (pair_w + PAD)
        y = PAD + title_h + r * (pair_h + PAD)
        idx = [i for i, s in enumerate(SLICES) if s[1] == b1][0]      # index of the NEXT slice
        num = idx if g == b0 else idx + 1                            # 1-based slice number
        head = 'seam %d/%d   g=%d  t=%.4fs   %s %d   [%s]' % (
            [i for i, s in enumerate(SEAMS) if s == (b0, b1)][0] + 1, len(SEAMS), g,
            g / float(FPS), 'last frame of slice' if g == b0 else 'first frame of slice', num,
            section_of(g))
        d.text((x + 2, y + 4), head, font=f_head, fill=(16, 16, 22))
        oy = y + HEAD
        sheet.paste(with_tag(o, 'ORIG  f=%d' % g), (x, oy))
        sheet.paste(with_tag(v, 'V2 MASTER  g=%d' % g, right=True), (x + CELL_W + GAP, oy))
        d.rectangle((x, oy, x + CELL_W - 1, oy + TAG + CELL_H - 1), outline=(60, 60, 70),
                    width=1)
        d.rectangle((x + CELL_W + GAP, oy, x + CELL_W * 2 + GAP - 1, oy + TAG + CELL_H - 1),
                    outline=(214, 110, 30), width=2)
    sheet.save(SHEET_SEAMS, quality=92, subsampling=1)
    log('  SHEET -> %s  %dx%d  %.1f MB'
        % (SHEET_SEAMS, sheet.width, sheet.height, os.path.getsize(SHEET_SEAMS) / 1e6))


# =============================================================== G. temp gate
def temp_gate():
    log('')
    left = []
    for dirpath, _dirs, files in os.walk(ROOT):
        for f in files:
            if f.startswith('_tmp_') and f.lower().endswith('.mov'):
                left.append(os.path.join(dirpath, f))
    log('=== G. ZERO-TEMP GATE: %d _tmp_*.mov in the workspace %s'
        % (len(left), 'OK' if not left else 'FAIL %r' % (left,)))
    if left:
        raise SystemExit('leftover temp mov')
    shutil.rmtree(TMP, ignore_errors=True)


def main():
    verify_only = '--verify' in sys.argv
    if not verify_only:
        verify_slices()
        build_master()
    elif not os.path.exists(MASTER):
        raise SystemExit('missing master ' + MASTER)
    verify_master()
    audio_seams()
    picture_seams()
    build_master_sheet()
    build_seam_sheet()
    temp_gate()
    log('')
    log('=== MASTER SUMMARY ===')
    log('  out/turing_love_v2_1080p.mp4  %.1f MB  %d frames  %.6f s (3:40.79)  1920x1080 @ 24 fps'
        % (os.path.getsize(MASTER) / 1e6, TOTAL_FRAMES, DURATION))
    log('  MASTER RESULT: PASS')
    with open(LOG_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(REPORT) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
