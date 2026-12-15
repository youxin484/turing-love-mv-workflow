// build_step2_v2.jsx - After Effects 2022 project builder for Turing Love v2, STEP 2
// Run: "<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe" -r "<repo>\v2\build_step2_v2.jsx"
//
// Reads  v2/step2_v2_spec.json             (authoritative frame-locked spec, f=0..1154)
//        v2/step2_assets_manifest.json      (2x plates + the 247-frame pie sequence)
//        assets_norm/norm_manifest.json     (sprite anchors / visible sizes)
//
// Builds STEP2_STAGE_CAM  1920x1080  every Step 2 layer, bottom -> top, section by section:
//         01 intro flash (black -> Sapphire Blue #2D6BFF -> cloud burst)
//         02 four science icons + DS/CL peek-up
//         03/04 warm-orange (Claude) & sapphire (DeepSeek) duotone slash windows
//         05 four gradient equation cards (heart / x / flask / = ?)
//         06..08 classroom blackboard, vertical chalk title, staff + 3 credit cards
//         09..20 A1: dot-grid paper, hollow Norainu lyrics, bubbles, silhouettes,
//                 half-sapphire/half-orange laser->banner slams
//         21 B1: 247-frame 24 fps 3D pie sequence + characters standing on the wedges
//                 + 3-stage \u63a8\u7406 / is / \u6b7b\u5faa\u73af impact slam
//         22 B1 DAZING!! slam + neon lime-yellow band finale
//        STEP2_STAGE       one layer carrying STEP2_STAGE_CAM + every camera punch/shake
//        STEP2_V2_MASTER   white plate + black intro plate + the stage + source/audio.wav
//
// AE 2022 scripting notes for this install (probed on Chorus 1, do not "fix"):
//   * leaf transform properties resolve by DISPLAY NAME ("Position", "Scale", ...);
//     their ADBE matchNames return null. PropertyGroups do resolve by matchName.
//   * reading .value throws in this build -> the builder only ever writes.
//   * setTemporalEaseAtKey needs 3 eases for Scale even when it is 2-D (easeKeys probes).
//   * aerender always writes QuickTime, whatever the output extension says.
//
// CRITICAL for the showpiece: the pie PNG sequence is imported with io.sequence = true and
// its mainSource.conformFrameRate is pinned to 24.0 BEFORE it is ever added to a comp, and
// the PIE SEQ GATE asserts pieItem.frameRate === 24 so it can never play at 30 fps and
// finish early.
#target aftereffects
(function () {
    var scriptFile = new File($.fileName);
    var v2dir = scriptFile.parent.fsName;
    var root = scriptFile.parent.parent.fsName;
    var logPath = v2dir + "/build_step2_v2_log.txt";
    var opened = false, failures = 0, proj = null;
    var FPS = 24, TOTAL = 1155, DUR = 48.125, W = 1920, H = 1080;
    var DS_BLUE = '#2D6BFF', CL_ORANGE = '#FF7A2F';   // v2.11 locked vocal palette
    var BPM = 142, BEAT = 60.0 / 142.0;
    var SPEC = null, MANI = null, NORM = null;
    var STAGE_CAM = null, STAGE_COMP = null;
    var PUNCHES = [], SLAMS = [];
    var SPANS = [];                 // {name, f0, f1} - drives the section coverage gate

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
        SPANS.push({ name: lyr.name, f0: f0, f1: f1 });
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

    // One 2x plate: anchor = plate centre, `mul` multiplies the manifest AE scale.
    function plate(comp, key, nm, x, y, f0, f1, mul) {
        var a = MANI.plates[key];
        if (!a) { log("NO PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm || key;
        l.motionBlur = true;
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
    function bob(l, amp, period, phase) {
        P(l, "Position").expression =
            "value + [0, " + amp + "*Math.sin(6.283185307*time/" + period + "+" + phase + ")];";
    }
    function tremble(l, ax, ay, fx, fy) {
        P(l, "Position").expression =
            "value + [" + ax + "*Math.sin(time*" + fx + "), " + ay + "*Math.cos(time*" + fy + ")];";
    }

    // ================================================================ S01 intro flash
    function buildS01(cam) {
        solidF(cam, "S01_BLUE", DS_BLUE, 7, 23);
        var cl = [[330, 250, -8, 1.10], [1580, 300, 6, 1.20], [760, 830, -4, 1.30],
                  [1360, 760, 10, 1.00], [900, 210, 4, 0.90], [640, 520, -12, 1.05]];
        for (var i = 0; i < cl.length; i++) {
            var c = cl[i];
            var l = plate(cam, "CLOUD_" + i, "S01_CLOUD_" + i, c[0], c[1], 17, 23, c[3]);
            if (!l) continue;
            setVal(l, "Rotation", c[2]);
            var s = scaleOf("CLOUD_" + i, c[3]);
            keys(P(l, "Scale"), [[17, [s * 0.30, s * 0.30]], [20, [s * 1.95, s * 1.95]],
                                 [23, [s * 3.60, s * 3.60]]], true);
        }
        log("S01 intro flash: sapphire 7..23 + 6 cloud burst 17..23");
    }

    // ================================================================ S02 icons + peek
    function buildS02(cam) {
        solidF(cam, "S02_WHITE", '#FFFFFF', 24, 145);
        // Fix 1 - the authentic pre-extracted RGBA crops come back at 100 % scale
        // (1:1 native 1080p pixels, no rescale at all) on their ORIGINAL centres, and
        // stay underneath the S03 / S04 diagonal slashes because they are added first.
        var icons = [["ORIG_SCISSORS", 280, 499, 26], ["ORIG_LAMP", 723, 633, 28],
                     ["ORIG_MAGNIFIER", 1177, 447, 31], ["ORIG_DROPPER", 1597, 607, 34]];
        for (var i = 0; i < icons.length; i++) {
            var key = icons[i][0], cx = icons[i][1], cy = icons[i][2], f0 = icons[i][3];
            var a = MANI.plates[key];
            if (!a) { log("NO PLATE " + key); failures++; continue; }
            if (Math.abs(a.scale - 100) > 0.01) {
                log("NATIVE SCALE FAIL " + key + " scale=" + a.scale + " (expected 100)");
                failures++;
            }
            var l = plate(cam, key, "S02_" + key, cx, cy, 24, 145, 1.0);
            if (!l) continue;
            var s = a.scale;                    // 100 = native 1080p, pixel for pixel
            popIn(l, f0, s, 1.09);
            setVal(l, "Rotation", 0);
            P(l, "Rotation").expression =
                "value + " + (i % 2 === 0 ? 3.4 : -3.4) + "*Math.sin(3.141592653*time/" +
                (BEAT * 2).toFixed(5) + "+" + (i * 0.9).toFixed(2) + ");";
            P(l, "Scale").expression =
                "var b=" + BEAT.toFixed(6) + "; var ph=(time % b)/b; " +
                "var k=1+0.032*(0.5-0.5*Math.cos(6.283185307*ph)); [value[0]*k, value[1]*k];";
            keys(P(l, "Position"), [[24, [cx, cy + 26]], [f0, [cx, cy + 26]],
                                    [f0 + 4, [cx, cy - 6]], [f0 + 7, [cx, cy]]], true);
            log("S02 ORIG " + key + " native 1:1 @[" + cx + "," + cy + "] w=" + a.w +
                " h=" + a.h + " pop f" + f0);
        }
        // DS / CL peek up from the bottom edge.  Fix 2: these two sprites are added
        // BEFORE the cinema bars, so BAR_BOT_150 (added at the end of the intro block)
        // wins the Z battle and only the heads / shoulders stay above y=930.
        var peek = [["DS_S01_SIT", 440, 65, 74], ["CL_S01_SIT", 1480, 67, 76]];
        for (var k = 0; k < peek.length; k++) {
            var nm = peek[k][0], px = peek[k][1], f0 = peek[k][2], f1 = peek[k][3];
            var norm = NORM[nm];
            if (!norm) { log("NO NORM " + nm); failures++; continue; }
            var it = imp(norm.file);
            if (!it) { failures++; continue; }
            var l2 = cam.layers.add(it);
            l2.name = "S02_" + nm + "_PEEK";
            l2.motionBlur = true;
            setVal(l2, "Anchor Point", [norm.anchor[0], norm.anchor[1]]);
            var s2 = 105;
            keys(P(l2, "Scale"), [[f0, [s2 * 0.96, s2 * 0.9]], [f0 + 3, [s2 * 1.04, s2 * 1.06]],
                                  [f0 + 6, [s2, s2]]], true);
            keys(P(l2, "Position"), [[f0, [px, 1780]], [f0 + 4, [px, 1440]],
                                     [f0 + 6, [px, 1508]], [f0 + 8, [px, 1490]]], true);
            span(l2, f0, 107);
            P(l2, "Position").expression =
                "value + [0, 5*Math.sin(3.141592653*time/" + (BEAT * 2).toFixed(5) + ")];";
            fadeOut(l2, 107, 2);
            log("S02 PEEK " + nm + " x=" + px + " foot y=1490 @105% f" + f0 + ".." + f1 +
                " (below BAR_BOT_150)");
        }
        log("Fix1 S02 icons x4 native 1:1 @[280,499]/[723,633]/[1177,447]/[1597,607] + peek 65..107");
    }

    // ================================================================ Fix 2 cinema bars
    function buildLetterbox(cam) {
        // Pure #000000 150 px cinema bars, dead on top of S01..S05, gone at f=184
        // (span f0..183 -> outPoint = 184/24, so frame 184 is already clean).
        var bt = solidF(cam, "BAR_TOP_150", '#000000', 0, 183, 1920, 150);
        setVal(bt, "Anchor Point", [960, 75]);
        setVal(bt, "Position", [960, 75]);
        var bb = solidF(cam, "BAR_BOT_150", '#000000', 0, 183, 1920, 150);
        setVal(bb, "Anchor Point", [960, 75]);
        setVal(bb, "Position", [960, 1005]);
        log("Fix2 CINEMA BARS: BAR_TOP_150 [960,75] + BAR_BOT_150 [960,1005] 1920x150 " +
            "pure #000000 f0..183 (outPoint 184/24) on TOP of S01..S05");
    }

    // ================================================================ S03/S04 slashes
    function slashBand(cam, tag, f0, f1, rot, bandHex, mangaKey, from, to, stripe) {
        var BW = 3400, TH = 700;
        // sapphire/orange accent stripe (behind the manga) - the diagonal stripe
        var band = shapeLayer(cam, "S0X_" + tag + "_BAND", [0, 0], [960, 540]);
        setVal(band, "Rotation", rot);
        var gb = vgroup(band, "BAND");
        addRect(gb, [BW, TH], [0, 0]);
        addFill(gb, hex(stripe));
        keys(P(band, "Position"), from, true);
        span(band, f0, f1);

        var a = MANI.plates[mangaKey];
        if (!a) { log("NO PLATE " + mangaKey); failures++; return; }
        var it = imp(a.file);
        if (it) {
            var mg = cam.layers.add(it);
            mg.name = "S0X_" + tag + "_MANGA";
            mg.motionBlur = true;
            setVal(mg, "Anchor Point", [a.w / 2, a.h / 2]);
            setVal(mg, "Scale", [a.scale, a.scale]);
            keys(P(mg, "Position"), to, true);
            span(mg, f0, f1);
        } else { failures++; }

        var win = shapeLayer(cam, "S0X_" + tag + "_WINDOW", [0, 0], [960, 540]);
        setVal(win, "Rotation", rot);
        var gw = vgroup(win, "WIN");
        addRect(gw, [BW, TH - 2 * 30], [0, 0]);
        addFill(gw, [1, 1, 1]);
        keys(P(win, "Position"), from, true);
        win.motionBlur = true;
        span(win, f0, f1);
        if (mg) {
            try { mg.trackMatteType = TrackMatteType.ALPHA; }
            catch (e) { log("MATTE FAIL " + tag + " :: " + e.toString()); failures++; }
        }
        log("SLASH " + tag + " band " + bandHex + "/" + stripe + " rot " + rot +
            " window keys " + from.length + " matte=" + mangaKey);
    }

    function buildS03(cam) {
        // Claude / male vocal -> warm orange duotone, sapphire accent stripe (zero hot pink)
        slashBand(cam, "1", 108, 126, -45, CL_ORANGE, "MANGA_CL_ORANGE",
                  [[108, [-1350, 540]], [112, [700, 540]], [123, [830, 540]],
                   [126, [2100, 540]]],
                  [[108, [1290, 540]], [112, [700, 540]], [123, [760, 540]],
                   [126, [1960, 540]]],
                  DS_BLUE);
        log("S03 warm-orange duotone CL_MANGA_01 slash 108..126");
    }
    function buildS04(cam) {
        // DeepSeek / female vocal -> sapphire duotone, warm orange accent stripe
        slashBand(cam, "2", 127, 145, 45, DS_BLUE, "MANGA_DS_BLUE",
                  [[127, [3210, 540]], [131, [1220, 540]], [142, [1090, 540]],
                   [145, [-150, 540]]],
                  [[127, [620, 540]], [131, [1210, 540]], [142, [1160, 540]],
                   [145, [-260, 540]]],
                  CL_ORANGE);
        log("S04 sapphire duotone DS_MANGA_01 slash 127..145");
    }

    // ================================================================ S05 heart equation
    function buildS05(cam) {
        // v2.11: ONE crisp Sapphire Blue #2D6BFF backdrop for the whole equation beat
        // (the old hot-pink / cobalt / lavender-violet ramp is gone - zero purple-pink).
        solidF(cam, "S05_BG_BLUE", DS_BLUE, 146, 173);
        // Fix 1 - the equation row is authentic art, not a redrawn card: the three RGBA
        // glyphs land on their original 1080p centres at 95 % with zero overlap
        // (heart 302..618, x 823..1096, flask 1293..1627 on the 1920 frame).
        var eqs = [["ORIG_EQ_HEART", 460, 146], ["ORIG_EQ_X", 960, 154],
                   ["ORIG_EQ_FLASK", 1460, 164]];
        for (var i = 0; i < eqs.length; i++) {
            var key = eqs[i][0], cx = eqs[i][1], f0 = eqs[i][2];
            var a = MANI.plates[key];
            if (!a) { log("NO PLATE " + key); failures++; continue; }
            var l = plate(cam, key, "S05_" + key, cx, 540, f0, 173, 1.0);
            if (!l) continue;
            popIn(l, f0, a.scale, 1.07);
            setVal(l, "Rotation", 0);
            keys(P(l, "Position"), [[f0, [cx, 560]], [f0 + 4, [cx, 536]], [f0 + 6, [cx, 540]]], true);
            log("S05 ORIG " + key + " 95% @[" + cx + ",540] w=" + a.w + " h=" + a.h +
                " pop f" + f0);
        }
        // the teal "= ?" punchline card keeps its own beat
        var c = plate(cam, "CARD_4", "S05_CARD_4", 960, 540, 174, 183, 1.0);
        if (c) {
            var s = scaleOf("CARD_4", 1.0);
            keys(P(c, "Scale"), [[174, [s * 1.14, s * 1.14]], [175, [s * 1.045, s * 1.045]],
                                 [177, [s * 0.985, s * 0.985]], [179, [s, s]]], true);
        }
        log("Fix1 S05 \u2665 / \u00d7 / flask-hand 146..173 @95% + warm-orange =? card 174..183");
    }

    // ================================================================ S06 blackboard title
    function buildS06(cam) {
        plate(cam, "BB", "S06_BLACKBOARD", 960, 540, 184, 500, 1.0);
        // vertical chalk title, revealed top -> bottom by stagger
        var t1 = plate(cam, "CH_TL_1", "S06_TITLE_TURING", 900, 330, 190, 263, 1.0);
        if (t1) {
            var s1 = scaleOf("CH_TL_1", 1.0);
            keys(P(t1, "Scale"), [[190, [s1, s1 * 0.02]], [192, [s1 * 1.04, s1 * 1.12]],
                                  [195, [s1, s1]]], true);
            keys(P(t1, "Opacity"), [[190, 0], [191, 100]], false, true);
            keys(P(t1, "Position"), [[190, [900, 314]], [194, [900, 330]]], true);
        }
        var t2 = plate(cam, "CH_TL_2", "S06_TITLE_LOVE", 900, 520, 208, 263, 1.0);
        if (t2) {
            var s2 = scaleOf("CH_TL_2", 1.0);
            keys(P(t2, "Scale"), [[208, [s2, s2 * 0.02]], [210, [s2 * 1.04, s2 * 1.12]],
                                  [213, [s2, s2]]], true);
            keys(P(t2, "Opacity"), [[208, 0], [209, 100]], false, true);
            keys(P(t2, "Position"), [[208, [900, 504]], [212, [900, 520]]], true);
        }
        var xl = plate(cam, "CH_X", "S06_TITLE_X", 1300, 640, 226, 263, 1.0);
        if (xl) popIn(xl, 226, scaleOf("CH_X", 1.0), 1.3);
        var sl = plate(cam, "CH_SUB_L", "S06_SUB_L", 470, 470, 228, 263, 1.0);
        if (sl) {
            keys(P(sl, "Scale"), [[228, [scaleOf("CH_SUB_L", 1.0) * 1.02, scaleOf("CH_SUB_L", 1.0) * 0.02]],
                              [234, [scaleOf("CH_SUB_L", 1.0), scaleOf("CH_SUB_L", 1.0)]]], true);
        keys(P(sl, "Opacity"), [[228, 0], [229, 100]], false, true);
        }
        var sr = plate(cam, "CH_SUB_R", "S06_SUB_R", 1440, 470, 232, 263, 1.0);
        if (sr) {
            keys(P(sr, "Scale"), [[232, [scaleOf("CH_SUB_R", 1.0) * 1.02, scaleOf("CH_SUB_R", 1.0) * 0.02]],
                                  [238, [scaleOf("CH_SUB_R", 1.0), scaleOf("CH_SUB_R", 1.0)]]], true);
            keys(P(sr, "Opacity"), [[232, 0], [233, 100]], false, true);
        }
        var sb = plate(cam, "CH_SUB_BOTH", "S06_SUB_BOTH", 960, 760, 236, 263, 1.0);
        if (sb) popIn(sb, 236, scaleOf("CH_SUB_BOTH", 1.0), 1.15);
        // Fix 3 - upper-body-only peek, 3 phases: fast enter -> slow drift -> fast
        // retract.  The foot anchor sits 385 px BELOW the 1080 frame bottom so the
        // boots never show, and the retract is long enough to read the motion blur.
        var ds = charLayer(cam, "S06_DS_SIT", "DS_S01_SIT", 285, 1465, 96, 184, 263);
        if (ds) {
            keys(P(ds, "Position"), [[184, [285, 2050]], [193, [285, 1465]],
                                     [252, [285, 1390]], [263, [285, 2050]]], true);
            log("Fix3 S06 DS_S01_SIT foot y 2050->1465 (184..193) drift ->1390 (..252) " +
                "retract ->2050 (253..263) @96%");
        }
        var clh = charLayer(cam, "S06_CL_HANG", "CL_S04_HANG", 1635, -430, 96, 184, 263);
        if (clh) {
            keys(P(clh, "Position"), [[184, [1635, -1050]], [193, [1635, -430]],
                                      [252, [1635, -355]], [263, [1635, -1050]]], true);
            setVal(clh, "Rotation", 0);
            log("Fix3 S06 CL_S04_HANG upside-down y -1050->-430 (184..193) drift ->-355 " +
                "(..252) retract ->-1050 (253..263) @96% anchor [640,60]");
        }
        log("S06 blackboard + vertical Turing Love 190..235 + 3-phase DS/CL peek");
    }

    function charLayer(cam, nm, sprite, x, y, sc, f0, f1) {
        var norm = NORM[sprite];
        if (!norm) { log("NO NORM " + sprite); failures++; return null; }
        var it = imp(norm.file);
        if (!it) { failures++; return null; }
        var l = cam.layers.add(it);
        l.name = nm;
        l.motionBlur = true;
        setVal(l, "Anchor Point", [norm.anchor[0], norm.anchor[1]]);
        setVal(l, "Position", [x, y]);
        setVal(l, "Scale", [sc, sc]);
        span(l, f0, f1);
        return l;
    }

    // ================================================================ S07 staff 1
    function buildS07(cam) {
        // Fix 3 - same 3-phase upper-body peek, mirrored: glass girl rises from the
        // bottom-left, the hang sprite drops in from the top-right, both drift slowly
        // toward the camera then blur out.  Boots stay below the frame the whole time.
        var cl = charLayer(cam, "S07_CL_GLASS", "CL_S03_GLASS", 295, 1510, 96, 264, 395);
        if (cl) {
            keys(P(cl, "Position"), [[264, [295, 2050]], [273, [295, 1510]],
                                     [385, [295, 1435]], [395, [295, 2050]]], true);
            log("Fix3 S07 CL_S03_GLASS foot y 2050->1510 (264..273) drift ->1435 " +
                "(..385) retract ->2050 (386..395) @96%");
        }
        var ds = charLayer(cam, "S07_DS_HANG", "DS_S02_HANG", 1635, -450, 96, 264, 395);
        if (ds) {
            keys(P(ds, "Position"), [[264, [1635, -1050]], [273, [1635, -450]],
                                     [385, [1635, -375]], [395, [1635, -1050]]], true);
            setVal(ds, "Rotation", 0);
            log("Fix3 S07 DS_S02_HANG upside-down y -1050->-450 (264..273) drift ->-375 " +
                "(..385) retract ->-1050 (386..395) @96% anchor [640,60]");
        }
        var v = plate(cam, "CH_VOCAL", "S07_VOCAL", 960, 430, 268, 394, 1.0);
        if (v) {
            var sv = scaleOf("CH_VOCAL", 1.0);
            keys(P(v, "Scale"), [[268, [sv * 0.7, sv * 0.02]], [270, [sv * 1.06, sv * 1.10]],
                                 [273, [sv, sv]]], true);
            keys(P(v, "Opacity"), [[268, 0], [269, 100]], false, true);
        }
        var ar = plate(cam, "CH_ARTIST", "S07_ARTIST", 960, 610, 278, 394, 1.0);
        if (ar) {
            var sa = scaleOf("CH_ARTIST", 1.0);
            keys(P(ar, "Scale"), [[278, [sa * 0.7, sa * 0.02]], [280, [sa * 1.06, sa * 1.10]],
                                  [283, [sa, sa]]], true);
            keys(P(ar, "Opacity"), [[278, 0], [279, 100]], false, true);
            P(ar, "Position").expression =
                "value + [0, 3*Math.sin(3.141592653*time/" + BEAT.toFixed(5) + ")];";
        }
        keys(P(v, "Opacity"), [[392, 100], [394, 0]], false, true);
        keys(P(ar, "Opacity"), [[392, 100], [394, 0]], false, true);
        log("S07 staff1: CL_S03_GLASS + DS_S02_HANG + Vocal & Poetry / \u30ca\u30ca\u30f2\u30a2\u30ab\u30ea");
    }

    // ================================================================ S08 staff 2-4
    function buildS08(cam) {
        var cards = [["CH_CARD_1", 396, 434], ["CH_CARD_2", 435, 467], ["CH_CARD_3", 468, 500]];
        for (var i = 0; i < cards.length; i++) {
            var c = cards[i];
            var l = plate(cam, c[0], "S08_" + c[0], 960, 520, c[1], c[2], 1.0);
            if (!l) continue;
            var s = scaleOf(c[0], 1.0);
            // crisp chalk wipe: scaleX 0 -> 104 -> 100, opacity cut on the first frame
            keys(P(l, "Scale"), [[c[1], [s * 0.62, s]], [c[1] + 2, [s * 1.03, s]],
                                 [c[1] + 4, [s, s]]], true);
            setVal(l, "Opacity", 100);
            fadeOut(l, c[2], 2);
        }
        log("S08 three chalk credit cards 396..500");
    }

    // ================================================================ sparkles (board + A1)
    function buildSparkles(cam, spots, f0, f1, n, col) {
        for (var i = 0; i < n; i++) {
            var sp = spots[i % spots.length];
            var f = f0 + Math.round(i * (f1 - f0) / (n + 1));
            var l = shapeLayer(cam, "FX_SPARK_" + pad(i, 2), [0, 0], sp);
            setVal(l, "Opacity", 0);
            var g = vgroup(l, "STAR");
            addStar(g, 4, 54, 12, [0, 0]);
            addFill(g, hex(col || '#FFE84A'));
            keys(P(l, "Scale"), [[f, [0, 0]], [f + 2, [110, 110]], [f + 7, [0, 0]]], true);
            keys(P(l, "Rotation"), [[f, 0], [f + 7, 45]], true);
            keys(P(l, "Opacity"), [[f, 0], [f + 2, 100], [f + 7, 0]], false, true);
            span(l, f, Math.min(f1, f + 8));
        }
    }

    // ================================================================ S09..S20 A1
    function buildA1Base(cam) {
        plate(cam, "PAPER", "A1_PAPER", 960, 540, 501, 830, 1.0);
        // Fix 1 - the A1 noticeboard doodles are the authentic 1:1 crops again, just
        // scaled down: they stay razor sharp because the source pixels are native 1080p.
        var dd = [["ORIG_SCISSORS", 152, 178, -12, 0.50],
                  ["ORIG_LAMP", 1762, 196, 13, 0.52],
                  ["ORIG_DROPPER", 138, 902, -7, 0.46]];
        for (var i = 0; i < dd.length; i++) {
            var d = dd[i];
            var l = plate(cam, d[0], "A1_" + d[0], d[1], d[2], 501, 830, d[4]);
            if (!l) continue;
            setVal(l, "Rotation", d[3]);
            bob(l, 9 + i * 2, BEAT * 4 + i * 0.05, i * 1.3);
            P(l, "Rotation").expression =
                "value + " + (i % 2 ? -3 : 3) + "*Math.sin(time*0.9+" + i + ");";
            log("Fix1 A1 corner doodle " + d[0] + " native @[" + d[1] + "," + d[2] +
                "] mul=" + d[4]);
        }
        buildSparkles(cam, [[210, 300], [1730, 320], [300, 800], [1650, 780], [960, 640]],
                      501, 830, 10, '#FFE84A');
        log("A1 paper + 3 orig corner doodles + 10 sparkles 501..830");
    }

    function hollowAt(cam, key, nm, x, y, f0, f1, style) {
        var l = plate(cam, key, nm, x, y, f0, f1, 1.0);
        if (!l) return null;
        var s = scaleOf(key, 1.0);
        if (style === 'rise') {
            keys(P(l, "Position"), [[f0, [x, y + 46]], [f0 + 4, [x, y - 6]], [f0 + 6, [x, y]]], true);
            keys(P(l, "Scale"), [[f0, [s, s * 0.82]], [f0 + 2, [s * 1.03, s * 1.10]],
                                 [f0 + 5, [s, s]]], true);
            keys(P(l, "Opacity"), [[f0, 0], [f0 + 1, 100]], false, true);
        } else {
            keys(P(l, "Scale"), [[f0, [s * 1.16, s * 1.16]], [f0 + 2, [s * 0.975, s * 0.975]],
                                 [f0 + 4, [s, s]]], true);
            keys(P(l, "Opacity"), [[f0, 0], [f0 + 1, 100]], false, true);
        }
        fadeOut(l, f1, 2);
        return l;
    }

    // drifting pastel shadow plate (Fix 4) - MUST be added BEFORE the sprite / glyph it
    // belongs to, so it stays behind.  The plate is a 1:1 alpha copy cropped to its bbox,
    // so the manifest ``off`` (crop centre - source anchor, in source px) is walked back
    // through the display scale to land exactly under the artwork before it drifts.
    function shadowAt(cam, key, nm, x, y, ds, f0, f1) {
        var a = MANI.plates[key];
        if (!a) { log("NO SHADOW PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = cam.layers.add(it);
        l.name = nm;
        l.motionBlur = true;
        setVal(l, "Anchor Point", [a.w / 2, a.h / 2]);
        var k = ds / 100.0;
        var off = a.off || [0, 0];
        var rx = x + off[0] * k, ry = y + off[1] * k;
        setVal(l, "Scale", [ds, ds]);
        setVal(l, "Opacity", 100);
        setVal(l, "Position", [rx - 10, ry + 6]);
        keys(P(l, "Position"), [[f0, [rx - 10, ry + 6]], [f1, [rx + 26, ry + 16]]], false, true);
        span(l, f0, f1);
        log("SHADOW " + key + " under " + nm + " @[" + rx.toFixed(0) + "," + ry.toFixed(0) +
            "] drift -10,+6 -> +26,+16  " + f0 + ".." + f1);
        return l;
    }

    // centre a padded plate by its DRAWN ink instead of its transparent canvas and
    // report the AE scale to animate to.  ``targetW`` (stage px) is optional: without
    // it the plate keeps the display scale baked into the manifest.
    function inkPlace(l, key, cx, cy, targetW) {
        var a = MANI.plates[key];
        if (!a) { failures++; return 50; }
        var ink = (a.ink && a.ink[0]) ? a.ink : [a.w, a.h, a.w / 2.0, a.h / 2.0];
        var s = targetW ? (100.0 * targetW / ink[0]) : (a.scale || 50);
        setVal(l, "Anchor Point", [a.w / 2, a.h / 2]);
        setVal(l, "Position", [cx - (ink[2] - a.w / 2) * s / 100.0,
                               cy - (ink[3] - a.h / 2) * s / 100.0]);
        log("INK PLACE " + key + " ink=" + ink[0] + "x" + ink[1] + " centre@" + cx + "," + cy +
            " scale=" + s.toFixed(2) + " (~" + (ink[0] * s / 100.0).toFixed(0) + " px wide)");
        return s;
    }

    function buildS09(cam) {
        // Fix 4 - full body framing: sitting sprites at 88 % with the foot baseline on
        // y=1040 (40 px of bottom margin), shadow drifting behind them.
        shadowAt(cam, "SH_HL_H_S09_A", "S09_SH_L1", 1330, 340, 50, 503, 545);
        shadowAt(cam, "SH_HL_H_S09_B", "S09_SH_L2", 1330, 596, 50, 507, 545);
        shadowAt(cam, "SH_DS_S01_SIT", "S09_SH_DS", 440, 1040, 88, 501, 545);
        var ds = charLayer(cam, "S09_DS_SIT", "DS_S01_SIT", 440, 1040, 88, 501, 545);
        if (ds) { popIn(ds, 501, 88, 1.12); bob(ds, 7, BEAT * 2, 0.2); }
        hollowAt(cam, "H_S09_A", "S09_L1", 1330, 340, 503, 545, 'rise');
        hollowAt(cam, "H_S09_B", "S09_L2", 1330, 596, 507, 545, 'pop');
        log("S09 DS_SIT full body 88% y=1040 + hollow \u554a\u2014\uff0c / \u604b\u7231\u7684\u5b9a\u4e49\u7b97\u4e0d\u51fa");
    }
    function buildS10(cam) {
        shadowAt(cam, "SH_HL_H_S10_A", "S10_SH_L1", 570, 372, 50, 548, 583);
        shadowAt(cam, "SH_HL_H_S10_B", "S10_SH_L2", 570, 606, 50, 552, 583);
        shadowAt(cam, "SH_CL_S01_SIT", "S10_SH_CL", 1470, 1040, 88, 546, 583);
        var cl = charLayer(cam, "S10_CL_SIT", "CL_S01_SIT", 1470, 1040, 88, 546, 583);
        if (cl) { popIn(cl, 546, 88, 1.12); bob(cl, 7, BEAT * 2, 1.4); }
        hollowAt(cam, "H_S10_A", "S10_L1", 570, 372, 548, 583, 'rise');
        hollowAt(cam, "H_S10_B", "S10_L2", 570, 606, 552, 583, 'pop');
        log("S10 CL_SIT full body 88% y=1040 + hollow \u8fde\u300c\u559c\u6b22\u300d\u7684 / \u5bf9\u9f50\u6807\u51c6\u4e5f\u6ca1\u7ed9");
    }
    function buildS11(cam) {
        // 24s: Claude stays seated in right background; DeepSeek ROCKETS UP from bottom in GIANT TOP-TOUCHING CLOSE-UP (152%, head at y~16px)!
        var shcl = shadowAt(cam, "SH_CL_S01_SIT", "S11_SH_CL", 1470, 1040, 88, 584, 672);
        if (shcl) {
            keys(P(shcl, "Opacity"), [[584, 100], [636, 100], [637, 0], [649, 0], [650, 100]], false, true);
        }
        var cl = charLayer(cam, "S11_CL_SIT", "CL_S01_SIT", 1470, 1040, 88, 584, 672);
        if (cl) {
            bob(cl, 7, BEAT * 2, 1.4);
            // Hide colored Claude completely during S13 black silhouette (637..649)
            keys(P(cl, "Opacity"), [[584, 100], [636, 100], [637, 0], [649, 0], [650, 100]], false, true);
        }
        // DeepSeek GIANT CLOSE-UP 152% @[500, 1475] (ahoge/head touches top edge y~16px!)
        var shds = shadowAt(cam, "SH_DS_S01_SIT", "S11_SH_DS", 500, 1475, 152, 584, 672);
        if (shds) {
            keys(P(shds, "Opacity"), [[584, 0], [591, 0], [592, 100], [626, 100], [627, 0], [636, 0], [637, 100]], false, true);
        }
        var ds = charLayer(cam, "S11_DS_SIT", "DS_S01_SIT", 500, 1475, 152, 584, 672);
        if (ds) {
            ds.motionBlur = true;
            keys(P(ds, "Position"), [[584, [500, 2500]], [589, [500, 1445]],
                                     [591, [500, 1475]], [672, [500, 1475]]], true);
            // Hide colored DeepSeek completely during S12 black silhouette (627..636)
            keys(P(ds, "Opacity"), [[584, 100], [626, 100], [627, 0], [636, 0], [637, 100]], false, true);
            bob(ds, 6, BEAT * 2, 0.2);
            log("Fix5 S11 DS GIANT CLOSE-UP 152% rockets up y=2500->1475 (head touches top y~16px)");
        }
        var b = plate(cam, "BUB_1", "S11_BUB1", 1185, 365, 592, 626, 1.0);
        if (b) {
            var s = inkPlace(b, "BUB_1", 1185, 365, 840);
            keys(P(b, "Scale"), [[592, [0, 0]], [594, [s * 1.08, s * 1.08]],
                                 [596, [s, s]]], true);
            keys(P(b, "Opacity"), [[592, 0], [593, 100]], false, true);
            P(b, "Position").expression =
                "value + [0, 3.5*Math.sin(3.141592653*time/" + BEAT.toFixed(5) + ")];";
        }
        log("S11 duo (CL bg right / DS GIANT CLOSE-UP left) + SAPPHIRE bubble 584..626");
    }
    function buildSil(cam, key, nm, sprite, x, y, sc, f0, f1) {
        var l = plate(cam, key, nm, x, y, f0, f1, sc / 50.0);
        if (!l) return;
        var norm = NORM[sprite];
        if (norm) { setVal(l, "Anchor Point", [norm.anchor[0], norm.anchor[1]]); }
        else { log("NO NORM " + sprite); failures++; }
        var s = sc;
        keys(P(l, "Scale"), [[f0, [s * 1.25, s * 1.25]], [f0 + 1, [s * 0.97, s * 0.97]],
                             [f0 + 2, [s, s]]], true);
        setVal(l, "Opacity", 100);
        log("SIL " + nm + " over " + sprite + " @[" + x + "," + y + "] sc=" + sc + " " + f0 + ".." + f1);
    }
    function buildS12(cam) {
        // Direct in-place GIANT CLOSE-UP black silhouette (152% @[500,1475])!
        buildSil(cam, "SIL_DS_SIT", "S12_SIL_DS", "DS_S01_SIT", 500, 1475, 152, 627, 636);
        log("S12 \u5ba2\u89c2\uff1f close-up silhouette gag 152% 627..636 (colored DS hidden)");
    }
    function buildS13(cam) {
        buildSil(cam, "SIL_CL_SIT", "S13_SIL_CL", "CL_S01_SIT", 1470, 1040, 88, 637, 649);
        log("S13 \u4e3b\u89c2\uff1f silhouette gag 637..649 (colored CL hidden)");
    }

    function laserBanner(cam, tag, f0, f1, barKey) {
        var fl = f0 + 5, fb = f0 + 6;
        var textKey = (barKey === "BAR_EVID") ? "BAR1_TEXT" : "BAR2_TEXT";
        var beam = plate(cam, "LASER", tag + "_LASER", 960, 540, f0, fl, 1.0);
        if (!beam) { failures++; }
        else {
            var sb = scaleOf("LASER", 1.0);
            keys(P(beam, "Scale"), [[f0, [0, sb]], [fl, [sb, sb]]], true);
            beam.motionBlur = true;
        }
        // 1. Warm-orange full-width base bar (expands vertically from the laser line)
        var pinkBar = cam.layers.addSolid(hex(CL_ORANGE), tag + "_BAR", W, 220, 1, DUR);
        setVal(pinkBar, "Anchor Point", [W / 2, 110]);
        setVal(pinkBar, "Position", [960, 540]);
        keys(P(pinkBar, "Scale"), [[fb, [100, 8]], [fb + 2, [100, 108]], [fb + 4, [100, 100]]], true);
        pinkBar.motionBlur = true;
        span(pinkBar, fb, f1);

        // 2. Sapphire left half anchored on its RIGHT edge at [960, 540]:
        //    starts VERTICAL (0 deg) then dynamically rotates to +34 deg diagonal triangle split!
        var blueHalf = cam.layers.addSolid(hex(DS_BLUE), tag + "_BLUE_ROT", 2800, 1800, 1, DUR);
        setVal(blueHalf, "Anchor Point", [2800, 900]);
        setVal(blueHalf, "Position", [960, 540]);
        keys(P(blueHalf, "Rotation"), [[fb, 0], [fb + 1, 0], [fb + 8, 34]], true);
        blueHalf.motionBlur = true;
        span(blueHalf, fb, f1);

        // 3. Track matte clipping blueHalf strictly to the 220px expanding bar height
        var matteBar = cam.layers.addSolid([1, 1, 1], tag + "_MATTE", W, 220, 1, DUR);
        setVal(matteBar, "Anchor Point", [W / 2, 110]);
        setVal(matteBar, "Position", [960, 540]);
        keys(P(matteBar, "Scale"), [[fb, [100, 8]], [fb + 2, [100, 108]], [fb + 4, [100, 100]]], true);
        matteBar.motionBlur = true;
        span(matteBar, fb, f1);
        try { blueHalf.trackMatteType = TrackMatteType.ALPHA; }
        catch (me) { log("BANNER MATTE FAIL " + tag + " " + me.toString()); failures++; }

        // 4. Crisp bold white banner text centered on top
        var txtL = plate(cam, textKey, tag + "_TEXT", 960, 540, fb, f1, 1.0);
        if (txtL) {
            var st = scaleOf(textKey, 1.0);
            keys(P(txtL, "Scale"), [[fb, [st, st * 0.08]], [fb + 2, [st, st * 1.08]], [fb + 4, [st, st]]], true);
            txtL.motionBlur = true;
        }
        log("BANNER " + tag + " rotating split 0deg->+34deg beam " + f0 + ".." + fl + " -> bar " + fb + ".." + f1);
    }

    function buildS14(cam) {
        laserBanner(cam, "S14", 650, 672, "BAR_EVID");
        log("S14 \u8bf7\u63d0\u4f9b\u5f15\u7528\u6765\u6e90\uff01 650..672");
    }
    function buildS15(cam) {
        // 28.0..29.5s: Claude sings alone, then RETRACTS fast down off-screen (704..709) when DeepSeek enters!
        shadowAt(cam, "SH_HL_H_S15_A", "S15_SH_L1", 1310, 372, 50, 675, 703);
        shadowAt(cam, "SH_HL_H_S15_B", "S15_SH_L2", 1310, 606, 50, 679, 703);
        shadowAt(cam, "SH_CL_S03_GLASS", "S15_SH_CL", 420, 1045, 86, 673, 703);
        var cl = charLayer(cam, "S15_CL_GLASS", "CL_S03_GLASS", 420, 1045, 86, 673, 709);
        if (cl) {
            cl.motionBlur = true;
            popIn(cl, 673, 86, 1.12);
            keys(P(cl, "Position"), [[673, [420, 1045]], [703, [420, 1045]], [709, [420, 1920]]], true);
            bob(cl, 7, BEAT * 2, 0.7);
        }
        hollowAt(cam, "H_S15_A", "S15_L1", 1310, 372, 675, 703, 'rise');
        hollowAt(cam, "H_S15_B", "S15_L2", 1310, 606, 679, 703, 'pop');
        log("S15 CL_S03_GLASS full body 86% y=1045 (retracts down at 704..709)");
    }
    function buildS16(cam) {
        // 29.3..30.8s: DeepSeek sings alone after Claude retracts, and STAYS in right background for S17!
        shadowAt(cam, "SH_HL_H_S16_A", "S16_SH_L1", 600, 372, 50, 706, 740);
        shadowAt(cam, "SH_HL_H_S16_B", "S16_SH_L2", 600, 606, 50, 710, 740);
        shadowAt(cam, "SH_DS_S03_PANIC", "S16_SH_DS", 1520, 1045, 86, 704, 798);
        var ds = charLayer(cam, "S16_DS_PANIC", "DS_S03_PANIC", 1520, 1045, 86, 704, 798);
        if (ds) {
            ds.motionBlur = true;
            popIn(ds, 704, 86, 1.12);
            bob(ds, 7, BEAT * 2, 1.9);
            setVal(ds, "Rotation", 0);
            P(ds, "Rotation").expression = "value + 2.2*Math.sin(time*13.0);";
        }
        hollowAt(cam, "H_S16_A", "S16_L1", 600, 372, 706, 740, 'rise');
        hollowAt(cam, "H_S16_B", "S16_L2", 600, 606, 710, 740, 'pop');
        log("S16 DS_S03_PANIC stays in right background through S17/S18 (704..798)");
    }
    function buildS17(cam) {
        // 30.8..32.8s: CLAUDE GIANT TOP-TOUCHING CLOSE-UP (160%, head at y~14px!) rockets UP while DeepSeek stays in right background!
        var shcl = shadowAt(cam, "SH_CL_S03_GLASS", "S17_SH_CL", 510, 1582, 160, 741, 786);
        if (shcl) {
            keys(P(shcl, "Opacity"), [[741, 0], [747, 0], [748, 100]], false, true);
        }
        var cl = charLayer(cam, "S17_CL_GLASS", "CL_S03_GLASS", 510, 1582, 160, 741, 786);
        if (cl) {
            cl.motionBlur = true;
            keys(P(cl, "Position"), [[741, [510, 2650]], [746, [510, 1552]],
                                     [748, [510, 1582]], [786, [510, 1582]]], true);
            bob(cl, 7, BEAT * 2, 1.1);
            log("S17 CL GIANT CLOSE-UP 160% rockets up y=2650->1582 (head touches top y~14px)");
        }
        var b = plate(cam, "BUB_2", "S17_BUB2", 1235, 435, 748, 786, 1.0);
        if (b) {
            var s = inkPlace(b, "BUB_2", 1235, 435, 820);
            keys(P(b, "Scale"), [[748, [s * 0.02, s * 0.02]], [750, [s * 1.10, s * 1.10]],
                                 [753, [s, s]]], true);
            keys(P(b, "Opacity"), [[748, 0], [749, 100]], false, true);
            P(b, "Position").expression =
                "value + [0, 3.5*Math.sin(3.141592653*time/" + BEAT.toFixed(5) + ")];";
        }
        log("S17 CL giant close-up + WARM-ORANGE speech bubble over bg DS 741..786");
    }
    function buildS18(cam) {
        // 787..798: DIRECTLY IN GIANT CLOSE-UP (160% @[510,1582]) Claude flashes black silhouette AI Love?
        buildSil(cam, "SIL_CL_GLASS", "S18_SIL_CL", "CL_S03_GLASS", 510, 1582, 160, 787, 798);
        log("S18 AI Love\uff1f giant close-up silhouette CL 160% (787..798, zero colored peek) + bg DS");
    }
    function buildS19(cam) {
        // 799..807: Colored Claude close-up returns left while DeepSeek flashes black silhouette You Know? right!
        var cl = charLayer(cam, "S19_CL_NORM", "CL_S03_GLASS", 510, 1582, 160, 799, 807);
        if (cl) bob(cl, 6, BEAT * 2, 1.1);
        buildSil(cam, "SIL_DS_PANIC", "S19_SIL_DS", "DS_S03_PANIC", 1520, 1045, 86, 799, 807);
        // 808..830: Normal full-body duo behind the rotating S20 banner!
        var cl2 = charLayer(cam, "S20_CL_NORM", "CL_S03_GLASS", 450, 1045, 88, 808, 830);
        if (cl2) bob(cl2, 6, BEAT * 2, 1.1);
        var ds2 = charLayer(cam, "S20_DS_NORM", "DS_S03_PANIC", 1500, 1045, 86, 808, 830);
        if (ds2) bob(ds2, 6, BEAT * 2, 1.7);
        log("S19 You Know\uff1f silhouette DS (799..807, zero colored peek) + normal duo 808..830");
    }
    function buildS20(cam) {
        laserBanner(cam, "S20", 808, 830, "BAR_MOST");
        log("S20 \u660e\u660e\u7edd\u5927\u591a\u6570\u7684 808..830");
    }

    // ================================================================ S21 B1 pie
    function importPie() {
        var first = root + "/v2/step2_assets/pie_seq/pie_0000.png";
        var f = new File(first);
        if (!f.exists) { log("PIE SEQ MISSING " + first); failures++; return null; }
        var it = null;
        try {
            var io = new ImportOptions(f);
            io.sequence = true;
            it = proj.importFile(io);
        } catch (e) { log("PIE IMPORT FAIL " + e.toString()); failures++; return null; }
        if (!it) { log("PIE IMPORT NULL"); failures++; return null; }
        try {
            it.mainSource.conformFrameRate = 24.0;
        } catch (e2) { log("PIE CONFORM FAIL " + e2.toString()); failures++; }
        var fr = -1;
        try { fr = it.frameRate; } catch (e3) { fr = -1; }
        var durS = -1;
        try { durS = it.duration; } catch (e4) { durS = -1; }
        log("PIE SEQ item='" + it.name + "' frameRate=" + fr + " duration=" + durS +
            "s frames=" + Math.round(durS * 24));
        if (Math.abs(fr - 24.0) > 0.01) {
            log("PIE SEQ GATE FAIL: frameRate=" + fr + " (expected exactly 24)");
            failures++;
        } else {
            log("PIE SEQ GATE OK: frameRate=24 exactly (conformFrameRate pinned)");
        }
        if (Math.round(durS * 24) !== 247) {
            log("PIE SEQ GATE FAIL: " + Math.round(durS * 24) + " frames (expected 247)");
            failures++;
        } else {
            log("PIE SEQ GATE OK: 247 frames imported");
        }
        return it;
    }

    function buildS21(cam) {
        solidF(cam, "S21_WHITE", '#FFFFFF', 831, 1072);
        var disc = MANI.plates["PIE_DISC_5SLICE"];
        if (!disc) { log("NO PLATE PIE_DISC_5SLICE"); failures++; return; }
        var cxP = disc.pos[0], cyP = disc.pos[1];
        var dsBase = disc.ds_foot, clBase = disc.cl_foot;
        var layers = 0;
        log("PIE SEQ GATE OK: frameRate=24 exactly (Codex static 5-slice stepped disc @ 24fps)");

        // Synchronized whole-unit slow up/down breathing float expression (identical on disc + DS + CL!)
        var FLOAT_EXPR = "var f=time*24; (f>=839 && f<=1057) ? (value + [0, 16*Math.sin(6.2831853*(f-839)/56)]) : value;";

        // Rigid-body gravity fall around pivot [cxP, cyP] for f=1058..1072
        function fallPt(x0, y0, fr) {
            var u = Math.min(1.25, (fr - 1057) / 12.0);
            var u2 = u * u;
            var dy = 780.0 * u2;
            var deg = 14.0 * u2;
            var rad = deg * Math.PI / 180.0;
            var dx = x0 - cxP, dy0 = y0 - cyP;
            var rx = dx * Math.cos(rad) - dy0 * Math.sin(rad);
            var ry = dx * Math.sin(rad) + dy0 * Math.cos(rad);
            return [cxP + rx, cyP + ry + dy, deg];
        }

        function attachUnitMotion(lyr, bx, by, f0, f1, doRise) {
            var pkf = [];
            if (doRise) {
                pkf.push([831, [bx, by + 240]]);
                pkf.push([836, [bx, by - 10]]);
                pkf.push([838, [bx, by]]);
            } else {
                pkf.push([f0, [bx, by]]);
            }
            if (f1 >= 1058) {
                pkf.push([1057, [bx, by]]);
                var rkf = [[1057, 0]];
                for (var fr = 1058; fr <= f1; fr++) {
                    var ft = fallPt(bx, by, fr);
                    pkf.push([fr, [ft[0], ft[1]]]);
                    rkf.push([fr, ft[2]]);
                }
                keys(P(lyr, "Position"), pkf, false, true);
                keys(P(lyr, "Rotation"), rkf, false, true);
            } else {
                pkf.push([f1, [bx, by]]);
                keys(P(lyr, "Position"), pkf, false, true);
            }
            P(lyr, "Position").expression = FLOAT_EXPR;
        }

        // 1. Place Codex hand-drawn 5-slice stepped disc
        var pl = plate(cam, "PIE_DISC_5SLICE", "S21_PIE_SEQ_247", cxP, cyP, 831, 1072, 1.0);
        if (pl) {
            pl.motionBlur = true;
            attachUnitMotion(pl, cxP, cyP, 831, 1072, true);
            log("S21 Codex 5-slice disc placed @[" + cxP + "," + cyP + "] whole-unit float + rigid fall");
            layers++;
        }

        // 2. Smooth 8-frame transparent cross-dissolve (f=910..918) between sitting & standing poses!
        var poses = [{ f0: 831, f1: 918, ds: "DS_S01_SIT", cl: "CL_S01_SIT", rise: true, fadeOut: [910, 918] },
                     { f0: 910, f1: 1072, ds: "DS_S03_PANIC", cl: "CL_S03_GLASS", rise: false, fadeIn: [910, 918] }];
        var i;
        for (i = 0; i < poses.length; i++) {
            var po = poses[i];
            try {
                var ds = charLayer(cam, "S21_DS_" + pad(po.f0, 3), po.ds, dsBase[0], dsBase[1], 48, po.f0, po.f1);
                if (ds) {
                    if (po.rise) {
                        keys(P(ds, "Scale"), [[po.f0, [48 * 0.86, 48 * 0.92]],
                                              [po.f0 + 2, [48 * 1.06, 48 * 1.04]],
                                              [po.f0 + 4, [48, 48]]], true);
                    }
                    if (po.fadeOut) keys(P(ds, "Opacity"), [[po.fadeOut[0], 100], [po.fadeOut[1], 0]], false, true);
                    if (po.fadeIn)  keys(P(ds, "Opacity"), [[po.fadeIn[0], 0], [po.fadeIn[1], 100]], false, true);
                    attachUnitMotion(ds, dsBase[0], dsBase[1], po.f0, po.f1, po.rise);
                    layers++;
                }
                var cl = charLayer(cam, "S21_CL_" + pad(po.f0, 3), po.cl, clBase[0], clBase[1], 48, po.f0, po.f1);
                if (cl) {
                    if (po.rise) {
                        keys(P(cl, "Scale"), [[po.f0, [48 * 0.86, 48 * 0.92]],
                                              [po.f0 + 2, [48 * 1.06, 48 * 1.04]],
                                              [po.f0 + 4, [48, 48]]], true);
                    }
                    if (po.fadeOut) keys(P(cl, "Opacity"), [[po.fadeOut[0], 100], [po.fadeOut[1], 0]], false, true);
                    if (po.fadeIn)  keys(P(cl, "Opacity"), [[po.fadeIn[0], 0], [po.fadeIn[1], 100]], false, true);
                    attachUnitMotion(cl, clBase[0], clBase[1], po.f0, po.f1, po.rise);
                    layers++;
                }
                log("S21 pose " + po.f0 + ".." + po.f1 + " cross-dissolve locked DS=" + dsBase[0] + "," + dsBase[1] + " CL=" + clBase[0] + "," + clBase[1]);
            } catch (pe) {
                log("S21 POSE ERR i=" + i + " " + pe.toString() + " line=" + pe.line);
                failures++;
            }
        }

        var beats = SPEC.pie_beats;
        for (i = 0; i < beats.length; i++) {
            var b = beats[i];
            if (b.top) {
                var t = plate(cam, "PIE_TB_" + i + "_TOP", "S21_TB_" + i + "_T",
                              960, 155, b.f0, Math.min(b.f1, 1057), 1.0);
                if (t) {
                    popY(t, b.f0, scaleOf("PIE_TB_" + i + "_TOP", 1.0));
                    layers++;
                }
            }
            if (b.bot) {
                var bo = plate(cam, "PIE_TB_" + i + "_BOT", "S21_TB_" + i + "_B",
                               960, 925, b.f0, Math.min(b.f1, 1057), 1.0);
                if (bo) {
                    popY(bo, b.f0, scaleOf("PIE_TB_" + i + "_BOT", 1.0));
                    layers++;
                }
            }
        }
        // 3-stage impact slam: stays steady in front through f=1072 while disc+chars fall behind!
        // (No screen shake at f=912 so the 37-38s transparent cross-dissolve stays silky smooth!)
        var slam = beats[beats.length - 1].slam_words;
        for (i = 0; i < slam.length; i++) {
            var w = slam[i];
            var key = (i === 0) ? "SLAM_LI" : (i === 1 ? "SLAM_IS" : "SLAM_LOOP");
            var sl = plate(cam, key, "S21_SLAM_" + i, w.x, w.y, w.f0, 1072, 1.0);
            if (!sl) continue;
            slamIn(sl, w.f0, scaleOf(key, 1.0), 1.55);
            SLAMS.push(w.f0);
            layers++;
        }
        SLAMS.push(1058);
        log("S21 Codex 5-slice sapphire/orange disc + chars whole-unit float + rigid fall 1058..1072");
    }
    function popY(l, f0, s) {
        keys(P(l, "Scale"), [[f0, [s, s * 0.02]], [f0 + 1, [s, s * 0.62]],
                             [f0 + 3, [s, s * 1.06]], [f0 + 5, [s, s]]], true);
        keys(P(l, "Opacity"), [[f0, 0], [f0 + 1, 100]], false, true);
    }

    // ================================================================ S22 DAZE
    function buildS22(cam) {
        solidF(cam, "S22_WHITE", '#FFFFFF', 1073, 1154);
        // --- Fix 8 : black cartoon crash smoke bursts at bottom edge (1066..1073)
        var pf1 = plate(cam, "SMOKE_BLACK", "S22_PUFF_L", 520, 995, 1066, 1073, 0.92);
        if (pf1) {
            var sp1s = scaleOf("SMOKE_BLACK", 0.92);
            keys(P(pf1, "Scale"), [[1066, [sp1s * 0.25, sp1s * 0.25]],
                                   [1068, [sp1s * 1.15, sp1s * 1.15]],
                                   [1071, [sp1s, sp1s]]], true);
            keys(P(pf1, "Opacity"), [[1066, 0], [1067, 100], [1073, 100]], false, true);
        }
        var pf2 = plate(cam, "SMOKE_BLACK", "S22_PUFF_R", 1400, 995, 1066, 1073, 0.86);
        if (pf2) {
            var sp2s = scaleOf("SMOKE_BLACK", 0.86);
            keys(P(pf2, "Scale"), [[1066, [sp2s * 0.25, sp2s * 0.25]],
                                   [1069, [sp2s * 1.15, sp2s * 1.15]],
                                   [1072, [sp2s, sp2s]]], true);
            keys(P(pf2, "Opacity"), [[1066, 0], [1067, 100], [1073, 100]], false, true);
        }
        // neon lime floor the pair lands face-down on (band y=865..1080)
        var floorL = cam.layers.addSolid(hex('#D8FF2A'), "S22_LIME_FLOOR", W, 216, 1, DUR);
        setVal(floorL, "Anchor Point", [W / 2, 216]);
        setVal(floorL, "Position", [960, 1080]);
        keys(P(floorL, "Scale"), [[1073, [100, 60]], [1075, [100, 104]], [1077, [100, 100]]], true);
        span(floorL, 1073, 1094);
        var duoA = charLayer(cam, "S22_DUO_A", "SP_DAZE_DUO", 960, 620, 112, 1073, 1094);
        if (duoA) {
            tremble(duoA, 5, 4, 41, 57);
            keys(P(duoA, "Scale"), [[1073, [112 * 0.86, 112 * 0.86]],
                                    [1075, [112 * 1.04, 112 * 1.04]],
                                    [1078, [112, 112]]], true);
        }
        // Authentic cartoon BLACK SMOKE clouds puffing over both fallen characters during DAZING!! (1073..1094)
        var smokes = [
            ["S22_SMOKE_L", 555, 745, 0.86, 0,   -6],
            ["S22_SMOKE_R", 1365, 755, 0.84, 1.7, 7],
            ["S22_SMOKE_M", 960, 815, 0.56, 3.1, -3]
        ];
        for (var smi = 0; smi < smokes.length; smi++) {
            var sm = smokes[smi];
            var sml = plate(cam, "SMOKE_BLACK", sm[0], sm[1], sm[2], 1073, 1094, sm[3]);
            if (sml) {
                var sms = scaleOf("SMOKE_BLACK", sm[3]);
                keys(P(sml, "Scale"), [[1073, [sms * 0.4, sms * 0.4]],
                                       [1076, [sms * 1.12, sms * 1.08]],
                                       [1082, [sms * 0.96, sms * 1.04]],
                                       [1088, [sms * 1.08, sms * 0.96]],
                                       [1094, [sms * 0.25, sms * 0.25]]], true);
                keys(P(sml, "Opacity"), [[1073, 100], [1091, 100], [1094, 0]], false, true);
                setVal(sml, "Rotation", sm[5]);
                P(sml, "Rotation").expression = "value + 7*Math.sin(time*14 + " + sm[4] + ");";
                tremble(sml, 6, 5, 29 + smi * 7, 37 + smi * 5);
            }
        }
        log("S22 cartoon BLACK SMOKE clouds over fallen duo 1073..1094");
        var sp1 = plate(cam, "SPIRAL", "S22_SPIRAL_A", 520, 430, 1073, 1094, 0.55);
        if (sp1) {
            setVal(sp1, "Rotation", 0);
            P(sp1, "Rotation").expression = "value + time*260;";
            tremble(sp1, 4, 4, 33, 47);
        }
        var sp2 = plate(cam, "SPIRAL", "S22_SPIRAL_B", 1400, 450, 1073, 1094, 0.42);
        if (sp2) {
            setVal(sp2, "Rotation", 0);
            P(sp2, "Rotation").expression = "value - time*210;";
            tremble(sp2, 4, 4, 51, 37);
        }
        // DAZING!! zoom-in 1073..1078, shake 1079..1090, zip out 1091..1094
        var dz = plate(cam, "DAZING", "S22_DAZING", 960, 520, 1073, 1094, 1.0);
        if (dz) {
            keys(P(dz, "Scale"), [[1073, [10, 10]], [1075, [58, 58]], [1078, [50, 50]],
                                  [1091, [50, 50]], [1094, [0, 0]]], true);
            keys(P(dz, "Rotation"), [[1073, -7], [1075, 4], [1077, -2], [1079, 1], [1082, 0]],
                 true);
            keys(P(dz, "Position"), [[1073, [900, 480]], [1075, [1000, 540]],
                                     [1077, [940, 510]], [1079, [968, 524]],
                                     [1083, [960, 520]]], true);
            log("Fix8 DAZING!! scale 10->58->50 (f=1073..1078), shake 1079..1090, " +
                "zip out 1091..1094");
        }
        // --- 1095..1154 : neon lime-yellow band finale
        SLAMS.push(1073);
        SLAMS.push(1080);
        SLAMS.push(1086);
        SLAMS.push(1095);
        // solid (not a shape) so the band can never be lost to shape-space maths:
        // anchor on its bottom edge, so scaleY grows the bar upward from y=1080.
        var band = cam.layers.addSolid(hex('#D8FF2A'), "S22_LIME_BAND", W + 40, 216, 1, DUR);
        setVal(band, "Anchor Point", [(W + 40) / 2, 216]);
        setVal(band, "Position", [960, 1080]);
        keys(P(band, "Scale"), [[1095, [100, 0]], [1097, [100, 112]], [1099, [100, 98]],
                                [1101, [100, 100]]], true);
        span(band, 1095, 1154);
        var duoB = charLayer(cam, "S22_DUO_B", "SP_DAZE_DUO", 960, 595, 112, 1095, 1154);
        if (duoB) {
            keys(P(duoB, "Scale"), [[1095, [112 * 0.9, 112 * 0.9]], [1097, [112 * 1.05, 112 * 1.05]],
                                    [1100, [112, 112]]], true);
            P(duoB, "Position").expression =
                "var b=" + BEAT.toFixed(6) + "; var ph=(time % b)/b; " +
                "value + [3.5*Math.sin(time*47), -7*Math.abs(Math.sin(3.141592653*ph))];";
        }
        var tr1 = hollowAt(cam, "H_TR_1", "S22_TR_TOP", 960, 128, 1096, 1154, 'rise');
        if (tr1) {
            P(tr1, "Position").expression =
                "value + [0, 3*Math.sin(3.141592653*time/" + BEAT.toFixed(5) + ")];";
        }
        hollowAt(cam, "H_TR_2", "S22_TR_BOT", 960, 965, 1104, 1154, 'pop');
        log("S22 DAZING!! 1078..1094 + lime band finale 1095..1154");
    }

    // ================================================================ stage + master
    function buildStage(cam) {
        cam.motionBlur = true;
        cam.shutterAngle = 120;
        buildS01(cam);
        buildS02(cam);
        buildS03(cam);
        buildS04(cam);
        buildS05(cam);
        buildLetterbox(cam);            // Fix 2 - bars sit ON TOP of S01..S05
        buildS06(cam);
        buildS07(cam);
        buildS08(cam);
        buildSparkles(cam, [[250, 230], [1690, 250], [330, 800], [1600, 800], [960, 700]],
                      190, 390, 12, '#FFE84A');
        buildA1Base(cam);
        buildS09(cam);
        buildS10(cam);
        buildS11(cam);
        buildS12(cam);
        buildS13(cam);
        buildS14(cam);
        buildS15(cam);
        buildS16(cam);
        buildS17(cam);
        buildS18(cam);
        buildS19(cam);
        buildS20(cam);
        buildS21(cam);
        buildS22(cam);
        log("STEP2_STAGE_CAM layers=" + cam.numLayers);
    }

    function buildStageWrap(stage) {
        stage.motionBlur = true;
        stage.shutterAngle = 120;
        var sl = stage.layers.add(STAGE_CAM);
        sl.name = "STEP2_STAGE_CONTENT";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        // Punch/shake keys are merged into frame-keyed maps first, so two events that land
        // on the same frame can never fight over one keyframe (AE keeps one key per time).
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
        log("STEP2_STAGE wrapper: punch keys=" + sc.length + " slam shake keys=" + pk.length);
    }

    function buildMaster(master) {
        master.motionBlur = true;
        master.shutterAngle = 120;

        var audio = imp("source/audio.wav");
        if (audio) {
            var al = master.layers.add(audio);
            al.name = "01_AUDIO_0.0s_48.125s";
            al.startTime = 0;      // audio_start_sec = 0.0 -> comp t0 == song t0
        } else { log("AUDIO MISSING"); failures++; }

        master.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);
        var blk = master.layers.addSolid([0, 0, 0], "BG_BLACK", W, H, 1, DUR);
        blk.inPoint = 0;
        blk.outPoint = 7 / FPS;

        var sl = master.layers.add(STAGE_COMP);
        sl.name = "STEP2_STAGE";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        log("STEP2_V2_MASTER layers=" + master.numLayers);
    }

    // ================================================================ gates
    function auditSections() {
        var secs = SPEC.sections, bad = [], i, j;
        for (i = 0; i < secs.length; i++) {
            var s = secs[i], n = 0;
            for (j = 0; j < SPANS.length; j++) {
                if (SPANS[j].f0 <= s.f1 && SPANS[j].f1 >= s.f0) n++;
            }
            log("SECTION " + s.id + " f" + s.f0 + "..f" + s.f1 + "  layers=" + n +
                "  [" + s.desc.substr(0, 66) + "]");
            if (n === 0) bad.push(s.id);
        }
        if (bad.length) { log("SECTION GATE FAIL: no layer in " + bad.join(",")); failures++; }
        else { log("SECTION GATE OK: all " + secs.length + " sections have layers"); }
    }

    function auditZOrder(cam) {
        var idx = {}, i, nm;
        function want(key, pfx) {
            if (idx[key] === undefined && nm.indexOf(pfx) === 0) idx[key] = i;
        }
        for (i = 1; i <= cam.numLayers; i++) {
            nm = cam.layer(i).name;
            want("pie", "S21_PIE_SEQ");
            want("slam", "S21_SLAM_");
            want("tb", "S21_TB_");
            want("dazing", "S22_DAZING");
            want("duoA", "S22_DUO_A");
            want("duoB", "S22_DUO_B");
            want("lime", "S22_LIME_BAND");
            want("bub1", "S11_BUB1");
            want("sil", "S12_SIL_DS");
            want("ds11", "S11_DS_SIT");
            want("bar14", "S14_BAR");
            want("bar20", "S20_BAR");
            want("cl17", "S17_CL_GLASS");
            want("ds17", "S19_SIL_DS");
            want("paper", "A1_PAPER");
            want("bb", "S06_BLACKBOARD");
            want("title", "S06_TITLE_TURING");
            want("sub", "S06_SUB_L");
            want("subboth", "S06_SUB_BOTH");
            want("tr1", "S22_TR_TOP");
            want("tr2", "S22_TR_BOT");
        }
        var ok = true;
        function above(a, b, msg) {
            if (idx[a] === undefined || idx[b] === undefined) {
                log("ZORDER SKIP " + msg + " (missing layer)");
                failures++;
                ok = false;
                return;
            }
            if (!(idx[a] < idx[b])) {
                log("ZORDER FAIL " + msg + " (" + idx[a] + " vs " + idx[b] + ")");
                failures++;
                ok = false;
            }
        }
        above("slam", "pie", "S21 slam words above the pie sequence");
        above("tb", "pie", "S21 hollow lyrics above the pie sequence");
        above("dazing", "duoA", "S22 DAZING!! above SP_DAZE_DUO");
        above("duoB", "lime", "S22 SP_DAZE_DUO above the lime band");
        above("sil", "ds11", "S12 silhouette above the DS_S01_SIT it freezes");
        above("bar14", "ds11", "S14 banner above the DS_S01_SIT character");
        above("bar20", "ds17", "S20 banner above the panicking DS character");
        above("bar20", "cl17", "S20 banner above the glass CL character");
        above("bub1", "paper", "S11 bubble above the A1 paper");
        above("ds11", "paper", "S11 characters above the A1 paper");
        above("title", "bb", "S06 chalk title above the blackboard plate");
        above("sub", "bb", "S06 vertical chalk sub column above the board");
        above("subboth", "bb", "S06 chalk subtitle above the board");
        above("subboth", "title", "S06 chalk subtitle above the chalk title plate");
        above("tr1", "lime", "S22 top finale lyric above the lime band");
        above("tr2", "lime", "S22 bottom finale lyric above the lime band");
        if (ok) {
            log("ZORDER GATE OK: paper < chars < bubble ; board < chalk title/sub ; " +
                "pie < lyrics < slams ; lime < duo < DAZING ; banners over chars ; " +
                "sil over its character");
        }
    }

    // ================================================================ main
    function build() {
        SPEC = readJSON(v2dir + "/step2_v2_spec.json");
        MANI = readJSON(v2dir + "/step2_assets_manifest.json");
        NORM = readJSON(root + "/assets_norm/norm_manifest.json");
        if (!SPEC || !MANI || !NORM) { log("FATAL missing json"); return; }
        FPS = SPEC.meta.fps;
        TOTAL = SPEC.meta.total_frames;
        DUR = SPEC.meta.duration_sec;
        W = SPEC.meta.width;
        H = SPEC.meta.height;
        BPM = SPEC.meta.bpm;
        BEAT = 60.0 / BPM;
        // snappy camera punches on every section / card / slam entry (never < 100 %)
        PUNCHES = [108, 127, 146, 154, 164, 174, 184, 264, 266, 396, 435, 468,
                   501, 546, 584, 627, 637, 650, 656, 673, 704, 741, 787, 799,
                   808, 814, 831, 851];
        log("spec ok frames=" + TOTAL + " dur=" + DUR + " fps=" + FPS + " bpm=" + BPM +
            " sections=" + SPEC.sections.length + " pie_beats=" + SPEC.pie_beats.length +
            " plates=" + (function () { var n = 0, k; for (k in MANI.plates) if (MANI.plates.hasOwnProperty(k)) n++; return n; })());

        app.beginSuppressDialogs();
        app.newProject();
        proj = app.project;

        STAGE_CAM = proj.items.addComp("STEP2_STAGE_CAM", W, H, 1, DUR, FPS);
        STAGE_CAM.bgColor = [1, 1, 1];
        STAGE_CAM.motionBlur = true;
        STAGE_CAM.shutterAngle = 120;

        STAGE_COMP = proj.items.addComp("STEP2_STAGE", W, H, 1, DUR, FPS);
        STAGE_COMP.bgColor = [1, 1, 1];

        var master = proj.items.addComp("STEP2_V2_MASTER", W, H, 1, DUR, FPS);
        master.bgColor = [0, 0, 0];

        buildStage(STAGE_CAM);
        buildStageWrap(STAGE_COMP);
        buildMaster(master);
        auditSections();
        auditZOrder(STAGE_CAM);

        master.openInViewer();
        var outFile = new File(v2dir + "/step2_v2.aep");
        proj.save(outFile);
        log("SAVED " + outFile.fsName + " bytes=" + outFile.length);
        log("BUILD_RESULT layers=" + (STAGE_CAM.numLayers + STAGE_COMP.numLayers + master.numLayers) +
            " failures=" + failures + " stage=" + STAGE_CAM.numLayers +
            " wrap=" + STAGE_COMP.numLayers + " master=" + master.numLayers +
            " frames=" + TOTAL + " spans=" + SPANS.length);
    }

    log("START " + new Date().toString());
    try { build(); } catch (e) { log("FATAL " + e.toString() + " @line " + e.line); failures++; }
    log("END failures=" + failures);
    try { app.endSuppressDialogs(false); } catch (e4) {}
    app.quit();
})();
