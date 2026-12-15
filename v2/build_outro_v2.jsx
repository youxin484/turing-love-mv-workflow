// build_outro_v2.jsx - After Effects 2022 project builder for Turing Love v2, Step 5B Outro
// Run: "<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe" -r "<repo>\v2\build_outro_v2.jsx"
//
// Reads  v2/outro_v2_spec.json            (authoritative frame-locked outro spec, g 4566..5298)
//        v2/outro_assets_manifest.json     (2x plates + iris face-centre probes)
//        assets_norm/norm_manifest.json    (sprite anchors / visible sizes)
//
// Builds ONE comp, OUTRO_V2_MASTER (1920x1080, 733 f, 24 fps, 30.541667 s):
//
//   Section 1  lf   0..329  pure white stage, 4 beats
//     B1  lf   0.. 83  Claude solo (warm orange)      + giant 'prove it!' plate + SOLID Gemini / ChatGPT cameos + callouts
//                                                      + top lyric 1 (lf 46)
//     B2  lf  84..169  DeepSeek solo (sapphire)       + giant + Euler / Fermat bottom cameos
//                                                      + top lyric 2 (lf 126)
//     B3  lf 170..249  duo (DS left / CL right)       + duet giant + 2 bottom cameos
//                                                      + top lyric 3 (lf 206)
//     B4  lf 250..329  duo finale: duet giant + 4 bottom cameos (Gemini/Pythagoras/Riemann/ChatGPT)
//                      + 4-frame comic explosions lf 280..295 + top lyric 4 Q.E.D. (lf 290)
//                      + ecstatic open-smile poses + dual-colour heart burst lf 298..322
//                      + GIANT HERO dual-colour heart lf 296..322 (peak lf 306..314)
//   Section 2  lf 330..732  green chalkboard
//     2A lf 330..409   board pops in, ONE bold vertical Chinese chalk title 图灵之爱 written
//                      top->bottom (lf 330..362) + vertical crisp-white chalk credits
//                      DeepSeek娘 (left, sapphire rim) / Claude娘 (right, orange rim),
//                      duo pops up in front (lf 350)
//     2B lf 416..489   DS sitting bottom-left + Claude hanging upside-down with the flask
//                      top-right (100 % visible from lf 420), explosions + sparkles 440..468
//     2C lf 486..529   chalk formula heart / x / flask pops on the beat (486 / 496 / 506)
//     2D lf 530..669   happy duo sway in front of the formula, explosions lf 610..628,
//                      giant dual-colour heart burst lf 628..669 + GIANT HERO heart
//                      lf 630..656 (peak lf 638..646) + beaming poses
//     2E lf 670..732   SMOOTH NATIVE AE VECTOR DOUBLE-CIRCLE IRIS: one white shape layer with
//                      two true vector ellipses at the two measured face centres drives an
//                      ALPHA_INVERTED track matte on a pure black solid, so black covers
//                      everything OUTSIDE the two crisp circles.  Radius curve matched to the
//                      original MV frame-for-frame: r 1350 (lf 662) -> 460 (lf 670, the closing
//                      figure-8 framing both characters) -> 195 (lf 680) -> hold (lf 692) ->
//                      125 (lf 700) -> 0 (lf 708) -> pure #000000 hold to lf 732.
//
// AE 2022 scripting notes for this install (probed by the Chorus 1 builder, do not "fix"):
//   * leaf transform properties resolve by DISPLAY NAME ("Position", "Rotation", ...);
//     their ADBE matchNames return null.  PropertyGroups do resolve by matchName.
//   * mask path / feather have no resolvable name -> accessed by property INDEX (1 / 2).
//   * reading .value throws in this build, so the builder only ever writes.
#target aftereffects
(function () {
    var scriptFile = new File($.fileName);
    var v2dir = scriptFile.parent.fsName;
    var root = scriptFile.parent.parent.fsName;
    var logPath = v2dir + "/build_outro_v2_log.txt";
    var opened = false, failures = 0, proj = null;
    var FPS = 24, TOTAL = 733, DUR = 733 / 24, W = 1920, H = 1080;
    var BPM = 142, BEAT = 60.0 / 142.0;
    var SPEC = null, MAN = null, NORM = null;
    var N_GIANT = 0, N_LY = 0, N_CAL = 0, N_CH = 0, N_CAM = 0, N_BOOM = 0, N_HEART = 0,
        N_SPARK = 0, N_CHALK = 0, N_HERO = 0;
    var IRIS = { ds: null, cl: null, r: [] };
    var FREEZE = 628;                    // characters stop bouncing here -> iris stays centred
    var RANKS = [];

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
        try {
            var it = proj.importFile(new ImportOptions(f));
            cache[rel] = it;
            return it;
        } catch (e) { log("IMPORT FAIL " + rel + " :: " + e.toString()); return null; }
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
    function span(lyr, f0, f1) {
        lyr.inPoint = f0 / FPS;
        lyr.outPoint = Math.min(DUR, (f1 + 1) / FPS);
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
    function addStroke(g, width, color) {
        var st = gcontents(g).addProperty("ADBE Vector Graphic - Stroke");
        st.property("Stroke Width").setValue(width);
        var c = st.property("Color");
        c.setValue(color);
        return c;
    }
    function addFill(g, color) {
        var fl = gcontents(g).addProperty("ADBE Vector Graphic - Fill");
        var c = fl.property("Color");
        c.setValue(color);
        return c;
    }

    // ---------------------------------------------------------------- plate helper
    function plate(comp, key, x, y, sc, name) {
        var a = (MAN.plates) ? MAN.plates[key] : null;
        if (!a) { log("NO PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = name ? name : key;
        l.motionBlur = true;
        setVal(l, "Anchor Point", [a.w / 2, a.h / 2]);
        setVal(l, "Position", [x, y]);
        setVal(l, "Scale", [sc, sc]);
        return l;
    }
    function mark(l, rank) {
        if (!l) return;
        RANKS.push([l.name, rank]);
    }

    // ================================================================ 0. background
    function buildBackground(comp) {
        comp.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);
        RANKS.push(["BG_WHITE", 10]);

        // two very soft palette blobs (18 % opacity) so the white stage is not dead flat
        var blobs = [["BG_BLOB_O", hex("#FF7A2F"), [1430, 320], 980],
                     ["BG_BLOB_B", hex("#2D6BFF"), [420, 830], 880]];
        for (var i = 0; i < blobs.length; i++) {
            var b = blobs[i];
            var l = shapeLayer(comp, b[0], [0, 0], b[2]);
            l.motionBlur = true;
            setVal(l, "Opacity", 13);
            var g = vgroup(l, "BLOB");
            addEllipse(g, [b[3], b[3]], [0, 0]);
            addFill(g, b[1]);
            P(l, "Position").expression =
                "value + [26*Math.sin(time*0.23+" + i + "), 18*Math.cos(time*0.19+" + (i + 1) + ")];";
            RANKS.push([b[0], 11]);
        }
        log("BG: white plate + 2 soft palette blobs (13 % opacity)");
    }

    // ================================================================ 1. giant proof plate
    function buildGiant(comp) {
        var G = SPEC.giant_keys;
        for (var i = 0; i < G.length; i++) {
            var e = G[i];
            var l = plate(comp, e.plate, e.pos[0], e.pos[1], e.scale, "GIANT_" + e.plate);
            if (!l) continue;
            if (e.lf0 <= 0) {
                l.motionBlur = false;
                setVal(l, "Opacity", 100);
                keys(P(l, "Scale"), [[0, [e.scale * 0.88, e.scale * 0.88]], [4, [e.scale, e.scale]]],
                     true);
                keys(P(l, "Opacity"), [[0, 100], [Math.max(1, e.lf1 - 3), 100], [e.lf1, 0]],
                     false, true);
            } else {
                keys(P(l, "Scale"), [
                    [e.lf0, [e.scale * 0.55, e.scale * 0.55]],
                    [e.lf0 + 3, [e.scale * 1.06, e.scale * 1.06]],
                    [e.lf0 + 6, [e.scale, e.scale]]
                ], true);
                keys(P(l, "Opacity"), [
                    [e.lf0, 0], [e.lf0 + 2, 100],
                    [Math.max(e.lf0 + 3, e.lf1 - 3), 100], [e.lf1, 0]
                ], false, true);
            }
            span(l, e.lf0, e.lf1);
            RANKS.push([l.name, 30]);
            N_GIANT++;
        }
        log("GIANT plates=" + N_GIANT + " (behind the characters)");
    }

    // ================================================================ 2. characters
    function charBounce(lyr, swing, amp) {
        // 142 BPM: one gentle sideways sway per beat + a half-beat vertical bounce.
        // Frozen from FREEZE on so the double-circle iris stays dead-centre.
        P(lyr, "Position").expression =
            "var b=60.0/142.0; var ph=(time % b)/b; var t0=" + FREEZE + "/24; " +
            "if (time >= t0) { value } else { value + [" + swing +
            "*Math.sin(6.283185307*ph), -" + amp + "*(0.5-0.5*Math.cos(12.566370614*ph))]; }";
    }

    function buildCast(comp) {
        var C = SPEC.cast;
        for (var i = 0; i < C.length; i++) {
            var e = C[i];
            var norm = NORM[e.sprite];
            if (!norm) { log("NO NORM " + e.sprite); failures++; continue; }
            var it = imp(norm.file);
            if (!it) { failures++; continue; }
            var l = comp.layers.add(it);
            l.name = "CH_" + e.key;
            setVal(l, "Anchor Point", [norm.anchor[0], norm.anchor[1]]);
            setVal(l, "Position", [e.pos[0], e.pos[1]]);
            if (e.lf0 <= 0) {
                // the slice opens on this character: it must be fully there on frame 0, so no
                // fade-in keys, no motion-blur shutter smear, and only a gentle push-in
                l.motionBlur = false;
                setVal(l, "Opacity", 100);
                keys(P(l, "Scale"), [[0, [e.scale * 0.92, e.scale * 0.92]], [5, [e.scale, e.scale]]],
                     true);
                keys(P(l, "Opacity"), [[0, 100], [e.lf1, 100], [e.lf1 + 1, 0]], false, true);
            } else {
                l.motionBlur = true;
                keys(P(l, "Scale"), [
                    [e.lf0, [e.scale * 0.72, e.scale * 0.72]],
                    [e.lf0 + 4, [e.scale * 1.03, e.scale * 1.03]],
                    [e.lf0 + 7, [e.scale, e.scale]]
                ], true);
                keys(P(l, "Opacity"), [
                    [e.lf0, 0], [e.lf0 + 2, 100],
                    [e.lf1, 100], [e.lf1 + 1, 0]
                ], false, true);
            }
            if (e.bounce) charBounce(l, 5.0, 7.0);
            span(l, e.lf0, e.lf1);
            RANKS.push([l.name, 40]);
            N_CH++;
        }
        log("CHARACTERS=" + N_CH + " (chibi sprites, Rule #8: zero lab coat)");
    }

    // ================================================================ 3. lyrics / callouts
    function buildLyrics(comp) {
        var L = SPEC.lyrics;
        for (var i = 0; i < L.length; i++) {
            var e = L[i];
            var l = plate(comp, e.key, e.pos[0], e.pos[1], 50.0, "LYR_" + e.key);
            if (!l) continue;
            keys(P(l, "Scale"), [
                [e.lf0, [50, 0]],
                [e.lf0 + 1, [50, 27.5]],
                [e.lf0 + 3, [50, 55]],
                [e.lf0 + 5, [50, 50]]
            ], true);
            keys(P(l, "Opacity"), [
                [e.lf0, 0], [e.lf0 + 1, 100],
                [Math.max(e.lf0 + 2, e.lf1 - 2), 100], [e.lf1, 0]
            ], false, true);
            span(l, e.lf0, e.lf1);
            RANKS.push([l.name, 50]);
            N_LY++;
        }
        log("LYRICS=" + N_LY + " top wide plates (orange / sapphire / duet split)");
    }

    function buildCallouts(comp) {
        // v2.13: `\ 证明吧！ /` sits at y 615 (lifted 35 px so it stays completely clear above
        // the enlarged 64 % cameos) and is tilted EXACTLY like the original MV's `\ 証明しよう /`
        // at f=4606: +14 deg (clockwise, sloping down-right) on the LEFT and -14 deg
        // (counter-clockwise) on the RIGHT - i.e. 100 % parallel to the +14 / -14 inward lean of
        // the two bottom-corner cameos (v2.12 had the two signs accidentally flipped).
        // It is ranked 75 (ABOVE CAMEO 70) so it is never hidden behind a cameo body, pops in
        // with the cameos (lf0+1 .. lf0+7), holds razor sharp at 100 % and snaps away with them
        // on the 4-frame retract (lf1-4 .. lf1) - it can never float alone.
        var C = SPEC.callouts;
        for (var i = 0; i < C.length; i++) {
            var e = C[i];
            for (var k = 0; k < 2; k++) {
                var p = (k === 0) ? e.left : e.right;
                var sgn = (k === 0) ? 1 : -1;            // left enters / exits on the left
                var l = plate(comp, e.plate, p[0], p[1], 50.0,
                              "CALLOUT_" + pad(e.lf0, 3) + (k === 0 ? "L" : "R"));
                if (!l) continue;
                var f0 = e.lf0, f1 = e.lf1;
                l.motionBlur = false;                    // razor-sharp on every frame
                keys(P(l, "Rotation"), [
                    [f0, p[2]], [f0 + 4, p[2] * 1.10], [f0 + CAMEO_POP_IN, p[2]],
                    [f1 - CAMEO_POP_OUT, p[2]], [f1, p[2] * 1.18]
                ], true);
                keys(P(l, "Scale"), [
                    [f0 + 1, [0, 0]], [f0 + 4, [56, 56]], [f0 + CAMEO_POP_IN, [50, 50]],
                    [f1 - CAMEO_POP_OUT, [50, 50]], [f1, [18, 18]]
                ], true);
                keys(P(l, "Position"), [
                    [f0 + 1, [p[0] - 90 * sgn, p[1] + 150]],
                    [f0 + 4, [p[0] + 8 * sgn, p[1] - 10]],
                    [f0 + CAMEO_POP_IN, [p[0], p[1]]],
                    [f1 - CAMEO_POP_OUT, [p[0], p[1]]],
                    [f1, [p[0] - 120 * sgn, p[1] + 190]]
                ], true);
                keys(P(l, "Opacity"), [
                    [f0 + 1, 0], [f0 + 2, 100], [f1 - 3, 100], [f1 - 1, 0]
                ], false, true);
                span(l, f0 + 1, f1);
                RANKS.push([l.name, 75]);
                N_CAL++;
                log("  CALLOUT " + l.name + " @" + p[0] + "," + p[1] + " rot " + p[2] +
                    "  pop lf" + (f0 + 1) + ".." + (f0 + CAMEO_POP_IN) + "  hold to lf" +
                    (f1 - CAMEO_POP_OUT) + "  snake-away lf" + (f1 - CAMEO_POP_OUT) + ".." +
                    f1 + "  rank 75 (above CAMEO 70)");
            }
        }
        log("CALLOUTS=" + N_CAL + " slanted callout stickers, synced to the cameos "
            + "(rank 75, motionBlur=false)");
    }

    // ================================================================ 4. bottom cameos
    // v2.13 - ONE tilted corner-cameo engine for all 10 Outro cameos, the EXACT same
    // kinematics as Chorus 1 / Chorus 2:
    //   anchor = BOTTOM-CENTRE [a.w/2, a.h], so the keyframed y IS the plate's bottom-centre
    //   point.  v2.13 lifts the pin PER CAMEO by (w*scale/2)*sin(14) so the HIGHEST (uplifted)
    //   rotated bottom corner still lands at 1094 -> 0.0 px white gap above y = 1080 on BOTH
    //   rotated bottom corners (v2.12 pinned everything at 1104 and left a 20..30 px white
    //   triangle above the frame edge on the outer corner).
    //   position  hidden off the bottom corner -> 4f gentle inward overshoot -> 7f settle ->
    //             13f crisp solid hold -> 4f FAST TILTED RETRACT back off the corner
    //   rotation  26 deg -> 12 deg (settle bounce) -> 14 deg (hold) -> 28 deg (tilt out)
    //   opacity   0 -> 100 one frame in -> 100 % solid -> 0 on the last two frames
    //   motionBlur = false -> 100 % crisp and vivid, never a translucent streak.
    var CAMEO_POP_IN = 7, CAMEO_POP_OUT = 4;          // 7f emergence (old 6f), 4f retract
    var CAMEO_HIT_X = 10, CAMEO_HIT_Y = -16;          // 4f inward overshoot
    var CAMEO_BACK_X = 240, CAMEO_BACK_Y = 400;       // 4f fast retract
    var CAMEO_TILT = { hidden: 26, out: 14, retract: 28, bounce: 12 };
    var CAMEO_LOG = [];

    function buildCameos(comp) {
        var C = SPEC.cameos, edgeOver = SPEC.cameo_geom.edge_over;
        var popN = SPEC.cameo_geom.pop_frames;
        if (popN !== CAMEO_POP_IN) {
            log("CAMEO GEOM FAIL: cameo_geom.pop_frames=" + popN + ", engine wants " +
                CAMEO_POP_IN);
            failures++;
        }
        for (var i = 0; i < C.length; i++) {
            var e = C[i];
            if (e.plate === "POP_Q" || e.plate === "POP_A") {
                log("CAMEO FAIL " + e.plate + ": the hollow letter sprite is GONE in v2.12 - " +
                    "use the SOLID CHEER_GEMINI / CHEER_CHATGPT chibi plates");
                failures++;
                continue;
            }
            var a = MAN.plates[e.plate];
            if (!a) { log("NO CAMEO PLATE " + e.plate); failures++; continue; }
            var solid = (a.center_transparent_pct === undefined) ? -1 : a.center_transparent_pct;
            if (solid !== 0) {
                log("CAMEO FAIL " + e.plate + ": plate centre transparent " + solid +
                    " % - every cameo must be a SOLID opaque sprite (ZERO hollow cut-out)");
                failures++;
            }
            var sx = (e.x >= W / 2) ? -1 : 1;
            if (Math.abs(e.tilt) !== CAMEO_TILT.out) {
                log("CAMEO FAIL " + e.plate + ": tilt " + e.tilt + " != " + (CAMEO_TILT.out * sx));
                failures++;
            }
            var k = e.scale / 100.0;
            var wd = a.w * k, hd = a.h * k;
            // v2.13 ZERO-GAP pin: rotating wd by 14 deg about the bottom-centre anchor lifts
            // the OUTER bottom corner by (wd/2)*sin(14).  Pin the plate that much LOWER so the
            // HIGHEST rotated bottom corner still lands >= 1080 + edgeOver -> 0 px white gap
            // under BOTH rotated bottom corners (v2.12 pinned every cameo at 1104 and left a
            // 20..30 px white triangle on the outside corner).
            var RAD_OUT = Math.abs(CAMEO_TILT.out) * Math.PI / 180.0;
            var uplift = (wd / 2.0) * Math.sin(RAD_OUT);
            var cx = e.x, cy = Math.ceil(H + uplift + edgeOver);   // bottom-centre pin
            var f0 = e.lf0, f1 = e.lf1;
            var l = plate(comp, e.plate, cx, cy, e.scale,
                          "CAMEO_" + pad(f0, 3) + "_" + i + "_" + e.plate);
            if (!l) continue;
            l.motionBlur = false;                             // v2.12: 100 % crisp and solid
            setVal(l, "Anchor Point", [a.w / 2, a.h]);
            setVal(l, "Scale", [e.scale, e.scale]);
            setVal(l, "Rotation", CAMEO_TILT.hidden * sx);
            keys(P(l, "Position"), [
                [f0, [cx - 220 * sx, cy + 380]],
                [f0 + 4, [cx + CAMEO_HIT_X * sx, cy + CAMEO_HIT_Y]],
                [f0 + CAMEO_POP_IN, [cx, cy]],
                [f1 - CAMEO_POP_OUT, [cx, cy]],
                [f1, [cx - CAMEO_BACK_X * sx, cy + CAMEO_BACK_Y]]
            ], true);
            keys(P(l, "Rotation"), [
                [f0, CAMEO_TILT.hidden * sx],
                [f0 + 4, CAMEO_TILT.bounce * sx],
                [f0 + CAMEO_POP_IN, CAMEO_TILT.out * sx],
                [f1 - CAMEO_POP_OUT, CAMEO_TILT.out * sx],
                [f1, CAMEO_TILT.retract * sx]
            ], true);
            keys(P(l, "Opacity"), [
                [f0, 0], [f0 + 1, 100], [f1 - 2, 100], [f1, 0]
            ], false, true);
            span(l, f0, f1);
            RANKS.push([l.name, 70]);
            N_CAM++;
            var rad = Math.abs(CAMEO_TILT.out) * Math.PI / 180.0;
            var highest = cy - (wd / 2.0) * Math.sin(rad);
            var lowest = cy + (wd / 2.0) * Math.sin(rad);
            CAMEO_LOG.push({ id: l.name, plate: e.plate, x: cx, y: cy, w: a.w, h: a.h,
                             scale: e.scale, sx: sx, f0: f0, f1: f1, popN: popN,
                             mb: l.motionBlur, retract: true, highest: highest, lowest: lowest,
                             uplift: uplift, cy: cy, solid: solid });
            log("  CAMEO " + e.plate + " tilt " + e.tilt + "  scale " + e.scale +
                "  bottom-centre [" + Math.round(cx) + "," + Math.round(cy) + "]  " +
                "uplift " + (Math.round(uplift * 10) / 10) + "  rotated bottom corners y " +
                (Math.round(highest * 10) / 10) + ".." + (Math.round(lowest * 10) / 10) +
                "  (frame 1080, gap " + (Math.round((highest - H) * 10) / 10) + " px, " +
                "BOTH corners >= 1080)  " + (f1 - f0) + "f window" +
                "  pop " + CAMEO_POP_IN + "f / retract " + CAMEO_POP_OUT + "f  motionBlur=false");
        }
        log("CAMEOS=" + N_CAM + " solid chibi plates, per-cameo zero-gap bottom-centre pin, " +
            "7f pop -> 13f hold -> 4f fast tilted retract, every HIGHEST rotated corner >= 1080");
    }

    // ================================================================ 5. 4-frame explosions
    function buildBooms(comp) {
        var B = SPEC.booms;
        for (var i = 0; i < B.length; i++) {
            var b = B[i];
            var n = b.f1 - b.f0 + 1;
            var chunk = Math.max(1, Math.round(n / 4.0));
            for (var s = 0; s < 4; s++) {
                var f0 = b.f0 + s * chunk;
                if (f0 > b.f1) break;
                var f1 = Math.min(b.f1, f0 + chunk - 1);
                for (var j = 0; j < b.spots.length; j++) {
                    var sp = b.spots[j];
                    var key = (sp[3] === "ds" ? "BOOM_DS_" : "BOOM_CL_") + (s + 1);
                    var l = plate(comp, key, sp[0], sp[1], sp[2],
                                  "BOOM_" + pad(b.f0, 3) + "_" + j + "_S" + (s + 1));
                    if (!l) continue;
                    l.motionBlur = true;
                    keys(P(l, "Scale"), [
                        [f0, [sp[2] * 0.55, sp[2] * 0.55]],
                        [f0 + 1, [sp[2] * 1.14, sp[2] * 1.14]],
                        [f1, [sp[2] * (1.0 + 0.05 * s), sp[2] * (1.0 + 0.05 * s)]]
                    ], true);
                    keys(P(l, "Rotation"), [
                        [f0, (s % 2 === 0 ? -6 : 5) * (j + 1)],
                        [f1, (s % 2 === 0 ? 7 : -6) * (j + 1)]
                    ], true);
                    keys(P(l, "Opacity"), [
                        [f0, 0], [f0 + 1, 100], [f1, 100]
                    ], false, true);
                    span(l, f0, f1);
                    RANKS.push([l.name, 80]);
                    N_BOOM++;
                }
            }
            log("  BOOM window lf " + b.f0 + ".." + b.f1 + "  chunk=" + chunk +
                " frames/stage x 4 stages x " + b.spots.length + " characters");
        }
        log("BOOMS=" + N_BOOM + " layers (4-frame comic explosion stages)");
    }

    // ================================================================ 6. heart bursts
    function buildBursts(comp) {
        var B = SPEC.bursts;
        for (var i = 0; i < B.length; i++) {
            var b = B[i];
            var fan = b.fan ? b.fan : [-90, -90];
            for (var j = 0; j < b.n; j++) {
                var key = (j % 2 === 0) ? "HEART_ORANGE" : "HEART_BLUE";
                var ang = fan[0] + (fan[1] - fan[0]) * (b.n > 1 ? j / (b.n - 1.0) : 0.5);
                var rad = ang * Math.PI / 180.0;
                var x0 = b.cx + Math.cos(rad) * b.r0;
                var y0 = b.cy + Math.sin(rad) * b.r0 * 0.78;
                var x1 = b.cx + Math.cos(rad) * b.r1;
                var y1 = b.cy + Math.sin(rad) * b.r1 * 0.78;
                var l = plate(comp, key, x0, y0, b.s0, "HEART_" + pad(b.f0, 3) + "_" + pad(j, 2));
                if (!l) continue;
                l.motionBlur = true;
                keys(P(l, "Position"), [
                    [b.f0, [x0, y0]],
                    [b.f1 - 3, [(x0 + x1) / 2.0, (y0 + y1) / 2.0]],
                    [b.f1, [x1, y1]]
                ], true);
                keys(P(l, "Scale"), [
                    [b.f0, [b.s0 * 0.15, b.s0 * 0.15]],
                    [b.f0 + 3, [b.s0, b.s0]],
                    [b.f1 - 5, [b.s1, b.s1]],
                    [b.f1, [b.s1 * 0.82, b.s1 * 0.82]]
                ], true);
                keys(P(l, "Rotation"), [
                    [b.f0, -b.spin * 0.5 + j * 9], [b.f1, b.spin * 0.5 + j * 9]
                ], true);
                keys(P(l, "Opacity"), [
                    [b.f0, 0], [b.f0 + 2, 100],
                    [b.f1 - 4, 100], [b.f1, 0]
                ], true);
                span(l, b.f0, b.f1);
                RANKS.push([l.name, 90]);
                N_HEART++;
            }
            for (var k = 0; k < b.spark; k++) {
                var sa = (360.0 / b.spark) * k + 18;
                var sr = sa * Math.PI / 180.0;
                var sx = b.cx + Math.cos(sr) * b.r1 * 0.92;
                var sy = b.cy + Math.sin(sr) * b.r1 * 0.72;
                var sl = plate(comp, "SPARK_GOLD", sx, sy, 22.0,
                               "SPARK_" + pad(b.f0, 3) + "_" + pad(k, 2));
                if (!sl) continue;
                keys(P(sl, "Scale"), [
                    [b.f0 + 2, [0, 0]], [b.f0 + 5, [34, 34]], [b.f0 + 10, [22, 22]],
                    [b.f1, [0, 0]]
                ], true);
                keys(P(sl, "Rotation"), [[b.f0, 0], [b.f1, 135]], true);
                keys(P(sl, "Opacity"), [
                    [b.f0 + 2, 0], [b.f0 + 4, 100], [b.f1 - 3, 100], [b.f1, 0]
                ], true);
                span(sl, b.f0 + 2, b.f1);
                RANKS.push([sl.name, 90]);
                N_SPARK++;
            }
            log("  BURST lf " + b.f0 + ".." + b.f1 + "  " + b.n + " hearts (orange|blue) + " +
                b.spark + " gold sparkles from [" + b.cx + "," + b.cy + "]");
        }
        log("BURST layers: hearts=" + N_HEART + " sparkles=" + N_SPARK + " (ZERO PINK)");
    }

    // ================================================================ 6b. giant hero heart
    // Fix 3: ONE giant dual-colour hero heart (left sapphire | right warm orange, white rim +
    // speculars, ZERO PINK) pops in the centre between the two characters, scale
    // 0 % -> 115 % -> 100 % (held over the whole peak window) -> burst-fade.
    function buildHeroHearts(comp) {
        var HH = SPEC.hero_hearts || [];
        for (var i = 0; i < HH.length; i++) {
            var e = HH[i];
            var l = plate(comp, e.plate, e.pos[0], e.pos[1], e.scale,
                          "HEART_HERO_" + pad(e.f0, 3));
            if (!l) continue;
            l.motionBlur = true;
            var s = e.scale, pk = e.peak;
            keys(P(l, "Scale"), [
                [e.f0, [0, 0]],
                [e.f0 + 3, [s * 1.15, s * 1.15]],
                [e.f0 + 7, [s, s]],
                [pk[1], [s, s]],
                [e.f1, [s * (e.burst / 100.0), s * (e.burst / 100.0)]]
            ], true);
            keys(P(l, "Rotation"), [
                [e.f0, -4], [e.f0 + 7, 0], [pk[1], 0], [e.f1, 5]
            ], true);
            keys(P(l, "Opacity"), [
                [e.f0, 0], [e.f0 + 1, 100],
                [Math.max(e.f0 + 2, e.f1 - 4), 100], [e.f1, 0]
            ], false, true);
            span(l, e.f0, e.f1);
            RANKS.push([l.name, 90]);
            N_HERO++;
            log("  HERO HEART lf " + e.f0 + ".." + e.f1 + " peak lf " + pk[0] + ".." + pk[1] +
                " (g " + e.orig_g[0] + ".." + e.orig_g[1] + ") at [" + e.pos[0] + "," +
                e.pos[1] + "] @" + e.scale + "% 0%->115%->100%->" + e.burst + "% burst-fade");
        }
        log("HERO HEARTS=" + N_HERO + " giant dual-colour centre punch plates");
    }

    // ================================================================ 7. chalkboard
    function animWipe(lyr, f0, f1, w, h, dir) {
        // rectangular mask swept 0 -> full: dir "x" = column by column (left to right),
        // dir "y" = row by row (top to bottom, i.e. chalk writing down a vertical column)
        var mp = null;
        try { mp = lyr.property("ADBE Mask Parade").addProperty("ADBE Mask Atom"); }
        catch (e) { log("MASK ADD FAIL " + lyr.name + " :: " + e.toString()); failures++; return false; }
        mp.maskMode = MaskMode.ADD;
        var pathProp = null, feather = null;
        try { pathProp = mp.property(1); feather = mp.property(2); }
        catch (e2) { log("MASK PROP FAIL " + lyr.name + " :: " + e2.toString()); failures++; return false; }
        try { feather.setValue([0, 0]); } catch (e3) {}
        function verts(v) {
            if (dir === "y") return [[0, 0], [w, 0], [w, v], [0, v]];
            return [[0, 0], [v, 0], [v, h], [0, h]];
        }
        var full = (dir === "y") ? h : w;
        var steps = [[f0, 2], [Math.round(f0 + (f1 - f0) * 0.55), Math.round(full * 0.62)], [f1, full]];
        var ok = true;
        for (var i = 0; i < steps.length; i++) {
            var sh = new Shape();
            sh.vertices = verts(steps[i][1]);
            sh.closed = true;
            sh.inTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
            sh.outTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
            try { pathProp.setValueAtTime(steps[i][0] / FPS, sh); }
            catch (e4) { log("MASK KF FAIL " + lyr.name + " @f" + steps[i][0] + " :: " + e4.toString()); failures++; ok = false; }
        }
        if (ok) {
            try {
                for (var k = 1; k <= pathProp.numKeys; k++) {
                    pathProp.setInterpolationTypeAtKey(k, KeyframeInterpolationType.LINEAR,
                                                       KeyframeInterpolationType.LINEAR);
                }
            } catch (e5) { log("MASK LIN FAIL " + lyr.name + " :: " + e5.toString()); failures++; }
        }
        return ok;
    }

    function buildChalk(comp) {
        // ---- board (opaque on its very first frame: a section boundary must never be blank)
        var bd = SPEC.board;
        var bl = plate(comp, "BOARD5", bd.pos[0], bd.pos[1], bd.scale, "BOARD5");
        if (bl) {
            // the board is the first frame of section 2 -> no fade, no shutter smear
            bl.motionBlur = false;
            setVal(bl, "Opacity", 100);
            keys(P(bl, "Scale"), [
                [bd.lf0, [bd.scale * 0.86, bd.scale * 0.86]],
                [bd.lf0 + 4, [bd.scale * 1.02, bd.scale * 1.02]],
                [bd.lf0 + 7, [bd.scale, bd.scale]]
            ], true);
            keys(P(bl, "Opacity"), [[bd.lf0, 100]], false, true);
            span(bl, bd.lf0, bd.lf1);
            RANKS.push([bl.name, 20]);
            log("BOARD5 popped at lf " + bd.lf0 + " @" + bd.scale + "% [white margin stage]");
        }

        // ---- chalk title: two VERTICAL columns, revealed one column at a time, each writing
        //      top -> bottom (native AE mask wipe), centred in the free gap between the cast
        var tl0 = SPEC.chalk.title;
        for (var ti = 0; ti < tl0.length; ti++) {
            var t = tl0[ti];
            var ta = MAN.plates[t.plate];
            var tl = plate(comp, t.plate, t.pos[0], t.pos[1], t.scale, t.plate);
            if (!tl) continue;
            keys(P(tl, "Opacity"), [
                [t.lf0, 0], [t.lf0 + 1, 100],
                [Math.max(t.lf0 + 2, t.lf1 - 3), 100], [t.lf1, 0]
            ], false, true);
            keys(P(tl, "Scale"), [[t.lf0, [t.scale, t.scale]], [t.lf1, [t.scale, t.scale]]], false);
            var okw = ta ? animWipe(tl, t.reveal[0], t.reveal[1], ta.w, ta.h, "y") : false;
            span(tl, t.lf0, t.lf1);
            RANKS.push([tl.name, 21]);
            N_CHALK++;
            log("CHALK title column " + t.plate + " at [" + t.pos[0] + "," + t.pos[1] +
                "] reveal lf " + t.reveal[0] + ".." + t.reveal[1] + " top->bottom (" +
                (okw ? "OK" : "FAILED") + ")");
        }

        // ---- vertical chalk credits
        var cr = SPEC.chalk.credits;
        for (var i = 0; i < cr.length; i++) {
            var e = cr[i];
            var a = MAN.plates[e.plate];
            var l = plate(comp, e.plate, e.pos[0], e.pos[1], e.scale, e.plate);
            if (!l) continue;
            l.motionBlur = true;
            keys(P(l, "Opacity"), [
                [e.lf0, 0], [e.lf0 + 1, 100],
                [Math.max(e.lf0 + 2, e.lf1 - 3), 100], [e.lf1, 0]
            ], false, true);
            if (a) animWipe(l, e.lf0, e.lf0 + 16, a.w, a.h, "y");
            span(l, e.lf0, e.lf1);
            RANKS.push([l.name, 21]);
            N_CHALK++;
            log("CHALK credit " + e.plate + " at [" + e.pos[0] + "," + e.pos[1] + "] lf " + e.lf0);
        }

        // ---- chalk formula symbols on the beat
        var sy = SPEC.chalk.symbols;
        for (var j = 0; j < sy.length; j++) {
            var s = sy[j];
            var sl = plate(comp, s.plate, s.pos[0], s.pos[1], s.scale, s.plate);
            if (!sl) continue;
            keys(P(sl, "Scale"), [
                [s.lf, [s.scale * 0.35, s.scale * 0.35]],
                [s.lf + 2, [s.scale * 1.12, s.scale * 1.12]],
                [s.lf + 5, [s.scale, s.scale]]
            ], true);
            keys(P(sl, "Opacity"), [[s.lf, 0], [s.lf + 1, 100]], false, true);
            span(sl, s.lf, SPEC.board.lf1);
            RANKS.push([sl.name, 22]);
            N_CHALK++;
            log("CHALK symbol " + s.plate + " pops lf " + s.lf + " at [" + s.pos[0] + "," +
                s.pos[1] + "] @" + s.scale + "%");
        }
        log("CHALK layer count=" + N_CHALK);
    }

    // ================================================================ 8. the iris
    function buildIris(comp) {
        var sp = SPEC.iris;
        var CAST = {};
        for (var i = 0; i < SPEC.cast.length; i++) CAST[SPEC.cast[i].key] = SPEC.cast[i];
        var sides = ["ds", "cl"];
        for (var s = 0; s < sides.length; s++) {
            var side = sides[s];
            var c = CAST[sp.sprites[s]];
            if (!c) { log("NO IRIS CAST " + sp.sprites[s]); failures++; continue; }
            var norm = NORM[c.sprite];
            var f = MAN.iris_faces ? MAN.iris_faces[c.sprite] : null;
            if (!norm || !f) { log("NO IRIS FACE " + c.sprite); failures++; continue; }
            var k = c.scale / 100.0;
            var cx = c.pos[0] + (f.cx - norm.anchor[0]) * k;
            var cy = c.pos[1] + (f.cy - norm.anchor[1]) * k;
            IRIS[side] = [cx, cy];
            log("IRIS FACE " + side + " sprite=" + c.sprite + " sprite-face (" + f.cx + "," + f.cy +
                ") anchor (" + norm.anchor[0] + "," + norm.anchor[1] + ") scale " + c.scale +
                "% -> comp circle centre [" + (Math.round(cx * 10) / 10) + ", " +
                (Math.round(cy * 10) / 10) + "]");
        }
        if (!IRIS.ds || !IRIS.cl) { log("IRIS ABORT: missing face centre"); failures++; return; }

        // ---- pure black overlay (the matted layer must be created FIRST so the matte can sit
        //      DIRECTLY above it in the layer stack)
        var black = comp.layers.addSolid([0, 0, 0], "IRIS_BLACK", W, H, 1, DUR);
        span(black, 0, TOTAL - 1);

        // ---- matte: ONE white shape layer, TWO true vector ellipses (native AE vectors)
        var m = comp.layers.addShape();
        m.name = "IRIS_MATTE";
        setVal(m, "Anchor Point", [0, 0]);
        setVal(m, "Position", [0, 0]);
        var groups = ["DS", "CL"];
        for (var g = 0; g < groups.length; g++) {
            var ctr = (g === 0) ? IRIS.ds : IRIS.cl;
            var grp = vgroup(m, "IRIS_" + groups[g]);
            addEllipse(grp, [2700, 2700], ctr);
            addFill(grp, [1, 1, 1]);
            var kfs = [];
            for (var q = 0; q < sp.r_keys.length; q++) {
                var rr = sp.r_keys[q][1] * 2.0;      // AE ellipse Size == [2r, 2r]
                kfs.push([sp.r_keys[q][0], [rr, rr]]);
            }
            // IRON RULE: never reuse a cached vector handle across addProperty() calls.
            // Structure first (ellipse + fill), then RE-WALK the handles by index.
            var el2 = null;
            try { el2 = grp.property("ADBE Vectors Group").property(1); }
            catch (e8) { log("ELLIPSE REWALK FAIL " + groups[g] + " :: " + e8.toString()); failures++; }
            if (!el2) continue;
            var szProp = el2.property("Size");
            keys(szProp, kfs, true);
            log("IRIS_MATTE ellipse " + groups[g] + " centre [" + ctr[0] + ", " + ctr[1] +
                "]  Size keys " + kfs.length + " : " + sp.r_keys[0][1] + "px r -> " +
                sp.r_keys[2][1] + "px r -> " + sp.r_keys[3][1] + "px r -> 0px r");
        }
        span(m, 0, TOTAL - 1);
        try { m.enabled = false; } catch (e6) { log("MATTE DISABLE FAIL :: " + e6.toString()); failures++; }
        try { black.trackMatteType = TrackMatteType.ALPHA_INVERTED; }
        catch (e7) { log("TRACK MATTE INVERTED FAIL :: " + e7.toString()); failures++; }
        RANKS.push(["IRIS_BLACK", 100]);
        RANKS.push(["IRIS_MATTE", 101]);
        log("IRIS: black #000000 + native vector ALPHA_INVERTED track matte (2 ellipses)");
    }

    // ================================================================ 8b. OUTRO POP GATE
    // Hard gate for all 10 corner cameos + the 6 `\ 证明吧！ /` callout layers.
    function auditCameoPops(comp) {
        var bad = 0, i, r, nm, cnt = 0;
        if (SPEC.cameos.length !== 10) {
            log("OUTRO POP GATE FAIL: cameo count " + SPEC.cameos.length + " != 10");
            bad++;
        }
        for (i = 0; i < CAMEO_LOG.length; i++) {
            r = CAMEO_LOG[i];
            cnt++;
            if (r.lowest < H) {
                log("OUTRO POP GATE FAIL " + r.id + " lowest rotated corner " +
                    (Math.round(r.lowest * 10) / 10) + " < " + H +
                    " (bottom-edge gap must be 0 px)");
                bad++;
            }
            if (r.highest < H) {
                log("OUTRO POP GATE FAIL " + r.id + " highest_bottom_corner_y " +
                    (Math.round(r.highest * 10) / 10) + " < " + H +
                    " (white gap under the OUTER rotated bottom corner)");
                bad++;
            }
            if (r.cy > H + 130) {
                log("OUTRO POP GATE FAIL " + r.id + " bottom-centre pin y=" +
                    (Math.round(r.cy * 10) / 10) + " is more than 130 px under the edge");
                bad++;
            }
            if (r.popN !== 7) {
                log("OUTRO POP GATE FAIL " + r.id + " pop_frames=" + r.popN + " != 7");
                bad++;
            }
            if (!r.retract || (r.f1 - r.f0) < (CAMEO_POP_IN + CAMEO_POP_OUT + 4)) {
                log("OUTRO POP GATE FAIL " + r.id + " window " + r.f0 + ".." + r.f1 +
                    " has no room for the tilted retract");
                bad++;
            }
            if (r.mb !== false) {
                log("OUTRO POP GATE FAIL " + r.id + " motionBlur=" + r.mb);
                bad++;
            }
            if (r.solid !== 0) {
                log("OUTRO POP GATE FAIL " + r.plate + " centre transparent " + r.solid +
                    " % (hollow cut-out)");
                bad++;
            }
            if (r.plate === "POP_Q" || r.plate === "POP_A") {
                log("OUTRO POP GATE FAIL " + r.id + " still uses the hollow " + r.plate);
                bad++;
            }
        }
        if (cnt !== 10) {
            log("OUTRO POP GATE FAIL: only " + cnt + "/10 cameo layers written");
            bad++;
        }
        // ZERO hollow Q / A layers may exist anywhere in the comp
        for (i = 1; i <= comp.numLayers; i++) {
            nm = comp.layer(i).name;
            if (nm.indexOf("POP_Q") === 0 || nm.indexOf("POP_A") === 0 ||
                nm.indexOf("chibi_pop") >= 0) {
                log("OUTRO POP GATE FAIL: hollow layer '" + nm + "' is still in the comp");
                bad++;
            }
        }
        if (bad) { failures += bad; }
        else {
            var cymin = 1e9, cymax = -1e9, gapmin = 1e9;
            for (i = 0; i < CAMEO_LOG.length; i++) {
                cymin = Math.min(cymin, CAMEO_LOG[i].y);
                cymax = Math.max(cymax, CAMEO_LOG[i].y);
                gapmin = Math.min(gapmin, CAMEO_LOG[i].highest - H);
            }
            log("OUTRO POP GATE OK: " + cnt + "/10 cameos - per-cameo bottom-centre pin y=" +
                cymin + ".." + cymax + " (cy = ceil(1080 + (w*scale/2)*sin(14) + " +
                SPEC.cameo_geom.edge_over + ")), HIGHEST rotated bottom corner >= " +
                (H + Math.round(gapmin * 10) / 10) + " > " + H + " -> 0.0 px white gap under " +
                "BOTH rotated bottom corners, pop_frames=7, 4f fast tilted retract, " +
                "motionBlur=false, solid opaque core 0.00 %, ZERO POP_Q/POP_A layers, " +
                "ZERO hollow chibi_pop sprites");
        }
        return bad;
    }

    // ================================================================ 9. z-order gate
    function rankOf(nm) {
        if (nm.indexOf("01_AUDIO") === 0) return 110;
        if (nm.indexOf("IRIS_") === 0) return 100;
        if (nm.indexOf("HEART_") === 0 || nm.indexOf("SPARK_") === 0) return 90;
        if (nm.indexOf("BOOM_") === 0) return 80;
        if (nm.indexOf("CALLOUT_") === 0) return 75;   // v2.12 ABOVE the cameos
        if (nm.indexOf("CAMEO_") === 0) return 70;
        if (nm.indexOf("LYR_") === 0) return 50;
        if (nm.indexOf("CH_") === 0) return 40;
        if (nm.indexOf("GIANT_") === 0) return 30;
        if (nm.indexOf("CHALK_") === 0) return 22;
        if (nm.indexOf("BOARD") === 0) return 20;
        if (nm.indexOf("BG_") === 0) return 10;
        return 0;
    }
    function auditZOrder(comp) {
        var bad = 0, prev = 999, counts = {}, i, r;
        for (i = 1; i <= comp.numLayers; i++) {
            var nm = comp.layer(i).name;
            r = rankOf(nm);
            counts[r] = (counts[r] || 0) + 1;
            if (r === 0) { log("ZORDER GATE FAIL: unranked layer " + nm); bad++; }
            if (r > prev) {
                log("ZORDER GATE FAIL: " + nm + " (rank " + r + ") sits above rank " + prev);
                bad++;
            }
            prev = r;
        }
        if (!counts[10] || !counts[20] || !counts[40] || !counts[100]) {
            log("ZORDER GATE FAIL: missing group (bg=" + (counts[10] || 0) + " board=" +
                (counts[20] || 0) + " chars=" + (counts[40] || 0) + " iris=" + (counts[100] || 0) + ")");
            bad++;
        }
        if (bad) { failures++; }
        else {
            log("ZORDER GATE OK: white < board/chalk < giant < characters < lyrics < callouts < " +
                "cameos < booms < hearts/sparkles < iris (ranks strictly non-increasing top->down)");
        }
    }

    // ================================================================ main
    function build() {
        SPEC = readJSON(v2dir + "/outro_v2_spec.json");
        MAN = readJSON(v2dir + "/outro_assets_manifest.json");
        NORM = readJSON(root + "/assets_norm/norm_manifest.json");
        if (!SPEC || !MAN || !NORM) { log("FATAL missing json"); return; }
        FPS = SPEC.meta.fps;
        TOTAL = SPEC.meta.total_frames;
        DUR = TOTAL / FPS;
        W = SPEC.meta.width;
        H = SPEC.meta.height;
        BPM = SPEC.meta.bpm;
        BEAT = 60.0 / BPM;

        app.beginSuppressDialogs();
        app.newProject();
        proj = app.project;

        var master = proj.items.addComp("OUTRO_V2_MASTER", W, H, 1, DUR, FPS);
        master.bgColor = [1, 1, 1];
        master.motionBlur = true;
        master.shutterAngle = 120;

        log("spec ok frames=" + TOTAL + " dur=" + DUR + " fps=" + FPS + " bpm=" + BPM +
            " cast=" + SPEC.cast.length + " lyrics=" + SPEC.lyrics.length +
            " cameos=" + SPEC.cameos.length + " booms=" + SPEC.booms.length +
            " bursts=" + SPEC.bursts.length);
        log("face probe source: v2/outro_assets_manifest.json (iris_faces)");

        buildBackground(master);
        buildChalk(master);
        buildGiant(master);
        buildCast(master);
        buildLyrics(master);
        buildCameos(master);        // v2.12: cameos first ...
        buildCallouts(master);      // ... callouts after -> rank 75 on top
        buildBooms(master);
        buildBursts(master);
        buildHeroHearts(master);
        buildIris(master);

        // audio: comp t=0 == song t=190.25 s (global frame 4566)
        var au = imp("source/audio.wav");
        if (au) {
            var al = master.layers.add(au);
            al.name = "01_AUDIO_190.25s";
            al.startTime = -190.25;
        } else { log("AUDIO MISSING"); failures++; }

        auditCameoPops(master);
        auditZOrder(master);

        master.openInViewer();
        var outFile = new File(v2dir + "/outro_v2.aep");
        proj.save(outFile);
        log("SAVED " + outFile.fsName + " bytes=" + outFile.length);
        log("BUILD_RESULT layers=" + master.numLayers + " failures=" + failures +
            " frames=" + TOTAL + " giant=" + N_GIANT + " chars=" + N_CH + " lyrics=" + N_LY +
            " callouts=" + N_CAL + " cameos=" + N_CAM + " booms=" + N_BOOM +
            " hearts=" + N_HEART + " sparks=" + N_SPARK + " hero=" + N_HERO +
            " chalk=" + N_CHALK);
    }

    log("START " + new Date().toString());
    try {
        build();
    } catch (e) {
        log("FATAL " + e.toString() + " @line " + e.line);
        failures++;
        try { proj.close(CloseOptions.DO_NOT_SAVE_CHANGES); } catch (e2) {}
    }
    log("END failures=" + failures);
    try { app.endSuppressDialogs(false); } catch (e4) {}
    app.quit();
})();
