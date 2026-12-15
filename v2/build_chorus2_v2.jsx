// build_chorus2_v2.jsx - After Effects 2022 project builder for Turing Love v2, Chorus 2
// Run: "<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe" -r "<repo>\v2\build_chorus2_v2.jsx"
//
// Reads  v2/chorus2_v2_spec.json            (authoritative frame-locked choreography)
//        v2/chorus2_assets_manifest.json     (2x plates + their sizes)
//        assets_norm/norm_manifest.json      (sprite anchors / visible sizes)
//
// Builds   CH2_3D_CUBE          900x900  real 3D wireframe cube: 50 mm camera + 3D null
//                                        tumble (rotX/Y/Z expressions + beat scale pulse)
//                                        + 6 x 320x320 stroked 3D faces (4 px frame,
//                                        2 px cross grid) parented to CUBE_CTRL
//         CH2_STAGE_CAM       1920x1080 multi-plane pastel stage: theme base, 45 deg
//                                        scrolling candy stripes (modular expression),
//                                        beat-pulsing giant circles, drifting triangles,
//                                        expanding ripple rings, hook colour-split bars,
//                                        the 3D cube, characters, hollow BACK_TB lyric
//                                        plates (in front of the characters), comic props,
//                                        hook letters, BPM blocks, sparkles
//         CH2_STAGE           1920x1080 one layer: CH2_STAGE_CAM carrying the entry zoom +
//                                        every beat camera punch (so the inset crop of the
//                                        master never breathes with the punch)
//         CHORUS2_V2_MASTER   1920x1080 white plate + CH2_STAGE masked to [32,32,1888,1048]
//                                        + crisp white flash + inset hairline border
//
// AE 2022 scripting notes for this install (probed, do not "fix"):
//   * leaf transform properties resolve by DISPLAY NAME ("Position", "X Rotation", ...);
//     their ADBE matchNames return null.  PropertyGroups do resolve by matchName.
//   * mask path / feather have no resolvable name -> accessed by property INDEX (1 / 2).
//   * reading .value throws in this build, so the builder only ever writes.
// Choreography -> sprites: the importer is fully dynamic.  Every character key named by
//   chorus2_v2_spec.json (incl. the 12 new hand-drawn dance keys CL_Q07..Q12 / DS_Q07..Q12)
//   is resolved out of assets_norm/norm_manifest.json and imported up front, then gated.
// Cel-animation rule (CRITICAL, v2.8 "zero wobble"): EVERY character segment is a 2D cel
//   beat -> NO vertical hop, NO left-right lean, NO rotation tilt, NO squash-stretch pop.
//   Scale stays exactly [flip?-bs:bs, bs], Position stays exactly [fr.x, fr.y] and Rotation
//   stays at 0 deg on EVERY frame of EVERY layer, and motion blur is OFF on every character
//   layer, so the dance reads as crisp 2D hand-drawn cel swaps (3 cels per 142 BPM beat,
//   i.e. the spec's 一拍三 cadence) instead of jelly bouncing.
// Flip rule: the scaleX sign is decided ONCE per segment and every scale keyframe of that
//   segment is normalised through S() -> flip always writes -Math.abs(scaleX), never a
//   positive X on a flipped segment (Q05_EGYPT 180 deg swing / Q06_SWAY L-R sway).
// Z-order law (bottom -> top): bg base < stripes < big shapes < ripples < hook bars <
//   3D cube < characters (CL_Q*, DS_Q*, DUO_POINT) < BACK_TB lyrics < comic props <
//   hook letters < BPM < sparkles
// The BACK_TB lyric plates are HOLLOW-outline typography (translucent 15 % interior +
// opaque coloured ring + thin white halo, forged in v2/build_chorus2_assets.py), so they
// are layered IN FRONT of the characters: hair / faces / dresses read through the letters
// while every Chinese and English glyph stays 100 % legible.
// v2.10 EXACT ORIGINAL-MV TRANSLATION RIG (supersedes the v2.9 "zero translation" law):
//   the cel table, the framing marks and the 0 deg / constant-scale / no-blur law are all
//   unchanged - what is new is that each choreography segment may carry a `pos_kfs`
//   `[lf, dx, dy]` translation curve measured straight off source/turing_love_orig.mp4.
//   Only 4 families may translate (inward pointing / settle dips / U-wave / hand-flick);
//   every hold frame is exactly (0, 0).  The DUO_POINT beat is split into DUO_POINT_CL +
//   DUO_POINT_DS so the two halves can slide inward independently and re-join with zero
//   seam at rest.
#target aftereffects
(function () {
    var scriptFile = new File($.fileName);
    var v2dir = scriptFile.parent.fsName;
    var root = scriptFile.parent.parent.fsName;
    var logPath = v2dir + "/build_chorus2_v2_log.txt";
    var opened = false, failures = 0, proj = null;
    var FPS = 24, TOTAL = 645, DUR = 26.875, W = 1920, H = 1080;
    var INSET = [32, 32, 1888, 1048];
    var BPM = 142, BEAT = 60.0 / 142.0;
    var SPEC = null, MANI = null, NORM = null, MANI3 = null;
    var PUNCHES = [];
    var STAGE_CAM = null, STAGE_COMP = null;
    var FLIP_CHECKS = [];          // {name, flip, sxs:[scaleX of every written scale key]}
    var CEL_N = 0, HOLD_N = 0;     // cel beats (planted) vs main-beat holds (pop + hop)
    var WOBBLE = [];               // one zero-wobble audit record per character layer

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
    // Display name only (matchNames do not resolve for leaves in this AE build).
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

    // AE wants one KeyframeEase per *internal* dimension (Scale always has 3, even 2D),
    // so probe the working arity on key 1 and reuse it for every key.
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

    // kfs: [[frame, value], ...] - write only, never reads .value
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
    function addLine(g, pts) {
        var pg = gcontents(g).addProperty("ADBE Vector Shape - Group");
        var sh = new Shape();
        sh.vertices = pts;
        sh.closed = false;
        var z = [];
        for (var i = 0; i < pts.length; i++) z.push([0, 0]);
        sh.inTangents = z;
        sh.outTangents = z;
        pg.property("Path").setValue(sh);
        return pg;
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

    // ---------------------------------------------------------------- theme colour keys
    function applyTheme(prop, pick) {
        var th = SPEC.bg_themes, out = [], prev = null;
        for (var i = 0; i < th.length; i++) {
            var col = hex(pick(th[i]));
            if (i === 0) { out.push([0, col]); }
            else { out.push([th[i].lf0, prev]); out.push([th[i].lf0 + 12, col]); }
            prev = col;
        }
        out.push([TOTAL - 1, prev]);
        keys(prop, out, false, true);
    }

    // ================================================================ CH2_3D_CUBE
    function buildCube(cube) {
        cube.motionBlur = false;
        cube.bgColor = [0, 0, 0];

        var cam = cube.layers.addCamera("CUBE_CAM_50mm", [450, 450]);
        setVal(cam, "Point of Interest", [450, 450, 0]);
        setVal(cam, "Position", [450, 450, -1100]);
        try {
            cam.property("ADBE Camera Options Group").property("Zoom").setValue(1250);   // true 50 mm on a 900 px comp
        } catch (e) { log("CAM ZOOM FAIL " + e.toString()); failures++; }

        var ctrl = cube.layers.addNull();
        ctrl.name = "CUBE_CTRL";
        ctrl.threeDLayer = true;
        setVal(ctrl, "Anchor Point", [450, 450, 0]);
        setVal(ctrl, "Position", [450, 450, 0]);
        P(ctrl, "X Rotation").expression = "time * 26";
        P(ctrl, "Y Rotation").expression = "time * 42";
        P(ctrl, "Z Rotation").expression = "time * 14";
        P(ctrl, "Scale").expression =
            "var b=60.0/142.0; var ph=(time % b)/b; var s=100+6*(0.5-0.5*Math.cos(6.283185307*ph)); [s,s,s];";

        // children live in the parent's layer space (origin = parent top-left), so a child
        // at [450,450,z] lands on the comp centre while the parent anchor [450,450] stays
        // the rotation / scale pivot.
        var faces = [
            ["FACE_FRONT", [450, 450, 160], 0, 0, 0],
            ["FACE_BACK", [450, 450, -160], 0, 180, 0],
            ["FACE_RIGHT", [610, 450, 0], 0, -90, 0],
            ["FACE_LEFT", [290, 450, 0], 0, 90, 0],
            ["FACE_TOP", [450, 290, 0], 90, 0, 0],
            ["FACE_BOTTOM", [450, 610, 0], -90, 0, 0]
        ];
        for (var i = 0; i < faces.length; i++) {
            var f = faces[i];
            var l = shapeLayer(cube, f[0], [0, 0, 0], f[1]);
            l.threeDLayer = true;
            setVal(l, "X Rotation", f[2]);
            setVal(l, "Y Rotation", f[3]);
            setVal(l, "Z Rotation", f[4]);
            l.parent = ctrl;
            setVal(l, "Opacity", 85);
            var g1 = vgroup(l, "SQUARE");
            addRect(g1, [320, 320], [0, 0]);
            addStroke(g1, 4, [1, 1, 1]);
            var g2 = vgroup(l, "GRID");
            addLine(g2, [[-160, 0], [160, 0]]);
            addLine(g2, [[0, -160], [0, 160]]);
            addStroke(g2, 2, [1, 1, 1]);
        }
        log("CH2_3D_CUBE layers=" + cube.numLayers);
    }

    // ================================================================ CH2_STAGE_CAM
    function buildStage(cam) {
        cam.motionBlur = true;
        cam.shutterAngle = 120;

        // ---- 2a theme base
        var base = shapeLayer(cam, "BG_BASE", [0, 0], [960, 540]);
        var bg = vgroup(base, "BASE");
        addRect(bg, [W + 8, H + 8], [0, 0]);
        applyTheme(addFill(bg, hex(SPEC.bg_themes[0].base)), function (t) { return t.base; });

        // ---- 2b 45 deg scrolling candy stripes
        var stripes = shapeLayer(cam, "BG_STRIPES_45", [0, 0], [960, 540]);
        setVal(stripes, "Rotation", 45);
        setVal(stripes, "Opacity", 45);
        var sf = vgroup(stripes, "STRIPES");
        for (var s = -6; s <= 6; s++) addRect(sf, [150, 3400], [s * 340, 0]);
        applyTheme(addFill(sf, hex(SPEC.bg_themes[0].stripe)), function (t) { return t.stripe; });
        P(stripes, "Position").expression =
            "var P0=340; var k=0.70710678; var d=((time*85) % P0)*k; value + [d,d];";

        // ---- 2c giant beat-pulsing pastel shapes
        var sak = shapeLayer(cam, "BG_CIRCLE_SAKURA", [0, 0], [960, 540]);
        var sg = vgroup(sak, "SAKURA");
        addEllipse(sg, [840, 840], [0, 0]);
        applyTheme(addFill(sg, hex(SPEC.bg_themes[0].c2)), function (t) { return t.c2; });
        setVal(sak, "Opacity", 82);
        P(sak, "Scale").expression =
            "var b=60.0/142.0; var ph=(time % b)/b; var s=100+5*(0.5-0.5*Math.cos(6.283185307*ph)); [s,s];";

        var mint = shapeLayer(cam, "BG_CIRCLE_MINT", [0, 0], [960, 540]);
        var mg = vgroup(mint, "MINT");
        addEllipse(mg, [680, 680], [0, 0]);
        applyTheme(addFill(mg, hex(SPEC.bg_themes[0].c1)), function (t) { return t.c1; });
        setVal(mint, "Opacity", 70);
        P(mint, "Position").expression =
            "var t=time; [960+285*Math.sin(t*0.30+1.2), 470+125*Math.cos(t*0.22)];";

        var tris = [
            ["BG_TRI_A", 3, 300, [286, 292], -14, 6.5, 0.62],
            ["BG_TRI_B", 4, 260, [1652, 800], 18, -5.2, 0.48],
            ["BG_TRI_C", 3, 232, [1512, 214], 42, 4.4, 0.36]
        ];
        for (var t = 0; t < tris.length; t++) {
            var d = tris[t];
            var tl = shapeLayer(cam, d[0], [0, 0], d[3]);
            setVal(tl, "Rotation", d[4]);
            setVal(tl, "Opacity", 55);
            var tg = vgroup(tl, "TRI");
            addStar(tg, d[1], d[2], d[2] * 0.42, [0, 0]);
            applyTheme(addFill(tg, hex(SPEC.bg_themes[0].tri)), function (th) { return th.tri; });
            P(tl, "Rotation").expression = "value + time*" + d[5] + ";";
            P(tl, "Position").expression =
                "value + [" + (d[6] * 26).toFixed(1) + "*Math.sin(time*0.7+" + t + "), " +
                (d[6] * 18).toFixed(1) + "*Math.cos(time*0.55+" + t + ")];";
        }

        // ---- ripple rings on every hook start + every punch beat
        var ev = [], i, j;
        for (i = 0; i < SPEC.hook_flash_bars.length; i++) ev.push(SPEC.hook_flash_bars[i].lf0);
        for (i = 0; i < PUNCHES.length; i++) ev.push(PUNCHES[i]);
        ev.sort(function (a, b) { return a - b; });
        var uniq = [];
        for (i = 0; i < ev.length; i++) if (i === 0 || ev[i] !== ev[i - 1]) uniq.push(ev[i]);
        for (i = 0; i < uniq.length; i++) {
            var f0 = uniq[i];
            var rl = shapeLayer(cam, "BG_RIPPLE_" + pad(f0, 3), [0, 0], [960, 540]);
            var rg = vgroup(rl, "RING");
            addEllipse(rg, [600, 600], [0, 0]);
            addStroke(rg, 4, (i % 2 === 0) ? [1, 1, 1] : hex("#F58FC0"));
            setVal(rl, "Opacity", 0);
            keys(P(rl, "Scale"), [[f0, [20, 20]], [f0 + 12, [145, 145]]], true);
            keys(P(rl, "Opacity"), [[f0, 85], [f0 + 12, 0]], true);
            span(rl, f0, f0 + 13);
        }
        log("ripple rings=" + uniq.length);

        // ---- 2d hook flash colour-split bars
        for (i = 0; i < SPEC.hook_flash_bars.length; i++) {
            var hb = SPEC.hook_flash_bars[i];
            for (j = 0; j < 2; j++) {
                var dir = (j === 0) ? 1 : -1;
                var byy = (j === 0) ? 452 : 628;
                var bl = shapeLayer(cam, "HOOK_BAR_" + pad(hb.lf0, 3) + (j === 0 ? "A" : "B"),
                                    [0, 0], [960, byy]);
                setVal(bl, "Rotation", j === 0 ? -8.5 : 7.5);
                setVal(bl, "Opacity", 55);
                bl.motionBlur = true;
                var bg2 = vgroup(bl, "BAR");
                addRect(bg2, [2600, 196], [0, 0]);
                addFill(bg2, hex(j === 0 ? hb.c_a : hb.c_b));
                keys(P(bl, "Position"), [
                    [hb.lf0, [960 - 1350 * dir, byy]],
                    [hb.lf0 + 8, [960, byy]],
                    [Math.max(hb.lf0 + 9, hb.lf1 - 8), [960 + 620 * dir, byy]],
                    [hb.lf1, [960 + 1400 * dir, byy]]
                ], true);
                span(bl, hb.lf0, hb.lf1);
            }
        }

        // ---- 2e real 3D wireframe cube (2D layer on purpose: 2D Z-order stays solid)
        var cubeItem = proj.items.addComp("CH2_3D_CUBE", 900, 900, 1, DUR, FPS);
        buildCube(cubeItem);
        var cubeLayer = cam.layers.add(cubeItem);
        cubeLayer.name = "CH2_3D_CUBE";
        try { cubeLayer.collapseTransformation = false; } catch (e) {}
        setVal(cubeLayer, "Anchor Point", [450, 450]);
        setVal(cubeLayer, "Position", [960, 540]);
        log("cube layer anchored at 960,540");

        // characters first, hollow lyric plates on top of them, foreground props/hooks last
        buildCharacters(cam);
        buildBackLyrics(cam);
        buildProps(cam);
        buildHooks(cam);
        buildBPM(cam);
        buildSparkles(cam);
        buildTailCard(cam);

        auditZOrder(cam);
        auditPropPops();

        log("CH2_STAGE_CAM layers=" + cam.numLayers);
    }

    // ---------------------------------------------------------------- z-order gate
    // Verifies the new layering law on the built comp: every TB_* plate sits ABOVE every
    // character layer and BELOW every foreground prop / hook / BPM / sparkle layer.
    function auditZOrder(cam) {
        var tbTop = 1e9, tbBot = -1, chTop = 1e9, fgBot = -1;
        var tbN = 0, chN = 0, fgN = 0, i, nm;
        for (i = 1; i <= cam.numLayers; i++) {
            nm = cam.layer(i).name;
            if (nm.indexOf("TB_") === 0) {
                tbN++; if (i < tbTop) tbTop = i; if (i > tbBot) tbBot = i;
            } else if (nm.indexOf("CL_") === 0 || nm.indexOf("DS_") === 0 ||
                       nm.indexOf("DUO_") === 0) {
                chN++; if (i < chTop) chTop = i;
            } else if (nm.indexOf("PROP_") === 0 || nm.indexOf("BPM") === 0 ||
                       nm.indexOf("HEART_") === 0 || nm.indexOf("FX_SPARK_") === 0 ||
                       nm.indexOf("HOOK_L") === 0) {
                fgN++; if (i > fgBot) fgBot = i;
            }
        }
        log("ZORDER TB=" + tbN + " layers idx " + tbTop + ".." + tbBot +
            " | chars=" + chN + " top idx " + chTop +
            " | fg props/hooks/bpm/spark=" + fgN + " bottom idx " + fgBot);
        if (tbN === 0 || chN === 0 || fgN === 0) {
            log("ZORDER GATE FAIL: missing group (tb=" + tbN + " ch=" + chN + " fg=" + fgN + ")");
            failures++;
            return;
        }
        if (!(tbBot < chTop)) {
            log("ZORDER GATE FAIL: TB bottom idx " + tbBot +
                " is NOT above every character layer (top char idx " + chTop + ")");
            failures++;
        }
        if (!(tbTop > fgBot)) {
            log("ZORDER GATE FAIL: TB top idx " + tbTop +
                " is NOT below the foreground props/hooks (bottom fg idx " + fgBot + ")");
            failures++;
        }
        if (tbBot < chTop && tbTop > fgBot) {
            log("ZORDER GATE OK: characters < BACK_TB lyrics < foreground props/hooks/bpm/fx");
        }
    }

    // ================================================================ BACK lyrics
    function buildBackLyrics(cam) {
        var n = 0;
        for (var i = 0; i < SPEC.lyrics.length; i++) {
            var e = SPEC.lyrics[i];
            if (e.kind !== "BACK_TB") continue;
            var rec = MANI.back_tb[e.id];
            if (!rec) { log("NO TB ASSET " + e.id); failures++; continue; }
            // final resting centres: top y=122, bot y=948 (x is always the comp centre)
            var lines = [["top", 122, 96, "top_lf"], ["bot", 948, 974, "bot_lf"]];
            for (var k = 0; k < 2; k++) {
                var keyName = lines[k][0];
                var a = rec[keyName];
                var it = imp(a.file);
                if (!it) { failures++; continue; }
                var f0 = e[lines[k][3]];
                var lyr = cam.layers.add(it);
                lyr.name = "TB_" + e.id + "_" + keyName.toUpperCase();
                setVal(lyr, "Anchor Point", [a.w / 2, a.h / 2]);
                lyr.motionBlur = true;
                var cy = lines[k][1], cy0 = lines[k][2];
                var sx = a.scale, sy = a.scale;
                keys(P(lyr, "Scale"), [
                    [f0, [sx, 0]],
                    [f0 + 1, [sx, sy * 0.55]],
                    [f0 + 3, [sx, sy * 1.10]],
                    [f0 + 5, [sx, sy]]
                ], true);
                keys(P(lyr, "Position"), [
                    [f0, [960, cy0]],
                    [f0 + 3, [960, cy]],
                    [f0 + 5, [960, cy]]
                ], true);
                // v2.7 Fix 2: the final top/bottom lyric plates are 100% gone by
                // lf=640, so g=1796..1799 / g=4232..4235 show a clean stage.
                if (e.lf1 >= 639) {
                    keys(P(lyr, "Opacity"), [[635, 100], [640, 0]], false, true);
                    span(lyr, f0, 641);
                } else {
                    keys(P(lyr, "Opacity"), [
                        [Math.max(f0, e.lf1 - 1), 100],
                        [e.lf1 + 1, 0]
                    ], false, true);
                    span(lyr, f0, e.lf1 + 1);
                }
                n++;
            }
        }
        log("back lyrics layers=" + n);
    }

    // ================================================================ characters
    // Every character sprite the choreography references, in spec order, de-duplicated.
    // Nothing is hard-coded here: the keys come straight out of chorus2_v2_spec.json.
    function specCharKeys() {
        var out = [], seen = {}, i;
        function pushKey(nm) {
            if (nm && !seen[nm]) { seen[nm] = 1; out.push(nm); }
        }
        for (i = 0; i < SPEC.choreography.length; i++) {
            var seg = SPEC.choreography[i];
            // v2.10 U1: a DUO beat is TWO plates (DUO_POINT_CL + DUO_POINT_DS) now
            if (seg.kind === "DUO") { pushKey(seg.cl); pushKey(seg.ds); }
            else { pushKey(seg.cl); pushKey(seg.ds); }
        }
        return out;
    }

    // The 12 brand-new hand-drawn dance keys = 6 poses x (CL + DS).
    var NEW12_POSES = ["Q07_POINT_UP", "Q08_PALM_FLIP", "Q09_CHEST_WAVE",
                       "Q10_CHEST_CUP", "Q11_TURN_SHY", "Q12_BPM_CHEER"];

    // Dynamic pre-import + gates: resolve each spec key through assets_norm/norm_manifest.json,
    // import the plate, and prove the 12 new dance keys are all present and usable.
    function preloadCharacters() {
        var list = specCharKeys(), miss = [], n = 0, i, nm, norm;
        for (i = 0; i < list.length; i++) {
            nm = list[i];
            norm = NORM[nm];
            if (!norm) { miss.push(nm + "(no norm entry)"); failures++; continue; }
            if (!imp(norm.file)) { miss.push(nm + "(import failed)"); failures++; continue; }
            n++;
        }
        var newOk = 0, newMiss = [], k, side;
        for (i = 0; i < NEW12_POSES.length; i++) {
            for (k = 0; k < 2; k++) {
                side = (k === 0) ? "CL_" : "DS_";
                nm = side + NEW12_POSES[i];
                norm = NORM[nm];
                if (norm && cache[norm.file]) newOk++;
                else newMiss.push(nm);
            }
        }
        log("CHAR ASSET KEYS from spec=" + list.length + " imported=" + n);
        log("CHAR ASSET KEYS list " + list.join(","));
        if (newMiss.length) {
            log("NEW12 GATE FAIL (" + newOk + "/12) missing=" + newMiss.join(","));
            failures++;
        } else {
            log("NEW12 GATE OK: all 12 new dance keys imported (CL_Q07..Q12 + DS_Q07..Q12) [12/12]");
        }
        if (miss.length) {
            log("CHAR ASSET GATE FAIL: " + miss.join(","));
            failures++;
        } else {
            log("CHAR ASSET GATE OK: every spec character key resolved + imported");
        }
        return n;
    }

    // Flip gate: within one segment scaleX must never change sign (0 keys, one sign only).
    function auditFlip() {
        var bad = 0, flipN = 0, i, j, v, r;
        for (i = 0; i < FLIP_CHECKS.length; i++) {
            r = FLIP_CHECKS[i];
            if (r.flip) flipN++;
            for (j = 0; j < r.sxs.length; j++) {
                v = r.sxs[j];
                if (r.flip ? (v >= 0) : (v <= 0)) {
                    log("FLIP GATE FAIL " + r.name + " flip=" + r.flip +
                        " scaleX[" + j + "]=" + v);
                    bad++;
                }
            }
        }
        if (bad) {
            log("FLIP GATE FAIL: " + bad + " scaleX key(s) with an accidental sign");
            failures++;
        } else {
            log("FLIP GATE OK: " + FLIP_CHECKS.length + " character layers (" + flipN +
                " flipped) - every scaleX key keeps its intended sign");
        }
        log("CEL GATE: cel beats (planted 2D cel)=" + CEL_N +
            " steady | legacy main-beat holds (pop+hop)=" + HOLD_N);
        if (CEL_N === 0) { log("CEL GATE FAIL: no cel beat detected"); failures++; }
        if (HOLD_N !== 0) {
            log("CEL GATE FAIL: " + HOLD_N + " legacy pop+hop hold(s) survived");
            failures++;
        }
    }

    function buildCharacters(cam) {
        var n = 0;
        preloadCharacters();
        for (var i = 0; i < SPEC.choreography.length; i++) {
            var seg = SPEC.choreography[i];
            if (seg.kind === "DUO") {
                // v2.10 U1: CL half + DS half, both on the duo framing mark
                if (addChar(cam, "DUO", seg, i, "CL")) n++;
                if (addChar(cam, "DUO", seg, i, "DS")) n++;
            } else {
                if (addChar(cam, "CL", seg, i)) n++;
                if (addChar(cam, "DS", seg, i)) n++;
            }
        }
        auditFlip();
        auditZeroWobble();
        log("character layers=" + n);
    }

    // ---------------------------------------------------------------- v2.13 POP GATE
    // Every one of the 4 corner props AND its `\ Question! /` / `\ Answer! /` sticker is
    // checked against the v2.12 kinematics:
    //   * 24-frame visible window (lf1 - lf0 == 24) = 7f pop + 13f solid hold + 4f retract
    //   * motionBlur OFF -> 100 % solid and crisp, never a translucent streak
    //   * per-cameo bottom-centre pin (yb = ceil(1080 + (w*scale/2)*sin(14) + 12)) so the
    //     HIGHEST rotated bottom corner >= 1080 -> 0.0 px white gap on BOTH bottom corners
    //   * inward tilt triple (left +26/+14/+28, right -26/-14/-28), 12 deg settle bounce
    //   * the sticker's FULL rotated bbox stays inside 1920x1080 with a >= 24 px margin and
    //     never crosses into the sprite's face (top 24 % of a chibi plate = hair only)
    var POP_FACE_TOP_FRAC = 0.24;
    var POP_IN_FRAMES = 7, POP_OUT_FRAMES = 4, POP_WINDOW = 24, POP_MARGIN = 24;

    function auditPropPops() {
        var bad = 0, i, r, highest, lowest, rad, sc, wS, hS, ang, bw, bh, l, rr, t, bb;
        for (i = 0; i < POP_LOG.length; i++) {
            r = POP_LOG[i];
            if (r.text) {
                if (r.mb !== false) {
                    log("POP GATE FAIL " + r.id + " motionBlur=" + r.mb);
                    bad++;
                }
                sc = r.scale / 100.0;
                wS = r.w * sc;
                hS = r.h * sc;
                ang = Math.abs(r.rot) * Math.PI / 180.0;
                bw = wS * Math.cos(ang) + hS * Math.sin(ang);
                bh = wS * Math.sin(ang) + hS * Math.cos(ang);
                l = r.x - bw / 2.0;
                rr = r.x + bw / 2.0;
                t = r.y - bh / 2.0;
                bb = r.y + bh / 2.0;
                if (l < POP_MARGIN || rr > W - POP_MARGIN || t < POP_MARGIN ||
                    bb > H - POP_MARGIN) {
                    log("POP GATE FAIL " + r.id + " rotated bbox [" + Math.round(l) + "," +
                        Math.round(t) + " .. " + Math.round(rr) + "," + Math.round(bb) +
                        "] leaves the " + W + "x" + H + " frame (margin " + POP_MARGIN + ")");
                    bad++;
                }
                if (bb > r.faceTop) {
                    log("POP GATE FAIL " + r.id + " sticker bottom " + Math.round(bb) +
                        " covers the face (face top " + Math.round(r.faceTop) + ")");
                    bad++;
                }
                if (r.f1 - r.f0 < Math.round(POP_WINDOW * 0.6)) {
                    log("POP GATE FAIL " + r.id + " sticker window " + r.f0 + ".." + r.f1 +
                        " is shorter than the body's");
                    bad++;
                }
                log("  POP STICKER " + r.id + " '" + r.text + "'  rotated bbox x " +
                    Math.round(l) + ".." + Math.round(rr) + "  y " + Math.round(t) + ".." +
                    Math.round(bb) + "  (frame " + W + "x" + H + ", face top " +
                    Math.round(r.faceTop) + " -> " + Math.round(r.faceTop - bb) +
                    " px clear)  rot " + r.rot + "  motionBlur=false");
                continue;
            }
            rad = POP_TILT.out * Math.PI / 180.0;
            // bottom-centre anchor: the keyframed y IS the plate's bottom-centre point, so
            // the HIGHEST rotated bottom corner is y - (w/2)*sin(tilt) and the LOWEST one is
            // y + (w/2)*sin(tilt).
            highest = r.y - (r.w * r.scale / 100.0) / 2.0 * Math.abs(Math.sin(rad));
            lowest = r.y + (r.w * r.scale / 100.0) / 2.0 * Math.abs(Math.sin(rad));
            if (highest < H) {
                log("POP GATE FAIL " + r.id + " highest_bottom_corner_y=" + highest.toFixed(1) +
                    " < " + H + " (white gap under the outer rotated bottom corner)");
                bad++;
            }
            if (lowest < H) {
                log("POP GATE FAIL " + r.id + " lowest corner " + lowest.toFixed(1) + " < " +
                    H + " (bottom-edge gap must be 0 px)");
                bad++;
            }
            if (r.side !== "left" && r.side !== "right") {
                log("POP GATE FAIL " + r.id + " side=" + r.side);
                bad++;
            }
            if (Math.abs(r.tilt[1]) !== POP_TILT.out || Math.abs(r.tilt[0]) !== POP_TILT.hidden ||
                Math.abs(r.tilt[2]) !== POP_TILT.retract) {
                log("POP GATE FAIL " + r.id + " tilt=" + r.tilt.join(","));
                bad++;
            }
            if (r.f1 - r.f0 !== POP_WINDOW) {
                log("POP GATE FAIL " + r.id + " window " + r.f0 + ".." + r.f1 + " != " +
                    POP_WINDOW + "f");
                bad++;
            }
            if (r.popIn !== POP_IN_FRAMES || r.popOut !== POP_OUT_FRAMES) {
                log("POP GATE FAIL " + r.id + " popIn=" + r.popIn + " popOut=" + r.popOut);
                bad++;
            }
            if (r.mb !== false) {
                log("POP GATE FAIL " + r.id + " motionBlur=" + r.mb + " (must stay crisp)");
                bad++;
            }
        }
        if (bad) failures += bad;
        var names = [];
        for (i = 0; i < POP_LOG.length; i++) {
            names.push(POP_LOG[i].id + (POP_LOG[i].text ? "(" + POP_LOG[i].text + ")" : "") +
                       " " + POP_LOG[i].f0 + ".." + POP_LOG[i].f1 + "=" +
                       (POP_LOG[i].f1 - POP_LOG[i].f0 + 1) + "f");
        }
        log("POP GATE " + (bad ? "FAIL " + bad : "OK") + ": " + names.length +
            " corner layers carry the v2.13 7f pop-out -> 13f solid hold -> 4f fast-tilted " +
            "retract (left +26/+12/+14/+28, right -26/-12/-14/-28, per-cameo bottom-centre " +
            "zero-gap pin, HIGHEST rotated bottom corner >= 1080 => 0.0 px gap on BOTH " +
            "corners, motionBlur=false): " +
            names.join(" | "));
        return bad;
    }

    // ================================================================ zero-wobble gate
    // Hard gate (v2.8): proves, layer by layer, that every character drawing is PLANTED.
    //   Rotation == 0 on every key   |   Position == [fr.x, fr.y] on every key
    //   Scale    == [+-bs, bs] constant   |   hop == 0, lean == 0, tilt == 0
    //   motionBlur == false
    var FAMILIES = { none: 1, inward_point: 1, settle_dip: 1, u_wave: 1, flick: 1, shy_cup: 1 };

    function auditZeroWobble() {
        var bad = 0, i, k, r, v, why, fam, dx, dy, key;
        var moving = 0, motionFrames = 0, maxdx = 0, maxdy = 0, holdKeys = 0;
        var famSeg = {}, famCount = 0;
        for (i = 0; i < WOBBLE.length; i++) {
            r = WOBBLE[i];
            why = [];
            fam = r.family;
            if (!FAMILIES[fam]) why.push("unknown family=" + fam);
            if (r.mb !== false) why.push("motionBlur=" + r.mb);
            for (k = 0; k < r.rot.length; k++) {
                if (r.rot[k] !== 0) why.push("rotation[" + k + "]=" + r.rot[k]);
            }
            for (k = 0; k < r.scale.length; k++) {
                v = r.scale[k];
                if (Math.abs(v[0]) !== r.bs || Math.abs(v[1]) !== r.bs) {
                    why.push("scale[" + k + "]=[" + v[0] + "," + v[1] + "]");
                }
                if (r.scale[0][0] !== v[0] || r.scale[0][1] !== v[1]) {
                    why.push("scale not constant at key " + k);
                }
            }
            // POS_KFS law: every written key must be framing + the segment's own measured
            // offset, and a "none" segment must sit dead on the framing mark.
            var moved = 0;
            for (k = 0; k < r.pos.length; k++) {
                v = r.pos[k];
                dx = r.kfs[k][1]; dy = r.kfs[k][2];
                if (r.kfs[k][0] < r.f0 || r.kfs[k][0] > r.f1) {
                    why.push("pos key lf" + r.kfs[k][0] + " outside the segment");
                }
                if (v[0] !== r.x + dx || v[1] !== r.y + dy) {
                    why.push("position[" + k + "]=[" + v[0] + "," + v[1] + "] != framing+pos_kfs");
                }
                if (dx !== 0 || dy !== 0) moved++;
                if (Math.abs(dx) > maxdx) maxdx = Math.abs(dx);
                if (Math.abs(dy) > maxdy) maxdy = Math.abs(dy);
                if (fam === "none" && (dx !== 0 || dy !== 0)) {
                    why.push("hold key lf" + r.kfs[k][0] + " moves (" + dx + "," + dy + ")");
                }
            }
            if (fam === "none") holdKeys += r.pos.length;
            if (moved) { moving++; motionFrames += (r.f1 - r.f0 + 1); }
            if (fam && fam !== "none") {
                // census is per SEGMENT (a PAIR segment writes 2 layers, a DUO 2 halves)
                if (!famSeg[fam]) famSeg[fam] = {};
                famSeg[fam]['' + r.idx] = 1;
            }
            famCount++;
            log("POS_KFS " + pad(i, 3) + " " + r.name +
                " lf" + pad(r.f0, 3) + ".." + pad(r.f1, 3) +
                " family=" + fam + " keys=" + r.pos.length +
                " moved=" + moved + " rotation=0 scale=[" + (r.flip ? "-" : "") + r.bs + "," +
                r.bs + "] motionBlur=false");
            if (why.length) {
                log("ZERO-WOBBLE GATE FAIL " + r.name + " :: " + why.join(" "));
                bad++;
            }
        }
        // spec side: no segment may carry a wobble instruction, and every family must be
        // one of the 4 approved original-MV motion families (or "none")
        var specBad = 0, s, n = SPEC.choreography.length, specFam = {};
        for (i = 0; i < n; i++) {
            s = SPEC.choreography[i];
            if ((s.hop !== undefined && s.hop !== 0) ||
                (s.lean_in !== undefined && s.lean_in !== 0) ||
                (s.tilt !== undefined && s.tilt !== 0)) {
                log("SPEC WOBBLE GATE FAIL seg " + i + " hop=" + s.hop + " lean_in=" + s.lean_in +
                    " tilt=" + s.tilt);
                specBad++;
            }
            if (s.flip === true) { log("SPEC MIRROR GATE FAIL seg " + i); specBad++; }
            if (!FAMILIES[s.family]) {
                log("SPEC MOTION GATE FAIL seg " + i + " family=" + s.family);
                specBad++;
            } else if (s.family !== "none") {
                specFam[s.family] = (specFam[s.family] || 0) + 1;
            }
            if (!s.pos_kfs || !s.pos_kfs.length || !s.pos_kfs_ds || !s.pos_kfs_ds.length) {
                log("SPEC MOTION GATE FAIL seg " + i + " missing pos_kfs");
                specBad++;
            }
        }
        if (specBad) {
            log("SPEC WOBBLE GATE FAIL: " + specBad + " segment(s) request a wobble / mirror");
            failures++;
        } else {
            log("SPEC WOBBLE GATE OK: 0/" + n + " segments carry hop / lean_in / tilt, " +
                "0 mirror pairs (flip=false everywhere)");
        }
        // family census must agree between the spec and what was actually written
        for (key in specFam) {
            var w = 0, kk;
            for (kk in (famSeg[key] || {})) w++;
            if (specFam[key] !== w) {
                log("POS_KFS GATE FAIL: family " + key + " spec=" + specFam[key] +
                    " written=" + w);
                bad++;
            }
        }
        if (specBad === 0 && bad === 0) {
            log("SPEC MOTION GATE OK: " + n + " segments, translation only on the approved " +
                "families (inward_point=" + (specFam.inward_point || 0) +
                " settle_dip=" + (specFam.settle_dip || 0) +
                " u_wave=" + (specFam.u_wave || 0) +
                " flick=" + (specFam.flick || 0) +
                " shy_cup=" + (specFam.shy_cup || 0) + ")");
            log("POS_KFS GATE OK: " + moving + "/" + WOBBLE.length + " character layers carry " +
                "original-MV translation (" + motionFrames + " motion frames), max |dx|=" + maxdx +
                " px, max dy=" + maxdy + " px, " + holdKeys + " hold keys exactly (dx=0, dy=0)");
        }
        if (bad) {
            log("ZERO-WOBBLE GATE FAIL: " + bad + " of " + WOBBLE.length +
                " character layers move, tilt or squash");
            failures++;
        } else {
            log("ZERO-WOBBLE GATE OK: all " + WOBBLE.length + " character layers are " +
                "PLANTED - Rotation == 0.00 deg, hop == 0, lean == 0, constant Scale " +
                "[+-bs, bs], motionBlur == false on EVERY frame; translation is written " +
                "ONLY through the approved pos_kfs curves (0 wobble, 0 squash, 0 mirror)");
        }
    }

    function addChar(cam, side, seg, idx, half) {
        var duo = (seg.kind === "DUO");
        var assetName = duo ? (half === "DS" ? seg.ds : seg.cl)
                            : (side === "CL" ? seg.cl : seg.ds);
        if (!assetName) { log("NO ASSET in seg " + idx); failures++; return false; }
        var norm = NORM[assetName];
        if (!norm) { log("NO NORM " + assetName); failures++; return false; }
        var it = imp(norm.file);
        if (!it) { failures++; return false; }

        var lyr = cam.layers.add(it);
        var tag = duo ? (half === "DS" ? "DUO_DS" : "DUO_CL") : side;
        lyr.name = tag + "_" + pad(idx, 3) + "_" + assetName;
        lyr.motionBlur = false;              // razor-sharp cel snap (never smeared)
        setVal(lyr, "Anchor Point", [norm.anchor[0], norm.anchor[1]]);

        var f0 = seg.lf0, f1 = seg.lf1, sp = f1 - f0, dur = sp + 1;
        var flip = (seg.flip === true);
        // every choreography segment is a 2D cel beat
        var cel = (seg.inbetween === true) || (dur <= 5);
        // base framing is read live from the spec -> "framing" (never typed)
        var FR = SPEC.framing || {};
        var fr = duo ? FR.duo_point : (side === "CL" ? FR.cl_solo : FR.ds_solo);
        if (!fr) {
            log("NO FRAMING for " + side + " - falling back to project defaults");
            failures++;
            fr = duo ? { x: 960, y: 620, scale: 120 }
                     : (side === "CL" ? { x: 385, y: 1215, scale: 112 }
                                      : { x: 1535, y: 1225, scale: 108 });
        }
        // ZERO-WOBBLE law: the spec's hop / lean_in / tilt are dead values - hard-wired to 0
        var lean = 0, hop = 0, tilt = 0;
        var bx = fr.x, by = fr.y, bs = fr.scale;
        var family = seg.family || "none";

        // flip-safe scale writer: the X sign is decided once per segment
        function S(vx, vy) { return [flip ? -Math.abs(vx) : Math.abs(vx), Math.abs(vy)]; }

        // 1) constant Scale - no jelly pop, no squash-stretch, ever
        var scaleKfs = [[f0, S(bs, bs)]];
        if (f1 > f0) scaleKfs.push([f1, S(bs, bs)]);
        keys(P(lyr, "Scale"), scaleKfs, false);

        // 2) v2.10 Position = framing mark + the segment's own measured pos_kfs offset.
        //    LINEAR keys so every frame lands exactly on the original-MV offset (a bezier
        //    ease would soften the crisp settle dips / flick snaps).
        var kfs = duo ? (half === "DS" ? seg.pos_kfs_ds : seg.pos_kfs)
                      : (side === "CL" ? seg.pos_kfs : seg.pos_kfs_ds);
        if (!kfs || !kfs.length) {
            log("NO POS_KFS " + lyr.name);
            failures++;
            kfs = [[f0, 0, 0], [f1, 0, 0]];
        }
        var posKfs = [], q, f, ddx, ddy;
        for (q = 0; q < kfs.length; q++) {
            f = kfs[q][0]; ddx = kfs[q][1]; ddy = kfs[q][2];
            if (f < f0 || f > f1) {
                log("POS_KFS OUT OF WINDOW lf" + f + " on " + lyr.name + " lf" + f0 + ".." + f1);
                failures++;
            }
            if (q && kfs[q][0] <= kfs[q - 1][0]) {
                log("POS_KFS NOT ASCENDING lf" + f + " on " + lyr.name);
                failures++;
            }
            posKfs.push([f, [bx + ddx, by + ddy]]);
        }
        if (posKfs[0][0] !== f0 || posKfs[posKfs.length - 1][0] !== f1) {
            log("POS_KFS INCOMPLETE on " + lyr.name);
            failures++;
        }
        keys(P(lyr, "Position"), posKfs, false, true);

        // 3) Rotation == 0 deg on every frame (no +-tilt, no DUO rock)
        var rotKfs = [[f0, 0]];
        if (f1 > f0) rotKfs.push([f1, 0]);
        keys(P(lyr, "Rotation"), rotKfs, false);

        CEL_N++;

        // flip audit trail: only what this builder wrote (AE 2022 reads of .value throw)
        var sxs = [];
        for (q = 0; q < scaleKfs.length; q++) sxs.push(scaleKfs[q][1][0]);
        FLIP_CHECKS.push({ name: lyr.name, flip: flip, sxs: sxs, cel: cel });

        // zero-wobble / pos_kfs audit trail: exactly what landed on this layer
        var posv = [], rotv = [], scv = [], kv = [];
        for (q = 0; q < posKfs.length; q++) posv.push(posKfs[q][1]);
        for (q = 0; q < rotKfs.length; q++) rotv.push(rotKfs[q][1]);
        for (q = 0; q < scaleKfs.length; q++) scv.push(scaleKfs[q][1]);
        for (q = 0; q < kfs.length; q++) kv.push([kfs[q][0], kfs[q][1], kfs[q][2]]);
        WOBBLE.push({
            name: lyr.name, idx: idx, flip: flip, f0: f0, f1: f1, x: bx, y: by, bs: bs,
            hop: hop, lean: lean, tilt: tilt, mb: lyr.motionBlur, cel: cel,
            family: family, pos: posv, rot: rotv, scale: scv, kfs: kv
        });

        span(lyr, f0, f1);
        return true;
    }

    // ================================================================ props
    function buildProps(cam) {
        for (var i = 0; i < SPEC.props.length; i++) {
            var e = SPEC.props[i];
            if (e.kind === "CAMEO_IMG") addPopProp(cam, e, MANI.props[e.id]);
            else if (e.kind === "LETTER_BADGE") addPopProp(cam, e, MANI.props[e.id]);
            else if (e.kind === "FLOATING_HEARTS") addHearts(cam, e);
        }
        log("props done");
    }

    // v2.13 - ONE inward-tilted pop engine for all four bottom-corner props: 7 frames of
    // eased emergence (one frame SLOWER than the Outro's `证明吧！` 6f pop) -> 13-frame crisp
    // solid hold (0.54 s) -> 4-frame fast tilted retract straight back into the corner.
    //   * anchor = BOTTOM-CENTRE [w/2, h], so the keyframed y IS the plate's bottom point; the
    //     pin is lifted per prop by (w*scale/2)*sin(14) so the HIGHEST rotated bottom corner
    //     is always >= 1092 (0.0 px white gap under BOTH rotated bottom corners).
    //   * motionBlur = false: the corner sprites stay 100 % solid, vivid and crisp instead of
    //     smearing into a translucent streak during the pop / retract.
    //   * the `\ Question! /` / `\ Answer! /` sticker rides the SAME corner vector one frame
    //     behind the body, pops 0.45 -> 1.12 -> 1.00 of its own scale, holds razor sharp and
    //     snaps away with the body so it can NEVER float alone after the character retracts.
    var POP_TILT = { hidden: 26, out: 14, retract: 28, bounce: 12 };
    var POP_POP_OUT_X = 220, POP_POP_OUT_Y = 380;      // hidden start, off the corner
    var POP_HIT_X = 10, POP_HIT_Y = -16;               // 4-frame inward overshoot
    var POP_BACK_X = 240, POP_BACK_Y = 400;            // 4-frame fast retract
    var POP_IN = 7, POP_OUT = 4;
    var POP_LOG = [];

    function popSign(e) { return (e.side === "right") ? -1 : 1; }

    function popPosKfs(e, xr, yr, dx, dy) {
        var sx = popSign(e), f0 = e.lf0, f1 = e.lf1;
        return [
            [f0, [xr - POP_POP_OUT_X * sx + dx, yr + POP_POP_OUT_Y + dy]],
            [f0 + 4, [xr + POP_HIT_X * sx + dx, yr + POP_HIT_Y + dy]],
            [f0 + POP_IN, [xr + dx, yr + dy]],
            [f1 - POP_OUT, [xr + dx, yr + dy]],
            [f1, [xr - POP_BACK_X * sx + dx, yr + POP_BACK_Y + dy]]
        ];
    }

    function addPopProp(cam, e, a) {
        if (!a) { log("NO POP PROP ASSET " + e.id); failures++; return; }
        var it = imp(a.file);
        if (!it) { failures++; return; }
        var sx = popSign(e);
        var s = a.scale, f0 = e.lf0, f1 = e.lf1;
        // v2.13 ZERO-GAP pin: rotating the displayed width by 14 deg about the bottom-centre
        // anchor lifts the OUTER bottom corner by (w*scale/2)*sin(14), so the pin has to sit
        // that much lower.  yr = ceil(1080 + uplift + 12) keeps the HIGHEST rotated bottom
        // corner at 1092 -> 0.0 px white gap above y = 1080 on BOTH rotated bottom corners.
        var radT = Math.abs(POP_TILT.out) * Math.PI / 180.0;
        var uplift = (a.w * (s / 100.0) / 2.0) * Math.sin(radT);
        var yrAuto = Math.ceil(H + uplift + 12.0);
        var xr = e.x, yr = (e.yb !== undefined) ? e.yb : yrAuto;
        if (e.yb !== undefined && Math.abs(e.yb - yrAuto) > 1) {
            log("POP GATE FAIL " + e.id + " spec yb=" + e.yb + " != computed zero-gap pin " +
                yrAuto + " (frame 1080 + uplift " + (Math.round(uplift * 10) / 10) + " + 12)");
            failures++;
        }
        var lyr = cam.layers.add(it);
        lyr.name = e.id;
        lyr.motionBlur = false;            // v2.12: never a blurry translucent streak
        setVal(lyr, "Anchor Point", [a.w / 2, a.h]);
        setVal(lyr, "Scale", [s, s]);
        setVal(lyr, "Rotation", POP_TILT.hidden * sx);
        keys(P(lyr, "Position"), popPosKfs(e, xr, yr, 0, 0), true);
        keys(P(lyr, "Rotation"), [
            [f0, POP_TILT.hidden * sx],
            [f0 + 4, POP_TILT.bounce * sx],
            [f0 + POP_IN, POP_TILT.out * sx],
            [f1 - POP_OUT, POP_TILT.out * sx],
            [f1, POP_TILT.retract * sx]
        ], true);
        keys(P(lyr, "Opacity"), [[f0, 0], [f0 + 1, 100], [f1 - 2, 100], [f1, 0]], false, true);
        span(lyr, f0, f1 + 1);

        // the shout sticker rides the SAME corner vector, one frame behind the body
        if (e.shout) {
            var sh = e.shout, sa = MANI.props[e.id + "_SHOUT"];
            if (!sa) { log("NO SHOUT ASSET " + e.id); failures++; }
            else {
                var sit = imp(sa.file);
                if (sit) {
                    var sl = cam.layers.add(sit);
                    sl.name = e.id + "_SHOUT";
                    // a comic callout stays RAZOR SHARP: the body carries the pop / retract,
                    // the sticker just snaps in and out with it (motionBlur off, always).
                    sl.motionBlur = false;
                    setVal(sl, "Anchor Point", [sa.w / 2, sa.h / 2]);
                    setVal(sl, "Rotation", sh.rot);
                    var ss = sa.scale;
                    keys(P(sl, "Scale"), [
                        [f0 + 1, [ss * 0.45, ss * 0.45]],
                        [f0 + 4, [ss * 1.12, ss * 1.12]],
                        [f0 + POP_IN, [ss, ss]],
                        [f1 - POP_OUT, [ss, ss]],
                        [f1, [ss * 0.18, ss * 0.18]]
                    ], true);
                    keys(P(sl, "Position"), popPosKfs(e, xr, yr, sh.dx, sh.dy), true);
                    keys(P(sl, "Opacity"),
                         [[f0 + 1, 0], [f0 + 2, 100], [f1 - 3, 100], [f1 - 1, 0]],
                         false, true);
                    span(sl, f0 + 1, f1);
                    POP_LOG.push({ id: e.id + "_SHOUT", text: sh.text, accent: sh.accent,
                                   x: xr + sh.dx, y: yr + sh.dy, rot: sh.rot,
                                   w: sa.w, h: sa.h, scale: ss, mb: sl.motionBlur,
                                   f0: f0 + 1, f1: f1,
                                   faceTop: yr - a.h * s / 100.0 * (1.0 - POP_FACE_TOP_FRAC) });
                } else { failures++; }
            }
        }
        POP_LOG.push({ id: e.id, side: e.side, sx: sx, x: xr, y: yr, scale: s,
                       w: a.w, h: a.h, f0: f0, f1: f1, mb: lyr.motionBlur,
                       popIn: POP_IN, popOut: POP_OUT, uplift: uplift,
                       highest: yr - uplift, lowest: yr + uplift,
                       tilt: [POP_TILT.hidden * sx, POP_TILT.out * sx,
                              POP_TILT.retract * sx] });
    }

    function addHearts(cam, e) {
        var pink = MANI.props.HEART_BLUE, coral = MANI.props.HEART_ORANGE;
        for (var i = 0; i < 8; i++) {
            var a = (i % 2 === 0) ? pink : coral;
            var it = imp(a.file);
            if (!it) { failures++; continue; }
            var lyr = cam.layers.add(it);
            lyr.name = "HEART_" + pad(i, 2);
            lyr.motionBlur = true;
            setVal(lyr, "Anchor Point", [a.w / 2, a.h / 2]);
            var x = 830 + i * 37;
            var f0 = e.lf0 + i * 3;
            var s = a.scale * 0.86;
            keys(P(lyr, "Scale"), [
                [f0, [0, 0]],
                [f0 + 2, [s * 1.25, s * 1.25]],
                [f0 + 5, [s, s]],
                [e.lf1 - 6, [s, s]]
            ], true);
            keys(P(lyr, "Position"), [
                [f0, [x, 770]],
                [f0 + 4, [x + 6, 700]],
                [f0 + 16, [x - 10, 470]],
                [f0 + 34, [x + 12, 300]],
                [e.lf1, [x - 6, 220]]
            ], true);
            keys(P(lyr, "Opacity"), [[f0, 100], [e.lf1 - 8, 100], [e.lf1, 0]], true);
            span(lyr, f0, e.lf1);
        }
        log("hearts layers=8");
    }

    // ================================================================ vertical hooks
    function buildHooks(cam) {
        var total = 0;
        for (var i = 0; i < SPEC.lyrics.length; i++) {
            var e = SPEC.lyrics[i];
            if (e.kind !== "HOOK_VERT_SCATTER") continue;
            var rec = MANI.hooks[e.id];
            if (!rec) { log("NO HOOK ASSET " + e.id); failures++; continue; }
            var L = rec.letters, n = L.length, k;
            var wsum = 0;
            for (k = 1; k < n; k++) wsum += (L[k].gap_before ? 1.45 : 1.0);
            var step = 860 / wsum;
            var ys = [105];
            for (k = 1; k < n; k++) ys.push(ys[k - 1] + step * (L[k].gap_before ? 1.45 : 1.0));

            for (k = 0; k < n; k++) {
                var a = L[k];
                var it = imp(a.file);
                if (!it) { failures++; continue; }
                var lyr = cam.layers.add(it);
                lyr.name = "HOOK_" + e.id + "_" + pad(k, 2) + "_" + a.char;
                lyr.motionBlur = true;
                setVal(lyr, "Anchor Point", [a.w / 2, a.h / 2]);

                var side = (k % 2 === 0) ? -1 : 1;
                var px = 960 + side * (145 + ((k * 37) % 9) * 14);
                var py = 170 + (n > 1 ? k * (740.0 / (n - 1)) : 370) + (((k * 53) % 7) - 3) * 20;
                var rot = side * (14 + ((k * 29) % 5) * 2);
                var fi = e.lf0 + Math.round(k * 1.5);
                var s = a.scale;

                keys(P(lyr, "Scale"), [
                    [fi, [0, 0]],
                    [fi + 1, [s * 0.78, s * 0.78]],
                    [fi + 3, [s * 1.25, s * 1.25]],
                    [fi + 5, [s, s]]
                ], true);
                keys(P(lyr, "Rotation"), [
                    [fi, rot],
                    [fi + 5, rot * 0.72],
                    [e.snap_lf, rot * 0.72],
                    [e.snap_lf + 5, 0]
                ], true);
                keys(P(lyr, "Position"), [
                    [fi, [px, py]],
                    [e.snap_lf, [px, py]],
                    [e.snap_lf + 5, [960, ys[k]]]
                ], true);
                keys(P(lyr, "Opacity"), [[e.lf1 - 1, 100], [e.lf1 + 1, 0]], false, true);
                span(lyr, fi, e.lf1 + 1);
                total++;
            }
        }
        log("hook letter layers=" + total);
    }

    // ================================================================ BPM split
    function buildBPM(cam) {
        var e = null, i;
        for (i = 0; i < SPEC.lyrics.length; i++) {
            if (SPEC.lyrics[i].kind === "CENTER_BPM_SPLIT") e = SPEC.lyrics[i];
        }
        if (!e) { log("NO BPM ENTRY"); failures++; return; }

        var h = MANI.bpm.mid_h;
        var ith = imp(h.file);
        if (ith) {
            var lh = cam.layers.add(ith);
            lh.name = "BPM_MID_H";
            lh.motionBlur = true;
            setVal(lh, "Anchor Point", [h.w / 2, h.h / 2]);
            setVal(lh, "Position", [960, 540]);
            keys(P(lh, "Scale"), [
                [e.lf0, [0, 0]],
                [e.lf0 + 2, [h.scale * 1.25, h.scale * 1.25]],
                [e.lf0 + 5, [h.scale, h.scale]]
            ], true);
            keys(P(lh, "Opacity"), [[e.split_lf - 2, 100], [e.split_lf, 0]], false, true);
            span(lh, e.lf0, e.split_lf);
        } else { failures++; }

        var v = MANI.bpm.mid_v;
        var itv = imp(v.file);
        if (itv) {
            var lv = cam.layers.add(itv);
            lv.name = "BPM_MID_V";
            lv.motionBlur = true;
            setVal(lv, "Anchor Point", [v.w / 2, v.h / 2]);
            setVal(lv, "Position", [895, 540]);
            keys(P(lv, "Scale"), [
                [e.split_lf, [0, 0]],
                [e.split_lf + 2, [v.scale * 1.22, v.scale * 1.22]],
                [e.split_lf + 5, [v.scale, v.scale]]
            ], true);
            keys(P(lv, "Opacity"), [[e.lf1 - 1, 100], [e.lf1 + 1, 0]], false, true);
            span(lv, e.split_lf, e.lf1 + 1);
        } else { failures++; }

        var ys = [310, 540, 770], lfs = [307, 313, 319];
        for (i = 0; i < MANI.bpm.letters.length && i < 3; i++) {
            var a = MANI.bpm.letters[i];
            var itl = imp(a.file);
            if (!itl) { failures++; continue; }
            var lb = cam.layers.add(itl);
            lb.name = "BPM_" + a.char;
            lb.motionBlur = true;
            setVal(lb, "Anchor Point", [a.w / 2, a.h / 2]);
            setVal(lb, "Position", [1040, ys[i]]);
            var f = (lfs[i] >= e.split_lf) ? lfs[i] : e.split_lf + i * 3;
            keys(P(lb, "Scale"), [
                [f, [0, 0]],
                [f + 2, [a.scale * 1.45, a.scale * 1.45]],
                [f + 4, [a.scale, a.scale]]
            ], true);
            keys(P(lb, "Rotation"), [[f, 0], [f + 2, (i % 2 === 0 ? -0.9 : 0.9)], [f + 5, 0]], true);
            keys(P(lb, "Opacity"), [[e.lf1 - 1, 100], [e.lf1 + 1, 0]], false, true);
            span(lb, f, e.lf1 + 1);
        }
        log("BPM plates done");
    }

    // ================================================================ sparkles
    function buildSparkles(cam) {
        var spots = [[150, 140], [1772, 148], [212, 928], [1712, 918], [960, 104]];
        var n = 0;
        for (var i = 0; i < SPEC.hook_flash_bars.length; i++) {
            var hb = SPEC.hook_flash_bars[i];
            for (var k = 0; k < spots.length; k++) {
                var f = hb.lf0 + (k % 2) * 2;
                var l = shapeLayer(cam, "FX_SPARK_" + pad(hb.lf0, 3) + "_" + k, [0, 0], spots[k]);
                setVal(l, "Opacity", 0);
                var g = vgroup(l, "STAR");
                addStar(g, 4, 66, 15, [0, 0]);
                addFill(g, (k % 2 === 0) ? [1, 1, 1] : hex("#FFF0A8"));
                keys(P(l, "Scale"), [[f, [0, 0]], [f + 2, [110, 110]], [f + 6, [0, 0]]], true);
                keys(P(l, "Rotation"), [[f, 0], [f + 6, 45]], true);
                keys(P(l, "Opacity"), [[f, 0], [f + 2, 100], [f + 6, 0]], false, true);
                span(l, f, f + 7);
                n++;
            }
        }
        log("sparkle layers=" + n);
    }

    // ================================================================ CH2_STAGE wrap
    function buildStageWrap(stage) {
        stage.motionBlur = true;
        stage.shutterAngle = 120;
        var sl = stage.layers.add(STAGE_CAM);
        sl.name = "CAM_PUNCH";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        // entry zoom 106 -> 100 over lf 0..5, then a snappy punch on every punch:true beat
        var sc = [[0, [106, 106]], [2, [101.6, 101.6]], [5, [100, 100]]];
        for (var i = 0; i < PUNCHES.length; i++) {
            var p = PUNCHES[i];
            if (p === 0) continue;              // lf 0 punch folded into the entry zoom
            sc.push([p, [100, 100]]);
            sc.push([p + 2, [103.5, 103.5]]);
            sc.push([p + 6, [100, 100]]);
        }
        keys(P(sl, "Scale"), sc, true);
        log("CH2_STAGE (punch wrapper) layers=" + stage.numLayers + " punchKeys=" + sc.length);
    }

    // ================================================================ MASTER
    function buildMaster(master) {
        master.motionBlur = true;
        master.shutterAngle = 120;

        var audio = imp("source/audio.wav");
        if (audio) {
            var al = master.layers.add(audio);
            al.name = "01_AUDIO_149.625s";
            al.startTime = -149.625;  // comp t=0 == song t=149.625 s (global f 3591)
        } else { log("AUDIO MISSING"); failures++; }

        master.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);

        var sl = master.layers.add(STAGE_COMP);
        sl.name = "CH2_STAGE";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;

        var mask = sl.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
        mask.maskMode = MaskMode.ADD;
        var sh = new Shape();
        sh.vertices = [[INSET[0], INSET[1]], [INSET[2], INSET[1]],
                       [INSET[2], INSET[3]], [INSET[0], INSET[3]]];
        sh.closed = true;
        sh.inTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
        sh.outTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
        mask.property(1).setValue(sh);          // mask path: index access (names don't resolve)
        mask.property(2).setValue([0, 0]);      // feather

        // v2.7 Fix 1: ending white flash REMOVED completely - the original MV has ZERO
        // white flash at the end of Chorus 1 / Chorus 2.

        // top: crisp inset hairline border
        var bd = shapeLayer(master, "INSET_BORDER", [0, 0], [0, 0]);
        var g = vgroup(bd, "FRAME");
        addRect(g, [INSET[2] - INSET[0], INSET[3] - INSET[1]],
                [(INSET[0] + INSET[2]) / 2, (INSET[1] + INSET[3]) / 2]);
        var col = addStroke(g, 3.5, hex(SPEC.bg_themes[0].border));
        applyTheme(col, function (t) { return t.border; });

        log("CHORUS2_V2_MASTER layers=" + master.numLayers);
    }

    // ================================================================ tail card handoff
    // v2.7 Fix 6: the exact Step 3B Manga 2 card (same plates / portrait / matte / mouth)
    // starts peeking at lf=643..644, so it glides across the 4235/4236 slice boundary.
    function plate3(cam, key, nm, x, y, mul, par, f0, f1) {
        var a = MANI3.plates[key];
        if (!a) { log("NO STEP3 PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = cam.layers.add(it);
        l.name = nm;
        if (par) { try { l.parent = par; } catch (e) { log("CARD PARENT FAIL " + nm); failures++; } }
        setVal(l, "Anchor Point", [a.w / 2, a.h / 2]);
        setVal(l, "Position", [x, y]);
        var s = a.scale * (mul === undefined ? 1 : mul);
        setVal(l, "Scale", [s, s]);
        span(l, f0, f1);
        return l;
    }

    function buildTailCard(cam) {
        var f0 = 643, f1 = 644;
        var nx = cam.layers.addNull(DUR);
        nx.name = "HANDOFF_CARD";
        setVal(nx, "Anchor Point", [0, 0]);
        setVal(nx, "Position", [745, 1500]);
        setVal(nx, "Rotation", 2);
        keys(P(nx, "Position"), [[643, [745, 1500]], [644, [745, 1440]]], false, true);
        span(nx, f0, f1);

        plate3(cam, "IF_MINT", "HANDOFF_CARD_IN", 0, 0, 1, nx, f0, f1);
        var port = plate3(cam, "DS_MANGA_02_NOMOUTH", "HANDOFF_CARD_PORT",
                          -4, -6, 0.72, nx, f0, f1);
        if (port) {
            var mat = cam.layers.addSolid([0, 0, 0], "HANDOFF_CARD_MATTE", 650, 1030, 1, DUR);
            try { mat.parent = nx; } catch (e1) { log("CARD MATTE PARENT FAIL"); failures++; }
            setVal(mat, "Anchor Point", [325, 515]);
            setVal(mat, "Position", [0, 0]);
            span(mat, f0, f1);
            try { mat.enabled = false; } catch (e2) {}
            try { port.trackMatteType = TrackMatteType.ALPHA; }
            catch (e3) { log("CARD MATTE FAIL " + e3.toString()); failures++; }
            var aC = MANI3.plates["MOUTH_DS_CLOSED"];
            var mw = aC ? (102.0 / aC.w) : 1.0;
            var mo = plate3(cam, "MOUTH_DS_CLOSED", "HANDOFF_CARD_MOUTH",
                            545, 738, mw, port, f0, f1);
            if (mo) setVal(mo, "Rotation", -16);
        }
        plate3(cam, "PF_MINT", "HANDOFF_CARD_FRAME", 0, 0, 1, nx, f0, f1);
        log("TAIL CARD: Manga2 DS panel at [745,1500->1440] lf643..644 (same plates as Step3B)");
    }

    // ================================================================ handoff BG plate
    // Duplicate the finished stage camera and disable every non-background layer, so
    // aerender can deliver a clean 1920x1080 plate at lf=644 for the Step 3 opening.
    function buildHandoffBG() {
        var bgCam = STAGE_CAM.duplicate();
        bgCam.name = "CH2_3D_CUBE_HANDOFF_BG_CAM";
        var off = 0, i, nm, l;
        for (i = 1; i <= bgCam.numLayers; i++) {
            l = bgCam.layer(i); nm = l.name;
            if (nm.indexOf("BG_") === 0 || nm.indexOf("CH2_3D_CUBE") === 0) continue;
            try { l.enabled = false; off++; } catch (e) { log("HANDOFF DISABLE FAIL " + nm); failures++; }
        }
        var m = proj.items.addComp("CH2_HANDOFF_BG", W, H, 1, DUR, FPS);
        m.bgColor = [1, 1, 1];
        m.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);
        var sl = m.layers.add(bgCam);
        sl.name = "CH2_STAGE_BG";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        var mask = sl.property("ADBE Mask Parade").addProperty("ADBE Mask Atom");
        mask.maskMode = MaskMode.ADD;
        var sh = new Shape();
        sh.vertices = [[INSET[0], INSET[1]], [INSET[2], INSET[1]],
                       [INSET[2], INSET[3]], [INSET[0], INSET[3]]];
        sh.closed = true;
        sh.inTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
        sh.outTangents = [[0, 0], [0, 0], [0, 0], [0, 0]];
        mask.property(1).setValue(sh);
        mask.property(2).setValue([0, 0]);
        var bd = shapeLayer(m, "INSET_BORDER", [0, 0], [0, 0]);
        var g = vgroup(bd, "FRAME");
        addRect(g, [INSET[2] - INSET[0], INSET[3] - INSET[1]],
                [(INSET[0] + INSET[2]) / 2, (INSET[1] + INSET[3]) / 2]);
        var col = addStroke(g, 3.5, hex(SPEC.bg_themes[0].border));
        applyTheme(col, function (t) { return t.border; });
        log("HANDOFF_BG layers=" + m.numLayers + " bgCamLayers=" + bgCam.numLayers +
            " disabled=" + off);
    }

    // ================================================================ main
    function build() {
        SPEC = readJSON(v2dir + "/chorus2_v2_spec.json");
        MANI = readJSON(v2dir + "/chorus2_assets_manifest.json");
        NORM = readJSON(root + "/assets_norm/norm_manifest.json");
        MANI3 = readJSON(root + "/v2/step3_assets_manifest.json");
        if (!SPEC || !MANI || !NORM) { log("FATAL missing json"); return; }
        FPS = SPEC.meta.fps;
        TOTAL = SPEC.meta.total_frames;
        DUR = TOTAL / FPS;
        W = SPEC.meta.width;
        H = SPEC.meta.height;
        INSET = SPEC.meta.inset_rect;
        BPM = SPEC.meta.bpm;
        BEAT = 60.0 / BPM;

        var i;
        for (i = 0; i < SPEC.choreography.length; i++) {
            if (SPEC.choreography[i].punch) PUNCHES.push(SPEC.choreography[i].lf0);
        }

        app.beginSuppressDialogs();
        app.newProject();
        proj = app.project;

        STAGE_CAM = proj.items.addComp("CH2_STAGE_CAM", W, H, 1, DUR, FPS);
        STAGE_CAM.bgColor = [1, 0.96, 0.98];
        STAGE_CAM.motionBlur = true;
        STAGE_CAM.shutterAngle = 120;

        STAGE_COMP = proj.items.addComp("CH2_STAGE", W, H, 1, DUR, FPS);
        STAGE_COMP.bgColor = [1, 1, 1];

        var master = proj.items.addComp("CHORUS2_V2_MASTER", W, H, 1, DUR, FPS);
        master.bgColor = [1, 1, 1];

        log("spec ok frames=" + TOTAL + " dur=" + DUR + " fps=" + FPS +
            " bpm=" + BPM + " punch=" + PUNCHES.length +
            " choreo=" + SPEC.choreography.length + " lyrics=" + SPEC.lyrics.length);
        var FRG = SPEC.framing || {};
        log("framing from spec: cl_solo=" + (FRG.cl_solo ? FRG.cl_solo.x + "," + FRG.cl_solo.y + "@" + FRG.cl_solo.scale : "?") +
            " ds_solo=" + (FRG.ds_solo ? FRG.ds_solo.x + "," + FRG.ds_solo.y + "@" + FRG.ds_solo.scale : "?") +
            " duo_point=" + (FRG.duo_point ? FRG.duo_point.x + "," + FRG.duo_point.y + "@" + FRG.duo_point.scale : "?"));
        var pr = MANI.props || {};
        log("cameo scale from manifest: pythagoras=" + (pr.PROP_PYTH ? pr.PROP_PYTH.x + "," + pr.PROP_PYTH.y + "@" + pr.PROP_PYTH.scale : "?") +
            " riemann=" + (pr.PROP_RIEM ? pr.PROP_RIEM.x + "," + pr.PROP_RIEM.y + "@" + pr.PROP_RIEM.scale : "?"));

        buildStage(STAGE_CAM);
        buildStageWrap(STAGE_COMP);
        buildMaster(master);
        buildHandoffBG();

        master.openInViewer();
        var outFile = new File(v2dir + "/chorus2_v2.aep");
        proj.save(outFile);
        log("SAVED " + outFile.fsName + " bytes=" + outFile.length);
        log("BUILD_RESULT layers=" + (STAGE_CAM.numLayers + STAGE_COMP.numLayers + master.numLayers) +
            " failures=" + failures + " stage=" + STAGE_CAM.numLayers +
            " mask=" + STAGE_COMP.numLayers + " master=" + master.numLayers +
            " frames=" + TOTAL);
    }

    log("START " + new Date().toString());
    try { build(); } catch (e) { log("FATAL " + e.toString() + " @line " + e.line); failures++; }
    log("END failures=" + failures);
    try { app.endSuppressDialogs(false); } catch (e4) {}
    app.quit();
})();
