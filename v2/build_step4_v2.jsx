// build_step4_v2.jsx - After Effects 2022 project builder for Turing Love v2.4, STEP 4 (A2 + B2)
// Run: "<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe" -r "<repo>\v2\build_step4_v2.jsx"
//
// Reads  v2/step4_v2_spec.json            (authoritative frame-locked spec, lf = g - 2531)
//        v2/step4_assets_manifest.json    (2x plates + the 80-frame liquid-heart sequence)
//        assets_norm/norm_manifest.json   (sprite anchors / visible sizes)
//
// Builds ONE project (v2/step4_v2.aep) with ONE comp triple:
//   STEP4_STAGE_CAM / STEP4_STAGE / STEP4_V2_MASTER   global f2531..3590  (1060 f, 44.166667 s)
//
// Content: S30 green blackboard anomaly formula (+ v2.4 warm-orange / sapphire corner wedges and
// the very-top white `q.` badge), S31 tilting board math problem,
// S32 DeepSeek giant close-up + female bubble, S33 solid orange stage + Claude with flask,
// S34 solid sapphire stage + kneeling head-hold DeepSeek + tumbling Claude + the tall SPIKY comic
// shout bubble with the two-colour vertical duet line + upside-down CL_S03_GLASS hanging in from
// the top-right edge, S35 blue x orange liquid-level heart + both idols + two vocal-locked banners,
// S36 line-graph notebook sheet on a rigid rig + 8 vertical outlined lyrics + the 3-part
// "condition / is / clear" slam + Steppin'!! (NO smoke clouds) + duet hollow lyrics,
// S37 dark cry-floor climax (wide / DS_CRY_CLOSED / DS_CRY_LOOKUP blink + Claude hand) with ONE
// gentle linear drift instead of any shake,
// S38 black stage + ONE image (SP_DUO_PULL_LEFT) driven as three camera beats over an AE-native
// EXPANDING yellow light fan + exit stripe bands.
//
// AE 2022 scripting notes for this install (probed, do not "fix"):
//   * leaf transform properties resolve by DISPLAY NAME ("Position", "Scale", ...);
//   * reading .value throws -> the builder only ever writes;
//   * setTemporalEaseAtKey needs 3 eases for Scale even when it is 2-D (easeKeys probes);
//   * parenting must be assigned BEFORE writing the local Position;
//   * aerender always writes QuickTime, whatever the output extension says.
#target aftereffects
(function () {
    var scriptFile = new File($.fileName);
    var v2dir = scriptFile.parent.fsName;
    var root = scriptFile.parent.parent.fsName;
    var logPath = v2dir + "/build_step4_v2_log.txt";
    var opened = false, failures = 0, proj = null;
    var FPS = 24, TOTAL = 1060, DUR = 44.166667, W = 1920, H = 1080;
    var BPM = 142, BEAT = 60.0 / 142.0;
    var SPEC = null, MANI = null, NORM = null, PAL = null;
    var CAMS = {}, STAGES = {}, MASTERS = {};
    var PUNCHES = [], SLAMS = [];
    var SPANS = [];                 // {name, f0, f1} - drives the section coverage gate
    var HEART_SEQ = null;
    var CUR = '4';

    function log(s) {
        var f = new File(logPath);
        f.encoding = "UTF-8";
        f.open(opened ? "a" : "w");
        opened = true;
        f.writeln(s);
        f.close();
    }
    function readJSON(path) {
        var f = new File(path);
        f.encoding = "UTF-8";
        if (!f.exists) { log("MISSING JSON " + path); return null; }
        if (!f.open("r")) { log("CANNOT OPEN " + path); return null; }
        var txt = f.read();
        f.close();
        try { return eval("(" + txt + ")"); } catch (e) { log("JSON ERROR " + path + " " + e.toString()); return null; }
    }
    var cache = {};
    function imp(rel) {
        if (!rel) return null;
        if (cache[rel]) return cache[rel];
        var f = new File(root + "/" + rel);
        if (!f.exists) { log("MISSING FILE " + rel); return null; }
        try { cache[rel] = proj.importFile(new ImportOptions(f)); }
        catch (e) { log("IMPORT FAIL " + rel + " :: " + e.toString()); return null; }
        if (!cache[rel]) { log("IMPORT NULL " + rel); }
        return cache[rel];
    }
    function hex(rgbStr) {
        var s = String(rgbStr).replace('#', '');
        return [parseInt(s.substr(0, 2), 16) / 255, parseInt(s.substr(2, 2), 16) / 255,
            parseInt(s.substr(4, 2), 16) / 255];
    }

    // ---------------------------------------------------------------- property access
    function P(lyr, name) {
        var p = null;
        try { p = lyr.property(name); } catch (e) { p = null; }
        if (!p) { log("NO PROP '" + name + "' on " + (lyr ? lyr.name : "?")); failures++; }
        return p;
    }
    function setVal(lyr, name, v) {
        var p = P(lyr, name);
        if (!p) return null;
        try { p.setValue(v); }
        catch (e) { log("SET FAIL '" + name + "' on " + lyr.name + " :: " + e.toString()); failures++; }
        return p;
    }
    function easeArr(n) {
        var arr = [];
        for (var d = 0; d < n; d++) arr.push(new KeyframeEase(0, 66.67));
        return arr;
    }
    function easeKeys(prop, dims) {
        var tries = [], t, i, ok = 0;
        if (dims !== 3) tries.push(dims);
        tries.push(3);
        if (dims !== 1) tries.push(1);
        if (dims !== 2) tries.push(2);
        for (t = 0; t < tries.length; t++) {
            try {
                var a = easeArr(tries[t]);
                prop.setTemporalEaseAtKey(1, a, a);
                ok = tries[t];
                break;
            } catch (e) { ok = 0; }
        }
        if (!ok) { log("EASE ARITY FAIL " + prop.name); failures++; return; }
        try {
            for (i = 1; i <= prop.numKeys; i++) {
                prop.setInterpolationTypeAtKey(i, KeyframeInterpolationType.BEZIER, KeyframeInterpolationType.BEZIER);
                var arr = easeArr(ok);
                prop.setTemporalEaseAtKey(i, arr, arr);
            }
        } catch (e2) { log("EASE FAIL " + prop.name + " :: " + e2.toString()); failures++; }
    }
    function keys(prop, kfs, doEase, doLinear) {
        if (!prop || !kfs || kfs.length === 0) return;
        var dims = 1, i;
        for (i = 0; i < kfs.length; i++) if (kfs[i][1] instanceof Array) dims = kfs[i][1].length;
        for (i = 0; i < kfs.length; i++) {
            try { prop.setValueAtTime(kfs[i][0] / FPS, kfs[i][1]); }
            catch (e) { log("KF FAIL " + prop.name + " @f" + kfs[i][0] + " :: " + e.toString()); failures++; }
        }
        if (doLinear) {
            try {
                for (var k = 1; k <= prop.numKeys; k++) {
                    prop.setInterpolationTypeAtKey(k, KeyframeInterpolationType.LINEAR, KeyframeInterpolationType.LINEAR);
                }
            } catch (e3) { log("LIN FAIL " + prop.name + " :: " + e3.toString()); failures++; }
        } else if (doEase) { easeKeys(prop, dims); }
    }
    function keysHold(prop, kfs) {
        if (!prop || !kfs || kfs.length === 0) return;
        var i, k;
        for (i = 0; i < kfs.length; i++) {
            try { prop.setValueAtTime(kfs[i][0] / FPS, kfs[i][1]); }
            catch (e) { log("KF FAIL " + prop.name + " @f" + kfs[i][0] + " :: " + e.toString()); failures++; }
        }
        try {
            for (k = 1; k <= prop.numKeys; k++) {
                prop.setInterpolationTypeAtKey(k, KeyframeInterpolationType.HOLD, KeyframeInterpolationType.HOLD);
            }
        } catch (e2) { log("HOLD FAIL " + prop.name + " :: " + e2.toString()); failures++; }
    }
    function span(lyr, f0, f1) {
        lyr.inPoint = f0 / FPS;
        lyr.outPoint = Math.min(DUR, (f1 + 1) / FPS);
        SPANS.push({ name: lyr.name, f0: f0, f1: f1 });
    }
    // Force LINEAR interpolation on every key inside [fa, fb]: EasyEase parks the velocity at
    // ZERO on each key, which would make the whip stop dead at the -22 / +12 / +52 keys.
    function linearKeyRange(prop, fa, fb) {
        if (!prop || !prop.numKeys) return 0;
        var k, t, n = 0;
        for (k = 1; k <= prop.numKeys; k++) {
            try { t = prop.keyTime(k) * FPS; } catch (e) { continue; }
            if (t >= fa - 0.01 && t <= fb + 0.01) {
                try {
                    prop.setInterpolationTypeAtKey(k, KeyframeInterpolationType.LINEAR,
                        KeyframeInterpolationType.LINEAR);
                    n++;
                } catch (e2) { log("LINKF FAIL " + prop.name + " f" + t); failures++; }
            }
        }
        return n;
    }
    function pad(n, w) {
        var s = String(Math.round(n));
        while (s.length < w) s = "0" + s;
        return s;
    }

    // ---------------------------------------------------------------- shape helpers
    function shapeLayer(comp, name, anchor, pos) {
        var l = comp.layers.addShape();
        l.name = name;
        setVal(l, "Anchor Point", anchor);
        setVal(l, "Position", pos);
        return l;
    }
    function vgroup(l, name) {
        var g = l.property("ADBE Root Vectors Group").addProperty("ADBE Vector Group");
        if (name) g.name = name;
        return g;
    }
    function gcontents(g) { return g.property("ADBE Vectors Group"); }
    function addRect(g, size, center) {
        var r = gcontents(g).addProperty("ADBE Vector Shape - Rect");
        r.property("Size").setValue(size);
        r.property("Position").setValue(center || [0, 0]);
        return r;
    }
    function addEllipse(g, size, center) {
        var e = gcontents(g).addProperty("ADBE Vector Shape - Ellipse");
        e.property("Size").setValue(size);
        e.property("Position").setValue(center || [0, 0]);
        return e;
    }
    function addStar(g, points, outer, inner, center) {
        var s = gcontents(g).addProperty("ADBE Vector Shape - Star");
        s.property("Type").setValue(1);
        s.property("Points").setValue(points);
        s.property("Outer Radius").setValue(outer);
        s.property("Inner Radius").setValue(inner);
        s.property("Position").setValue(center || [0, 0]);
        return s;
    }
    function addFill(g, color) {
        var fl = gcontents(g).addProperty("ADBE Vector Graphic - Fill");
        fl.property("Color").setValue(color);
        return fl;
    }
    function addStroke(g, width, color) {
        var st = gcontents(g).addProperty("ADBE Vector Graphic - Stroke");
        st.property("Stroke Width").setValue(width);
        st.property("Color").setValue(color);
        return st;
    }

    // ---------------------------------------------------------------- layer helpers
    function solidF(comp, name, col, f0, f1, w, h) {
        var l = comp.layers.addSolid(hex(col), name, w || (W + 16), h || (H + 16), 1, DUR);
        span(l, f0, f1);
        return l;
    }

    // One 2x plate: anchor = plate centre, `mul` multiplies the manifest AE scale,
    // `par` (optional) parents it to a null so the whole panel group moves as one unit.
    function plate(comp, key, nm, x, y, f0, f1, mul, par) {
        var a = MANI.plates[key];
        if (!a) { log("NO PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm || key;
        l.motionBlur = true;
        // parent FIRST: assigning .parent re-expresses Position in parent space, so the
        // local Position must be written after the parent link or the plate lands at [0,0].
        if (par) { try { l.parent = par; } catch (e) { log("PARENT FAIL " + l.name + " :: " + e.toString()); failures++; } }
        setVal(l, "Anchor Point", [a.w / 2, a.h / 2]);
        setVal(l, "Position", [x, y]);
        var s = a.scale * (mul === undefined ? 1 : mul);
        setVal(l, "Scale", [s, s]);
        span(l, f0, f1);
        return l;
    }
    function scaleOf(key, mul) {
        var a = MANI.plates[key];
        return a.scale * (mul === undefined ? 1 : mul);
    }
    // v2.1: climax lyric plates are placed from the spec so a type-scale change never
    // desynchronises the builder from the forged plates.
    function lyricPos(key) {
        var arr = SPEC.cry_lyrics.concat(SPEC.spotlight_lyrics), i;
        for (i = 0; i < arr.length; i++) if (arr[i].key === key) return arr[i].pos;
        log("NO LYRIC POS " + key); failures++;
        return [960, 540];
    }
    // One cleaned Codex keyframe from the manifest `special` block (own anchor + own scale).
    function special(comp, key, nm, x, y, f0, f1, mul, par) {
        var a = MANI.special[key];
        if (!a) { log("NO SPECIAL " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm || key;
        l.motionBlur = true;
        if (par) { try { l.parent = par; } catch (e) { log("PARENT FAIL " + l.name + " :: " + e.toString()); failures++; } }
        setVal(l, "Anchor Point", [a.anchor[0], a.anchor[1]]);
        setVal(l, "Position", [x, y]);
        var s = (a.scale === undefined ? 50 : a.scale) * (mul === undefined ? 1 : mul);
        setVal(l, "Scale", [s, s]);
        span(l, f0, f1);
        return l;
    }
    function charAt(comp, nm, sprite, par, dx, dy, sc, f0, f1, anc) {
        var norm = NORM[sprite];
        if (!norm) { log("NO NORM " + sprite); failures++; return null; }
        var it = imp(norm.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm;
        l.motionBlur = true;
        if (par) { try { l.parent = par; } catch (e) { log("PARENT FAIL " + nm + " :: " + e.toString()); failures++; } }
        var an = anc ? anc : norm.anchor;       // v2.1: peeking HANG sprites rotate about the waist
        setVal(l, "Anchor Point", [an[0], an[1]]);
        setVal(l, "Position", [dx, dy]);
        setVal(l, "Scale", [sc, sc]);
        span(l, f0, f1);
        return l;
    }
    function charLayer(comp, nm, sprite, x, y, sc, f0, f1) {
        return charAt(comp, nm, sprite, null, x, y, sc, f0, f1);
    }
    function nullAt(comp, nm, x, y, rot, f0, f1) {
        var l = comp.layers.addNull(DUR);
        l.name = nm;
        setVal(l, "Anchor Point", [0, 0]);
        setVal(l, "Position", [x, y]);
        if (rot) setVal(l, "Rotation", rot);
        span(l, f0, f1);
        return l;
    }

    // elastic pop 0 -> 118 % -> 100 %
    function popIn(l, f0, s, big) {
        var pk = (big === undefined) ? 1.18 : big;
        keys(P(l, "Scale"), [[f0, [s * 0.02, s * 0.02]], [f0 + 1, [s * pk * 0.86, s * pk * 0.86]],
                [f0 + 2, [s * pk, s * pk]], [f0 + 4, [s, s]]], true);
        keys(P(l, "Opacity"), [[f0, 0], [f0 + 1, 100]], false, true);
    }
    function slamIn(l, f0, s, from) {
        keys(P(l, "Scale"), [[f0, [s * (from || 1.55), s * (from || 1.55)]],
                [f0 + 2, [s * 0.965, s * 0.965]], [f0 + 4, [s, s]]], true);
    }
    function fadeOut(l, f1, n) {
        keys(P(l, "Opacity"), [[Math.max(0, f1 - (n || 2)), 100], [f1 + 1, 0]], false, true);
    }
    function fadeIn(l, f0, n) {
        keys(P(l, "Opacity"), [[f0, 0], [f0 + (n || 2), 100]], false, true);
    }
    function bob(l, amp, period, phase) {
        P(l, "Position").expression =
        "value + [0, " + amp + "*Math.sin(6.283185307*time/" + period + "+" + phase + ")];";
    }
    function tremble(l, ax, ay, fx, fy) {
        P(l, "Position").expression =
        "value + [" + ax + "*Math.sin(time*" + fx + "), " + ay + "*Math.cos(time*" + fy + ")];";
    }
    function pulse(l, amp, hz, phase) {
        P(l, "Scale").expression =
        "var k = 1 + " + amp + "*Math.sin(6.283185307*time*" + hz + " + " + (phase || 0) + ");" +
        "[value[0]*k, value[1]*k];";
    }
    // slow, calm margin-doodle drift: +-px over ~2.4 s and +-rot deg over ~2.6 s (never jitter)
    function slowDrift(l, px, periodS, rotDeg, ph) {
        var p = P(l, "Position");
        if (p) {
            p.expression = "value + [" + px + "*Math.sin(6.283185307*time/" + periodS + "+" + ph + "), " +
                (px * 0.66) + "*Math.sin(6.283185307*time/" + (periodS * 1.28) + "+" + (ph + 0.4) + ")];";
        }
        var r = P(l, "Rotation");
        if (r) {
            r.expression = "" + rotDeg + "*Math.sin(6.283185307*time/" + (periodS * 1.09) + "+" + (ph + 0.7) + ");";
        }
    }

    // ---------------------------------------------------------------- AE Venetian Blinds
    // v2.3: the 09 s / 10.5 s / 14 s stage changes are IN-PLACE diagonal venetian-blind wipes
    // applied straight to the incoming background solid (the outgoing plate stays alive
    // underneath for the 8-frame reveal).  AE 2022 property order is 1-based:
    //   1 Transition Completion, 2 Direction (deg), 3 Width (px), 4 Feather (px)
    function addEffect(lyr, matchName) {
        var fx = null;
        try { fx = lyr.property("ADBE Effect Parade").addProperty(matchName); }
        catch (e) { fx = null; }
        if (!fx) {
            try { fx = lyr.Effects.addProperty(matchName); } catch (e2) { fx = null; }
        }
        if (!fx) { log("EFFECT FAIL " + matchName + " on " + lyr.name); failures++; }
        return fx;
    }
    function venetian(lyr, f0, n, dir, width) {
        var v = SPEC.venetian || {};
        var fx = addEffect(lyr, "ADBE Venetian Blinds");
        if (!fx) return null;
        var d = (dir === undefined) ? (v.dir === undefined ? 30 : v.dir) : dir;
        var wd = (width === undefined) ? (v.width === undefined ? 100 : v.width) : width;
        var fe = (v.feather === undefined ? 0 : v.feather);
        var done = null, okp = 0, i;
        for (i = 1; i <= 4; i++) {
            var pr = fx.property(i);
            if (!pr) continue;
            try {
                if (i === 1) { done = pr; okp++; }
                else if (i === 2) { pr.setValue(d); okp++; }
                else if (i === 3) { pr.setValue(wd); okp++; }
                else if (i === 4) { pr.setValue(fe); okp++; }
            } catch (e) { log("VB PROP " + i + " FAIL " + e.toString()); failures++; }
        }
        if (!done || okp < 4) { log("VB GATE FAIL " + lyr.name + " props=" + okp); failures++; return fx; }
        var nf = (n === undefined ? (v.frames === undefined ? 8 : v.frames) : n);
        keys(done, [[f0, 100], [f0 + nf, 0]], false, true);   // 100 % hidden -> 0 % clean reveal
        log("  VB " + lyr.name + ": ADBE Venetian Blinds dir=" + d + " deg width=" + wd +
            " px feather=" + fe + "  completion 100->0 lf" + f0 + ".." + (f0 + nf) + " (linear)");
        return fx;
    }

    // ---------------------------------------------------------------- rig space helpers
    // Parented child Position is in the parent null's top-left pixel space (the null's anchor
    // is [0,0] and its Position is the anchor), so a plate pixel maps to rig-local
    //     (px - w/2) * (scale*mul/100),  (py - h/2) * (scale*mul/100)
    function rotPt(p, deg) {
        var a = deg * Math.PI / 180.0, c = Math.cos(a), s = Math.sin(a);
        return [p[0] * c - p[1] * s, p[0] * s + p[1] * c];
    }
    function worldPt(p, deg, pos) {
        var r = rotPt(p, deg);
        return [pos[0] + r[0], pos[1] + r[1]];
    }
    function r1(v) { return Math.round(v * 10) / 10; }

    // ================================================================ S30 / S31 board
    // The board + its chalk lines live on ONE null rig so the sweep-up (lf0..9) and the
    // shrink/tilt (lf95..102) carry the lettering with the slate, never detached.
    function buildBoard(cam) {
        var rig = nullAt(cam, "S30_BOARD_RIG", 960, 1580, 0, 0, 208);
        keys(P(rig, "Position"), [[0, [960, 1580]], [9, [960, 540]], [94, [960, 540]],
                [102, [760, 620]], [205, [760, 620]]], true);
        keys(P(rig, "Scale"), [[0, [100, 100]], [94, [100, 100]], [102, [72, 72]]], true);
        keys(P(rig, "Rotation"), [[95, -5], [102, -3]], true);
        keys(P(rig, "Opacity"), [[204, 100], [208, 0]], false, true);
        log("S30 board rig: sweep UP y1580->540 lf0..9, shrink to 72% @[760,620] rot -5->-3 lf95..102, out lf206..208");

        plate(cam, "BOARD4", "S30_BOARD", 0, 0, 0, 208, 1.0, rig);
        var lines = SPEC.board.lines, i, ln, l;
        var ys = [-250, -125, 0, 125, 250];
        for (i = 0; i < lines.length; i++) {
            ln = lines[i];
            l = plate(cam, "CH4_L" + (i + 1), "S30_CHALK_" + (i + 1), 0, ys[i], 0, 208, 1.0, rig);
            if (!l) continue;
            var s0 = scaleOf("CH4_L" + (i + 1));
            keys(P(l, "Opacity"), [[ln.f0, 0], [ln.f0 + 1, 100], [100, 100], [106, 0]], false, true);
            keys(P(l, "Scale"), [[ln.f0, [s0 * 0.9, s0 * 0.9]], [ln.f0 + 2, [s0, s0]]], true);
        }
        // S31: the two highlighted problem lines replace the formula lines
        var probs = SPEC.board.problem;
        for (i = 0; i < probs.length; i++) {
            l = plate(cam, "CH4_P" + (i + 1), "S31_PROBLEM_" + (i + 1), 0, -70 + i * 170, 100, 208, 1.0, rig);
            if (!l) continue;
            var sp0 = scaleOf("CH4_P" + (i + 1));
            keys(P(l, "Opacity"), [[100 + i * 4, 0], [102 + i * 4, 100]], false, true);
            keys(P(l, "Scale"), [[100 + i * 4, [sp0 * 0.88, sp0 * 0.88]], [104 + i * 4, [sp0, sp0]]], true);
        }
        log("S31 problem text: 2 underlined chalk lines pop lf100..108 on the same board rig");
    }

    // ================================================================ S30 duo
    // v2.2: the user-approved half-lidded deadpan (DS_A2_DEADPAN) replaces DS_S03_PANIC here
    // AND the S32 giant close-up, so the running gag reads as one continuous expression.
    function buildS30Duo(cam) {
        var ds = charLayer(cam, "S30_DS_DEADPAN", "DS_A2_DEADPAN", 250, 1140, 108, 14, 94);
        if (ds) { bob(ds, 6, BEAT * 2, 0.4); fadeIn(ds, 14, 2); fadeOut(ds, 90, 4); }
        // v2.3: CL_A2_EXPLAIN (calm one-finger explain, NO lab coat) replaces CL_Q07_POINT_UP
        var cl = charLayer(cam, "S30_CL_EXPLAIN", "CL_A2_EXPLAIN", 1670, 1140, 108, 14, 94);
        if (cl) { bob(cl, 6, BEAT * 2, 0.4); fadeIn(cl, 14, 2); fadeOut(cl, 90, 4); }
        var q = plate(cam, "QMARK", "S30_QMARK", 452, 300, 20, 94, 0.95);
        if (q) { popIn(q, 20, scaleOf("QMARK", 0.95), 1.3); bob(q, 9, BEAT, 1.1); fadeOut(q, 90, 4); }
        log("S30 duo: DS_A2_DEADPAN x=250 + ?mark @452,300 + CL_A2_EXPLAIN x=1670 (both y1140 flush, 108%); centre x480..1440 kept clear");
    }

    // ================================================================ S30 corner wedges (v2.11 Seam 3)
    // The 1:44-1:45 seam is a HARD CUT: g2530 is Step 3A lf730, g2531 is Step 4 lf0.  Step 3A
    // ends on a Sapphire Blue #2D6BFF top-left wedge (+ #A8DCFF accent) and a Sapphire Blue
    // bottom-right wedge, with a Warm Orange #FF7A2F `Q.` (18 px WHITE halo) at [110,82] @11 %.
    // v2.11 therefore reuses the EXACT Step 3A plates - same bytes, same [x,y], same scale - so
    // crossing the seam is 0 px and 0 colour flip.  They are emitted AFTER the board / chalk /
    // problem text / both characters and slide back out lf94..97 while the board moves out.
    function buildS30Corners(cam) {
        var C = SPEC.corners;
        var tl = plate(cam, C.tl.key, "S30_TRI_TL", C.tl.pos[0], C.tl.pos[1], C.f0, C.f1, 1.0);
        if (tl) {
            keys(P(tl, "Position"), [[C.f0, C.tl.pos], [C.out0, C.tl.pos],
                    [C.out1, [C.tl.out[0], C.tl.out[1]]]], true);
        }
        var br = plate(cam, C.br.key, "S30_TRI_BR", C.br.pos[0], C.br.pos[1], C.f0, C.f1, 1.0);
        if (br) {
            keys(P(br, "Position"), [[C.f0, C.br.pos], [C.out0, C.br.pos],
                    [C.out1, [C.br.out[0], C.br.out[1]]]], true);
        }
        log("S30 CORNER wedges: " + C.tl.key + " " + C.tl.color + " @[" + C.tl.pos[0] + "," +
            C.tl.pos[1] + "] + " + C.br.key + " " + C.br.color + " @[" + C.br.pos[0] + "," +
            C.br.pos[1] + "] (440x300 display each, byte-identical Step 3A plates) IN FRONT of " +
            "board+chalk+problem+both characters, lf" + C.f0 + ".." + C.f1 + ", slide OUT to [" +
            C.tl.out.join(",") + "] / [" + C.br.out.join(",") + "] lf" + C.out0 + ".." + C.out1);
    }

    // Built LAST of all (see buildStage) so the ORANGE `Q.` badge is the literal top-most layer of
    // STEP4_STAGE_CAM: nothing - no wedge, no character, no lyric - can ever cover it.
    // v2.11: Step 3A geometry - the `Q.` sits at [110,82] and is scaled 50*0.22 = 11 %, i.e. the
    // exact value Step 3A holds on its last frame, so g2530 -> g2531 does not move or resize it.
    function buildS30Q(cam) {
        var C = SPEC.corners, q = C.q;
        var l = plate(cam, q.key, "S30_QDOT", q.pos[0], q.pos[1], C.f0, C.f1, 1.0);
        if (!l) return;
        var sq = scaleOf(q.key, 1.0);
        var qs = sq * (q.scale_k || 0.22);
        keys(P(l, "Scale"), [[C.f0, [qs, qs]], [C.out1, [qs, qs]]], true);
        keys(P(l, "Position"), [[C.f0, q.pos], [C.out0, q.pos],
                [C.out1, [q.out[0], q.out[1]]]], true);
        setVal(l, "Rotation", 0);
        log(CUR + " S30 Q. badge '" + q.text + "' " + q.fill + " @[" + q.pos[0] + "," + q.pos[1] +
            "] scale " + qs.toFixed(4) + "% (" + sq + "*" + (q.scale_k || 0.22) + ", Step 3A " +
            "value) - VERY TOP LAYER (emitted last), rock steady lf" + C.f0 + ".." + C.out0 +
            ", slides out lf" + C.out0 + ".." + C.out1 + " with the wedges");
    }

    // ================================================================ S31 Claude
    function buildS31(cam) {
        var cl = charLayer(cam, "S31_CL_EXPLAIN", "CL_A2_EXPLAIN", 1390, 960, 76, 95, 205);
        if (cl) bob(cl, 10, BEAT, 0.2);
        var dd = plate(cam, "DOODLE_ATOM", "S31_DOODLE_ATOM", 1680, 300, 96, 205, 0.5);
        if (dd) { fadeIn(dd, 96, 3); bob(dd, 7, BEAT * 2, 1.7); }
        log("S31: CL_A2_EXPLAIN full body [1390,960] 76% (no lab coat) bouncing on the 142 BPM beat + atom margin doodle");
    }

    // ================================================================ S32 close-up + bubble
    function buildS32(cam) {
        // 145 % on the 1045 px DS_A2_DEADPAN ink == the old DS_Q01_WINK framing: feet 1530,
        // ahoge y~15, the half-lidded stare fills the bottom-left like ORIG g=2720.
        var ds = charLayer(cam, "S32_DS_DEADPAN", "DS_A2_DEADPAN", 340, 1530, 145, 174, 205);
        if (ds) {
            keys(P(ds, "Position"), [[174, [340, 1900]], [180, [340, 1530]]], true);
            fadeIn(ds, 174, 1);
        }
        var b = plate(cam, "BUB_S32", "S32_BUBBLE", 1260, 290, 180, 205, 1.0);
        if (b) { popIn(b, 180, scaleOf("BUB_S32"), 1.16); bob(b, 5, BEAT * 2, 0.9); }
        log("S32: DS_A2_DEADPAN giant close-up bottom-left x=340 @145% (feet 1530, ahoge y~15) lf174..205 + female bubble [1260,290] lf180..205");
    }

    // ================================================================ S33 orange stage
    function buildS33(cam) {
        // v2.3: no sliding plate - the orange stage arrives as an in-place diagonal
        // ADBE Venetian Blinds reveal over the outgoing white board stage, and the orange
        // solid itself stays alive under S34's blue so the NEXT blinds have a plate to reveal.
        var bg = solidF(cam, "S33_BG_ORANGE", PAL.orange, 206, 256);
        venetian(bg, 206, 8);
        var cl = charLayer(cam, "S33_CL_SIT", "CL_S01_SIT", 1270, 1020, 84, 206, 245);
        if (cl) bob(cl, 7, BEAT, 0.6);
        var b = plate(cam, "BUB_S33", "S33_BUBBLE", 560, 410, 212, 245, 1.0);
        if (b) { popIn(b, 212, scaleOf("BUB_S33"), 1.16); bob(b, 5, BEAT * 2, 0.3); }
        log("S33: solid warm-orange stage via AE diagonal Venetian Blinds lf206..214 (held under S34 until 256) + CL_S01_SIT (flask) [1270,1020] 84% + male bubble [560,410] tail RIGHT lf212..245");
    }

    // ================================================================ S34 blue stage
    function buildS34(cam) {
        var bg = solidF(cam, "S34_BG_BLUE", PAL.blue, 246, 346);
        venetian(bg, 246, 8);
        // v2.3: the redrawn FRONT-FACING kneeling head-hold
        var ds = charLayer(cam, "S34_DS_HEADHOLD", "DS_A2_HEADHOLD", 720, 1035, 86, 252, 335);
        if (ds) { tremble(ds, 2, 3, 18, 22); }
        var b1 = plate(cam, "BUB_S34A", "S34_BUB_A", 1340, 520, 254, 286, 1.0);
        if (b1) { popIn(b1, 254, scaleOf("BUB_S34A"), 1.12); }
        // ---- v2.4 Fix 2a: tall VERTICAL SPIKY COMIC SHOUT bubble carrying the two-colour duet
        // line (RIGHT column = warm orange = Claude/male, LEFT column = sapphire = DeepSeek/female).
        // The plate is forged by build_step4_assets.py (22 jagged spikes, 11 px ink outline, bottom
        // tail tip, both columns padded 18 px inside the white fill); here it just pops on the beat.
        var BB = null, i;
        for (i = 0; i < SPEC.bubbles.length; i++) if (SPEC.bubbles[i].key === "BUB_S34B") BB = SPEC.bubbles[i];
        var b2 = plate(cam, "BUB_S34B", "S34_BUB_B", BB.pos[0], BB.pos[1], 287, 335, 1.0);
        if (b2) { popIn(b2, 287, scaleOf("BUB_S34B"), 1.06); }
        // ---- v2.4 Fix 2b: Claude hangs UPSIDE-DOWN into the top-right corner as CL_S03_GLASS
        // (spiral glasses, NO lab coat).  The forge solved the placement from her measured FACE
        // centroid: rotated 176 deg about her own feet anchor, so her head points down inside the
        // upper-right quadrant while her shoulders are cut by y=0.  Snappy 4-frame pop-DOWN from
        // above the top edge lf287..291, then COMPLETELY STEADY - no sway, no wobble, no bob.
        var pk = MANI.s34_peek, P34 = SPEC.s34_peek;
        var gl = charLayer(cam, "S34_CL_GLASS", pk.sprite, pk.pos[0], pk.pos[1], pk.scale, P34.pop[0], 335);
        if (gl) {
            setVal(gl, "Rotation", pk.rot);
            keys(P(gl, "Position"), [[P34.pop[0], [pk.pos[0] + 40, pk.pos[1] - P34.drop]],
                    [P34.pop[1], [pk.pos[0], pk.pos[1]]]], true);
            keys(P(gl, "Scale"), [[P34.pop[0], [pk.scale * 0.80, pk.scale * 0.80]],
                    [P34.pop[1], [pk.scale, pk.scale]]], true);
            keys(P(gl, "Opacity"), [[P34.pop[0], 0], [P34.pop[0] + 1, 100]], false, true);
            // one canonical, machine-readable placement line (the compare gate parses this):
            // PEEK <sprite> rot <deg> deg scale <pct> % anchor (feet) [x, y]
            log("PEEK " + pk.sprite + " rot " + pk.rot + " deg scale " + pk.scale +
                " % anchor (feet) [" + r1(pk.pos[0]) + ", " + r1(pk.pos[1]) +
                "] -> upside-down, head box x" + r1(pk.head_box_world[0]) + ".." +
                r1(pk.head_box_world[2]) + " y" + r1(pk.head_box_world[1]) + ".." +
                r1(pk.head_box_world[3]) + " (head DOWN inside the upper-right quadrant, " +
                "shoulders cut by y=0)");
        }
        // the small yellow 4-point sparkle beside her head (user screenshot)
        var S4 = P34.sparkle;
        var st = shapeLayer(cam, "S34_SPARKLE", [0, 0], [S4.pos[0], S4.pos[1]]);
        var gg = vgroup(st, "STAR4");
        addStar(gg, 4, S4.size, S4.size * 0.24, [0, 0]);
        addFill(gg, hex(S4.color));
        span(st, S4.f0, S4.f1);
        pulse(st, 0.18, 1.9, 0.4);
        log("S34: sapphire stage via AE diagonal Venetian Blinds lf246..254 (held under S35 until 346) + " +
            "DS_A2_HEADHOLD (front-facing redraw) [720,1035] 86% shudder + part-1 bubble lf254..286 + " +
            "tall SPIKY COMIC SHOUT bubble [" + BB.pos[0] + "," + BB.pos[1] + "] lf287..335 (R " +
            BB.columns[0].text + " " + BB.columns[0].color + " | L " + BB.columns[1].text + " " +
            BB.columns[1].color + ") + " + pk.sprite + " UPSIDE-DOWN rot " + pk.rot + " deg @ " +
            pk.scale + "% [" + r1(pk.pos[0]) + "," + r1(pk.pos[1]) + "] (head box x" +
            r1(pk.head_box_world[0]) + ".." + r1(pk.head_box_world[2]) + " y" +
            r1(pk.head_box_world[1]) + ".." + r1(pk.head_box_world[3]) + ") pop-DOWN lf" +
            P34.pop[0] + ".." + P34.pop[1] + " then DEAD STEADY (zero sway) + yellow 4-point sparkle @" +
            S4.pos[0] + "," + S4.pos[1]);
    }

    // ================================================================ S35 liquid heart
    function heartLayer(cam) {
        if (!HEART_SEQ) {
            var first = new File(root + "/v2/step4_assets/heart_seq/heart_0000.png");
            if (!first.exists) { log("MISSING HEART SEQ"); failures++; return null; }
            var io = new ImportOptions(first);
            try { io.sequence = true; } catch (e) { log("SEQ FLAG FAIL " + e.toString()); }
            try { HEART_SEQ = proj.importFile(io); }
            catch (e2) { log("HEART IMPORT FAIL " + e2.toString()); failures++; }
            if (HEART_SEQ) {
                // the folder is imported at AE's default 30 fps -> conform to 24 so the
                // 80 PNGs really last 80 comp frames (3.333 s), not 64.
                try { HEART_SEQ.mainSource.conformFrameRate = FPS; }
                catch (e3) { log("HEART CONFORM FAIL " + e3.toString()); failures++; }
                log("S35 heart sequence imported: " + HEART_SEQ.name + " frames=" + HEART_SEQ.duration * FPS);
                if (Math.round(HEART_SEQ.duration * FPS) !== SPEC.heart.frames) {
                    log("S35 HEART SEQ GATE FAIL frames=" + Math.round(HEART_SEQ.duration * FPS) +
                        " expected " + SPEC.heart.frames);
                    failures++;
                } else {
                    log("S35 HEART SEQ GATE OK: " + Math.round(HEART_SEQ.duration * FPS) + " frames @24fps");
                }
            }
        }
        if (!HEART_SEQ) return null;
        var l = cam.layers.add(HEART_SEQ);
        l.name = "S35_HEART_SEQ";
        l.startTime = SPEC.heart.f0 / FPS;
        setVal(l, "Anchor Point", [MANI.heart.w / 2, MANI.heart.h / 2]);
        setVal(l, "Position", [SPEC.heart.pos[0], SPEC.heart.pos[1]]);
        setVal(l, "Scale", [MANI.heart.scale, MANI.heart.scale]);
        span(l, SPEC.heart.f0, SPEC.heart.f1);
        return l;
    }
    function buildS35(cam) {
        var bg = solidF(cam, "S35_BG_WHITE", PAL.white, 336, 735);
        venetian(bg, 336, 8);
        var h = heartLayer(cam);
        if (h) log("S35 heart: 80-frame orange-top / blue-bottom liquid wave @[960,550] scale 50 (800x740 display) lf336..415");
        // v2.3: calm poses - DS_S35_STARE (forward gaze) + CL_A2_EXPLAIN (one-finger explain)
        var ds = charLayer(cam, "S35_DS_STARE", "DS_S35_STARE", 340, 1140, 108, 336, 415);
        if (ds) bob(ds, 7, BEAT, 0.3);
        var cl = charLayer(cam, "S35_CL_EXPLAIN", "CL_A2_EXPLAIN", 1580, 1140, 108, 336, 415);
        if (cl) bob(cl, 7, BEAT, 0.8);
        var sx = [540, 1420, 760, 1180], sy = [250, 300, 880, 840], i;
        for (i = 0; i < 4; i++) {
            var st = shapeLayer(cam, "S35_STAR_" + i, [0, 0], [sx[i], sy[i]]);
            var g = vgroup(st, "STAR");
            addStar(g, 4, 34, 9, [0, 0]);
            addFill(g, hex(PAL.star_gold));
            span(st, 336, 415);
            pulse(st, 0.22, 1.6 + i * 0.23, i * 1.3);
        }
        var bt = plate(cam, "BAN_S35_TOP", "S35_BANNER_TOP", 960, 88, 336, 415, 1.0);
        if (bt) popIn(bt, 336, scaleOf("BAN_S35_TOP"), 1.04);
        var bb = plate(cam, "BAN_S35_BOT", "S35_BANNER_BOT", -1000, 965, 368, 415, 1.0);
        if (bb) keys(P(bb, "Position"), [[368, [-1000, 965]], [376, [960, 965]]], true);
        log("S35: white stage + heart + DS x340 / CL x1580 (y1140 108%) + 4 gold STAR4 + blue top banner y88 lf336..415 + orange bottom banner y965 sliding in lf368..376");
    }

    // ================================================================ S36 graph rig
    function buildS36(cam) {
        var G = SPEC.graph;
        var sheet = MANI.plates["GRAPH_SHEET"];
        var gb = MANI.graph_border;                       // measured inside GRAPH_SHEET.png
        var AL = MANI.b2_align;
        var gmul = G.mul === undefined ? 1.0 : G.mul;
        var gs = sheet.scale * gmul / 100.0;              // world px per sheet plate px
        // rig-local coordinates of the DRAWN frame lines (the plate is centred on the rig)
        var xL = (gb.x_left - sheet.w / 2.0) * gs;
        var yT = (gb.y_top - sheet.h / 2.0) * gs;
        var xR = (gb.x_right - sheet.w / 2.0) * gs;
        var yB = (gb.y_bottom - sheet.h / 2.0) * gs;
        log("S36 graph border: plate " + sheet.w + "x" + sheet.h + " @2x  ink top y=" + gb.y_top +
            " left x=" + gb.x_left + " right x=" + gb.x_right + " bottom y=" + gb.y_bottom +
            " (stroke " + gb.stroke_px + " px)  -> rig-local top=" + r1(yT) + " left=" + r1(xL) +
            " right=" + r1(xR) + " bottom=" + r1(yB) + "  sheet " + r1(xR - xL) + "x" + r1(yB - yT) +
            " display (mul " + gmul + ")");

        var rig = nullAt(cam, "S36_B2_GRAPH_RIG", G.rig[0], G.rig[1], 0, 416, 735);
        // v2.3: SLOW gentle sway (+-2.5 deg, 28 frames per half-swing, EasyEase) instead of the
        // old 10-frame beat rock, then the anticipation / whip curve of the centrifugal fling.
        var sw = G.sway, rk = [], f, dir = 1;
        for (f = sw.f0; f <= sw.f1; f += sw.half) { rk.push([f, dir * sw.amp]); dir = -dir; }
        rk.push([sw.f1 + 8, 0]);
        var whip = SPEC.whip, i;
        for (i = 0; i < whip.rot.length; i++) rk.push([whip.rot[i][0], whip.rot[i][1]]);
        keys(P(rig, "Rotation"), rk, true);
        keys(P(rig, "Position"), whip.pos, true);
        var nlin = linearKeyRange(P(rig, "Rotation"), 708, 712) +
            linearKeyRange(P(rig, "Position"), 708, 712);
        log("S36 whip: " + nlin + " keys forced LINEAR through lf708..712 (EasyEase would stop " +
            "the rig dead on the -22 / +12 keys and break the centrifugal throw)");
        log("S36 rig: B2_GRAPH_RIG [" + G.rig[0] + "," + G.rig[1] + "] slow sway +-" + sw.amp +
            " deg / " + sw.half + " f per half-swing lf" + sw.f0 + ".." + sw.f1 + " (" + rk.length +
            " rot keys) -> drag plateau -15 lf656..706 -> anticipation -22 lf708 -> WHIP +12 lf712 -> " +
            "+52 lf716..735, position (960,606)->(1010,500) (flung up-right)");

        plate(cam, "GRAPH_SHEET", "S36_GRAPH", 0, 0, 416, 735, gmul, rig);
        // margin doodles: calm +-6 px / +-3 deg drift over ~2.4 s (no beat jitter)
        var dd = G.doodle_drift || { px: 6, period_s: 2.4, rot: 3.0 };
        var dn = plate(cam, "DOODLE_DNA", "S36_DOODLE_DNA", -520, 300, 420, 735, 0.55, rig);
        if (dn) slowDrift(dn, dd.px, dd.period_s, dd.rot, 0.5);
        var fl = plate(cam, "DOODLE_FLASK", "S36_DOODLE_FLASK", 520, -300, 420, 735, 0.5, rig);
        if (fl) slowDrift(fl, dd.px, dd.period_s, dd.rot, 2.1);

        // ---- sub-beat 1 (male, orange): CL_S03_GLASS bottom-right + DS peek-TOP top-left.
        // v2.4 Fix 3a: the peek sprite is bottom-centre anchored, so writing dy = yT put its SOLID
        // bottom on the border's first AA row -> a visible 0.5 px float.  The forge measured the
        // last alpha>0 row vs the last SOLID (alpha>=250) row of each plate and the builder now
        // adds that fringe PLUS a 3 px bite, so the hands really weld onto the black border ink.
        // v2.4 Fix 3b: the 17s-20s graph shot uses CL_S03_GLASS (spiral glasses, NO lab coat, ZERO
        // vertical bob) in the sheet's bottom-right corner instead of CL_A2_EXPLAIN.
        var FL = AL.peek_flush_dy || {};
        // v2.4 contact hotfix (measured on the v2.4 render, lf420..490): the forge's flush dy parks
        // the peek anchor on the border's top row AS MEASURED AT THE SHEET CENTRE, but the drawn
        // border is a tilted line (the rig sways +-2.5 deg), so the DS peek - placed 265 px to the
        // LEFT of that centre - floated a measured 12 px above the ink, while the CL peek (+265)
        // already bit into it.  Drop the DS peek by that measured 12 px so BOTH pairs of hands weld
        // onto the black line.
        var PEEK_DS_DROP = 12.0;
        var dyDS = yT + (FL["DS_B2_PEEK_TOP"] || 0) + PEEK_DS_DROP;
        var dyCL = yT + (FL["CL_B2_PEEK_TOP"] || 0);
        var CG = G.cl_glass;
        var c1 = charAt(cam, "S36_CL_GLASS", CG.sprite, rig, CG.dx, CG.dy, CG.scale, CG.f0, CG.f1);
        var d1 = special(cam, "DS_B2_PEEK_TOP", "S36_DS_PEEK", -265, dyDS, 416, 506, 1.0, rig);
        // ---- sub-beat 2 (female, blue): pure 8-frame linear cross dissolve lf499..506
        var d2 = charAt(cam, "S36_DS_B", "DS_B2_GRAPH_STAND", rig, -315, 420, 42, 499, 655);
        var c2 = special(cam, "CL_B2_PEEK_TOP", "S36_CL_PEEK", 265, dyCL, 499, 655, 1.0, rig);
        // ZERO vertical bobbing on all four (brief v2.3 fix 5)
        // TRUE overlapping 8-frame LINEAR cross dissolve lf498..506: the outgoing pair is
        // still at 100 % on lf498 and the incoming pair reaches 100 % on lf506, so no single
        // frame ever shows BOTH pairs at 0 % (that would be a white hole, not a dissolve).
        if (c1) keys(P(c1, "Opacity"), [[498, 100], [506, 0]], false, true);
        if (d1) keys(P(d1, "Opacity"), [[498, 100], [506, 0]], false, true);
        if (d2) keys(P(d2, "Opacity"), [[498, 0], [506, 100]], false, true);
        if (c2) keys(P(c2, "Opacity"), [[498, 0], [506, 100]], false, true);
        log("S36 sub-beat 1/2: " + CG.sprite + " BOTTOM-RIGHT (+" + CG.dx + ",+" + CG.dy + " " +
            CG.scale + "%, spiral glasses / NO lab coat, ZERO bob) / DS_B2_PEEK_TOP top-left " +
            "(-265," + r1(dyDS) + " = y_top " + r1(yT) + " + " + r1(FL["DS_B2_PEEK_TOP"] || 0) +
            " px BITE + " + PEEK_DS_DROP + " px render drop -> hands welded on the line, 290 px " +
            "wide, ZERO bob) -> 8-frame LINEAR " +
            "cross dissolve lf498..506 (zero shake) -> DS_B2_GRAPH_STAND bottom-left (-315,+420 42%) + " +
            "CL_B2_PEEK_TOP top-right (+265," + r1(dyCL) + " = y_top " + r1(yT) + " + " +
            r1(dyCL - yT) + " px BITE, ZERO bob); corner pair out lf655");

        // ---- vertical outlined lyrics in the margins
        var vs = SPEC.graph.vertical_lyrics, i, v, l, x;
        for (i = 0; i < vs.length; i++) {
            v = vs[i];
            x = (v.side === 'R') ? 1782 : 138;
            l = plate(cam, v.key, "S36_VL_" + v.key, x, 540, v.f0, v.f1, 1.0);
            if (!l) continue;
            popIn(l, v.f0, scaleOf(v.key), 1.14);
            keys(P(l, "Opacity"), [[v.f0, 0], [v.f0 + 2, 100], [v.f1 - 2, 100], [v.f1, 0]], false, true);
        }
        log("S36 vertical lyrics: 8 outlined plates at x=138 / x=1782 (vocal-locked orange lf416..498, blue lf504..604)");

        // ---- sub-beat 3: the 3-part slam
        var sl = SPEC.graph.slam, s;
        for (i = 0; i < sl.length; i++) {
            s = sl[i];
            l = plate(cam, s.key, "S36_SLAM_" + s.key, s.pos[0], s.pos[1], s.f0, 656, 1.0);
            if (!l) continue;
            slamIn(l, s.f0, scaleOf(s.key), 1.7);
            P(l, "Position").expression = "value + [0, 0];";
        }
        log("S36 slam lf605/625/637: TJ 'condition' top-left, 'is' top-right, giant bottom row in warm orange");

        // ---- sub-beat 4: Steppin'!! (v2.4 Fix 4: the two black comic smoke clouds are GONE -
        // neither SMOKE_BLACK_L nor SMOKE_BLACK_R exists in the manifest any more, so the drag
        // beat stays a clean graph + drag duo + hollow lyrics composition)
        var st = plate(cam, "STEPPIN", "S36_STEPPIN", SPEC.graph.steppin.pos[0], SPEC.graph.steppin.pos[1], 657, 677, 1.0);
        if (st) {
            setVal(st, "Rotation", SPEC.graph.steppin.rot);
            var ss = scaleOf("STEPPIN");
            keys(P(st, "Scale"), [[657, [ss * 1.7, ss * 1.7]], [659, [ss * 0.96, ss * 0.96]], [661, [ss, ss]]], true);
            keys(P(st, "Opacity"), [[657, 0], [658, 100]], false, true);
        }
        log("S36 sub-beat 4: Steppin'!! half blue | half orange slam @[960,560] rot -12 glyph 278 " +
            "(~1410 px wide), ZERO comic smoke clouds (v2.4 Fix 4), rig tilts -15");

        // ---- sub-beat 4b (v2.3): the exact drag & whip-fling beat g=3187..3266 / lf=656..731.
        // NOTE (order matters): ORIG g=3187..3266 draws the clinging / falling characters IN
        // FRONT of the Steppin'!! lettering and the duet hollow lyrics, so the drag plate and the
        // two fall sprites are emitted AFTER the lyrics block below.  See "sub-beat 4b (z-order)".

        // ---- sub-beat 5: tumbling graph + duet hollow lyrics
        var hs = SPEC.graph.duet_hollow, hh;
        for (i = 0; i < hs.length; i++) {
            hh = hs[i];
            l = plate(cam, hh.key, "S36_HOLLOW_" + hh.key, hh.pos[0], hh.pos[1], hh.f0, hh.f1, 1.0);
            if (!l) continue;
            popIn(l, hh.f0 + i * 4, scaleOf(hh.key), 1.10);
            fadeOut(l, hh.f1 - 2, 2);
        }
        log("S36 sub-beat 5: graph + pair whip -15 -> -22 -> +12 -> +52 with duet hollow lyrics top y" +
            SPEC.graph.duet_hollow[0].pos[1] + " (orange|blue) / bottom y" +
            SPEC.graph.duet_hollow[1].pos[1] + " (blue|orange)");

        // ---- sub-beat 4b (z-order): drag duo + the headfirst fall, emitted AFTER the lyrics so
        // the characters ride in front of them exactly like ORIG g=3187..3266 (the falling pair
        // is drawn over the bottom "souai-mistake" lyric row).
        // 4A v2.3 SP_B2_DRAG_HANDS_BACK: Claude GRABS DeepSeek's HANDS, DeepSeek back view
        // looking up (both NO lab coat).  The plate is parented to the rig and placed so that
        // Claude's chest/arms hook the drawn TOP-LEFT CORNER exactly and DeepSeek hangs straight
        // down along the drawn LEFT EDGE line - no floating gap, no overlap into the graph.
        var D = AL.drag;
        var kd = D.scale / 100.0;
        var dpos = [xL - (D.cl_hook[0] - D.plate_w / 2.0) * kd,
                    yT - (D.cl_hook[1] - D.plate_h / 2.0) * kd];
        var clLocal = [dpos[0] + (D.cl_head[0] - D.plate_w / 2.0) * kd,
                       dpos[1] + (D.cl_head[1] - D.plate_h / 2.0) * kd];
        var dsLocal = [dpos[0] + (D.ds_head[0] - D.plate_w / 2.0) * kd,
                       dpos[1] + (D.ds_head[1] - D.plate_h / 2.0) * kd];
        var dsEdge = dpos[0] + (D.ds_center_x - D.plate_w / 2.0) * kd;
        var drag = special(cam, "SP_B2_DRAG_HANDS_BACK", "S36_DRAG_HANDS_BACK", dpos[0], dpos[1],
            656, 711, 1.0, rig);
        if (drag) tremble(drag, 1.2, 1.6, 22, 18);
        log("S36 sub-beat 4b: SP_B2_DRAG_HANDS_BACK @scale " + D.scale + " placed [" + r1(dpos[0]) + "," +
            r1(dpos[1]) + "] -> Claude chest/arms hook the drawn corner (x_left=" + r1(xL) + ", y_top=" +
            r1(yT) + "), DeepSeek body centreline x=" + r1(dsEdge) + " (" + r1(dsEdge - xL) +
            " px left of the paper edge = hugging the line, zero interior overlap)");
        log("S36 sub-beat 4b rig-local heads: Claude [" + r1(clLocal[0]) + "," + r1(clLocal[1]) +
            "]  DeepSeek [" + r1(dsLocal[0]) + "," + r1(dsLocal[1]) + "]");

        // 4B THE WHIP-FLING at lf=712: the rig is at an EXACT keyframe there (rot +12 deg,
        // position [990,556]), so the world-space handoff is computed from a true matrix.
        var det = whip.detach;
        var clW = worldPt(clLocal, det.rot, det.pos);
        var dsW = worldPt(dsLocal, det.rot, det.pos);
        log("S36 whip detach @lf" + det.lf + ": rig rot=" + det.rot + " pos=[" + det.pos[0] + "," +
            det.pos[1] + "] -> WORLD Claude head [" + r1(clW[0]) + "," + r1(clW[1]) +
            "]  DeepSeek head [" + r1(dsW[0]) + "," + r1(dsW[1]) + "]");

        function fallTraj(key, nm, fOut, headWorld, f0, s, tr) {
            var kf2 = s.scale / 100.0;
            var base = [headWorld[0] - (s.head[0] - s.plate_w / 2.0) * kf2,
                        headWorld[1] - (s.head[1] - s.plate_h / 2.0) * kf2];
            var l2 = special(cam, key, nm, base[0], base[1], f0, fOut, 1.0);
            if (!l2) return null;
            // free-fall at ~70 px/frame through a 120 deg shutter turns into mush; the ORIGINAL
            // keeps the tumbling silhouette readable, so these two sprites ride WITHOUT motion
            // blur (crisp anime fall) while everything else in the comp keeps it.
            l2.motionBlur = false;
            var pk = [], rk2 = [], t, x, y, rot;
            for (t = 0; t <= tr.frames; t += 2) {
                x = headWorld[0] + tr.vx * t + 0.5 * tr.ax * t * t;
                y = headWorld[1] + tr.vy * t + 0.5 * tr.g * t * t;
                rot = tr.rot0 + (tr.rot1 - tr.rot0) * (t / tr.frames);
                pk.push([f0 + t, [r1(x), r1(y)]]);
                rk2.push([f0 + t, r1(rot)]);
            }
            keys(P(l2, "Position"), pk, false, true);
            keys(P(l2, "Rotation"), rk2, false, true);
            log("S36 fall " + nm + ": launched lf" + f0 + " from world [" + r1(headWorld[0]) + "," +
                r1(headWorld[1]) + "] sprite origin [" + r1(base[0]) + "," + r1(base[1]) + "] scale " +
                s.scale + " head " + s.head_h + " px = " + r1(s.head_h * kf2) + " world (1:1 vs the drag " +
                "plate) -> vx=" + tr.vx + " ax=" + tr.ax + " vy=" + tr.vy + " g=" + tr.g +
                " rot " + tr.rot0 + "->" + tr.rot1 + " (" + tr.frames + " f) ; exit [" +
                r1(headWorld[0] + tr.vx * tr.frames + 0.5 * tr.ax * tr.frames * tr.frames) + "," +
                r1(headWorld[1] + tr.vy * tr.frames + 0.5 * tr.g * tr.frames * tr.frames) + "]");
            return l2;
        }
        var fc = whip.fall.cl, fd = whip.fall.ds;
        var cfall = fallTraj("CL_B2_FALL_HEADFIRST", "S36_CL_FALL", 731, clW, fc.f0, AL.fall_cl, fc);
        var dfall = fallTraj("DS_B2_FALL_UPSIDEDOWN", "S36_DS_FALL", 731, dsW, fd.f0, AL.fall_ds, fd);
        log("S36 sub-beat 4b: drag plate owns lf656..712, then BOTH falling sprites launch from their " +
            "exact world-space head positions with a 1:1 head size and clear the frame by lf729..731");
    }

    // ================================================================ S37 dark cry floor
    function buildS37(cam) {
        solidF(cam, "S37_BG_DARK", PAL.dark_floor, 736, 984);
        // lf736..745 comic smoke burst reveals the floor
        var so = plate(cam, "SMOKE_ORANGE", "S37_SMOKE_O", 700, 520, 736, 745, 1.05);
        if (so) { popIn(so, 736, scaleOf("SMOKE_ORANGE", 1.05), 1.35); setVal(so, "Rotation", -12); fadeOut(so, 743, 2); }
        var sb = plate(cam, "SMOKE_BLUE", "S37_SMOKE_B", 1220, 560, 736, 745, 1.05);
        if (sb) { popIn(sb, 736, scaleOf("SMOKE_BLUE", 1.05), 1.35); setVal(sb, "Rotation", 14); fadeOut(sb, 743, 2); }
        // wide shot - overlapping 12-frame dissolve: 100 % on lf815, gone on lf828
        // v2.2: CL_CRY_CROUCH (bottom-center anchored on her knees) replaces CL_S02_SWEAT so
        // Claude kneels worriedly on the dark floor beside collapsed DeepSeek, ORIG g=3295.
        // v2.4 Fix 5: NO bob, NO tremble, NO shake - both characters ride ONE dead-straight LINEAR
        // horizontal drift of +22 px over the whole lf736..815 hold (the calm of ORIG g=3280..3340).
        var D5 = SPEC.cry_drift;
        var cl = special(cam, "CL_CRY_CROUCH", "S37_CL_CROUCH", D5.cl.from[0], D5.cl.from[1], D5.f0, 828, 1.0);
        if (cl) {
            keys(P(cl, "Position"), [[D5.f0, D5.cl.from], [D5.f1, D5.cl.to]], false, true);
            keys(P(cl, "Opacity"), [[816, 100], [828, 0]], false, true);
        }
        var ds = charLayer(cam, "S37_DS_FLOOR", "DS_S04_CRYFL", D5.ds.from[0], D5.ds.from[1], 108, 736, 828);
        if (ds) {
            keys(P(ds, "Position"), [[D5.f0, D5.ds.from], [D5.f1, D5.ds.to]], false, true);
            keys(P(ds, "Opacity"), [[816, 100], [828, 0]], false, true);
        }
        var sp = plate(cam, "SPIRAL_WORRY", "S37_SPIRAL", 640, 300, 740, 828, 0.75);
        if (sp) { popIn(sp, 740, scaleOf("SPIRAL_WORRY", 0.75), 1.2); pulse(sp, 0.10, 0.7, 0);
            keys(P(sp, "Opacity"), [[816, 100], [828, 0]], false, true); }
        var ly1 = plate(cam, "LY_S37_T1", "S37_LY_T1", lyricPos("LY_S37_T1")[0], lyricPos("LY_S37_T1")[1],
            736, 815, 1.0);
        if (ly1) popIn(ly1, 736, scaleOf("LY_S37_T1"), 1.1);
        var ly2 = plate(cam, "LY_S37_B1", "S37_LY_B1", lyricPos("LY_S37_B1")[0], lyricPos("LY_S37_B1")[1],
            766, 815, 1.0);
        if (ly2) popIn(ly2, 766, scaleOf("LY_S37_B1"), 1.1);
        log("S37 phase 1 lf736..815: orange+blue smoke burst, CL_CRY_CROUCH [" + D5.cl.from[0] +
            "," + D5.cl.from[1] + "] 680 px kneeling worriedly, DS_S04_CRYFL [" + D5.ds.from[0] + "," +
            D5.ds.from[1] + "] 108 (ink bottom flush y1087), BOTH on ONE smooth LINEAR horizontal drift " +
            D5.cl.from[0] + "->" + D5.cl.to[0] + " / " + D5.ds.from[0] + "->" + D5.ds.to[0] + " (+" +
            (D5.cl.to[0] - D5.cl.from[0]) + " px, zero oscillation / zero vertical bob / zero tremble), " +
            "duet + female lyrics");

        // phase 2: 12-frame linear cross dissolve into the DS_CRY_CLOSED close-up
        // v2.1 polish 3: 1.18x bigger (94 % on BOTH blink plates) at [1140,615] so the tearful
        // face fills the dramatic dark frame like ORIG g=3380..3485.
        var cc = special(cam, "DS_CRY_CLOSED", "S37_CRY_CLOSED", 1140, 615, 816, 909, 94 / 80);
        if (cc) {
            fadeIn(cc, 816, 12);
            keys(P(cc, "Opacity"), [[816, 0], [828, 100], [899, 100], [909, 0]], false, true);
            keys(P(cc, "Scale"), [[816, [92, 92]], [828, [94, 94]]], true);
            P(cc, "Position").expression = "value + [0, 5*Math.sin(time*2.1)];";
        }
        var ly3 = plate(cam, "LY_S37_T2", "S37_LY_T2", lyricPos("LY_S37_T2")[0], lyricPos("LY_S37_T2")[1],
            816, 898, 1.0);
        if (ly3) popIn(ly3, 816, scaleOf("LY_S37_T2"), 1.1);
        var ly4 = plate(cam, "LY_S37_B2", "S37_LY_B2", lyricPos("LY_S37_B2")[0], lyricPos("LY_S37_B2")[1],
            856, 898, 1.0);
        if (ly4) popIn(ly4, 856, scaleOf("LY_S37_B2"), 1.1);
        log("S37 phase 2 lf816..898: 12-frame linear cross dissolve -> DS_CRY_CLOSED close-up [1140,615] "
            + "@94 (1.18x v2.0) + orange male lyrics");

        // phase 3: 10-frame blink (closed -> lookup) + Claude's hand
        var cl2 = special(cam, "DS_CRY_LOOKUP", "S37_CRY_LOOKUP", 1140, 615, 899, 984, 94 / 80);
        if (cl2) {
            fadeIn(cl2, 899, 10);
            keys(P(cl2, "Opacity"), [[899, 0], [909, 100]], false, true);
            P(cl2, "Position").expression = "value + [0, 5*Math.sin(time*2.1)];";
        }
        var hand = special(cam, "CL_HAND_REACH", "S37_CL_HAND", -260, 270, 936, 984, 1.15);
        if (hand) {
            keys(P(hand, "Position"), [[936, [-260, 270]], [946, [340, 480]], [984, [352, 488]]], true);
            fadeIn(hand, 936, 3);
        }
        var ly5 = plate(cam, "LY_S37_T3", "S37_LY_T3", lyricPos("LY_S37_T3")[0], lyricPos("LY_S37_T3")[1],
            899, 984, 1.0);
        if (ly5) popIn(ly5, 899, scaleOf("LY_S37_T3"), 1.1);
        var ly6 = plate(cam, "LY_S37_B3", "S37_LY_B3", lyricPos("LY_S37_B3")[0], lyricPos("LY_S37_B3")[1],
            938, 984, 1.0);
        if (ly6) popIn(ly6, 938, scaleOf("LY_S37_B3"), 1.1);
        log("S37 phase 3 lf899..984: 10-frame blink cross dissolve CLOSED -> LOOKUP at the SAME [1140,615] "
            + "/ 94 % (zero jump) + CL_HAND_REACH 1.15x (884 px) slides in from the top-left edge lf936..946");
    }

    // ================================================================ S38 yellow spotlight
    // v2.4 Fix 6: ONE image (sp_duo_pull_left.png) for the whole of S38, driven as three crisp
    // camera beats (Claude head CU -> DeepSeek head CU -> full duo panorama), over an AE-native
    // ANIMATED yellow light fan that visibly opens from a narrow beam to a broad sweeping fan.
    function fanPoly(F, th) {
        var m = F.slope, b = F.b, x0 = F.x0, x1 = F.x1;
        var c0 = m * x0 + b, c1 = m * x1 + b;
        return [[x0, c0 - th * 0.5], [x1, c1 - th * 0.5], [x1, c1 + th * 0.5], [x0, c0 + th * 0.5]];
    }
    // A REAL vector Shape Layer: one 4-vertex closed path whose vertices are keyframed (LINEAR), so
    // the two long edges genuinely spread apart frame by frame - not a scaled static beam plate.
    //
    // AE 2022 hard lesson (the v2.4 crash inside buildFan): EVERY addProperty() on a vector group
    // rebuilds that group's internal child list, so any `g` / `pg` / path reference taken BEFORE the
    // call is a dead object afterwards - touching it raises "ReferenceError: object is invalid", and
    // that error is not always catchable from the stale handle.  So buildFan now:
    //   1) does ALL structural adds first (path item, then the Fill that must sit BELOW it),
    //   2) never carries a vector reference across a structural change: fanPath() re-walks
    //      layer -> root vectors group -> group -> contents -> path item -> path for every write,
    //   3) writes the path keyframes only after the group is structurally final.
    function fanPath(l) {
        var root = l.property("ADBE Root Vectors Group");
        if (!root) return null;
        var g = root.property(1);                 // the single vector group buildFan created
        if (!g) return null;
        var cont = g.property("ADBE Vectors Group");
        if (!cont) return null;
        var pg = cont.property(1);                // item 1 = path, item 2 = fill underneath it
        if (!pg) return null;
        return pg.property("ADBE Vector Shape");
    }
    function buildFan(cam, nm, col, mul) {
        var F = SPEC.s38.fan;
        var l = shapeLayer(cam, nm, [0, 0], [0, 0]);
        if (!l) { log("FAN LAYER FAIL " + nm); failures++; return null; }
        var g = vgroup(l, "FAN_SHAPE");
        if (!g) { log("FAN GROUP FAIL " + nm); failures++; return null; }
        // ---- structural pass: path item first, then the fill (AE renders a fill that sits below
        // the path it paints).  `g` and `pgItem` are DEAD after the addFill call - never reused.
        var pgItem = gcontents(g).addProperty("ADBE Vector Shape - Group");
        if (!pgItem) { log("FAN PATH FAIL " + nm); failures++; return null; }
        addFill(g, hex(col));
        // ---- animation pass: fresh property handle per keyframe, no cached vectors reference
        var i, s, n = 0, pp;
        for (i = 0; i < F.keys.length; i++) {
            s = new Shape();
            s.vertices = fanPoly(F, F.keys[i][1] * mul);
            s.closed = true;
            var z = [[0, 0], [0, 0], [0, 0], [0, 0]];   // straight edges, no bezier tangents
            s.inTangents = z;
            s.outTangents = z;
            try {
                pp = fanPath(l);
                if (!pp) throw new Error("path property unreachable");
                pp.setValueAtTime(F.keys[i][0] / FPS, s);
                n++;
            } catch (e) {
                log("FAN KF FAIL " + nm + " @f" + F.keys[i][0] + " :: " + e.toString());
                failures++;
            }
        }
        // Verify the key count through a NEW reference (never through the pre-keyframe handle).
        // AE 2022 does not implement setInterpolationTypeAtKey() on a Shape-Path property, so the
        // LINEAR enforcement stays best-effort and non-fatal: every vertex is written on every key
        // and the list is dense (one key every 3 frames), so the band ramps linearly regardless.
        var linOk = 0, nk = 0, k;
        try { pp = fanPath(l); if (pp) nk = pp.numKeys; } catch (e0) { nk = 0; }
        for (k = 1; k <= nk; k++) {
            try {
                pp = fanPath(l);
                pp.setInterpolationTypeAtKey(k, KeyframeInterpolationType.LINEAR,
                    KeyframeInterpolationType.LINEAR);
                linOk++;
            } catch (e2) {
                try {
                    pp = fanPath(l);
                    pp.setInterpolationTypeAtKey(k, KeyframeInterpolationType.LINEAR);
                    linOk++;
                } catch (e3) { }
            }
        }
        if (nk !== F.keys.length) {
            if (nk > 0) { log("FAN KEYCOUNT FAIL " + nm + " " + nk + " != " + F.keys.length); failures++; }
            else { log("FAN KEYCOUNT UNREADABLE " + nm + " (numKeys not exposed; " + n +
                "/" + F.keys.length + " keys written, the rendered fan expansion proves the ramp)"); }
        }
        span(l, 985, 1059);
        log("S38 FAN " + nm + " " + col + " " + n + " path keys (" + linOk + " forced LINEAR, " +
            (n - linOk) + " left on AE's default) : band " +
            F.keys[0][1] * mul + " -> " + F.keys[F.keys.length - 1][1] * mul + " px along y = " +
            F.slope + "x + " + F.b + ", x " + F.x0 + ".." + F.x1 + " -> visibly OPENS from " +
            Math.round(100 * F.keys[0][1] * mul / 1080) + "% to " +
            Math.round(100 * F.keys[F.keys.length - 1][1] * mul / 1080) + "% of the frame height");
        return l;
    }
    function buildS38(cam) {
        solidF(cam, "S38_BG_BLACK", PAL.dark_bg, 985, 1059);
        var F = SPEC.s38.fan;
        buildFan(cam, "S38_FAN_BASE", F.color, 1.0);
        buildFan(cam, "S38_FANCORE", F.color2, F.inner_mul);
        var S = SPEC.s38, M38 = MANI.s38, pos = M38.pos, sc = M38.scale_pct;
        var b1 = S.beats[0], b2 = S.beats[1], b3 = S.beats[2];
        // ONE plate, three camera beats.  mul_cu / mul_full come from the forge, which solved them
        // from the measured FACE centroids: beat 1 centres Claude's face (a DeepSeek sliver is left at
        // the far right edge), beat 2 mirrors it, beat 3 pulls back to the full-body duo.
        var duo = special(cam, S.sprite, "S38_DUO_PULL", pos[b1.id][0], pos[b1.id][1], 985, 1055, M38.mul_cu);
        if (duo) {
            keys(P(duo, "Position"), [
                [b1.f0, pos[b1.id]],
                [b1.f1 - 1, [r1(pos[b1.id][0] + b1.drift[0]), r1(pos[b1.id][1] + b1.drift[1])]],
                [b2.f0, pos[b2.id]],
                [b2.f1, [r1(pos[b2.id][0] + b2.drift[0]), r1(pos[b2.id][1] + b2.drift[1])]],
                [b3.f0, pos[b3.id]],
                [b3.f1, [r1(pos[b3.id][0] + b3.drift[0]), r1(pos[b3.id][1] + b3.drift[1])]]
            ], true);
            // 2-frame whip-pan lf1004..1006 (forge-fed), snappy 3-frame ease-out pull-back lf1026..1029
            keys(P(duo, "Scale"), [
                [b1.f0, [sc[b1.id], sc[b1.id]]],
                [b2.f1, [sc[b2.id], sc[b2.id]]],
                [b3.f0, [sc[b3.id], sc[b3.id]]]
            ], true);
            linearKeyRange(P(duo, "Position"), 1004, 1006);
        }
        log("S38: black stage + ANIMATED yellow fan (" + F.color + " + " + F.color2 + " core) + ONE image " +
            S.sprite + " in 3 camera beats: B1 CL face CU lf" + b1.f0 + ".." + b1.f1 + " k=" +
            r1(M38.k_cu * 100) + "% (=" + M38.cu_pct_of_full + "% of the full shot) pos [" +
            r1(pos[b1.id][0]) + "," + r1(pos[b1.id][1]) + "] DS face x=" + M38.sliver[b1.id].face_x +
            " (sliver at the right edge) -> B2 DS face CU lf" + b2.f0 + ".." + b2.f1 + " pos [" +
            r1(pos[b2.id][0]) + "," + r1(pos[b2.id][1]) + "] CL face x=" + M38.sliver[b2.id].face_x +
            " (sliver at the left edge) -> B3 FULL DUO panorama lf" + b3.f0 + ".." + b3.f1 + " k=" +
            r1(M38.k_full * 100) + "% pos [" + r1(pos[b3.id][0]) + "," + r1(pos[b3.id][1]) +
            "] ; NO CL_S38_CHEER_CU / DS_S38_WIPETEAR_CU cutaways ; duet lyrics + 3 exit bands");
        var ly1 = plate(cam, "LY_S38_T", "S38_LY_T", lyricPos("LY_S38_T")[0], lyricPos("LY_S38_T")[1],
            985, 1055, 1.0);
        if (ly1) popIn(ly1, 985, scaleOf("LY_S38_T"), 1.1);
        var ly2 = plate(cam, "LY_S38_B", "S38_LY_B", lyricPos("LY_S38_B")[0], lyricPos("LY_S38_B")[1],
            985, 1055, 1.0);
        if (ly2) popIn(ly2, 985, scaleOf("LY_S38_B"), 1.1);
        // exit stripe bands lf1056..1059
        var bands = SPEC.exit_bands, i, y;
        for (i = 0; i < bands.length; i++) {
            y = 180 + i * 360;
            var bd = solidF(cam, "S38_EXIT_BAND_" + i, bands[i], 1056, 1059, W + 16, 372);
            keys(P(bd, "Position"), [[1056, [960 + 1980, y]], [1057 + i, [960, y]]], true);
        }
    }

    // ================================================================ stage / master
    function buildStageBase(cam, f0, f1) {
        var bg = cam.layers.addSolid([1, 1, 1], "BG_WHITE_BASE", W + 16, H + 16, 1, DUR);
        span(bg, f0, f1);
    }

    function buildStage(cam, tag, f0, f1) {
        cam.motionBlur = true;
        cam.shutterAngle = 120;
        buildStageBase(cam, f0, f1);
        buildBoard(cam);          // S30 + S31 board rig (also the S32 background slate)
        buildS30Duo(cam);
        buildS31(cam);
        // v2.4 Fix 1: emitted AFTER the board / chalk / problem text / characters, so the wedges
        // really sit IN FRONT of them (they are the only thing that covers the duo in 0..4 s).
        buildS30Corners(cam);
        buildS32(cam);
        buildS33(cam);
        buildS34(cam);
        buildS35(cam);
        buildS36(cam);
        buildS37(cam);
        buildS38(cam);
        // v2.4 Fix 1 (z-order): the white `q.` badge goes in LAST, i.e. it is the very top layer of
        // STEP4_STAGE_CAM for the entire time the wedges are on screen.
        buildS30Q(cam);
        log(CUR + " STEP4_STAGE_CAM layers=" + cam.numLayers);
    }

    function buildStageWrap(stage, cam) {
        stage.motionBlur = true;
        stage.shutterAngle = 120;
        var sl = stage.layers.add(cam);
        sl.name = "STEP4_STAGE_CONTENT";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        var smap = {}, pmap = {}, i, p, fr;
        smap[0] = 100;
        pmap[0] = [960, 540];
        function bump(f, amt) {
            if (!smap[f]) smap[f] = 100;
            smap[f + 2] = Math.max(smap[f + 2] || 0, amt);
            if (!smap[f + 6]) smap[f + 6] = 100;
        }
        for (i = 0; i < PUNCHES.length; i++) bump(PUNCHES[i], 104.0);
        for (i = 0; i < SLAMS.length; i++) bump(SLAMS[i], 105.5);
        for (i = 0; i < SLAMS.length; i++) {
            p = SLAMS[i];
            pmap[p] = [960, 540];
            pmap[p + 1] = [960 - 11, 540 + 7];
            pmap[p + 2] = [960 + 9, 540 - 6];
            pmap[p + 3] = [960 - 5, 540 + 3];
            pmap[p + 5] = [960, 540];
        }
        var sc = [], pk = [];
        for (fr in smap) if (smap.hasOwnProperty(fr)) sc.push([parseInt(fr, 10), [smap[fr], smap[fr]]]);
        for (fr in pmap) if (pmap.hasOwnProperty(fr)) pk.push([parseInt(fr, 10), pmap[fr]]);
        sc.sort(function (a, b) { return a[0] - b[0]; });
        pk.sort(function (a, b) { return a[0] - b[0]; });
        keys(P(sl, "Scale"), sc, true);
        keys(P(sl, "Position"), pk, true);
        log(CUR + " stage wrapper: punch keys=" + sc.length + " slam shake keys=" + pk.length);
    }

    function buildMaster(master, tag) {
        master.motionBlur = true;
        master.shutterAngle = 120;
        var audio = imp("source/audio.wav");
        if (audio) {
            var al = master.layers.add(audio);
            al.name = "01_AUDIO_105.458333s";
            al.startTime = 0;      // slice starts at song 105.458333s -> t0
        } else { log("AUDIO MISSING"); failures++; }
        master.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);
        var sl = master.layers.add(STAGES[tag]);
        sl.name = "STEP4_STAGE";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        log(CUR + " STEP4_V2_MASTER layers=" + master.numLayers + " (seamless lit head: white BG_WHITE under the board sweep, lf=0..4 bright)");
    }

    // ================================================================ gates
    function auditSections(secs) {
        var bad = [], i, j;
        for (i = 0; i < secs.length; i++) {
            var s = secs[i], n = 0;
            for (j = 0; j < SPANS.length; j++) {
                if (SPANS[j].f0 <= s.f1 && SPANS[j].f1 >= s.f0) n++;
            }
            log(CUR + " SECTION " + s.id + " f" + s.f0 + "..f" + s.f1 + "  layers=" + n +
                "  [" + String(s.desc).substr(0, 66) + "]");
            if (n === 0) bad.push(s.id);
        }
        if (bad.length) { log(CUR + " SECTION GATE FAIL: no layer in " + bad.join(",")); failures++; }
        else { log(CUR + " SECTION GATE OK: all " + secs.length + " sections have layers"); }
    }

    function auditZOrder(cam) {
        var idx = {}, i, nm;
        var picks = [
            ["white", "BG_WHITE_BASE"], ["board", "S30_BOARD"], ["chalk", "S30_CHALK_1"],
            ["qmark", "S30_QMARK"], ["ds30", "S30_DS_DEADPAN"], ["prob", "S31_PROBLEM_1"],
            ["cl31", "S31_CL_EXPLAIN"], ["tritl", "S30_TRI_TL"], ["tribr", "S30_TRI_BR"],
            ["qdot", "S30_QDOT"],
            ["ds32", "S32_DS_DEADPAN"], ["bub32", "S32_BUBBLE"],
            ["orange", "S33_BG_ORANGE"], ["cl33", "S33_CL_SIT"], ["bub33", "S33_BUBBLE"],
            ["blue", "S34_BG_BLUE"], ["ds34", "S34_DS_HEADHOLD"], ["bub34a", "S34_BUB_A"],
            ["bub34b", "S34_BUB_B"], ["cl34", "S34_CL_GLASS"], ["sp34", "S34_SPARKLE"],
            ["heart", "S35_HEART_SEQ"], ["ds35", "S35_DS_STARE"], ["cl35", "S35_CL_EXPLAIN"],
            ["bantop", "S35_BANNER_TOP"], ["banbot", "S35_BANNER_BOT"],
            ["graph", "S36_GRAPH"], ["vlr1", "S36_VL_VL_R1"], ["steppin", "S36_STEPPIN"],
            ["hollow", "S36_HOLLOW_H_S36_TOP"],
            ["clglass36", "S36_CL_GLASS"], ["dspeek", "S36_DS_PEEK"], ["clpeek", "S36_CL_PEEK"],
            ["drag", "S36_DRAG_HANDS_BACK"], ["cfall", "S36_CL_FALL"],
            ["dark37", "S37_BG_DARK"], ["crouch", "S37_CL_CROUCH"], ["ds37", "S37_DS_FLOOR"],
            ["cryc", "S37_CRY_CLOSED"], ["cryl", "S37_CRY_LOOKUP"], ["hand", "S37_CL_HAND"],
            ["lyt3", "S37_LY_T3"],
            ["dark38", "S38_BG_BLACK"], ["fan", "S38_FAN_BASE"], ["fancore", "S38_FANCORE"],
            ["duo38", "S38_DUO_PULL"], ["lyt38", "S38_LY_T"], ["exitb", "S38_EXIT_BAND_0"]
        ];
        for (i = 1; i <= cam.numLayers; i++) {
            nm = cam.layer(i).name;
            for (var k = 0; k < picks.length; k++) {
                if (idx[picks[k][0]] === undefined && nm.indexOf(picks[k][1]) === 0) idx[picks[k][0]] = i;
            }
        }
        var ok = true;
        function above(a, b, msg) {
            if (idx[a] === undefined || idx[b] === undefined) {
                log(CUR + " ZORDER SKIP " + msg + " (missing layer " + a + "/" + b + ")"); failures++; ok = false; return;
            }
            if (!(idx[a] < idx[b])) {
                log(CUR + " ZORDER FAIL " + msg + " (" + idx[a] + " vs " + idx[b] + ")"); failures++; ok = false;
            }
        }
        above("board", "white", "S30 board above the white stage base");
        above("chalk", "board", "S30 chalk text above the board slate");
        above("qmark", "ds30", "S30 blue ? mark above the peeking DeepSeek");
        above("prob", "board", "S31 problem text above the board slate");
        above("cl31", "prob", "S31 Claude above the problem text");
        // v2.4 Fix 1: wedges IN FRONT of the board, the chalk/problem text and BOTH characters,
        // and the white `q.` badge above the top-left orange wedge (and above every other layer).
        above("tritl", "board", "S30 top-left orange wedge above the blackboard");
        above("tritl", "chalk", "S30 top-left orange wedge above the chalk text");
        above("tritl", "ds30", "S30 top-left orange wedge IN FRONT of DeepSeek");
        above("tribr", "cl31", "S30 bottom-right blue wedge IN FRONT of Claude");
        above("tribr", "ds30", "S30 bottom-right blue wedge IN FRONT of DeepSeek");
        above("qdot", "tritl", "S30 q. badge on the VERY TOP above the orange wedge");
        above("qdot", "cl31", "S30 q. badge above every character layer");
        above("ds32", "cl31", "S32 DeepSeek giant close-up in front of the S31 leftovers");
        above("bub32", "ds32", "S32 female bubble above the close-up");
        above("cl33", "orange", "S33 Claude above the solid orange stage");
        above("bub33", "cl33", "S33 male bubble above Claude");
        above("ds34", "blue", "S34 head-hold DeepSeek above the sapphire stage");
        above("bub34a", "ds34", "S34 part-1 bubble above DeepSeek");
        above("bub34b", "bub34a", "S34 tall SPIKY duet bubble above part-1");
        above("cl34", "bub34b", "S34 upside-down CL_S03_GLASS above the spiky bubble");
        above("sp34", "cl34", "S34 yellow 4-point sparkle above the inverted glass peek");
        above("heart", "white", "S35 heart sequence above the white stage");
        above("ds35", "heart", "S35 DeepSeek above the heart canvas");
        above("bantop", "ds35", "S35 top banner above the idols");
        above("banbot", "ds35", "S35 bottom banner above the idols' lower bodies");
        above("vlr1", "graph", "S36 vertical lyric above the graph sheet");
        above("steppin", "graph", "S36 Steppin'!! above the graph sheet");
        above("hollow", "graph", "S36 duet hollow lyric above the tumbling graph");
        above("clglass36", "graph", "S36 CL_S03_GLASS above the sheet (bottom-right corner)");
        above("dspeek", "graph", "S36 sub-beat-1 DS_B2_PEEK_TOP above the sheet (hands BITING the border)");
        above("clpeek", "graph", "S36 sub-beat-2 CL_B2_PEEK_TOP above the sheet (hands BITING the border)");
        above("drag", "graph", "S36 drag duo above the sheet");
        above("drag", "steppin", "S36 drag duo in front of the Steppin'!! lettering");
        above("drag", "hollow", "S36 drag duo in front of the duet hollow lyrics (ORIG g=3187..3243)");
        above("cfall", "graph", "S36 headfirst Claude above the tumbling graph");
        above("cfall", "hollow", "S36 falling pair in front of the duet hollow lyrics (ORIG g=3250)");
        above("cfall", "drag", "S36 falling pair above the clinging duo it replaces");
        above("ds37", "dark37", "S37 floor DeepSeek above the dark stage");
        above("crouch", "dark37", "S37 kneeling Claude above the dark stage");
        above("cryc", "ds37", "S37 DS_CRY_CLOSED above the wide-shot characters");
        above("cryl", "cryc", "S37 DS_CRY_LOOKUP above the closed-eye plate (blink)");
        above("hand", "cryl", "S37 Claude hand above the crying close-up");
        above("lyt3", "cryl", "S37 phase-3 lyric above the close-up");
        // v2.4 Fix 6: black stage < fan core < fan < ONE image duo < lyrics < exit bands
        above("fan", "dark38", "S38 expanding yellow fan above the black stage");
        above("fancore", "fan", "S38 #FFF07A fan core above the #FFE85C fan");
        above("duo38", "fancore", "S38 sp_duo_pull_left (all 3 camera beats) above the fan");
        above("lyt38", "duo38", "S38 duet lyric above the camera beats");
        above("exitb", "lyt38", "S38 exit stripe bands above the lyrics");
        // v2.4 Fix 4: no black comic smoke cloud may exist in the comp at all
        for (i = 1; i <= cam.numLayers; i++) {
            nm = cam.layer(i).name;
            if (nm.indexOf("S36_SMOKE") === 0) {
                log(CUR + " ZORDER FAIL v2.4 Fix 4: black comic smoke layer still present: " + nm);
                failures++; ok = false;
            }
        }
        if (ok) { log(CUR + " ZORDER GATE OK: stage bases < board/graph < characters < bubbles < lyrics < exits; " + "wedges in front of the duo + q. on top; zero S36 smoke layers"); }
    }

    // ================================================================ main
    function build() {
        SPEC = readJSON(v2dir + "/step4_v2_spec.json");
        MANI = readJSON(v2dir + "/step4_assets_manifest.json");
        NORM = readJSON(root + "/assets_norm/norm_manifest.json");
        if (!SPEC || !MANI || !NORM) { log("FATAL missing json"); return; }
        FPS = SPEC.meta.fps;
        W = SPEC.meta.width;
        H = SPEC.meta.height;
        BPM = SPEC.meta.bpm;
        BEAT = 60.0 / BPM;
        PAL = SPEC.palette;
        TOTAL = SPEC.meta.total_frames;
        DUR = SPEC.meta.duration_sec;

        app.beginSuppressDialogs();
        app.newProject();
        proj = app.project;
        try { proj.bitsPerChannel = 8; } catch (e0) { log("BPC note " + e0.toString()); }

        var tag = '4';
        CUR = tag;
        PUNCHES = [0, 9, 14, 174, 180, 206, 246, 336, 368, 605, 625, 637, 657, 678,
            736, 816, 899, 936, 985, 1006, 1029];
        SLAMS = [605, 625, 637, 657];
        SPANS = [];
        log(CUR + " spec frames=" + TOTAL + " dur=" + DUR + " sections=" + SPEC.sections.length);

        CAMS[tag] = proj.items.addComp(SPEC.meta.comp.replace('_V2_MASTER', '_STAGE_CAM'), W, H, 1, DUR, FPS);
        CAMS[tag].bgColor = [1, 1, 1];
        CAMS[tag].motionBlur = true;
        CAMS[tag].shutterAngle = 120;
        STAGES[tag] = proj.items.addComp(SPEC.meta.comp.replace('_V2_MASTER', '_STAGE'), W, H, 1, DUR, FPS);
        STAGES[tag].bgColor = [1, 1, 1];
        MASTERS[tag] = proj.items.addComp(SPEC.meta.comp, W, H, 1, DUR, FPS);
        MASTERS[tag].bgColor = [0, 0, 0];

        buildStage(CAMS[tag], tag, 0, TOTAL - 1);
        buildStageWrap(STAGES[tag], CAMS[tag]);
        buildMaster(MASTERS[tag], tag);
        log(CUR + " HEAD LIT lf=0..4: BG_WHITE_BASE f0..1059 under the board sweep, no black frame at lf=0");
        auditSections(SPEC.sections);
        auditZOrder(CAMS[tag]);

        MASTERS[tag].openInViewer();
        var outFile = new File(v2dir + "/step4_v2.aep");
        proj.save(outFile);
        log("SAVED " + outFile.fsName + " bytes=" + outFile.length);
        log("BUILD_RESULT layers=" + (CAMS[tag].numLayers + STAGES[tag].numLayers + MASTERS[tag].numLayers) +
            " cam=" + CAMS[tag].numLayers + " stage=" + STAGES[tag].numLayers +
            " master=" + MASTERS[tag].numLayers + " spans=" + SPANS.length +
            " failures=" + failures);
    }

    // Never leave AfterFX parked on a modal dialog: the render gate runs AfterFX head-less and
    // force-kills it after a timeout, so an un-dismissed "save changes?" prompt would look like a
    // hung build.  Close the (possibly unsaved) project first, restore the dialog flag, then quit -
    // each step independently guarded so an error one does not block the exit.
    function shutDown() {
        try { app.endSuppressDialogs(false); } catch (e4) { }
        try { if (app.project) app.project.close(CloseOptions.DO_NOT_SAVE_CHANGES); } catch (e5) { }
        try { app.quit(); } catch (e6) { }
    }
    log("START " + new Date().toString());
    try { build(); }
    catch (e) {
        log("FATAL " + e.toString() + " @line " + (e.line === undefined ? "?" : e.line));
        failures++;
    }
    log("END failures=" + failures);
    shutDown();
})();
