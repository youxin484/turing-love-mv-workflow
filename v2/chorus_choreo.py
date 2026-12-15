#!/usr/bin/env python -X utf8
# -*- coding: utf-8 -*-
"""v2/chorus_choreo.py - ONE authoritative source for the Chorus 1 / Chorus 2
EXACT ORIGINAL-MV FRAME-LOCKED pose, pause AND translation table (v2.10).

WHY THIS FILE EXISTS
--------------------
v2.8 rebuilt the dance as a mechanical "one beat = three cel changes" cadence
(3f + 3f + 4f on every one of the 142 BPM beats).  That machine-gunned 3-3-4 cel swaps
straight through the original MV's own holds / pauses, so the chorus no longer matched
the picture it is cut against.

v2.9 replaced the cadence generator with the EXACT pose & pause table measured on
`source/turing_love_orig.mp4`, frame by frame, for the whole of Chorus 1 (lf 0..644,
global 1155..1799).  The table is transcribed verbatim below and is the ONLY way the
choreography is produced (100 segments):

    seg  lf0..lf1   dur   pose / asset          original MV action
      0   0..10     11    DUO_POINT (punch)      Hook 1 pointing HOLD
      1  11..20     10    Q07_POINT_UP          arms raised HOLD
      2  21..22      2    Q08_PALM_FLIP         quick 2f hand transition
      3  23..33     11    Q01_WINK              cheek V-wink HOLD
      33 184..187    4    Q05_EGYPT   (punch)   Question EGYPT flick
      34 188..201   14    Q05B_EGYPT_R          Question FAST FLICK -> hold
      98 607..626   20    Q10_CHEST_CUP         inward shy cup 20f PAUSE HOLD
      99 627..644   18    Q11_TURN_SHY          cheek shy smile 18f HOLD -> Seam 2

v2.10 adds the FOUR EXACT ORIGINAL-MV TRANSLATIONS (Antigravity tracked every character
(dx, dy) straight off the 640x360 source, scaled 3x to 1920x1080) WITHOUT touching a single
cel boundary, Rotation (0.00 deg everywhere), Scale (constant), mirror (none) or motion
blur (off on every character layer):

  U1  INWARD POINTING  `DUO_POINT` is split into `DUO_POINT_CL` / `DUO_POINT_DS` and the
      two halves slide inward along the measured curve (dt 0..10) before snapping home on
      the Q07_POINT_UP frame that follows.  4 DUO beats: lf0 = 0 / 82 / 325 / 405.
  U2  CRISP VERTICAL SETTLE DIPS ("顿一下", +dy = down) on the measured transitions only:
      Q08 -> Q01 landing (21..25), the Q01 exit dip into Q03 (last 2f), every one of the
      16 two-frame Q08 flips (+18 -> +42), the 4 uncertainty Q06_SWAY transitions, the 2
      BPM cheer beat dips (+33 -> +60 -> +33) and the BPM shy cup inward pull.  Holds keep
      dy = 0 ROCK SOLID.
  U3  SUBTLE SMOOTH U-SHAPED ARC on the 4 hands-crossed chest-wave phrases (u-shaped in
      BOTH x and y: dx -28 -> 0 -> +28 (or mirrored) and dy 0 -> +28 -> 0).
  U4  56 s FAST LEFT-RIGHT HAND-FLICK: each of the 4 Egypt holds is split into a 4f
      flick impulse + a longer snapped hold (Q05 <-> Q05B), so the table grows 100 -> 104
      segments.  The bottom-corner cameo pops move AFTER the flick (spec `props`).

The STRICT ZERO-WOBBLE / ZERO-HOP / ZERO-SQUASH / ZERO-MIRROR law is untouched:
  * hop      = 0 on every segment   (feet never leave [fr.x, fr.y] + the U1..U4 dip only)
  * lean_in  = 0 on every segment   (no independently animated left-right slide)
  * tilt     = 0 on every segment   (Rotation = 0 deg on every frame)
  * scale    = constant [bs, bs]    (no jelly squash-stretch)
  * flip     = false everywhere     (zero mirror pairs)
  * motionBlur = false on every character layer (razor-sharp cel snaps)
All translation lives in the per-segment `pos_kfs` / `pos_kfs_ds` lists below
(`[lf, dx, dy]`, dx/dy in 1080p px relative to the segment's own framing mark) and is
restricted to the 4 approved families - every other frame is exactly (0, 0).

Chorus 2 (global 3591..4235) is the EXACT same sequence shifted -2 frames earlier
(lf_c2 = lf_c1 - 2, corr = 0.9018), so it is generated straight from the Chorus 1 table -
never re-typed: seg 0 clips to 0..8 (which makes the inward-pointing curve START at dt=2,
dx = +-90 -> +-21 -> 0 -> -+6 -> 0, exactly as the original MV's Chorus 2 does) and the
tail extends to 625..644.

At lf=644 BOTH slices therefore still end on Q11_TURN_SHY, planted flat at
CL [385,1215]@112 / DS [1535,1225]@108 with Rotation = 0.00 deg, dx = dy = 0 - i.e.
exactly the handoff pose Step 3A / Step 3B lf=0 already reads from disk.

PUNCHES are preserved: the ten `punch: true` rows below are the hook / beat starts
nearest to the v2.8 punch list [0, 84, 183, 224, 305, 325, 407, 513, 554], so the
background ripple rings and the lf=644 handoff BG plate stay in the same musical places
(the last punch is lf 549 <= 632, i.e. 12+ frames before 644 -> not one ripple pixel can
reach the handoff plate).

Usage (library):
    import chorus_choreo as CC
    ch1 = CC.build_choreography(1)            # list of spec segments (Chorus 1)
    ch2 = CC.build_choreography(2)            # shifted -2 (Chorus 2)
    CC.validate(ch1, 645, 1)                  # raises SystemExit on any violation
    print('\\n'.join(CC.report_text(ch1, 645, 1)))
"""

VERSION = 'v2.10'
BEAT_F = 10.140845          # 60 / 142 * 24
TOTAL = 645                 # lf 0..644
C2_SHIFT = -2               # lf_c2 = lf_c1 - 2 (verified corr = 0.9018)

# ---------------------------------------------------------------------------
# approved dance keys - 12 of them are the hand-drawn NEW12 set
NEW12 = ['Q07_POINT_UP', 'Q08_PALM_FLIP', 'Q09_CHEST_WAVE',
         'Q10_CHEST_CUP', 'Q11_TURN_SHY', 'Q12_BPM_CHEER']

APPROVED = ['Q01_WINK', 'Q02_OPEN_V', 'Q03_BACK_V', 'Q04_CROSS',
            'Q05_EGYPT', 'Q05B_EGYPT_R', 'Q06_SWAY', 'Q06A_CROSS_R',
            'Q06B_CROSS_L'] + NEW12

# v2.8 punch list, kept only as a preservation reference (see validate()).
PUNCH_V28 = [0, 84, 183, 224, 305, 325, 407, 513, 554]
PUNCH_TOL = 5               # a v2.8 punch must survive within +-5 frames
PUNCH_TAIL_GUARD = 632      # no punch keyframe may reach the lf=644 handoff plate

HALF1 = 'lf 0..324 (half 1)'
HALF2 = 'lf 325..644 (half 2)'

# ---------------------------------------------------------------------------
# THE EXACT ORIGINAL-MV FRAME-LOCKED TABLE  (Chorus 1, lf 0..644)
#   (lf0, lf1, dur, kind, pose_or_asset, punch, original MV action)
# ---------------------------------------------------------------------------
TABLE1 = [
    # ---------------------------------------------------------------- half 1
    (0,   10,  11, 'DUO',  'DUO_POINT',       True,  'Hook 1 pointing HOLD'),
    (11,  20,  10, 'PAIR', 'Q07_POINT_UP',    False, 'arms raised HOLD'),
    (21,  22,   2, 'PAIR', 'Q08_PALM_FLIP',   False, 'quick 2f hand transition'),
    (23,  33,  11, 'PAIR', 'Q01_WINK',        False, 'cheek V-wink HOLD'),
    (34,  42,   9, 'PAIR', 'Q03_BACK_V',      False, 'mellow backhand V HOLD'),
    (43,  44,   2, 'PAIR', 'Q08_PALM_FLIP',   False, 'crisp 2f flip'),
    (45,  52,   8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (53,  54,   2, 'PAIR', 'Q08_PALM_FLIP',   False, 'crisp 2f flip'),
    (55,  62,   8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (63,  64,   2, 'PAIR', 'Q08_PALM_FLIP',   False, 'crisp 2f flip'),
    (65,  72,   8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (73,  74,   2, 'PAIR', 'Q08_PALM_FLIP',   False, 'crisp 2f flip'),
    (75,  81,   7, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (82,  92,  11, 'DUO',  'DUO_POINT',       True,  'Hook 2 pointing HOLD'),
    (93,  101,  9, 'PAIR', 'Q07_POINT_UP',    False, 'arms raised HOLD'),
    (102, 103,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f transition'),
    (104, 113, 10, 'PAIR', 'Q01_WINK',        False, 'cheek V-wink HOLD'),
    (114, 121,  8, 'PAIR', 'Q03_BACK_V',      False, '1-2-3 backhand V HOLD'),
    (122, 123,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (124, 131,  8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (132, 133,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (134, 141,  8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (142, 143,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (144, 151,  8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (152, 153,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (154, 161,  8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (162, 164,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Question 1-beat-3 wave 1'),
    (165, 167,  3, 'PAIR', 'Q04_CROSS',       False, 'Question 1-beat-3 wave 2'),
    (168, 171,  4, 'PAIR', 'Q10_CHEST_CUP',   False, 'Question 1-beat-3 wave 3'),
    (172, 174,  3, 'PAIR', 'Q09B_CHEST_WAVE_R', False, 'Question 1-beat-3 wave 4'),
    (175, 177,  3, 'PAIR', 'Q04_CROSS',       False, 'Question 1-beat-3 wave 5'),
    (178, 180,  3, 'PAIR', 'Q10_CHEST_CUP',   False, 'Question 1-beat-3 wave 6'),
    (181, 183,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Question 1-beat-3 wave 7'),
    (184, 187,  4, 'PAIR', 'Q05_EGYPT',       True,  'Question EGYPT hands-RIGHT flick 4f'),
    (188, 201, 14, 'PAIR', 'Q05B_EGYPT_R',    False, 'Question FAST FLICK -> EGYPT_R 14f HOLD'),
    (202, 204,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Answer 1-beat-3 wave 1'),
    (205, 207,  3, 'PAIR', 'Q04_CROSS',       False, 'Answer 1-beat-3 wave 2'),
    (208, 211,  4, 'PAIR', 'Q10_CHEST_CUP',   False, 'Answer 1-beat-3 wave 3'),
    (212, 214,  3, 'PAIR', 'Q09B_CHEST_WAVE_R', False, 'Answer 1-beat-3 wave 4'),
    (215, 217,  3, 'PAIR', 'Q04_CROSS',       False, 'Answer 1-beat-3 wave 5'),
    (218, 220,  3, 'PAIR', 'Q10_CHEST_CUP',   False, 'Answer 1-beat-3 wave 6'),
    (221, 223,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Answer 1-beat-3 wave 7'),
    (224, 227,  4, 'PAIR', 'Q05B_EGYPT_R',    True,  'Answer EGYPT_R hands-LEFT flick 4f'),
    (228, 242, 15, 'PAIR', 'Q05_EGYPT',       False, 'Answer FAST FLICK -> EGYPT 15f HOLD'),
    (243, 245,  3, 'PAIR', 'Q06_SWAY',        False, 'neutral 3f transition'),
    (246, 261, 16, 'PAIR', 'Q06B_CROSS_L',    False, 'Uncertainty LEFT 16f PAUSE HOLD'),
    (262, 264,  3, 'PAIR', 'Q06_SWAY',        False, 'neutral 3f transition'),
    (265, 283, 19, 'PAIR', 'Q06A_CROSS_R',    False, 'Uncertainty RIGHT 19f PAUSE HOLD'),
    (284, 295, 12, 'PAIR', 'Q10_CHEST_CUP',   False, 'shy inward cup HOLD'),
    (296, 304,  9, 'PAIR', 'Q12_BPM_CHEER',   False, 'BPM cheer 1 HOLD'),
    (305, 307,  3, 'PAIR', 'Q02_OPEN_V',      False, 'BPM beat dip 1'),
    (308, 313,  6, 'PAIR', 'Q12_BPM_CHEER',   True,  'BPM cheer 2 HOLD'),
    (314, 316,  3, 'PAIR', 'Q02_OPEN_V',      False, 'BPM beat dip 2'),
    (317, 324,  8, 'PAIR', 'Q12_BPM_CHEER',   True,  'BPM cheer 3 HOLD'),
    # ---------------------------------------------------------------- half 2
    (325, 335, 11, 'DUO',  'DUO_POINT',       True,  'Hook 3 pointing HOLD'),
    (336, 345, 10, 'PAIR', 'Q07_POINT_UP',    False, 'arms raised HOLD'),
    (346, 347,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f transition'),
    (348, 356,  9, 'PAIR', 'Q01_WINK',        False, 'cheek V-wink HOLD'),
    (357, 365,  9, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (366, 367,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (368, 375,  8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (376, 377,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (378, 385,  8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (386, 387,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (388, 395,  8, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (396, 397,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (398, 404,  7, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (405, 415, 11, 'DUO',  'DUO_POINT',       True,  'Hook 4 pointing HOLD'),
    (416, 424,  9, 'PAIR', 'Q07_POINT_UP',    False, 'arms raised HOLD'),
    (425, 426,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f transition'),
    (427, 438, 12, 'PAIR', 'Q01_WINK',        False, 'cheek V-wink HOLD'),
    (439, 446,  8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (447, 448,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (449, 455,  7, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (456, 457,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (458, 465,  8, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (466, 467,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (468, 474,  7, 'PAIR', 'Q02_OPEN_V',      False, 'open fingers HOLD'),
    (475, 476,  2, 'PAIR', 'Q08_PALM_FLIP',   False, '2f flip'),
    (477, 486, 10, 'PAIR', 'Q03_BACK_V',      False, 'backhand V HOLD'),
    (487, 489,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Euler/Pyth 1-beat-3 wave 1'),
    (490, 492,  3, 'PAIR', 'Q04_CROSS',       False, 'Euler/Pyth 1-beat-3 wave 2'),
    (493, 496,  4, 'PAIR', 'Q10_CHEST_CUP',   False, 'Euler/Pyth 1-beat-3 wave 3'),
    (497, 499,  3, 'PAIR', 'Q09B_CHEST_WAVE_R', False, 'Euler/Pyth 1-beat-3 wave 4'),
    (500, 502,  3, 'PAIR', 'Q04_CROSS',       False, 'Euler/Pyth 1-beat-3 wave 5'),
    (503, 505,  3, 'PAIR', 'Q10_CHEST_CUP',   False, 'Euler/Pyth 1-beat-3 wave 6'),
    (506, 508,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Euler/Pyth 1-beat-3 wave 7'),
    (509, 512,  4, 'PAIR', 'Q05_EGYPT',       True,  'Euler/Pyth EGYPT hands-RIGHT flick 4f'),
    (513, 526, 14, 'PAIR', 'Q05B_EGYPT_R',    False, 'Euler/Pyth FAST FLICK -> EGYPT_R 14f HOLD'),
    (527, 529,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Fermat/Riemann 1-beat-3 wave 1'),
    (530, 532,  3, 'PAIR', 'Q04_CROSS',       False, 'Fermat/Riemann 1-beat-3 wave 2'),
    (533, 536,  4, 'PAIR', 'Q10_CHEST_CUP',   False, 'Fermat/Riemann 1-beat-3 wave 3'),
    (537, 539,  3, 'PAIR', 'Q09B_CHEST_WAVE_R', False, 'Fermat/Riemann 1-beat-3 wave 4'),
    (540, 542,  3, 'PAIR', 'Q04_CROSS',       False, 'Fermat/Riemann 1-beat-3 wave 5'),
    (543, 545,  3, 'PAIR', 'Q10_CHEST_CUP',   False, 'Fermat/Riemann 1-beat-3 wave 6'),
    (546, 548,  3, 'PAIR', 'Q09_CHEST_WAVE',  False, 'Fermat/Riemann 1-beat-3 wave 7'),
    (549, 552,  4, 'PAIR', 'Q05B_EGYPT_R',    True,  'Fermat/Riemann EGYPT_R hands-LEFT flick 4f'),
    (553, 567, 15, 'PAIR', 'Q05_EGYPT',       False, 'Fermat/Riemann FAST FLICK -> EGYPT 15f HOLD'),
    (568, 570,  3, 'PAIR', 'Q06_SWAY',        False, 'neutral 3f transition'),
    (571, 585, 15, 'PAIR', 'Q06B_CROSS_L',    False, 'Variable LEFT 15f PAUSE HOLD'),
    (586, 588,  3, 'PAIR', 'Q06_SWAY',        False, 'neutral 3f transition'),
    (589, 606, 18, 'PAIR', 'Q06A_CROSS_R',    False, 'Variable RIGHT 18f PAUSE HOLD'),
    (607, 626, 20, 'PAIR', 'Q10_CHEST_CUP',   False, 'inward shy cup 20f PAUSE HOLD'),
    (627, 644, 18, 'PAIR', 'Q11_TURN_SHY',    False, 'cheek shy smile 18f HOLD into the seam'),
]

# pause / hold rows (>= 8 frames of one single drawing) - the thing v2.8 destroyed
HOLD_MIN = 8

# ===========================================================================
# v2.10 EXACT ORIGINAL-MV TRANSLATION FAMILIES
# ===========================================================================
FAMILIES = ('none', 'inward_point', 'settle_dip', 'u_wave', 'flick', 'shy_cup')

FAMILY_LABEL = {
    'none': 'no translation (rock-solid hold, dx=dy=0)',
    'inward_point': 'U1 mutual-pointing split inward slide',
    'settle_dip': 'U2 crisp down-up vertical settle dip',
    'u_wave': 'U3 subtle smooth U-shaped chest-wave arc',
    'flick': 'U4 56s fast left-right hand-flick impulse',
    'shy_cup': 'U2.6 BPM shy cup inward pull + exit dip',
}

# U1 - the measured DUO_POINT inward slide, dt = frames after the DUO segment's lf0.
# Antigravity's exact keys; dt=6 and dt=8 are linear midpoints of the 5->7 / 7->9 legs
# (the brief lists 5, 7, 9 only, and AE eases between keys, so the interpolated frames
# are what the original MV reads at 24 fps).
DUO_CURVE = {
    0: (-138, -42), 1: (-138, -42), 2: (-90, -42), 3: (-21, -36),
    4: (0, -36), 5: (6, -30), 6: (6, -24), 7: (6, -18),
    8: (3, -11), 9: (0, -3), 10: (0, 0),
}
DUO_SPLIT = {'DUO_POINT': ('DUO_POINT_CL', 'DUO_POINT_DS')}
DUO_SLIDE_MAX = 138          # |dx| of the widest inward slide

# U2 - every frame of the measured settle dips (Chorus 1 lf)
FLIP_INTO_WINK = (21, 102, 346, 425)          # Q08 landing into Q01: +45 -> +39
FLIP_PAIR = (43, 53, 63, 73, 122, 132, 142, 152,
             366, 376, 386, 396, 447, 456, 466, 475)   # 16 crisp flips: +18 -> +42
SWAY_FRAMES = (243, 262, 568, 586)            # Q06_SWAY 3f: +30 -> +54 -> +32
CROSS_LANDING = (246, 265, 571, 589)          # landing cross: +12 -> 0
BPM_DIP_FRAMES = (305, 314)                   # Q02 3f: +33 -> +60 -> +33
SHY_CUP_FRAMES = (284,)                       # Q10 12f inward pull + 2f exit dip
SHY_CUP_DX = 48
SHY_CUP_DY = 22
SHY_CUP_EXIT_DY = 48

# U3 - the 4 hands-crossed chest-wave phrases: (start, end, +1 = left->right)
U_PHRASES = ((162, 183, 1),      # Question
             (202, 223, -1),     # Answer
             (487, 508, 1),      # Euler / Pythagoras
             (527, 548, -1))     # Fermat / Riemann
U_AMP_X = 28
U_AMP_Y = 28

# U4 - the 56 s Egypt beat flick.  3-step snap on Question / Answer (the brief's
# "+-18 -> +-6 -> 0"), 2-step snap on Euler-Pyth / Fermat-Riemann ("quick +-18 -> 0").
FLICK3_FRAMES = (184, 188, 224, 228)
FLICK2_FRAMES = (509, 513, 549, 553)
FLICK_IMPULSE = 18
FLICK_MID = 6

# U4 - the bottom-corner props pop AFTER the hand-flick has landed, never during it
# (Chorus 1 lf; Chorus 2 = every window shifted -2).  Ids are the Chorus 1 ids; Chorus 2
# renames the two cameos to PROP_PYTH / PROP_RIEM and shifts the windows.
CAMEO_TIMING = {
    'PROP_Q': (194, 203),           # Question: bottom-left Q badge, 6f after the snap
    'PROP_A': (236, 244),           # Answer:   bottom-right A badge, 8f after the snap
    'PROP_EULER': (519, 528),       # Euler / Pythagoras cameo
    'PROP_FERMAT': (561, 569),      # Fermat / Riemann cameo
}


# ---------------------------------------------------------------------------
def _kfs(lf0, lf1, pts):
    """[[lf, dx, dy], ...] from [(dt, dx, dy), ...]; always opens at lf0, closes at lf1."""
    out = []
    for dt, dx, dy in pts:
        f = lf0 + dt
        if f > lf1:
            continue
        if out and out[-1][0] == f:
            out[-1] = [f, dx, dy]
        else:
            out.append([f, dx, dy])
    if not out or out[0][0] != lf0:
        out.insert(0, [lf0, 0, 0])
    if out[-1][0] < lf1:
        out.append([lf1, out[-1][1], out[-1][2]])
    return out


def _u_curve(lf, start, end, direction):
    """U3 smooth U-arc: dx sweeps -28 -> +28 (or mirrored), dy 0 -> +28 -> 0."""
    u = (float(lf) - float(start)) / float(end - start)
    dx = (U_AMP_X * 2.0 * u - U_AMP_X) if direction > 0 else (U_AMP_X - U_AMP_X * 2.0 * u)
    dy = U_AMP_Y * (1.0 - (2.0 * u - 1.0) ** 2)
    return round(dx, 2), round(dy, 2)


def _u_keys(lf0, lf1, start, end, direction):
    return [[lf] + list(_u_curve(lf, start, end, direction))
            for lf in range(lf0, lf1 + 1)]


def _u_phrase_for(lf0, lf1):
    for start, end, direction in U_PHRASES:
        if lf0 >= start and lf1 <= end:
            return start, end, direction
    return None


def motion(lf0, lf1, kind, pose):
    """(family, pos_kfs[CL], pos_kfs_ds[DS]) for one locked segment.

    dx / dy are 1080p pixels RELATIVE to the segment's own framing mark, so the AE writer
    only ever has to add them to [fr.x, fr.y].
    """
    zero = [[lf0, 0, 0], [lf1, 0, 0]] if lf1 > lf0 else [[lf0, 0, 0]]

    # ---- U1 mutual pointing (DUO_POINT split into CL / DS halves)
    if kind == 'DUO':
        keys_cl = [[lf0 + dt, DUO_CURVE[dt][0], DUO_CURVE[dt][1]]
                   for dt in range(lf1 - lf0 + 1)]
        keys_ds = [[f, -dx, dy] for f, dx, dy in keys_cl]
        return 'inward_point', keys_cl, keys_ds

    # ---- U3 chest-wave U-arc (checked before the dips: no frame sets overlap)
    ph = _u_phrase_for(lf0, lf1)
    if ph:
        keys = _u_keys(lf0, lf1, ph[0], ph[1], ph[2])
        return 'u_wave', keys, [k[:] for k in keys]

    # ---- U4 56 s Egypt hand-flick (the 4 Egypt holds are split 4f flick + snapped hold)
    if pose in ('Q05_EGYPT', 'Q05B_EGYPT_R'):
        sgn = FLICK_IMPULSE if pose == 'Q05_EGYPT' else -FLICK_IMPULSE
        if lf0 in FLICK3_FRAMES:
            pts = [(0, sgn, 0), (1, sgn * FLICK_MID // FLICK_IMPULSE, 0), (2, 0, 0)]
        elif lf0 in FLICK2_FRAMES:
            pts = [(0, sgn, 0), (1, 0, 0)]
        else:
            return 'none', zero, [k[:] for k in zero]
        keys = _kfs(lf0, lf1, pts)
        return 'flick', keys, [k[:] for k in keys]

    # ---- U2.6 BPM shy cup (CL pulls right, DS pulls left = inward toward the centre)
    if pose == 'Q10_CHEST_CUP' and lf0 in SHY_CUP_FRAMES:
        n = lf1 - lf0
        cl = _kfs(lf0, lf1, [(0, 0, 0), (1, SHY_CUP_DX // 2, SHY_CUP_DY),
                             (2, SHY_CUP_DX, SHY_CUP_DY),
                             (n - 2, SHY_CUP_DX, SHY_CUP_DY),
                             (n - 1, SHY_CUP_DX, SHY_CUP_EXIT_DY),
                             (n, SHY_CUP_DX, SHY_CUP_EXIT_DY)])
        ds = [[f, -dx, dy] for f, dx, dy in cl]
        return 'shy_cup', cl, ds

    # ---- U2 crisp settle dips
    if pose == 'Q08_PALM_FLIP':
        if lf0 in FLIP_INTO_WINK:
            keys = _kfs(lf0, lf1, [(0, 0, 45), (1, 0, 39)])
        elif lf0 in FLIP_PAIR:
            keys = _kfs(lf0, lf1, [(0, 0, 18), (1, 0, 42)])
        else:
            return 'none', zero, [k[:] for k in zero]
        return 'settle_dip', keys, [k[:] for k in keys]

    if pose == 'Q01_WINK':
        n = lf1 - lf0
        # 3f landing (+24 -> +4 -> 0), dead-flat hold, then the 2f exit dip into Q03
        pts = [(0, 0, 24), (1, 0, 4), (2, 0, 0)]
        if n - 2 > 2:
            pts.append((n - 2, 0, 0))
        pts += [(n - 1, 0, 36), (n, 0, 48)]
        keys = _kfs(lf0, lf1, pts)
        return 'settle_dip', keys, [k[:] for k in keys]

    if pose == 'Q06_SWAY' and lf0 in SWAY_FRAMES:
        keys = _kfs(lf0, lf1, [(0, 0, 30), (1, 0, 54), (2, 0, 32)])
        return 'settle_dip', keys, [k[:] for k in keys]

    if pose in ('Q06B_CROSS_L', 'Q06A_CROSS_R') and lf0 in CROSS_LANDING:
        keys = _kfs(lf0, lf1, [(0, 0, 12), (1, 0, 0)])
        return 'settle_dip', keys, [k[:] for k in keys]

    if pose == 'Q02_OPEN_V' and lf0 in BPM_DIP_FRAMES:
        keys = _kfs(lf0, lf1, [(0, 0, 33), (1, 0, 60), (2, 0, 33)])
        return 'settle_dip', keys, [k[:] for k in keys]

    return 'none', zero, [k[:] for k in zero]


def _seg(lf0, lf1, kind, name, punch, note=''):
    if kind == 'DUO':
        cl, ds = DUO_SPLIT[name]
        s = {'lf0': lf0, 'lf1': lf1, 'kind': 'DUO', 'asset': name, 'cl': cl, 'ds': ds}
        fam, k_cl, k_ds = motion(lf0, lf1, 'DUO', name)
    elif kind == 'PAIR':
        s = {'lf0': lf0, 'lf1': lf1, 'kind': 'PAIR',
             'cl': 'CL_' + name, 'ds': 'DS_' + name}
        fam, k_cl, k_ds = motion(lf0, lf1, 'PAIR', name)
    else:
        raise SystemExit('unknown kind %r in the locked table' % (kind,))
    s['family'] = fam
    s['pos_kfs'] = k_cl
    s['pos_kfs_ds'] = k_ds
    s['flip'] = False
    s['inbetween'] = True
    s['punch'] = bool(punch)
    if note:
        s['note'] = note
    return s


def table(slice_no=1):
    """The locked table for Chorus 1 (1) or Chorus 2 (2, shifted -2 frames)."""
    rows = TABLE1
    if slice_no == 1:
        return [(a, b, k, n, p, note) for (a, b, _d, k, n, p, note) in rows]
    if slice_no != 2:
        raise SystemExit('slice_no must be 1 (Chorus 1) or Chorus 2')
    out = []
    for i, (a, b, _d, k, n, p, note) in enumerate(rows):
        if i == 0:
            # clipped at lf=0: 0..8 (9f) -> the inward slide starts at dt=2
            out.append((0, max(0, b + C2_SHIFT), k, n, p, note))
        elif i == len(rows) - 1:
            # extended to cover lf=644 cleanly into Step 3B lf=0: 625..644 (20f)
            out.append((a + C2_SHIFT, TOTAL - 1, k, n, p, note))
        else:
            out.append((a + C2_SHIFT, b + C2_SHIFT, k, n, p, note))
    return out


def _sample(kfs, lf):
    """Linear read of a pos_kfs curve (flat outside its own range)."""
    if lf <= kfs[0][0]:
        return [kfs[0][1], kfs[0][2]]
    if lf >= kfs[-1][0]:
        return [kfs[-1][1], kfs[-1][2]]
    for a, b in zip(kfs, kfs[1:]):
        if a[0] <= lf <= b[0]:
            if b[0] == a[0]:
                return [a[1], a[2]]
            t = (float(lf) - a[0]) / float(b[0] - a[0])
            return [round(a[1] + (b[1] - a[1]) * t, 2),
                    round(a[2] + (b[2] - a[2]) * t, 2)]
    return [kfs[-1][1], kfs[-1][2]]


def pos_at(choreo, lf, side='CL'):
    """The (dx, dy) the rig actually puts on that layer at frame lf."""
    for s in choreo:
        if s['lf0'] <= lf <= s['lf1']:
            kfs = s['pos_kfs'] if side == 'CL' else s['pos_kfs_ds']
            return _sample(kfs, lf)
    raise SystemExit('lf %d is outside the choreography' % lf)


def _clip_keys(kfs, lf0, lf1):
    """Clamp a shifted curve to the new window (always keeps lf0 / lf1 keys)."""
    v0 = _sample(kfs, lf0)
    v1 = _sample(kfs, lf1)
    inner = [[f, dx, dy] for f, dx, dy in kfs if lf0 < f < lf1]
    return [[lf0, v0[0], v0[1]]] + inner + [[lf1, v1[0], v1[1]]]


def _shift_c2(ch1):
    """Chorus 2 = Chorus 1 shifted -2 frames, pos_kfs included (seg 0 clips at dt=2)."""
    out = []
    last = len(ch1) - 1
    for i, s in enumerate(ch1):
        t = {}
        for k, v in s.items():
            t[k] = list(v) if k in ('pos_kfs', 'pos_kfs_ds') else v
        if i == 0:
            t['lf0'], t['lf1'] = 0, max(0, s['lf1'] + C2_SHIFT)
        elif i == last:
            t['lf0'], t['lf1'] = s['lf0'] + C2_SHIFT, TOTAL - 1
        else:
            t['lf0'], t['lf1'] = s['lf0'] + C2_SHIFT, s['lf1'] + C2_SHIFT
        for k in ('pos_kfs', 'pos_kfs_ds'):
            shifted = [[f + C2_SHIFT, dx, dy] for f, dx, dy in s[k]]
            t[k] = _clip_keys(shifted, t['lf0'], t['lf1'])
        out.append(t)
    return out


def build_choreography(slice_no=1):
    """The full 645-frame frame-locked choreography for Chorus 1 or Chorus 2."""
    ch1 = [_seg(a, b, k, n, p, note) for (a, b, k, n, p, note) in table(1)]
    if slice_no == 1:
        return ch1
    if slice_no != 2:
        raise SystemExit('slice_no must be 1 (Chorus 1) or Chorus 2')
    return _shift_c2(ch1)


def seen_all(choreo):
    out = set()
    for s in choreo:
        if s['kind'] == 'DUO':
            out.add(s.get('asset'))
        else:
            out.add(s['cl'])
            out.add(s['ds'])
    return out


# ---------------------------------------------------------------------------
# the brief's own numbers, checked frame by frame (Chorus 1 lf; Chorus 2 = lf + 2)
EXPECT_CL = [
    # U1 inward slide + snap home to Q07
    (0, -138, -42), (1, -138, -42), (2, -90, -42), (3, -21, -36), (4, 0, -36),
    (5, 6, -30), (7, 6, -18), (9, 0, -3), (10, 0, 0), (11, 0, 0), (20, 0, 0),
    (82, -138, -42), (92, 0, 0), (93, 0, 0),
    (325, -138, -42), (335, 0, 0), (336, 0, 0),
    (405, -138, -42), (415, 0, 0), (416, 0, 0),
    # U2.1 Q07 -> Q08 -> Q01 landing
    (21, 0, 45), (22, 0, 39), (23, 0, 24), (24, 0, 4), (25, 0, 0), (26, 0, 0),
    (102, 0, 45), (103, 0, 39), (104, 0, 24), (106, 0, 0),
    (346, 0, 45), (347, 0, 39), (348, 0, 24), (350, 0, 0),
    (425, 0, 45), (426, 0, 39), (427, 0, 24), (429, 0, 0),
    # U2.2 Q01 exit dip into Q03
    (32, 0, 36), (33, 0, 48), (34, 0, 0), (42, 0, 0),
    (112, 0, 36), (113, 0, 48), (114, 0, 0),
    (355, 0, 36), (356, 0, 48), (357, 0, 0),
    (437, 0, 36), (438, 0, 48), (439, 0, 0),
    # U2.3 the 16 two-frame flips + rock-solid landings
    (43, 0, 18), (44, 0, 42), (45, 0, 0), (52, 0, 0),
    (73, 0, 18), (74, 0, 42), (75, 0, 0),
    (152, 0, 18), (153, 0, 42), (154, 0, 0),
    (366, 0, 18), (367, 0, 42), (368, 0, 0),
    (475, 0, 18), (476, 0, 42), (477, 0, 0),
    # U2.4 uncertainty sway + landing cross
    (243, 0, 30), (244, 0, 54), (245, 0, 32), (246, 0, 12), (247, 0, 0), (261, 0, 0),
    (262, 0, 30), (263, 0, 54), (264, 0, 32), (265, 0, 12), (266, 0, 0), (283, 0, 0),
    (568, 0, 30), (569, 0, 54), (570, 0, 32), (571, 0, 12), (572, 0, 0),
    (586, 0, 30), (587, 0, 54), (588, 0, 32), (589, 0, 12), (590, 0, 0),
    # U2.5 BPM cheer beat dips
    (305, 0, 33), (306, 0, 60), (307, 0, 33), (308, 0, 0), (313, 0, 0),
    (314, 0, 33), (315, 0, 60), (316, 0, 33), (317, 0, 0), (324, 0, 0),
    # U2.6 BPM shy cup inward pull + exit dip
    (284, 0, 0), (285, 24, 22), (286, 48, 22), (293, 48, 22),
    (294, 48, 48), (295, 48, 48), (296, 0, 0), (304, 0, 0),
    # U3 chest-wave U-arc endpoints
    (162, -28, 0), (183, 28, 0),
    (202, 28, 0), (223, -28, 0),
    (487, -28, 0), (508, 28, 0),
    (527, 28, 0), (548, -28, 0),
    # U4 56 s fast hand-flick (impulse then snapped hold)
    (184, 18, 0), (185, 6, 0), (186, 0, 0), (201, 0, 0),
    (188, -18, 0), (189, -6, 0), (190, 0, 0),
    (224, -18, 0), (225, -6, 0), (226, 0, 0), (242, 0, 0),
    (228, 18, 0), (229, 6, 0), (230, 0, 0),
    (509, 18, 0), (510, 0, 0), (526, 0, 0),
    (513, -18, 0), (514, 0, 0),
    (549, -18, 0), (550, 0, 0),
    (553, 18, 0), (554, 0, 0), (567, 0, 0),
    # the seam tail must stay dead flat (handoff)
    (627, 0, 0), (640, 0, 0), (644, 0, 0),
]

# frames whose DS half must be the exact X mirror of CL (duo / shy cup)
MIRROR_FAMILIES = ('inward_point', 'shy_cup')


def _family_of(choreo, lf):
    for s in choreo:
        if s['lf0'] <= lf <= s['lf1']:
            return s['family']
    return None


def validate(choreo, total=TOTAL, slice_no=1):
    """Hard gate.  Returns a dict of stats; raises SystemExit on any violation."""
    err = []
    if not choreo:
        raise SystemExit('empty choreography')
    want = table(slice_no)

    # 0) the table itself must be a clean, self-consistent 0..644 tiling
    if len(want) != 104:
        err.append('locked table holds %d segments (must be 104)' % len(want))
    for i, (a, b, _k, _n, _p, _note) in enumerate(want):
        if b < a:
            err.append('table seg %d has lf1 < lf0' % i)
        if i and a != want[i - 1][1] + 1:
            err.append('table break at seg %d: %d != %d+1' % (i, a, want[i - 1][1]))
    if want[0][0] != 0 or want[-1][1] != total - 1:
        err.append('table does not tile 0..%d' % (total - 1))

    # 1) the build must be the table, segment for segment (no generator drift)
    if len(choreo) != len(want):
        err.append('%d segments built (locked table = %d)' % (len(choreo), len(want)))
    brief_dur = [row[2] for row in TABLE1]
    for i in range(min(len(choreo), len(want))):
        s = choreo[i]
        a, b, k, n, p, _note = want[i]
        # the brief's own duration column must hold (seg 0 clipped / seg 103 extended
        # for the -2 shifted Chorus 2)
        if slice_no == 1:
            exp_d = brief_dur[i]
        elif i == 0:
            exp_d = 9
        elif i == len(want) - 1:
            exp_d = 20
        else:
            exp_d = brief_dur[i]
        if s['lf1'] - s['lf0'] + 1 != exp_d:
            err.append('seg %d lf%d..%d is %d frames, brief says %d'
                       % (i, s['lf0'], s['lf1'], s['lf1'] - s['lf0'] + 1, exp_d))
        if (s['lf0'], s['lf1']) != (a, b):
            err.append('seg %d window %d..%d != table %d..%d'
                       % (i, s['lf0'], s['lf1'], a, b))
        if s['kind'] != k:
            err.append('seg %d kind %r != %r' % (i, s['kind'], k))
        nm = s.get('asset') if s['kind'] == 'DUO' else \
            (s.get('cl', '')[3:] if s.get('cl', '').startswith('CL_') else s.get('cl'))
        if nm != n:
            err.append('seg %d pose %r != %r' % (i, nm, n))
        if bool(s.get('punch')) != p:
            err.append('seg %d punch %r != %r' % (i, s.get('punch'), p))

    # 2) exact tiling, no gaps, no overlaps
    if choreo[0]['lf0'] != 0:
        err.append('first segment starts at lf%d (must be 0)' % choreo[0]['lf0'])
    if choreo[-1]['lf1'] != total - 1:
        err.append('last segment ends at lf%d (must be %d)' % (choreo[-1]['lf1'], total - 1))
    for i, s in enumerate(choreo):
        if s['lf1'] < s['lf0']:
            err.append('segment %d has lf1 < lf0 (%d..%d)' % (i, s['lf0'], s['lf1']))
        if i:
            p = choreo[i - 1]
            if s['lf0'] != p['lf1'] + 1:
                err.append('tiling break at seg %d: %d != %d+1 (gap/overlap)'
                           % (i, s['lf0'], p['lf1']))

    # 3) zero wobble: no hop / lean / tilt key at all
    for i, s in enumerate(choreo):
        for k in ('hop', 'lean_in', 'tilt', 'hop_px'):
            if k in s and s[k] not in (0, None):
                err.append('seg %d carries %s=%r (zero-wobble law)' % (i, k, s[k]))
        if s.get('flip') not in (False, None):
            err.append('seg %d flips its sprite (zero-mirror law)' % i)
        if s['kind'] not in ('PAIR', 'DUO'):
            err.append('seg %d has unknown kind %r' % (i, s['kind']))
        if s['kind'] == 'DUO' and not (s.get('asset') and s.get('cl') and s.get('ds')):
            err.append('seg %d DUO without asset/cl/ds' % i)
        if s['kind'] == 'PAIR' and not (s.get('cl') and s.get('ds')):
            err.append('seg %d PAIR without cl+ds' % i)

    # 4) dance-key coverage: every approved key on screen, NEW12 12/12
    seen = set()
    for s in choreo:
        if s['kind'] == 'DUO':
            for nm in (s['cl'], s['ds']):
                seen.add(nm.split('_CL')[0].split('_DS')[0])
        else:
            for k in (s['cl'], s['ds']):
                seen.add(k[3:] if k.startswith(('CL_', 'DS_')) else k)
    miss = [p for p in APPROVED if p not in seen]
    if miss:
        err.append('dance keys never used: %s' % ','.join(miss))
    both = seen_all(choreo)
    new_hit = sum(2 for p in NEW12 if ('CL_' + p) in both and ('DS_' + p) in both)
    if new_hit != 12:
        err.append('NEW12 coverage %d/12' % new_hit)

    # 5) the original MV's pauses must survive: enough real holds, and the long ones
    holds = [s for s in choreo if s['lf1'] - s['lf0'] + 1 >= HOLD_MIN]
    if len(holds) < 40:
        err.append('only %d pauses/holds >= %df (the original MV holds far more)'
                   % (len(holds), HOLD_MIN))
    longest = max(choreo, key=lambda s: s['lf1'] - s['lf0'])
    if len(holds) and (longest['lf1'] - longest['lf0'] + 1) < 18:
        err.append('longest hold is %d frames - the MV pauses are gone'
                   % (longest['lf1'] - longest['lf0'] + 1))

    # 6) PUNCHES preserved: every v2.8 punch survives within +-5 frames, none reaches 644
    pun = [s['lf0'] for s in choreo if s.get('punch')]
    if slice_no == 1:
        for p in PUNCH_V28:
            if not any(abs(q - p) <= PUNCH_TOL for q in pun):
                err.append('v2.8 punch lf%d has no replacement within +-%d frames'
                           % (p, PUNCH_TOL))
    else:
        for p in PUNCH_V28:
            q0 = max(0, p + C2_SHIFT)
            if not any(abs(q - q0) <= PUNCH_TOL for q in pun):
                err.append('Chorus 2 punch lf%d (v2.8 %d shifted) lost' % (q0, p))
    if not pun or min(pun) != 0:
        err.append('the hook-1 punch at lf=0 is gone')
    if max(pun) > PUNCH_TAIL_GUARD:
        err.append('punch keyframe lf%d reaches the lf=644 handoff plate (max %d)'
                   % (max(pun), PUNCH_TAIL_GUARD))

    # 7) the seam tail must be the flat, planted Q11 hold ending exactly at lf=644
    last = choreo[-1]
    if last['kind'] != 'PAIR' or last['cl'] != 'CL_Q11_TURN_SHY' or last['lf1'] != total - 1:
        err.append('tail is not the flat CL/DS_Q11_TURN_SHY hold into the seam')
    for f, dx, dy in last['pos_kfs'] + last['pos_kfs_ds']:
        if dx or dy:
            err.append('tail pos_kfs lf%d = (%s, %s) - the handoff must be dead flat'
                       % (f, dx, dy))

    # 8) v2.10 POS_KFS GATE: only the 4 approved motion families may translate
    fam_seg = {f: 0 for f in FAMILIES}
    fam_frames = {f: 0 for f in FAMILIES}
    max_dx = max_dy = 0
    for i, s in enumerate(choreo):
        fam = s.get('family')
        if fam not in FAMILIES:
            err.append('seg %d has unknown family %r' % (i, fam))
            continue
        fam_seg[fam] += 1
        for key, side in (('pos_kfs', 'CL'), ('pos_kfs_ds', 'DS')):
            kfs = s.get(key)
            if not kfs:
                err.append('seg %d has no %s' % (i, key))
                continue
            if kfs[0][0] != s['lf0'] or kfs[-1][0] != s['lf1']:
                err.append('seg %d %s does not open at lf0 / close at lf1' % (i, key))
            for a, b in zip(kfs, kfs[1:]):
                if b[0] <= a[0]:
                    err.append('seg %d %s is not strictly increasing at lf%d'
                               % (i, key, b[0]))
            for f, dx, dy in kfs:
                if not (s['lf0'] <= f <= s['lf1']):
                    err.append('seg %d %s key lf%d outside the segment' % (i, key, f))
                max_dx = max(max_dx, abs(dx))
                max_dy = max(max_dy, abs(dy))
                if fam == 'none' and (dx or dy):
                    err.append('seg %d HOLD frame lf%d moves (dx=%s dy=%s)'
                               % (i, f, dx, dy))
        if fam == 'none':
            fam_frames[fam] += s['lf1'] - s['lf0'] + 1
        if fam == 'inward_point' and s['kind'] != 'DUO':
            err.append('seg %d inward_point is not a DUO segment' % i)
        if fam == 'inward_point' and not (s['cl'].endswith('_CL') and s['ds'].endswith('_DS')):
            err.append('seg %d inward_point does not use the split CL/DS plates' % i)
        for f, dx, dy in s['pos_kfs_ds']:
            if fam in MIRROR_FAMILIES:
                cl = _sample(s['pos_kfs'], f)
                if cl[0] != -dx or cl[1] != dy:
                    err.append('seg %d lf%d DS is not the exact X mirror of CL' % (i, f))
        if fam == 'settle_dip' and any(k[1] for k in s['pos_kfs']):
            err.append('seg %d settle_dip moves in X (dx=%r)' % (i, s['pos_kfs']))
        if fam == 'settle_dip' and any(k[2] < 0 for k in s['pos_kfs']):
            err.append('seg %d settle_dip goes UP (dy<0)' % i)
        if fam == 'u_wave':
            for f, dx, dy in s['pos_kfs']:
                if abs(dx) > U_AMP_X + 0.01 or dy < -0.01 or dy > U_AMP_Y + 0.01:
                    err.append('seg %d u_wave out of bounds at lf%d (%s, %s)' % (i, f, dx, dy))
        if fam == 'flick':
            first, final = s['pos_kfs'][0], s['pos_kfs'][-1]
            if abs(first[1]) != FLICK_IMPULSE or first[2] != 0:
                err.append('seg %d flick impulse %r is not +-%d px'
                           % (i, first, FLICK_IMPULSE))
            if final[1] != 0 or final[2] != 0:
                err.append('seg %d flick does not land on 0 (last key %r)' % (i, final))

    if fam_seg['inward_point'] != 4:
        err.append('inward_point covers %d segments (must be 4)' % fam_seg['inward_point'])
    if fam_seg['u_wave'] != 28:
        err.append('u_wave covers %d segments (must be 28 = 7 x 4 phrases)' % fam_seg['u_wave'])
    if fam_seg['flick'] != 8:
        err.append('flick covers %d segments (must be 8 = 4 Egypt beats x 2)' % fam_seg['flick'])
    if fam_seg['shy_cup'] != 1:
        err.append('shy_cup covers %d segments (must be 1)' % fam_seg['shy_cup'])
    if fam_seg['settle_dip'] != 34:
        err.append('settle_dip covers %d segments (must be 34)' % fam_seg['settle_dip'])
    if sum(fam_seg.values()) != len(choreo):
        err.append('family census %d != %d segments' % (sum(fam_seg.values()), len(choreo)))
    if max_dx > DUO_SLIDE_MAX:
        err.append('max |dx| = %d px exceeds the measured inward slide (%d)'
                   % (max_dx, DUO_SLIDE_MAX))

    # 9) the brief's own numbers, frame by frame (Chorus 2 shows the same curve 2 frames
    #    EARLIER: C1 frame lf is displayed at C2 frame lf - 2)
    checks = 0
    off = C2_SHIFT if slice_no == 2 else 0
    for lf, dx, dy in EXPECT_CL:
        base = lf + off
        if base < 0 or base > total - 1:
            continue
        got = pos_at(choreo, base, 'CL')
        if abs(got[0] - dx) > 0.01 or abs(got[1] - dy) > 0.01:
            err.append('%s lf%d pos (%s, %s) != measured (%s, %s)'
                       % ('C2' if slice_no == 2 else 'C1', base, got[0], got[1], dx, dy))
        checks += 1
        fam = _family_of(choreo, base)
        if fam in MIRROR_FAMILIES:
            ds = pos_at(choreo, base, 'DS')
            if abs(ds[0] + got[0]) > 0.01 or abs(ds[1] - got[1]) > 0.01:
                err.append('%s lf%d DS (%s, %s) is not the mirror of CL (%s, %s)'
                           % ('C2' if slice_no == 2 else 'C1', base, ds[0], ds[1],
                              got[0], got[1]))

    # 10) the U-arc really is a U (bottom of the arc sits on the phrase midpoint)
    for start, end, direction in U_PHRASES:
        mid = start + (end - start) // 2
        for f in (start, mid, end):
            lf = f + off
            if lf < 0 or lf > total - 1:
                continue
            got = pos_at(choreo, lf, 'CL')
            u = (float(f) - start) / float(end - start)
            exp_dx = (U_AMP_X * 2.0 * u - U_AMP_X) if direction > 0 else \
                (U_AMP_X - U_AMP_X * 2.0 * u)
            exp_dy = U_AMP_Y * (1.0 - (2.0 * u - 1.0) ** 2)
            if abs(got[0] - round(exp_dx, 2)) > 0.01 or abs(got[1] - round(exp_dy, 2)) > 0.01:
                err.append('U-arc at lf%d is (%s, %s) != (%s, %s)'
                           % (lf, got[0], got[1], round(exp_dx, 2), round(exp_dy, 2)))
        mid_lf = mid + off
        mid_dy = pos_at(choreo, mid_lf, 'CL')[1]
        if not (26.5 <= mid_dy <= U_AMP_Y + 0.01):
            err.append('U-arc bottom at lf%d is dy=%s (must reach ~%d)'
                       % (mid_lf, mid_dy, U_AMP_Y))

    if err:
        for e in err:
            print('CHOREO GATE FAIL: ' + e)
        raise SystemExit('choreography gate failed (%d)' % len(err))
    return dict(slice_no=slice_no,
                segments=len(choreo),
                pair=sum(1 for s in choreo if s['kind'] == 'PAIR'),
                duo=sum(1 for s in choreo if s['kind'] == 'DUO'),
                poses=sorted(seen), new12=new_hit,
                holds=len(holds), hold_frames=sum(s['lf1'] - s['lf0'] + 1 for s in holds),
                longest_hold=longest['lf1'] - longest['lf0'] + 1,
                punches=pun,
                tail=last['cl'],
                fam_seg=fam_seg, fam_frames=fam_frames,
                max_dx=max_dx, max_dy=max_dy, expect_checks=checks,
                motion_segments=sum(v for k, v in fam_seg.items() if k != 'none'))


def report_text(choreo, total=TOTAL, slice_no=1):
    st = validate(choreo, total, slice_no)
    tag = 'CHORUS %d' % slice_no
    ch2 = ' (C2 = C1 shifted %d)' % C2_SHIFT if slice_no == 2 else ''
    lines = []
    lines.append('%s CHOREO: %d segments tile lf0..%d with 0 gaps / 0 overlaps '
                 '(%d pair + %d duo)' % (tag, st['segments'], total - 1, st['pair'], st['duo']))
    lines.append('%s CHOREO: exact original-MV frame lock - %d pauses/holds >= %df '
                 '(%d of %d frames), longest hold %df'
                 % (tag, st['holds'], HOLD_MIN, st['hold_frames'], total,
                    st['longest_hold']))
    lines.append('%s CHOREO: %d approved dance keys on screen, NEW12 %d/12, '
                 '0 flipped (zero mirror)'
                 % (tag, len(st['poses']), st['new12']))
    lines.append('%s CHOREO: punches preserved at %s (<= %d, handoff plate untouched)'
                 % (tag, st['punches'], PUNCH_TAIL_GUARD))
    lines.append('%s CHOREO: ZERO-WOBBLE GATE OK: 0 segments carry hop / lean_in / tilt, '
                 '0 mirror pairs (flip=false everywhere), tail %s at %d'
                 % (tag, st['tail'], total - 1))
    fs = st['fam_seg']
    lines.append('%s CHOREO: POS_KFS GATE OK: %d/%d segments carry original-MV translation'
                 ' - inward_point %d / settle_dip %d / u_wave %d / flick %d / shy_cup %d, '
                 '%d hold segments exactly (dx=0, dy=0)'
                 % (tag, st['motion_segments'], st['segments'], fs['inward_point'],
                    fs['settle_dip'], fs['u_wave'], fs['flick'], fs['shy_cup'], fs['none']))
    lines.append('%s CHOREO: max |dx| = %s px, max dy = %s px, %d brief numbers '
                 're-checked frame by frame%s'
                 % (tag, st['max_dx'], st['max_dy'], st['expect_checks'], ch2))
    return lines


if __name__ == '__main__':
    for sl in (1, 2):
        ch = build_choreography(sl)
        for ln in report_text(ch, TOTAL, sl):
            print(ln)
        print('')
        print('%-4s %-9s %-5s %-22s %-13s %s'
              % ('idx', 'lf', 'dur', 'pose', 'family', 'action'))
        for i, s in enumerate(ch):
            nm = s.get('asset') if s['kind'] == 'DUO' else s['cl'][3:]
            print('%-4d %-9s %-5d %-22s %-13s %s%s'
                  % (i, '%d..%d' % (s['lf0'], s['lf1']), s['lf1'] - s['lf0'] + 1, nm,
                     s['family'], s.get('note', ''), '  PUNCH' if s.get('punch') else ''))
        print('')
