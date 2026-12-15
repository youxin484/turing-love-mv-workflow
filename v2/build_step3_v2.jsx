// build_step3_v2.jsx - After Effects 2022 project builder for Turing Love v2, STEP 3
// Run: "<AFTER_EFFECTS_DIR>\Support Files\AfterFX.exe" -r "<repo>\v2\build_step3_v2.jsx"
//
// Reads  v2/step3_v2_spec.json            (authoritative frame-locked spec, two slices)
//        v2/step3_assets_manifest.json    (2x plates, manga panels with a transparent window)
//        assets_norm/norm_manifest.json   (sprite anchors / visible sizes)
//
// Builds ONE project (v2/step3_v2.aep) with TWO independent comp triples:
//   STEP3A_STAGE_CAM / STEP3A_STAGE / STEP3A_V2_MASTER   global f1800..2530  (731 f, 30.458333s)
//   STEP3B_STAGE_CAM / STEP3B_STAGE / STEP3B_V2_MASTER   global f4236..4565  (330 f, 13.750000s)
//
// Content = the "manga interlude" section of the MV: shared manga page (paper + orange/blue
// inset frame + solid-orange CL silhouette left + solid-blue DS silhouette right + 4-point
// diamond star + glossy heart + the two tilted badges), then the manga-cameo panels
// (ALPHA track-matte windows with a parallaxing portrait inside), speech bubbles, the QED
// stack, the double-V + afro-boom explosion, the running interlude, the giant word blasts
// and the final bump, then 3B: second-pass manga panels + the hair-magnet gag + the shy
// sub panel + the cliffhanger ribbon.
//
// AE 2022 scripting notes for this install (probed, do not "fix"):
//   * leaf transform properties resolve by DISPLAY NAME ("Position", "Scale", ...);
//     their ADBE matchNames return null. PropertyGroups do resolve by matchName.
//   * reading .value throws in this build -> the builder only ever writes.
//   * setTemporalEaseAtKey needs 3 eases for Scale even when it is 2-D (easeKeys probes).
//   * trackMatteType works: the matte layer must sit DIRECTLY above the matted layer
//     (add the matted layer first, then the matte), and matte.enabled = false still cuts.
//   * parenting works: a group of layers parented to a null rotates/scales as one unit,
//     which is how the tilted manga panels + their crop mattes stay locked together.
//   * aerender always writes QuickTime, whatever the output extension says.
#target aftereffects
(function () {
    var scriptFile = new File($.fileName);
    var v2dir = scriptFile.parent.fsName;
    var root = scriptFile.parent.parent.fsName;
    var logPath = v2dir + "/build_step3_v2_log.txt";
    var opened = false, failures = 0, proj = null;
    var FPS = 24, TOTAL = 731, DUR = 30.458333, W = 1920, H = 1080;
    var BPM = 142, BEAT = 60.0 / 142.0;
    var SPEC = null, MANI = null, NORM = null;
    var ST = null;                  // SPEC.stage palette
var HO = null;                  // SPEC.handoff exact Chorus lf=644 match
    var CAMS = {}, STAGES = {}, MASTERS = {};
    var PUNCHES = [], SLAMS = [];
    var SPANS = [];                 // {name, f0, f1} - drives the section coverage gate
    var MOUTH_GROUPS = [];          // five mutually-exclusive mouth layer stacks per portrait
    var CUR = null;                 // current slice tag, for log prefixes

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
    // `par` (optional) parents it to a null so the whole panel group tilts as one unit.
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
    // Same as plate() but keeps the artwork's own anchor (used by the pre-baked
    // 1280x1280 chorus silhouettes whose anchor [640,1160] must match assets_norm).
    function plateAnch(comp, key, nm, x, y, anc, mul, f0, f1) {
        var a = MANI.plates[key];
        if (!a) { log("NO PLATE " + key); failures++; return null; }
        var it = imp(a.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm || key;
        l.motionBlur = true;
        setVal(l, "Anchor Point", anc);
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
    function charAt(comp, nm, sprite, par, dx, dy, sc, f0, f1) {
        var norm = NORM[sprite];
        if (!norm) { log("NO NORM " + sprite); failures++; return null; }
        var it = imp(norm.file);
        if (!it) { failures++; return null; }
        var l = comp.layers.add(it);
        l.name = nm;
        l.motionBlur = true;
        if (par) { try { l.parent = par; } catch (e) { log("PARENT FAIL " + nm + " :: " + e.toString()); failures++; } }
        setVal(l, "Anchor Point", [norm.anchor[0], norm.anchor[1]]);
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
    // Opaque rectangle used ONLY as an ALPHA track matte (never rendered).
    function matteRect(comp, nm, par, x, y, w, h, f0, f1) {
        var l = comp.layers.addSolid([0, 0, 0], nm, w, h, 1, DUR);
        if (par) { try { l.parent = par; } catch (e) { log("PARENT FAIL " + nm + " :: " + e.toString()); failures++; } }
        setVal(l, "Anchor Point", [w / 2, h / 2]);
        setVal(l, "Position", [x, y]);
        span(l, f0, f1);
        try { l.enabled = false; } catch (e2) { log("MATTE DISABLE FAIL " + nm + " :: " + e2.toString()); failures++; }
        return l;
    }
    function matte(target) {
        try { target.trackMatteType = TrackMatteType.ALPHA; }
        catch (e) { log("TRACK MATTE FAIL " + target.name + " :: " + e.toString()); failures++; }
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
    // pulse the scale around its keyed value (keeps 2 positive scale components)
    function pulse(l, amp, hz, phase) {
        P(l, "Scale").expression =
        "var k = 1 + " + amp + "*Math.sin(6.283185307*time*" + hz + " + " + (phase || 0) + ");" +
        "[value[0]*k, value[1]*k];";
    }

    // ---------------------------------------------------------------- shared manga stage
    // A manga panel = tilted null group carrying: portrait(s) cropped by an ALPHA matte
    // solid, then the interior wash plate, then the border plate.  `ports` entries are
    //   ['S', spriteKey, dx, dy, scalePercent]   sprite from assets_norm (local dx,dy)
    //   ['P', plateKey,  dx, dy, mul]            any 2x plate, mul on the manifest scale
    function panelGroup(comp, tag, x, y, pfKey, ifKey, ports, rot, f0, f1, lip, matteBox) {
        var a = MANI.plates[pfKey];
        if (!a) { log("NO PANEL PLATE " + pfKey); failures++; return null; }
        if (!a.window && !a.polygon) { log("PANEL HAS NO WINDOW " + pfKey); failures++; return null; }
        var ww = a.window ? a.window[0] : a.panel[0];
        var wh = a.window ? a.window[1] : a.panel[1];
        var i, l, lastPort = null;
        var nx = nullAt(comp, "PNL_" + tag, x, y, rot, f0, f1);
        // 1. Interior pastel wash FIRST (bottom of panel stack, BEHIND portraits!)
        plate(comp, ifKey, "I_" + tag, 0, 0, f0, f1, 1.0, nx);
        // 2. Portraits MIDDLE, each cropped strictly to the panel window via ALPHA track matte
        for (i = 0; i < ports.length; i++) {
            var p = ports[i], nm = "P_" + tag + "_" + pad(i, 2);
            if (p[0] === 'S') l = charAt(comp, nm, p[1], nx, p[2], p[3], p[4], f0, f1);
            else l = plate(comp, p[1], nm, p[2], p[3], f0, f1, p[4], nx);
            if (!l) continue;
            lastPort = l;
            var m;
            if (a.polygon) {
                var mk = pfKey.replace(/^PF_/, "") + "_MASK";
                m = plate(comp, mk, "M_" + tag + "_" + pad(i, 2), 0, 0, f0, f1, 1.0, nx);
                if (m) { try { m.enabled = false; } catch (e0) {} }
            } else if (matteBox) {
                m = matteRect(comp, "M_" + tag + "_" + pad(i, 2), nx,
                    matteBox[0], matteBox[1], matteBox[2], matteBox[3], f0, f1);
            } else {
                m = matteRect(comp, "M_" + tag + "_" + pad(i, 2), nx, 0, 0, ww, wh, f0, f1);
            }
            matte(l);
        }
        // 2b. lip-sync stack (parented to the portrait, above its matte, below the frame)
        if (lip && lastPort) mouthLayers(comp, tag, lastPort, lip, f0, f1);
        // 3. Crisp dark-ink border frame ON TOP (transparent interior window)
        plate(comp, pfKey, "P_" + tag + "_FRAME", 0, 0, f0, f1, 1.0, nx);
        return nx;
    }

    // Five MUTUALLY EXCLUSIVE mouth layers parented straight to the mouthless portrait.
    // AE parenting rule (v2.4 fix): a child's Position is expressed in the PARENT LAYER's
    // own pixel space whose origin is the parent's top-left [0,0] - NOT relative to the
    // parent's anchor point.  The mouth landmark (mx,my) is a source-pixel coordinate of
    // the 1024x1536 portrait, so it is used as-is.  (The old `mx-512 / my-768` offset threw
    // every mouth up to 153 px above the portrait.)  HOLD keys: zero cross-fade ghosting.
    // v2.6 Fix 1 - TWO new mouth modes on the `lip` spec (mutually exclusive with sing0/sing1):
    //   lip.staticClosed === true : CLOSED 100 / A,O,E,U 0 on EVERY frame f0..f1 (zero movement)
    //   lip.track = [[frame, state], ...] : 0=CLOSED 1=A 2=O 3=E 4=U - exact HOLD keys on every
    //                               transition, i.e. literal single-frame vocal sync measured
    //                               directly off source/turing_love_orig.mp4.
    function mouthLayers(comp, tag, port, lip, f0, f1) {
        var pre = "MOUTH_" + tag + "_", grp = lip.prefix, i, k;
        var seq = ["CLOSED", "A", "O", "E", "U"];
        var mode = lip.staticClosed ? "static" : (lip.track ? "track" : "cycle");
        var px = lip.mx, py = lip.my;
        var openKey = "MOUTH_" + grp + "_A";
        var closeKey = "MOUTH_" + grp + "_CLOSED";
        var aw = MANI.plates[openKey] ? MANI.plates[openKey].w : 1;
        var cw = MANI.plates[closeKey] ? MANI.plates[closeKey].w : 1;
        var so = (lip.openW / aw) * 100.0;
        var sc = (lip.closedW / cw) * 100.0;
        var ls = [];
        for (i = 0; i < seq.length; i++) {
            var ly = plate(comp, "MOUTH_" + grp + "_" + seq[i], pre + seq[i],
                px, py, f0, f1, 1.0, port);
            if (ly) {
                setVal(ly, "Scale", [i === 0 ? sc : so, i === 0 ? sc : so]);
                setVal(ly, "Rotation", lip.rot);
                setVal(ly, "Opacity", 0);
            }
            ls.push(ly);
        }
        var arrs = [[], [], [], [], []];
        function addState(f, on) {
            for (var q = 0; q < 5; q++) arrs[q].push([f, q === on ? 100 : 0]);
        }
        if (mode === "static") {
            // one explicit key at each end of the span, 100 % CLOSED / 0 % everywhere else
            addState(f0, 0);
            addState(f1, 0);
        } else if (mode === "track") {
            if (lip.track[0][0] > f0) addState(f0, 0);
            for (i = 0; i < lip.track.length; i++) addState(lip.track[i][0], lip.track[i][1]);
            if (lip.track[lip.track.length - 1][0] < f1) addState(f1, 0);
        } else {
            addState(f0, 0);
            if (lip.sing0 > f0) addState(lip.sing0 - 1, 0);
            // state indexes the layer array: 1=A,2=O,3=E,4=U,0=CLOSED.
            // v2.5 Upgrade 6: snappy 3-frame vowel cycle A->O->E->U then a 2-frame CLOSED
            // gap, so the mouth keeps snapping shut on the consonants and lands on CLOSED
            // 1 frame after sing1 (hard stop, no drifting open mouth).
            var f = lip.sing0, state = 1;
            addState(f, state);
            while (f < lip.sing1) {
                f += (state === 0 ? 2 : 3);
                state = (state === 0) ? 1 : ((state + 1) % 5);
                if (f <= lip.sing1) addState(f, state);
            }
            addState(lip.sing1 + 1, 0);
        }
        for (k = 0; k < 5; k++) {
            if (!ls[k]) { failures++; continue; }
            keysHold(P(ls[k], "Opacity"), arrs[k]);
        }
        // numeric summary the gates re-prove on every single frame
        var firstOpen = -1, lastClose = -1;
        if (mode === "static") {
            firstOpen = -1; lastClose = -1;
        } else if (mode === "track") {
            var lastOn = -1;
            for (i = 0; i < lip.track.length; i++) {
                if (lip.track[i][1] !== 0) {
                    if (firstOpen < 0) firstOpen = lip.track[i][0];
                    lastOn = i;
                }
            }
            // lastClose = the key that shuts the mouth for good (the key right after the last
            // open syllable); CLOSED must be 100 % on every frame from there to f1.
            if (lastOn >= 0) {
                lastClose = (lastOn + 1 < lip.track.length) ? lip.track[lastOn + 1][0]
                                                           : lip.track[lastOn][0] + 1;
            }
        } else {
            firstOpen = lip.sing0; lastClose = lip.sing1;
        }
        MOUTH_GROUPS.push({ comp: comp, tag: tag, prefix: pre, port: port,
                            layers: ls, f0: f0, f1: f1, mode: mode,
                            sing0: lip.sing0, sing1: lip.sing1,
                            track: lip.track || null, firstOpen: firstOpen, lastClose: lastClose });
        log(CUR + " LIP " + tag + " 5 exclusive mouths at " + lip.mx + "," + lip.my
            + " rot " + lip.rot + " open " + Math.round(so * 100) / 100
            + "% closed " + Math.round(sc * 100) / 100 + "% mode " + mode
            + (mode === "track" ? " keys " + lip.track.length : "")
            + (mode === "static" ? " STATIC CLOSED " + f0 + ".." + f1 : ""));
    }
    function zipOut(nx, f0, f1) {
        // v2.5 Upgrade 5: retired.  Manga panels never squash - they fly straight UP out
        // of the top edge ([[.., 540], [.., -680]]) exactly like the original MV.
        log(CUR + " zipOut() call ignored - v2.5 panels fly UP out the top edge");
    }

    function buildStageBase(comp, f0, f1, silF, silOut, tag) {
        solidF(comp, "BASE_WHITE", '#FFFFFF', f0, f1);
        // v2.7 Fix 4: the exact Chorus 1 / Chorus 2 lf=644 plate sits UNDER the step-3
        // paper for the opening handoff.  It is opaque 1920x1080 (white surround + the
        // real masked chorus stage + its inset hairline border), rendered from the same
        // AE background layers, so the seam is pixel-for-pixel.
        var hcfg = HO ? HO[tag === 'A' ? '3a' : '3b'] : null;
        if (hcfg) {
            var hit = imp(hcfg.bg);
            if (hit) {
                var hl = comp.layers.add(hit);
                hl.name = "HANDOFF_BG_" + tag;
                setVal(hl, "Anchor Point", [960, 540]);
                setVal(hl, "Position", [960, 540]);
                setVal(hl, "Scale", [100, 100]);
                hl.motionBlur = false;
                span(hl, 0, 16);
            } else {
                log(CUR + " HANDOFF BG MISSING " + hcfg.bg); failures++;
            }
        }
        var pa = plate(comp, "PAPER3", "BASE_PAPER", 960, 540, f0, f1, 1.0);
        if (pa) {
            // paper is invisible at the exact seam, then becomes the clean white manga
            // page by lf=4 (matching the original g=1804 / g=4240 white page).
            var ok = [[0, 0], [1, 0], [hcfg ? hcfg.bg_fade_end : 4, 100]];
            if (silOut !== undefined && silOut !== null) {
                ok.push([silOut, 100]);
                ok.push([silOut + 6, 0]);
            }
            keys(P(pa, "Opacity"), ok, false, true);
        }
        log((CUR || "") + " base: handoff chorus plate + paper fade 0..4 + orange/blue frame");
    }

    // ------------------------------------------------ in-place chorus continuity
    // The full-colour idols stay exactly where chorus 1 framed them (cl_solo / ds_solo).
    // A pre-baked town-tone silhouette (same 1280x1280 canvas + anchor) sits directly above
    // each and is wiped by a native ADBE Venetian Blinds effect: stripes of solid colour
    // reveal the same character underneath - no extra mini characters anywhere.
    function buildChorusContinuity(cam, tag) {
        var h = HO ? HO[tag === 'A' ? '3a' : '3b'] : null;
        if (!h) { log(CUR + " NO HANDOFF CONFIG"); failures++; return; }
        var lastFull = (tag === 'A') ? 313 : 329;
        // v2.7 Fix 4: lf=0 is the EXACT chorus tail pose [427,1215] / [1493,1225] at
        // +-2.5 deg (lean_in 42).  Over lf0..6 we settle onto the approved v2.6 framing
        // [385,1215] / [1535,1225] at 0 deg while the striped silhouettes fade in.
        var cl = charAt(cam, "CONT_CL_FULL", "CL_Q11_TURN_SHY", null,
                        h.cl_x, h.cl_y, h.cl_scale, 0, lastFull);
        var ds = charAt(cam, "CONT_DS_FULL", "DS_Q11_TURN_SHY", null,
                        h.ds_x, h.ds_y, h.ds_scale, 0, lastFull);
        if (cl) {
            keys(P(cl, "Position"), [[0, [h.cl_x, h.cl_y]], [6, [385, 1215]]], true);
            keys(P(cl, "Rotation"), [[0, h.cl_rot], [6, 0]], true);
        }
        if (ds) {
            keys(P(ds, "Position"), [[0, [h.ds_x, h.ds_y]], [6, [1535, 1225]]], true);
            keys(P(ds, "Rotation"), [[0, h.ds_rot], [6, 0]], true);
        }
        // v2.7: a paper cover ABOVE the colour bodies and BELOW the stripe silhouettes
        // turns the gaps between stripes into clean white page (matching the original MV
        // at g=1806 / g=4242) instead of letting the full-colour body read through.
        var cov = plate(cam, "PAPER3", "CONT_PAPER_COVER", 960, 540, 0,
                        (tag === 'A') ? 304 : 329, 1.0);
        if (cov) {
            // vanishes exactly when the striped silhouettes end, so the approved
            // full-colour body still gets its final frame at lf313 (v2.6 preserved).
            var ck = [[0, 0], [2, 0], [h.sil_fade_end, 100]];
            keys(P(cov, "Opacity"), ck, false, true);
        }
        // v2.4 fix: the full-canvas silhouettes share the 1280x1280 canvas + anchor
        // [640,1160] of the colour bodies, so they must carry the SAME display scale
        // (CL 112 % / DS 108 %) - plateAnch mul = 1.12 / 1.08 -> 0.0 px size jump.
        var pair = [
            ["CL", "SIL_CL_SHY_ORG", cl, h.cl_x, h.cl_y, -25, 1.12, h.cl_rot, 385],
            ["DS", "SIL_DS_SHY_BLU", ds, h.ds_x, h.ds_y, 25, 1.08, h.ds_rot, 1535]
        ];
        var lastSil = (tag === 'A') ? 304 : 329;
        for (var i = 0; i < pair.length; i++) {
            var p = pair[i];
            var sil = plateAnch(cam, p[1], "CONT_" + p[0] + "_SIL", p[3], p[4],
                [640, 1160], p[6], 0, lastSil);
            if (sil) {
                setVal(sil, "Rotation", p[7]);
                keys(P(sil, "Position"), [[0, [p[3], p[4]]], [6, [p[8], p[4]]]], true);
                keys(P(sil, "Rotation"), [[0, p[7]], [6, 0]], true);
                keys(P(sil, "Opacity"), [[0, 0], [h.sil_fade_end, 100]], false, true);
                var fx = null;
                try {
                    fx = sil.property("ADBE Effect Parade").addProperty("ADBE Venetian Blinds");
                } catch (e) {
                    log("VENETIAN ADD FAIL " + p[0] + " :: " + e.toString()); failures++;
                }
                if (fx) {
                    try {
                        fx.property(1).setValue(100);
                        fx.property(2).setValue(p[5]);
                        fx.property(3).setValue(22);
                        fx.property(4).setValue(0);
                        if (tag === 'A') {
                            keys(fx.property(1), [[0, 100], [18, 0], [292, 0], [304, 100]], false, true);
                        } else {
                            keys(fx.property(1), [[0, 100], [18, 0], [329, 0]], false, true);
                        }
                    } catch (e2) {
                        log("VENETIAN SET FAIL " + p[0] + " :: " + e2.toString()); failures++;
                    }
                }
            }
        }
        // v2.7: the chorus master is inset-masked at y=1048; hide the 32 px strip below
        // that line for the first 4 frames only, so the seam bottom edge matches exactly.
        var bstrip = cam.layers.addSolid([1, 1, 1], "CONT_BOTTOM_MASK", W, 30, 1, DUR);
        setVal(bstrip, "Anchor Point", [W / 2, 15]);
        setVal(bstrip, "Position", [960, 1065]);
        span(bstrip, 0, 3);

        if (tag === 'A') {
            charAt(cam, "CONT_CL_OPEN", "CL_Q02_OPEN_V", null, 385, 1215, 112, 314, 335);
            charAt(cam, "CONT_DS_OPEN", "DS_Q02_OPEN_V", null, 1535, 1225, 108, 314, 335);
        }
        log(CUR + " CONTINUITY " + tag + " seam pose [" + h.cl_x + "," + h.cl_y + "] / ["
            + h.ds_x + "," + h.ds_y + "] at +-2.5 deg -> approved [385/1535] by lf6; "
            + "striped silhouettes 0..6; venetian 0..18"
            + (tag === 'A' ? " reverse 292..304, in-place OPEN_V 314..335" : ""));
    }

    // ============================================================== cheer squad (bottom pop)
    // v2.4: every cheer plate is anchored BOTTOM-CENTRE [w/2, h] and the plates are cropped
    // to 0 px bottom margin, so the keyed y IS the solid lower edge of the body.  Resting
    // edges sit below the 1080 frame line (AI girls 1108, mathematicians 1105) and the
    // +-10 px bob never lifts them above 1080 -> ZERO floating gap on every frame.
    var BOB_PX = 10;
    function popCheerPair(comp, tag, f0, f1, mode) {
        var i, l;
        // v2.5 Upgrade 7: inward corner tilt on EVERY bottom-popping cheer pair.
        // LEFT  (x=240):  rotation +22 -> +14 (clockwise, leaning right toward centre)
        // RIGHT (x=1680): rotation -22 -> -14 (counter-clockwise, leaning left toward centre)
        // bottom-centre anchor [w/2,h]; resting y=1175, overshoot 1162, bob +-10 px,
        // enter/exit from y=1660.  Even the raised outer lower corner stays below 1080.
        var CHEER_X = [240, 1680], CHEER_Y = 1175, CHEER_OVER = 1162, CHEER_IN = 1660;
        if (mode === "ai") {
            var side = [["CHEER_GEM_A", "CHEER_GEM_B", 240], ["CHEER_GPT_A", "CHEER_GPT_B", 1680]];
            for (i = 0; i < side.length; i++) {
                var s = side[i];
                var aA = MANI.plates[s[0]], aB = MANI.plates[s[1]];
                if (!aA || !aB) { log("NO CHEER PLATE " + s[0] + "/" + s[1]); failures++; continue; }
                var A = plateAnch(comp, s[0], tag + "_" + s[0], s[2], CHEER_IN, [aA.w / 2, aA.h], 1.0, f0, f1);
                var B = plateAnch(comp, s[1], tag + "_" + s[1], s[2], CHEER_IN, [aB.w / 2, aB.h], 1.0, f0, f1);
                var kA = [[f0, 0], [f0 + 1, 100]], kB = [[f0, 0], [f0 + 1, 0]];
                for (var kk = f0 + 4; kk < f1 - 2; kk += 5) {
                    var onA = (((kk - f0) / 5) % 2 === 0);
                    kA.push([kk, onA ? 100 : 0]);
                    kB.push([kk, onA ? 0 : 100]);
                }
                kA.push([f1, 0]); kB.push([f1, 0]);
                var rotKeys = (i === 0) ? [[f0, 22], [f0 + 3, 14], [f1 - 2, 14], [f1, 22]]
                                        : [[f0, -22], [f0 + 3, -14], [f1 - 2, -14], [f1, -22]];
                // bottom edge: 1660 -> overshoot 1162 -> settle 1175 (hold) -> 1660
                var posKeys = [[f0, [s[2], CHEER_IN]], [f0 + 3, [s[2], CHEER_OVER]], [f0 + 4, [s[2], CHEER_Y]],
                               [f1 - 3, [s[2], CHEER_Y]], [f1, [s[2], CHEER_IN]]];
                // ExtendScript is ES3: no Array.forEach - plain loop instead
                var kk2, lay2 = [A, B];
                for (kk2 = 0; kk2 < lay2.length; kk2++) {
                    var cl2 = lay2[kk2];
                    if (!cl2) continue;
                    keys(P(cl2, "Position"), posKeys, true);
                    keys(P(cl2, "Rotation"), rotKeys, true);
                    P(cl2, "Position").expression = "value + [0, " + BOB_PX + "*Math.sin(6.283185307*time/"
                        + (BEAT * 2).toFixed(5) + ")];";
                }
                if (A) keys(P(A, "Opacity"), kA, false, true);
                if (B) keys(P(B, "Opacity"), kB, false, true);
            }
        } else {
            var pair = (mode === "math2")
                ? [["CAM_PYTH", 240], ["CAM_RIEM", 1680]]
                : [["CAM_EULER", 240], ["CAM_FERMAT", 1680]];
            for (i = 0; i < pair.length; i++) {
                var ca = MANI.plates[pair[i][0]];
                if (!ca) { log("NO CAM PLATE " + pair[i][0]); failures++; continue; }
                l = plateAnch(comp, pair[i][0], tag + "_" + pair[i][0], pair[i][1], CHEER_IN,
                              [ca.w / 2, ca.h], 1.0, f0, f1);
                if (!l) continue;
                keys(P(l, "Position"), [[f0, [pair[i][1], CHEER_IN]], [f0 + 3, [pair[i][1], CHEER_OVER]],
                                        [f0 + 4, [pair[i][1], CHEER_Y]], [f1 - 3, [pair[i][1], CHEER_Y]],
                                        [f1, [pair[i][1], CHEER_IN]]], true);
                keys(P(l, "Opacity"), [[f0, 0], [f0 + 1, 100], [f1 - 1, 100], [f1, 0]], false, true);
                keys(P(l, "Rotation"), (i === 0) ? [[f0, 22], [f0 + 3, 14], [f1 - 2, 14], [f1, 22]]
                                                 : [[f0, -22], [f0 + 3, -14], [f1 - 2, -14], [f1, -22]], true);
                P(l, "Position").expression = "value + [0, " + BOB_PX + "*Math.sin(6.283185307*time/"
                    + (BEAT * 2).toFixed(5) + ")];";
            }
        }
        // shout stickers sit just above the enlarged girls' heads (head top ~604 at bob peak)
        var sl = plate(comp, "SHOUT_L", tag + "_SHOUT_L", 365, 575, f0 + 2, f1 - 2, 1.0);
        var sr = plate(comp, "SHOUT_R", tag + "_SHOUT_R", 1555, 575, f0 + 2, f1 - 2, 1.0);
        if (sl) {
            popIn(sl, f0 + 2, scaleOf("SHOUT_L"), 1.18);
            bob(sl, 10, BEAT * 2, 0.7);
        }
        if (sr) {
            popIn(sr, f0 + 2, scaleOf("SHOUT_R"), 1.18);
            bob(sr, 10, BEAT * 2, 1.9);
        }
        log(CUR + " CHEER " + tag + " mode=" + mode + " bottom-anchored INWARD-TILTED pop " + f0 + ".." + f1
            + " (x 240/1680, rot +-22 -> +-14 deg, lower edge 1175 overshoot 1162, bob +-10 px, 0 px bottom gap)");
    }

    // ---------------------------------------------------------------- S22 M1 DS
    function buildS22(cam) {
        // v2.7 Fix 5: the giant horizontal SLASH_STRIPES bar is GONE.  The manga card
        // rises crisply from the bottom on a smooth continuous Y curve (no motion blur).
        var nx = panelGroup(cam, "S22", 1195, 540, "PF_CORAL", "IF_CORAL",
            [['P', "DS_MANGA_01_NOMOUTH", 8, -8, 0.72]], -2, 0, 94,
            { prefix: "DS", mx: 535, my: 615, rot: -16,
                openW: 78, closedW: 112, sing0: 48, sing1: 73 });
        if (nx) {
            keys(P(nx, "Position"), [
                [0, [1195, 1650]], [1, [1195, 1550]], [2, [1195, 1430]],
                [3, [1195, 1280]], [4, [1195, 1100]], [5, [1195, 900]],
                [6, [1195, 700]], [7, [1195, 580]], [8, [1195, 540]],
                [48, [1195, 540]], [49, [1195, 540]],
                [88, [1195, 528]], [94, [1195, -680]]
            ], true);
            keys(P(nx, "Scale"), [[0, [100, 100]]], false, true);
            keys(P(nx, "Opacity"), [[0, 100]], false, true);
        }
        // turn motion blur OFF on the whole rising S22 card only (crisp 2D cel rise)
        var li, ln;
        for (li = 1; li <= cam.numLayers; li++) {
            ln = cam.layer(li).name;
            if (ln.indexOf("PNL_S22") === 0 || ln.indexOf("I_S22") === 0 ||
                ln.indexOf("P_S22") === 0 || ln.indexOf("M_S22") === 0 ||
                ln.indexOf("MOUTH_S22") === 0) {
                cam.layer(li).motionBlur = false;
            }
        }
        var b1 = plate(cam, "BUB_A1", "S22_BUB1", 715, 520, 48, 94, 1.0);
        if (b1) {
            var s1 = scaleOf("BUB_A1");
            keys(P(b1, "Position"), [[48, [665, 520]], [51, [715, 520]], [88, [715, 520]],
                    [94, [715, -680]]], true);
            keys(P(b1, "Scale"), [[48, [s1 * 0.86, s1 * 0.86]], [51, [s1, s1]]], true);
            keys(P(b1, "Opacity"), [[48, 0], [49, 100]], false, true);
        }
        popCheerPair(cam, "S22", 22, 50, "ai");
        log(CUR + " S22 M1 DS: crisp bottom-up DS_MANGA_01_NOMOUTH card 0..94 (no stripe bar, "
            + "no motion blur) + 5-mouth rig sing 48..73 + bubble 48..94 + cheer 22..50");
    }

    // ---------------------------------------------------------------- S23 M1 CL
    function buildS23(cam) {
        var nx = panelGroup(cam, "S23", 725, 540, "PF_YELLOW", "IF_YELLOW",
            [['P', "CL_MANGA_01_NOMOUTH", 0, -6, 0.72]], 2, 96, 176,
            { prefix: "CL", mx: 520, my: 603, rot: -10,
                openW: 64, closedW: 80, sing0: 130, sing1: 162 });
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 96, fly UP out the top edge at 175
            keys(P(nx, "Position"), [[96, [725, 1650]], [103, [725, 540]],
                    [169, [725, 530]], [175, [725, -680]]], true);
            keys(P(nx, "Opacity"), [[96, 100], [175, 100], [176, 0]], false, true);
        }
        popCheerPair(cam, "S23", 102, 132, "math1");
        var b2 = plate(cam, "BUB_A2", "S23_BUB2", 1225, 520, 130, 176, 1.0);
        if (b2) {
            var s2 = scaleOf("BUB_A2");
            keys(P(b2, "Position"), [[130, [1275, 520]], [133, [1225, 520]], [169, [1225, 520]],
                    [175, [1225, -680]]], true);
            keys(P(b2, "Scale"), [[130, [s2 * 0.86, s2 * 0.86]], [133, [s2, s2]]], true);
            keys(P(b2, "Opacity"), [[130, 0], [131, 100]], false, true);
        }
        log(CUR + " S23 M1 CL: apricot CL_MANGA_01_NOMOUTH panel 96..176 (bottom in, UP out top at 175) + 5-mouth rig sing 130..162 + cheer 102..132 + bubble 130..175 (UP out)");
    }

    // ---------------------------------------------------------------- S24 M1 FLASK
    function buildS24(cam) {
        var nx = panelGroup(cam, "S24", 1045, 540, "PF_PEACH", "IF_PEACH",
            [['P', "ART_FLASK", 0, 10, 1.0]], -3, 177, 248);
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 177, fly UP out the top edge at 247
            keys(P(nx, "Position"), [[177, [1045, 1650]], [184, [1045, 540]],
                    [241, [1045, 532]], [247, [1045, -680]]], true);
            keys(P(nx, "Rotation"), [[177, -7], [184, -3]], true);
            keys(P(nx, "Opacity"), [[177, 100], [247, 100], [248, 0]], false, true);
        }
        var tk = plate(cam, "SFX_TICK", "S24_TICK", 1255, 295, 196, 247, 1.0);
        if (tk) {
            popIn(tk, 196, scaleOf("SFX_TICK"), 1.2);
            setVal(tk, "Rotation", -4);
            P(tk, "Rotation").expression = "value + 4*Math.sin(time*3.1);";
            keys(P(tk, "Position"), [[241, [1255, 295]], [247, [1255, 295 - 1220]]], false, true);
            keys(P(tk, "Opacity"), [[246, 100], [247, 0]], false, true);
        }
        var ed = plate(cam, "EDGE_CLIFF", "S24_EDGE", 295, 98, 186, 247, 1.0);
        if (ed) {
            setVal(ed, "Rotation", -2);
            var sed = scaleOf("EDGE_CLIFF");
            keys(P(ed, "Position"), [[186, [360, 74]], [192, [295, 98]], [241, [286, 102]],
                    [247, [286, 102 - 1220]]], true);
            keys(P(ed, "Opacity"), [[186, 0], [188, 100], [246, 100], [247, 0]], false, true);
            keys(P(ed, "Scale"), [[186, [sed * 0.9, sed * 0.9]], [192, [sed, sed]]], true);
        }
        var b3 = plate(cam, "BUB_A3", "S24_BUB3", 685, 535, 208, 247, 1.0);
        if (b3) {
            popIn(b3, 208, scaleOf("BUB_A3"), 1.14);
            keys(P(b3, "Position"), [[241, [685, 535]], [247, [685, 535 - 1220]]], false, true);
            keys(P(b3, "Opacity"), [[246, 100], [247, 0]], false, true);
        }
        popCheerPair(cam, "S24", 186, 214, "ai");
        log(CUR + " S24 M1 FLASK: peach panel 177..247 (bottom in, UP out top) + flask + tick + cliff tab + bubble all flying UP out 241..247 + cheer 186..214");
    }

    // ---------------------------------------------------------------- S25 M1 PROVE
    function buildS25(cam) {
        var nx = nullAt(cam, "PNL_S25", 960, 600, 0, 247, 292);
        plate(cam, "IF_SKY", "I_S25", 0, 0, 247, 292, 1.0, nx);
        // v2.4 fix 5: Claude (CL_S05_PIPE) on the LEFT, DeepSeek (DS_Q11_TURN_SHY) on the RIGHT
        // (matches the duet panel border: orange left | blue right, and the chorus blocking).
        var cl = charAt(cam, "P_S25_00", "CL_S05_PIPE", nx, -260, 320, 58, 247, 292);
        if (cl) {
            var mc = matteRect(cam, "M_S25_00", nx, 0, -166, 1110, 908, 247, 292);
            matte(cl);
        }
        var ds = charAt(cam, "P_S25_01", "DS_Q11_TURN_SHY", nx, 260, 320, 58, 247, 292);
        if (ds) {
            var md = matteRect(cam, "M_S25_01", nx, 0, -166, 1110, 908, 247, 292);
            matte(ds);
        }
        plate(cam, "PF_SKY", "P_S25_FRAME", 0, 0, 247, 292, 1.0, nx);
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 247, fly UP out the top edge at 292 (NO Scale Y squash)
            keys(P(nx, "Position"), [[247, [960, 1650]], [253, [960, 600]],
                    [286, [960, 600]], [292, [960, -680]]], true);
        }
        var b4 = plate(cam, "BUB_A4", "S25_BUB4", 960, 490, 256, 292, 1.0);
        if (b4) {
            popIn(b4, 256, scaleOf("BUB_A4"), 1.16);
            bob(b4, 5, BEAT * 2, 0.9);
            keys(P(b4, "Position"), [[286, [960, 490]], [292, [960, -750]]], true);
        }
        popCheerPair(cam, "S25", 266, 290, "math1");
        // v2.5 Upgrade 4 - "Q.E.D." as 6 independent glyph layers (QED_0..5):
        // staggered alternating LEFT/RIGHT two-column pop-in (even rows RIGHT x=1075,
        // odd rows LEFT x=845), then at lf325..328 (head-explosion beat) ALL six zip
        // horizontally into ONE tight centre beam at x=960, hold to 371, cut at 372.
        var qy = [155, 305, 455, 605, 755, 905];
        var qin = [302, 306, 310, 314, 318, 322];
        for (var qi = 0; qi < 6; qi++) {
            var xcol = (qi % 2 === 0) ? 1075 : 845;        // even RIGHT, odd LEFT
            var xin = (qi % 2 === 0) ? 1125 : 795;         // slide in from +-50 further out
            var qg = plate(cam, "QED_" + qi, "S25_QED_" + qi, xcol, qy[qi], qin[qi], 371, 1.0);
            if (!qg) continue;
            var sq0 = scaleOf("QED_" + qi);
            keys(P(qg, "Position"), [[qin[qi], [xin, qy[qi]]], [qin[qi] + 3, [xcol, qy[qi]]],
                                     [325, [xcol, qy[qi]]], [328, [960, qy[qi]]],
                                     [371, [960, qy[qi]]]], true);
            keys(P(qg, "Scale"), [[qin[qi], [sq0 * 0.3, sq0 * 0.3]], [qin[qi] + 2, [sq0 * 1.15, sq0 * 1.15]],
                                   [qin[qi] + 4, [sq0, sq0]]], true);
            keys(P(qg, "Opacity"), [[qin[qi], 0], [qin[qi] + 1, 100], [371, 100], [372, 0]], false, true);
        }
        log(CUR + " S25 M1 PROVE: duet sky panel 247..292 (UP out top) + Q.E.D. 6 glyph layers: "
            + "alternating L/R columns (even x=1075 / odd x=845) 302..325 -> snap-merge to x=960 at 325..328 -> hold to 371 -> cut 372");
    }

    // ---------------------------------------------------------------- S26 M1 QED
    function buildS26(cam) {
        // v2.4 fix 2: afro-boom heads are locked to the EXACT chorus body transform
        // (same 1280x1280 canvas, anchor [640,1160]): CL [385,1215] x112, DS [1535,1225] x108
        // -> pixel-identical to CONT_*_FULL / CONT_*_SIL / CONT_*_OPEN (zero size jump).
        // They stay clean and static through lf=371 and cut to 0 at lf=372 (S27 smoke pop).
        charLayer(cam, "S26_CL_AFRO", "CL_AFRO_BOOM", 385, 1215, 112, 334, 371);
        charLayer(cam, "S26_DS_AFRO", "DS_AFRO_BOOM", 1535, 1225, 108, 335, 371);
        // lf326..342 - 4-frame cel-animated explosions over each head, 125 %, centred on the
        // heads at y=360 (112 % / 108 % scale puts the head centre ~360, feet at 1215/1225)
        var cel = [["BOOM_CL_1", 385, 326, 328], ["BOOM_CL_2", 385, 329, 331],
            ["BOOM_CL_3", 385, 332, 336], ["BOOM_CL_4", 385, 337, 341],
            ["BOOM_DS_1", 1535, 327, 329], ["BOOM_DS_2", 1535, 330, 332],
            ["BOOM_DS_3", 1535, 333, 337], ["BOOM_DS_4", 1535, 338, 342]];
        for (var i = 0; i < cel.length; i++) {
            var p = cel[i];
            plate(cam, p[0], "S26_" + p[0], p[1], 360, p[2], p[3], 125.0 / 120.0);
        }
        for (var wf = 0; wf < 2; wf++) {
            var fx0 = wf ? 1535 : 385;
            var fl = shapeLayer(cam, "S26_FLASH_" + wf, [0, 0], [fx0, 360]);
            var fg = vgroup(fl, "BURST");
            addEllipse(fg, [900, 900], [0, 0]);
            addFill(fg, [1, 1, 1]);
            var ff = 326 + (wf ? 1 : 0);
            keys(P(fl, "Scale"), [[ff, [55, 55]], [ff + 2, [112, 112]]], true);
            keys(P(fl, "Opacity"), [[ff, 0], [ff + 1, 35], [ff + 2, 0]], false, true);
            span(fl, ff, ff + 2);
        }
        for (var rg = 0; rg < 2; rg++) {
            var rx0 = rg ? 1535 : 385;
            var rl = shapeLayer(cam, "S26_SMOKE_RING_" + rg, [0, 0], [rx0, 360]);
            var rgg = vgroup(rl, "RING");
            addEllipse(rgg, [720, 720], [0, 0]);
            addStroke(rgg, 18, [1, 1, 1]);
            var rf = 339 + rg;
            keys(P(rl, "Scale"), [[rf, [88, 88]], [rf + 9, [121, 121]]], true);
            keys(P(rl, "Opacity"), [[rf, 48], [rf + 9, 0]], false, true);
            span(rl, rf, rf + 9);
        }
        log(CUR + " S26 M1 QED: in-place OPEN_V swap 314..335 + 8 cel explosions 326..342 @125% y=360 + afro heads locked [385,1215]x112 / [1535,1225]x108 334..371");
    }

    // ---------------------------------------------------------------- S27 INT RUN
    // v2.4 fix 6 - rebuilt 1:1 on the original MV gravity-sink gag (g=2166..2276):
    //   A lf367..381  coloured comic smoke pop -> hollow ring -> scatter over each afro head
    //   B lf378..421  DS_S01_SIT zero-gravity descent down the centre, lab doodles drifting,
    //                 4 mathematicians bottom-anchored BEHIND her (lf396..416)
    //   C lf424..475  CL_S01_SIT (flask) descent right of centre, panicking DS bottom-left,
    //                 dropper drift, scissors sinking right above Claude's head
    //   D lf476       straight into the orange Q. slam (buildS28)
    function buildS27(cam) {
        var i, l;
        // ---- Phase A: smoke burst (above the S26 afro heads, below everything added later)
        var heads = [["ORG", 385], ["BLU", 1535]];
        for (i = 0; i < heads.length; i++) {
            var hx = heads[i][1], c = heads[i][0];
            var pop = plate(cam, "SMOKE_POP_" + c, "S27_SMOKE_POP_" + c, hx, 390, 367, 371, 0.35);
            if (pop) {
                var sp = scaleOf("SMOKE_POP_" + c);
                keys(P(pop, "Scale"), [[367, [sp * 0.35, sp * 0.35]], [371, [sp * 1.05, sp * 1.05]]], true);
                keys(P(pop, "Opacity"), [[367, 0], [368, 100]], false, true);
            }
            var ring = plate(cam, "SMOKE_RING_" + c, "S27_SMOKE_RING_" + c, hx, 420, 372, 381, 0.85);
            if (ring) {
                var sr = scaleOf("SMOKE_RING_" + c);
                keys(P(ring, "Scale"), [[372, [sr * 0.85, sr * 0.85]], [376, [sr * 1.15, sr * 1.15]]], true);
                keys(P(ring, "Opacity"), [[372, 100], [377, 100], [381, 0]], false, true);
            }
            var scat = plate(cam, "SMOKE_SCAT_" + c, "S27_SMOKE_SCAT_" + c, hx, 420, 376, 381, 1.0);
            if (scat) {
                var ss = scaleOf("SMOKE_SCAT_" + c);
                keys(P(scat, "Scale"), [[376, [ss, ss]], [381, [ss * 1.3, ss * 1.3]]], true);
                keys(P(scat, "Opacity"), [[376, 100], [381, 0]], false, true);
            }
        }
        // ---- Phase B: bottom chorus row of 4 mathematicians (BEHIND DeepSeek, bottom-anchored)
        var cams = [["CAM_EULER", 210, -8], ["CAM_FERMAT", 530, -4],
            ["CAM_PYTH", 1390, 4], ["CAM_RIEM", 1710, 8]];
        for (i = 0; i < cams.length; i++) {
            var cm = MANI.plates[cams[i][0]];
            if (!cm) { log("NO PLATE " + cams[i][0]); failures++; continue; }
            var mc = plateAnch(cam, cams[i][0], "S27_" + cams[i][0], cams[i][1], 1480,
                [cm.w / 2, cm.h], 0.95, 396, 416);
            if (!mc) continue;
            keys(P(mc, "Position"), [[396, [cams[i][1], 1480]], [400, [cams[i][1], 1105]],
                    [412, [cams[i][1], 1105]], [416, [cams[i][1], 1480]]], true);
            setVal(mc, "Rotation", cams[i][2]);
            bob(mc, 10, BEAT, i * 0.8);
        }
        // v2.5 Upgrade 3: every doodle is a strict 2-keyframe LINEAR top-to-bottom drift
        var mag = plate(cam, "DOODLE_MAGNET", "S27_DOODLE_MAGNET", 1320, 120, 376, 394, 1.0);
        if (mag) {
            keys(P(mag, "Position"), [[376, [1320, -160]], [394, [1480, 1240]]], false, true);
            keys(P(mag, "Rotation"), [[376, -18], [394, 28]], false, true);
        }
        var lamp = plate(cam, "ORIG3_LAMP", "S27_ORIG3_LAMP", 180, 120, 400, 420, 1.0);
        if (lamp) {
            keys(P(lamp, "Position"), [[400, [180, -160]], [420, [120, 1180]]], false, true);
            keys(P(lamp, "Rotation"), [[400, -10], [420, 8]], false, true);
        }
        var mgn = plate(cam, "ORIG3_MAGNIFIER", "S27_ORIG3_MAGNIFIER", 1560, 300, 396, 414, 1.0);
        if (mgn) keys(P(mgn, "Position"), [[396, [1560, -200]], [414, [1660, 1240]]], false, true);
        // DeepSeek sits and sinks down the centre on top of the mathematicians -
        // STRICTLY LINEAR 378 -> 426, ZERO mid-air pause.
        var ds = charLayer(cam, "S27_DS_SIT", "DS_S01_SIT", 960, 60, 88, 378, 428);
        if (ds) {
            keys(P(ds, "Position"), [[378, [960, 60]], [426, [960, 1870]]], false, true);
            keys(P(ds, "Rotation"), [[378, -3], [426, 4]], false, true);
        }
        // 3 twinkling STAR4 sparkles flanking her
        var tw = [[580, 420, 394], [1360, 380, 397], [1320, 560, 400]];
        for (i = 0; i < tw.length; i++) {
            var stl = plate(cam, "STAR4", "S27_STAR4_" + pad(i, 2), tw[i][0], tw[i][1], 394, 410, 1.0);
            if (!stl) continue;
            var s4 = scaleOf("STAR4"), tf = tw[i][2];
            keys(P(stl, "Scale"), [[tf, [0, 0]], [tf + 3, [s4 * 1.35, s4 * 1.35]],
                    [tf + 6, [s4 * 0.85, s4 * 0.85]], [410, [0, 0]]], true);
            keys(P(stl, "Opacity"), [[tf, 0], [tf + 1, 100], [406, 100], [410, 0]], false, true);
            P(stl, "Rotation").expression = "value + 40*time;";
        }
        // Phase C: Claude sits (Erlenmeyer flask) and sinks right of centre -
        // STRICTLY LINEAR 422 -> 474 (lf448 y=1030 centred, lf464 y=1578 head top ~732).
        var cl = charLayer(cam, "S27_CL_SIT", "CL_S01_SIT", 1090, 140, 94, 422, 475);
        if (cl) {
            keys(P(cl, "Position"), [[422, [1090, 140]], [474, [1090, 1920]]], false, true);
            keys(P(cl, "Rotation"), [[422, 3], [474, -4]], false, true);
        }
        // panicking DeepSeek peeking up from the bottom-left edge (feet anchor 1340 -> no gap)
        var pan = charLayer(cam, "S27_DS_PANIC", "DS_S03_PANIC", 260, 1660, 72, 430, 456);
        if (pan) {
            keys(P(pan, "Position"), [[430, [260, 1660]], [434, [260, 1340]],
                    [452, [260, 1340]], [456, [260, 1660]]], true);
            tremble(pan, 5, 4, 27, 23);
        }
        var dr = plate(cam, "ORIG3_DROPPER", "S27_ORIG3_DROPPER", 1780, 220, 434, 452, 1.0);
        if (dr) {
            keys(P(dr, "Position"), [[434, [1780, -200]], [452, [1740, 1180]]], false, true);
            keys(P(dr, "Rotation"), [[434, 10], [452, -16]], false, true);
        }
        // scissors: strict linear fall ~190 px ABOVE Claude's head top (never touches
        // the orange hair): lf464 scissors centre y=543 vs Claude head top y=732.
        var sci = plate(cam, "ORIG3_SCISSORS", "S27_SCISSORS", 1090, 65, 450, 476, 1.05);
        if (sci) {
            keys(P(sci, "Position"), [[450, [1090, 65]], [474, [1090, 885]]], false, true);
            keys(P(sci, "Opacity"), [[474, 100], [476, 0]], false, true);
            P(sci, "Rotation").expression = "8*Math.sin(6.283185307*time*1.6);";
        }
        log(CUR + " S27 INT RUN: clean white stage 372..476 | A smoke pop->ring->scatter 367..381 | "
            + "B DS_S01_SIT STRICT LINEAR 378..426 + linear magnet/lamp/magnifier drift + 3 stars + "
            + "4 mathematicians behind 396..416 | C CL_S01_SIT STRICT LINEAR 422..474 + panic DS 430..456 "
            + "+ linear dropper + scissors LINEAR 450..474 ~190px above CL hair");
    }

    // ---------------------------------------------------------------- S28 INT WORDS
    function buildS28(cam) {
        // v2.6 final tweak 1: DeepSeek girl hangs out of the top-left blue triangle.  The sprite
        // DS_S02_HANG is ALREADY drawn upside-down (shoes y=60, head/face y=700..1050), so the
        // old +142 deg spun her head back INTO the corner.  Rotation -38 deg (CCW) about the
        // chest anchor [640,540] swings her head + upper body DOWN-RIGHT, straight past the
        // triangle hypotenuse (x/400 + y/260 > 1) and toward the screen centre (960,540), while
        // her legs / skirt stay tucked BEHIND S28_TRI_TL.  Scale 74 %, resting [225,195].
        var hang = charAt(cam, "S28_DS_HANG", "DS_S02_HANG", null, 225, 195, 74, 492, 524);
        if (hang) {
            setVal(hang, "Anchor Point", [640, 540]);
            setVal(hang, "Rotation", -38);
            keys(P(hang, "Position"), [[492, [-200, -200]], [496, [225, 195]], [520, [225, 195]],
                                      [524, [-200, -200]]], true);
            P(hang, "Rotation").expression = "value + 4*Math.sin(time*3.3);";
        }
        var rk = plate(cam, "TX_ROCKET", "S28_ROCKET", 960, 155, 496, 556, 1.0);
        if (rk) {
            var sr = scaleOf("TX_ROCKET", 1.0);
            keys(P(rk, "Position"), [[496, [2600, 540]], [512, [960, 540]], [522, [960, 540]],
                    [527, [960, 155]], [552, [960, 155]]], true);
            keys(P(rk, "Scale"), [[496, [sr * 1.15, sr * 1.15]], [522, [sr * 1.15, sr * 1.15]], [527, [sr, sr]]], true);
            keys(P(rk, "Opacity"), [[496, 0], [497, 100], [550, 100], [556, 0]], false, true);
            P(rk, "Position").expression =
            "var v = value; v + [0, 4*Math.sin(6.283185307*time/" + (BEAT * 2).toFixed(5) + ")];";
        }
        // v2.6 final tweak 2: Claude girl still peeks out from BEHIND the bottom-right triangle
        // (S28_TRI_BR is added AFTER her), but her resting spot moved up-left to [1695,1280] at
        // 78 % so her head, face, raised dropper hand and shoulders emerge clearly more.
        var pipe = charLayer(cam, "S28_CL_PIPE", "CL_S05_PIPE", 1695, 1280, 78, 524, 540);
        if (pipe) {
            setVal(pipe, "Rotation", -24);
            keys(P(pipe, "Position"), [[524, [2060, 1600]], [528, [1695, 1280]], [536, [1695, 1280]],
                                      [540, [2060, 1600]]], true);
        }
        // v2.6 Fix 6 - Z-ORDER: the two sapphire corner triangles are added HERE, i.e. AFTER
        // S28_DS_HANG / S28_CL_PIPE, so they strictly COVER both characters (they peek out from
        // BEHIND the blue wedges), and BEFORE S28_PROVE so the PROVE sticker stays readable on
        // top.  Pinned TL [220,150] / BR [1700,930] across lf478..730, sliding in 478..485.
        var triTL = plate(cam, "TRI_TL_BLUE", "S28_TRI_TL", 220, 150, 478, 731, 1.0);
        if (triTL) keys(P(triTL, "Position"), [[478, [-240, -160]], [485, [220, 150]]], true);
        var triBR = plate(cam, "TRI_BR_BLUE", "S28_TRI_BR", 1700, 930, 478, 731, 1.0);
        if (triBR) keys(P(triBR, "Position"), [[478, [2160, 1240]], [485, [1700, 930]]], true);
        // v2.6 final tweak 3: PROVE sticker lifted to [1450,455] so it floats cleanly between
        // TX_ROCKET above and Claude's raised hair/head below - ZERO overlap with her sprite.
        var pv = plate(cam, "TX_PROVE", "S28_PROVE", 1450, 455, 526, 538, 0.92);
        if (pv) {
            popIn(pv, 526, scaleOf("TX_PROVE", 0.92), 1.16);
            setVal(pv, "Rotation", -14);
            fadeOut(pv, 536, 2);
        }
        // v2.5 Upgrade 4b: the kinetic line assembles from OPPOSITE sides into the centre
        // stack - blue TX_DEEP zips in from the LEFT (540..545), orange TX_HARD from the
        // RIGHT (544..549) - then both sweep cleanly LEFT together 556..573.
        var dp = plate(cam, "TX_DEEP", "S28_DEEP", 960, 480, 540, 574, 1.19);
        if (dp) {
            keys(P(dp, "Position"), [[540, [-450, 480]], [545, [960, 480]], [556, [960, 480]],
                                     [573, [-1400, 440]]], true);
            keys(P(dp, "Opacity"), [[540, 0], [541, 100], [572, 100], [574, 0]], false, true);
        }
        var hd = plate(cam, "TX_HARD", "S28_HARD", 960, 660, 544, 574, 1.276);
        if (hd) {
            var sh = scaleOf("TX_HARD", 1.276);
            keys(P(hd, "Position"), [[544, [2370, 660]], [549, [960, 660]], [556, [960, 660]],
                                     [573, [-1400, 560]]], true);
            keys(P(hd, "Scale"), [[544, [sh, sh]], [556, [sh, sh]]], true);
            keys(P(hd, "Opacity"), [[544, 0], [545, 100], [572, 100], [574, 0]], false, true);
            setVal(hd, "Rotation", -2);
        }
        // v2.5 Upgrade 9 - A S A P ! locked to the exact vocal onsets, ZERO shake / overshoot /
        // drift: clean 2-frame pop (0.72 -> 1.0, no overshoot), STATIC position, hold rock
        // steady to lf604, quick exit 604..606.  (cfg.A has NO punch/slam in 574..606.)
        var lts = [["L_A", 290, 490, 574, -14], ["L_S", 625, 600, 580, 12], ["L_A2", 960, 500, 588, -12],
                   ["L_P", 1305, 585, 594, 10], ["L_EX", 1605, 520, 598, -8]];
        for (var i = 0; i < lts.length; i++) {
            var t = lts[i];
            var l = plate(cam, t[0], "S28_LT_" + t[0], t[1], t[2], t[3], 606, 1.0);
            if (!l) continue;
            var sa = scaleOf(t[0], 1.0);
            keys(P(l, "Scale"), [[t[3], [sa * 0.72, sa * 0.72]], [t[3] + 2, [sa, sa]]], true);
            setVal(l, "Position", [t[1], t[2]]);
            setVal(l, "Rotation", t[4]);
            keys(P(l, "Opacity"), [[t[3], 0], [t[3] + 1, 100], [604, 100], [606, 0]], false, true);
        }
        var w1 = plate(cam, "TX_WANT1", "S28_WANT1", 960, 540, 607, 627, 1.55);
        if (w1) {
            var s1 = scaleOf("TX_WANT1", 1.55);
            keys(P(w1, "Scale"), [[607, [s1 * 0.85, s1 * 0.85]], [618, [s1 * 1.25, s1 * 1.25]],
                    [626, [s1 * 1.25, s1 * 1.25]]], true);
            keys(P(w1, "Opacity"), [[607, 0], [608, 100], [624, 100], [627, 0]], false, true);
            setVal(w1, "Rotation", -2);
        }
        var w2 = plate(cam, "TX_WANT2", "S28_WANT2", 960, 540, 627, 648, 1.75);
        if (w2) {
            keys(P(w2, "Position"), [[627, [2300, 540]], [643, [-300, 540]]], true);
            keys(P(w2, "Opacity"), [[627, 0], [629, 100], [645, 100], [648, 0]], false, true);
            setVal(w2, "Rotation", 2);
        }
        // v2.5 Upgrade 8: tilted +-10 deg, fast 4 f pop-in / 3 f retract
        var peekL = charLayer(cam, "S28_PANIC_L", "DS_S03_PANIC", 440, 1320, 96, 655, 671);
        var peekR = charLayer(cam, "S28_GLASS_R", "CL_S03_GLASS", 1480, 1320, 96, 655, 671);
        if (peekL) {
            keys(P(peekL, "Position"), [[655, [440, 1520]], [659, [440, 1320]], [668, [440, 1320]],
                                        [671, [440, 1520]]], true);
            setVal(peekL, "Rotation", 10);
        }
        if (peekR) {
            keys(P(peekR, "Position"), [[655, [1480, 1520]], [659, [1480, 1320]], [668, [1480, 1320]],
                                        [671, [1480, 1520]]], true);
            setVal(peekR, "Rotation", -10);
        }
        var bx = plate(cam, "BOX_RACE", "S28_BOX", 960, 460, 648, 671, 1.0);
        if (bx) {
            slamIn(bx, 648, scaleOf("BOX_RACE", 1.0), 1.5);
            keys(P(bx, "Opacity"), [[648, 0], [649, 100], [668, 100], [671, 0]], false, true);
        }
        log(CUR + " S28 INT WORDS: DS hang BEHIND TL triangle [225,195] rot-38 74% 492..524 + rocket + CL pipe peeking BEHIND BR triangle [1695,1280] rot-24 78% 524..540 + prove [1450,455] above both + deep(L)/hard(R) zip + ASAP vocal-synced 0-shake 574..606 + want1/2 + race box 648..670 (Q. added LAST by buildS28Q)");
    }

    // ---------------------------------------------------------------- S29 INT BUMP
    function buildS29(cam) {
        var ds = charLayer(cam, "S29_DS_PANIC", "DS_S03_PANIC", 520, 1060, 122, 671, 705);
        if (ds) {
            setVal(ds, "Rotation", -10);                 // v2.5: tilted left (diagonal energy)
            tremble(ds, 7, 6, 21, 17);
        }
        var t1a = plate(cam, "TX_BUMP1A", "S29_TX1A", 960, 340, 671, 709, 1.55);
        if (t1a) {
            popIn(t1a, 671, scaleOf("TX_BUMP1A", 1.55), 1.18);
            setVal(t1a, "Rotation", -3);
            P(t1a, "Rotation").expression = "value + 2.5*Math.sin(time*2.2);";
            fadeOut(t1a, 702, 2);
        }
        var t1b = plate(cam, "TX_BUMP1B", "S29_TX1B", 960, 640, 680, 709, 1.55);
        if (t1b) {
            popIn(t1b, 680, scaleOf("TX_BUMP1B", 1.55), 1.18);
            setVal(t1b, "Rotation", 2);
            fadeOut(t1b, 702, 2);
        }
        var gl = charLayer(cam, "S29_CL_GLASS", "CL_S03_GLASS", 1280, 1060, 104, 705, 730);
        if (gl) {
            setVal(gl, "Rotation", 10);                  // v2.5: tilted right
            keys(P(gl, "Position"), [[705, [1280, 1260]], [709, [1280, 1060]]], true);
        }
        var sk = [["SHOCK_ORANGE", 960, 540, 705], ["SHOCK_BLUE", 960, 540, 706]];
        for (var i = 0; i < sk.length; i++) {
            var s = sk[i];
            var l = plate(cam, s[0], "S29_" + s[0], s[1], s[2], s[3], 731, 1.0);
            if (!l) continue;
            var ss = scaleOf(s[0]);
            keys(P(l, "Scale"), [[s[3], [ss * 0.4, ss * 0.4]], [s[3] + 2, [ss * 1.1, ss * 1.1]],
                    [s[3] + 5, [ss, ss]]], true);
            keys(P(l, "Rotation"), [[s[3], i ? 22 : 0], [720, i ? 40 : 18]], true);
            keys(P(l, "Opacity"), [[s[3], 0], [s[3] + 1, 100], [726, 100], [731, 0]], false, true);
        }
        var t2a = plate(cam, "TX_BUMP2A", "S29_TX2A", 960, 340, 705, 731, 1.55);
        if (t2a) {
            popIn(t2a, 705, scaleOf("TX_BUMP2A", 1.55), 1.2);
            setVal(t2a, "Rotation", -3);
            P(t2a, "Rotation").expression = "value + 2.5*Math.sin(time*2.2);";
        }
        var t2b = plate(cam, "TX_BUMP2B", "S29_TX2B", 960, 640, 714, 731, 1.55);
        if (t2b) {
            popIn(t2b, 714, scaleOf("TX_BUMP2B", 1.55), 1.2);
            setVal(t2b, "Rotation", 2);
        }
        log(CUR + " S29 INT BUMP: panic + 2 orange lines 671..704, glass + orange/blue shock + 2 lines 705..730");
    }

    // ---------------------------------------------------------------- S28 Q. (VERY TOP)
    // v2.6 Fix 9: the orange Q. used to fade out at lf496 - the original MV keeps it tucked in
    // the top-left corner for the whole corner-triangle stretch.  It is now built LAST (after
    // buildS29) so it is the top-most layer of STEP3A_STAGE_CAM: nothing - no triangle, no
    // interlude text (TX_ROCKET / TX_DEEP / TX_HARD / ASAP / TX_WANT / BOX_RACE / TX_BUMP) -
    // can ever cover it.  Keyframes are exact:
    //   lf476..485  centre [960,540]  Scale 130 % -> 100 %  Opacity 100 %
    //   lf485..493  flies + shrinks to [110,82]  Scale 100 % -> 22 %
    //   lf493..730  rock-steady [110,82]  Scale 22 %  Opacity 100 %
    function buildS28Q(cam) {
        var q = plate(cam, "L_QDOT", "S28_QDOT", 960, 540, 476, 731, 1.0);
        if (!q) return;
        var sq = scaleOf("L_QDOT", 1.0);
        keys(P(q, "Scale"), [[476, [sq * 1.3, sq * 1.3]], [480, [sq * 0.96, sq * 0.96]],
                             [482, [sq, sq]], [485, [sq, sq]], [493, [sq * 0.22, sq * 0.22]],
                             [730, [sq * 0.22, sq * 0.22]]], true);
        keys(P(q, "Position"), [[476, [960, 540]], [485, [960, 540]], [493, [110, 82]],
                                [730, [110, 82]]], true);
        keys(P(q, "Opacity"), [[476, 0], [477, 100]], false, true);
        setVal(q, "Rotation", 0);
        log(CUR + " S28_QDOT: TOP-MOST layer (added after every S28/S29 element) 476..730, "
            + "tucked [110,82] at 22 % from lf493 to lf730, NEVER fades");
    }

    // ---------------------------------------------------------------- 3B: S43 M2 DS
    function buildS43(cam) {
        // v2.6 Fix 1: EXACT single-frame syllable track measured directly off
        // source/turing_love_orig.mp4 (AUDIO LAG = 0.00 frames).  v2.5 flapped 7-8 frames
        // before the vocals and stopped 12 frames early - this rig cannot drift:
        //   CLOSED 100 %  lf 0..51  |  vocal syllables  lf 52..75  |  CLOSED 76..90
        var nx = panelGroup(cam, "S43", 745, 540, "PF_MINT", "IF_MINT",
                            [['P', "DS_MANGA_02_NOMOUTH", -4, -6, 0.72]], 2, 0, 90,
                            { prefix: "DS", mx: 545, my: 738, rot: -16,
                              openW: 74, closedW: 102,
                              track: [[0, 0], [52, 1], [54, 0], [56, 3], [58, 2], [60, 0],
                                      [62, 1], [65, 3], [68, 2], [70, 0], [72, 4], [76, 0]] });
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 0, fly UP out the top edge at 90
            // v2.7 Fix 6: zero-lag Y curve shared with Chorus 2 lf=643..644
            // (1500 -> 1440) -> Step3B (1380 -> 1290 -> 1160 -> 1000 -> 820 -> 670
            // -> 570 -> 540).  Continuous, no 3-frame lag, no 1px jump at 4235/4236.
            keys(P(nx, "Position"), [[0, [745, 1380]], [1, [745, 1290]], [2, [745, 1160]],
                    [3, [745, 1000]], [4, [745, 850]], [5, [745, 760]],
                    [6, [745, 700]], [7, [745, 620]], [8, [745, 540]],
                    [84, [745, 530]],
                    [90, [745, -680]]], true);
            keys(P(nx, "Scale"), [[0, [100, 100]]], false, true);
            keys(P(nx, "Opacity"), [[0, 100]], false, true);
        }
        popCheerPair(cam, "S43", 14, 46, "ai");
        var nb = plate(cam, "BUB_B1", "S43_BUB1", 1235, 520, 44, 90, 1.0);
        if (nb) {
            var s = scaleOf("BUB_B1");
            keys(P(nb, "Position"), [[44, [1285, 520]], [47, [1235, 520]], [84, [1235, 520]],
                                     [90, [1235, -680]]], true);
            keys(P(nb, "Scale"), [[44, [s * 0.86, s * 0.86]], [47, [s, s]]], true);
            keys(P(nb, "Opacity"), [[44, 0], [45, 100]], false, true);
        }
        log(CUR + " S43 M2 DS: blue-mint DS_MANGA_02_NOMOUTH panel 0..90 (bottom in, UP out top at 90) + 5-mouth EXACT TRACK rig (12 syllable keys, CLOSED 0..51 / open 52..75 / CLOSED 76..90) + bubble 44..90 (UP out) + cheer 14..46");
    }

    // ---------------------------------------------------------------- 3B: S44 M2 CL
    function buildS44(cam) {
        // v2.6 Fix 1: EXACT single-frame syllable track for the full sentence:
        //   CLOSED 100 % lf 91..130 | syllables lf 131..167 (nasal pause CLOSED at 138..143
        //   and 151..152 and 161..162) | CLOSED 100 % lf 168..174
        var nx = panelGroup(cam, "S44", 1175, 540, "PF_LAV", "IF_LAV",
                            // v2.5 Upgrade 1: NEW forehead-swirl-glasses mouthless Claude
                            // (edge-connected flood-fill alpha).  Mouth landmark measured on
                            // the 1024x1536 art: nose dot (435,624), chin tip (484,777) ->
                            // dead centre (459.5, 700.5).
                            [['P', "CL_MANGA_02_NOMOUTH", 4, -6, 0.72]], -2, 91, 174,
                            { prefix: "CL", mx: 459, my: 700, rot: -8,
                              openW: 68, closedW: 82,
                              track: [[91, 0], [131, 2], [133, 4], [136, 1], [138, 0],
                                      [144, 2], [147, 1], [149, 3], [151, 0], [153, 4],
                                      [157, 1], [159, 3], [161, 0], [163, 4], [168, 0]] });
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 91, fly UP out the top edge at 174
            keys(P(nx, "Position"), [[91, [1175, 1650]], [98, [1175, 540]], [168, [1175, 532]],
                                     [174, [1175, -680]]], true);
            keys(P(nx, "Opacity"), [[91, 100]], false, true);
        }
        popCheerPair(cam, "S44", 96, 126, "math2");
        var nb = plate(cam, "BUB_B2", "S44_BUB2", 695, 520, 124, 174, 1.0);
        if (nb) {
            var s = scaleOf("BUB_B2");
            keys(P(nb, "Position"), [[124, [645, 520]], [127, [695, 520]], [168, [695, 520]],
                                     [174, [695, -680]]], true);
            keys(P(nb, "Scale"), [[124, [s * 0.86, s * 0.86]], [127, [s, s]]], true);
            keys(P(nb, "Opacity"), [[124, 0], [125, 100]], false, true);
        }
        log(CUR + " S44 M2 CL: NEW forehead-glasses CL_MANGA_02_NOMOUTH panel 91..174 (bottom in, UP out top at 174) + 5-mouth EXACT TRACK rig (15 syllable keys, CLOSED 91..130 / open 131..167 / CLOSED 168..174) + cheer 96..126 + bubble 124..174 (UP out)");
    }

    // ---------------------------------------------------------------- 3B: S45 M2 MAGNET
    function buildS45(cam) {
        // ---- part 1: lf169..251 diagonal sky/mint panel with the hair magnet
        var nx = panelGroup(cam, "S45A", 1060, 445, "PF_DIAG", "IF_DIAG",
                            [['P', "ART_MAGNET", 0, -14, 0.92]], -6, 172, 254);
        if (nx) {
            // v2.5 Upgrade 5: bottom in at 172, holds, flies UP out the top edge at 254
            keys(P(nx, "Position"), [[172, [1060, 1650]], [178, [1060, 445]], [248, [1060, 445]],
                                     [254, [1060, -720]]], true);
            keys(P(nx, "Rotation"), [[172, -10], [178, -6]], true);
            keys(P(nx, "Opacity"), [[172, 100]], false, true);
        }
        var nb = plate(cam, "BUB_B3", "S45_BUB_HAIR", 615, 420, 172, 254, 1.0);
        if (nb) {
            popIn(nb, 172, scaleOf("BUB_B3"), 1.12);
            setVal(nb, "Rotation", -3);
            keys(P(nb, "Position"), [[248, [615, 420]], [254, [615, 420 - 1220]]], false, true);
            keys(P(nb, "Opacity"), [[253, 100], [254, 0]], false, true);
        }
        var sou = plate(cam, "SFX_SOU", "S45_SOU", 810, 240, 176, 206, 1.0);
        if (sou) {
            popIn(sou, 176, scaleOf("SFX_SOU"), 1.2);
            setVal(sou, "Rotation", -12);
            keys(P(sou, "Position"), [[176, [760, 240]], [204, [880, 228]]], true);
            P(sou, "Rotation").expression = "value + 4*Math.sin(time*2.6);";
            fadeOut(sou, 204, 2);
        }
        var mag = plate(cam, "SFX_MAG", "S45_MAG", 760, 660, 212, 254, 1.0);
        if (mag) {
            popIn(mag, 212, scaleOf("SFX_MAG"), 1.24);
            setVal(mag, "Rotation", 7);
            P(mag, "Rotation").expression = "value + 5*Math.sin(time*3.4);";
            keys(P(mag, "Position"), [[248, [760, 660]], [254, [760, 660 - 1220]]], false, true);
            keys(P(mag, "Opacity"), [[253, 100], [254, 0]], false, true);
        }
        var nb2 = plate(cam, "BUB_B4", "S45_BUB_STD", 1355, 530, 212, 254, 1.0);
        if (nb2) {
            popIn(nb2, 212, scaleOf("BUB_B4"), 1.14);
            keys(P(nb2, "Position"), [[248, [1355, 530]], [254, [1355, 530 - 1220]]], false, true);
            keys(P(nb2, "Opacity"), [[253, 100], [254, 0]], false, true);
        }
        popCheerPair(cam, "S45A", 180, 212, "ai");
        // ---- part 2: lf252..329 warm hero panel + shy sub panel + ribbon
        // v2.5 Upgrade 5: hero panel slides UP cleanly from the bottom (250 -> 256)
        // v2.6 Fix 2: DeepSeek girl's mouth is STATIC CLOSED (cute smile) for the WHOLE
        // lf250..329 - zero opening, zero movement, zero red open-mouth pixels.
        var hero = panelGroup(cam, "S45B", 855, 540, "PF_HERO", "IF_HERO",
                             [['P', "SP_DS_MAGNET_NOMOUTH", -20, -10, 0.72]], 2, 250, 329,
                             { prefix: "DS", mx: 530, my: 600, rot: -16,
                               openW: 78, closedW: 108, staticClosed: true });
        if (hero) {
            keys(P(hero, "Position"), [[250, [855, 1650]], [256, [855, 540]], [300, [855, 536]]], true);
            keys(P(hero, "Opacity"), [[250, 100]], false, true);
        }
        var ka = plate(cam, "SFX_KA", "S45_KA", 865, 650, 254, 300, 1.0);
        if (ka) {
            popIn(ka, 254, scaleOf("SFX_KA"), 1.22);
            setVal(ka, "Rotation", -12);
            P(ka, "Rotation").expression = "value + 4*Math.sin(time*2.9);";
            fadeOut(ka, 298, 2);
        }
        var slice = panelGroup(cam, "S45D", 1300, 215, "PF_SLICE", "IF_SLICE",
            [['P', "ART_MAGNET", 0, 10, 0.58]], -4, 252, 329);
        if (slice) {
            keys(P(slice, "Scale"), [[252, [72, 72]], [256, [102, 102]], [258, [100, 100]]], true);
            keys(P(slice, "Opacity"), [[252, 0], [253, 100]], false, true);
        }
        popCheerPair(cam, "S45B", 258, 288, "math2");
        // floating hearts around the shy sub panel
        var hts = [[1160, 520, 0.34, 296], [1290, 470, 0.42, 300], [1430, 530, 0.34, 304]];
        for (var j = 0; j < hts.length; j++) {
            var h = hts[j];
            var hl = plate(cam, "HEART_ORG", "S45_HEART_" + pad(j, 2), h[0], h[1], h[3], 329, h[2]);
            if (!hl) continue;
            keys(P(hl, "Position"), [[h[3], [h[0], h[1] + 40]], [329, [h[0] - 18, h[1] - 120]]], true);
            setVal(hl, "Rotation", -14 + j * 9);
            keys(P(hl, "Opacity"), [[h[3], 0], [h[3] + 1, 100], [326, 100], [329, 0]], false, true);
        }
        // v2.5 Upgrade 1: the chibi is replaced by the NEW tall shoujo-manga shy Claude.
        // 1024x1536 plate at 36 % = 369x553 inside the 340x500 sub panel; dy +46 keeps
        // ~27 px of clean headroom above her hair (verified in the framing probe) and
        // crops at the thigh exactly like the original bottom-right sub panel.
        var sub = panelGroup(cam, "S45C", 1515, 780, "PF_SMALL", "IF_SMALL",
                             [['P', "CL_MANGA_SHY", 0, 46, 0.36]], -7, 290, 329);
        if (sub) {
            keys(P(sub, "Scale"), [[290, [88, 88]], [293, [100.4, 100.4]], [295, [100, 100]]], true);
            keys(P(sub, "Rotation"), [[290, -13], [295, -7]], true);
            keys(P(sub, "Opacity"), [[290, 0], [291, 100]], false, true);
        }
        // v2.6 Fix 5: BUB_B5 now carries a RIGHT-pointing tail and sits right beside
        // Claude girl's S45C sub panel (x 1345..1685) so the tail aims straight at her face /
        // shoulder; its left edge stays clear of DeepSeek girl's face at x = 855.
        var shy = plate(cam, "BUB_B5", "S45_BUB_SHY", 1215, 695, 296, 329, 1.0);
        if (shy) {
            popIn(shy, 296, scaleOf("BUB_B5"), 1.16);
            setVal(shy, "Rotation", -2);
        }
        var rb = plate(cam, "RIBBON", "S45_RIBBON", 315, 122, 266, 329, 0.86);
        if (rb) {
            setVal(rb, "Rotation", -3);
            var sr = scaleOf("RIBBON", 0.86);
            keys(P(rb, "Position"), [[266, [-260, 122]], [271, [315, 122]]], true);
            keys(P(rb, "Scale"), [[266, [sr * 0.86, sr * 0.86]], [271, [sr, sr]]], true);
            keys(P(rb, "Opacity"), [[266, 0], [267, 100]], false, true);
            P(rb, "Rotation").expression = "value + 2.4*Math.sin(time*0.9);";
        }
        log(CUR + " S45 M2 MAGNET: diag magnet 172..254 (bottom in, UP out) + hero 250..329 (bottom in, mouth STATIC CLOSED 250..329) + slice inset + NEW tall shoujo CL_MANGA_SHY sub panel + BUB_B5 right-tail at [1215,695] + cheer 258..288");
    }

    // ---------------------------------------------------------------- stage + master
    function buildStage(cam, tag, f0, f1, silF, silOut) {
        cam.motionBlur = true;
        cam.shutterAngle = 120;
        buildStageBase(cam, f0, f1, silF, silOut, tag);
        buildChorusContinuity(cam, tag);
        if (tag === 'A') {
            buildS22(cam);
            buildS23(cam);
            buildS24(cam);
            buildS25(cam);
            buildS26(cam);
            buildS27(cam);
            buildS28(cam);
            buildS29(cam);
        } else {
            buildS43(cam);
            buildS44(cam);
            buildS45(cam);
        }
        // magazine header rides in the TOP-LEFT safe zone during manga beats ONLY (exits at lf=295 in 3A!)
        var hdEnd = (tag === 'A') ? 295 : f1;
        var hdStart = 4;   // v2.7: keep the exact seam frame header-free
        var hd = plate(cam, "HDR_MANGA", "HDR_MANGA_TOPLEFT", 368, 36, hdStart, hdEnd, 1.0);
        if (hd) {
            keys(P(hd, "Opacity"), [[hdStart, 0], [hdStart + 1, 100]], false, true);
            setVal(hd, "Rotation", 0);
            if (tag === 'A') fadeOut(hd, 294, 2);
        }
        // v2.6 Fix 9: the tucked orange Q. is the VERY LAST layer of 3A - strictly on top of
        // the triangles, every interlude text and the header, for the whole lf476..730.
        if (tag === 'A') buildS28Q(cam);
        // v2.5 Upgrade 2: DECO_STAR, DECO_HEART and FX_SPARK_* removed from BOTH 3A and 3B.
        log(CUR + " STEP3" + tag + "_STAGE_CAM layers=" + cam.numLayers);
    }

    function buildStageWrap(stage, cam) {
        stage.motionBlur = true;
        stage.shutterAngle = 120;
        var sl = stage.layers.add(cam);
        sl.name = "STEP3_STAGE_CONTENT";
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
            al.name = "01_AUDIO_" + (CUR === 'A' ? "75.0s" : "176.5s");
            al.startTime = 0;      // slice A starts at song 75.000s, B at 176.500s -> t0
        } else { log("AUDIO MISSING"); failures++; }
        master.layers.addSolid([1, 1, 1], "BG_WHITE", W, H, 1, DUR);
        var sl = master.layers.add(STAGES[tag]);
        sl.name = "STEP3" + tag + "_STAGE";
        setVal(sl, "Anchor Point", [960, 540]);
        setVal(sl, "Position", [960, 540]);
        sl.motionBlur = true;
        // Seamless mid-MV entry (no BG_BLACK_HEAD flicker from Chorus 1 / Chorus 2!)
        log(CUR + " STEP3" + tag + "_V2_MASTER layers=" + master.numLayers);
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
                "  [" + s.desc.substr(0, 66) + "]");
            if (n === 0) bad.push(s.id);
        }
        if (bad.length) { log(CUR + " SECTION GATE FAIL: no layer in " + bad.join(",")); failures++; }
        else { log(CUR + " SECTION GATE OK: all " + secs.length + " sections have layers"); }
    }

    function auditZOrder(cam, tag) {
        var idx = {}, i, nm, want;
        function mk(pfx) {
            return function (key) {
                if (idx[key] === undefined && nm.indexOf(pfx) === 0) idx[key] = i;
            };
        }
        var picks = tag === 'A'
        ? [["p22", "PNL_S22"], ["b22", "S22_BUB1"], ["p23", "PNL_S23"], ["b23", "S23_BUB2"],
            ["p24", "PNL_S24"], ["b24", "S24_BUB3"], ["p25", "PNL_S25"], ["b25", "S25_BUB4"],
                ["qed", "S25_QED_0"], ["contc", "CONT_CL_FULL"], ["contd", "CONT_DS_FULL"],
            ["silc2", "CONT_CL_SIL"], ["sild2", "CONT_DS_SIL"],
            ["boom", "S26_BOOM_CL_4"], ["afro", "S26_CL_AFRO"], ["smoke", "S27_SMOKE_POP_ORG"],
            ["cams27", "S27_CAM_EULER"], ["dssit", "S27_DS_SIT"], ["clsit", "S27_CL_SIT"],
            ["panic27", "S27_DS_PANIC"], ["sci27", "S27_SCISSORS"],
                ["qdot", "S28_QDOT"], ["rocket", "S28_ROCKET"],
                ["tritl", "S28_TRI_TL"], ["tribr", "S28_TRI_BR"],
            ["dshang", "S28_DS_HANG"], ["clpipe", "S28_CL_PIPE"], ["prove", "S28_PROVE"],
            ["deep", "S28_DEEP"], ["hard", "S28_HARD"], ["box", "S28_BOX"],
            ["panicL", "S28_PANIC_L"], ["ds29", "S29_DS_PANIC"], ["t1a", "S29_TX1A"],
            ["glass29", "S29_CL_GLASS"], ["shock", "S29_SHOCK_ORANGE"], ["t2a", "S29_TX2A"],
            ["hdr", "HDR_MANGA_TOPLEFT"], ["paper", "BASE_PAPER"],
            ["silc", "CONT_CL_SIL"], ["sild", "CONT_DS_SIL"]]
        : [["p43", "PNL_S43"], ["b43", "S43_BUB1"], ["p44", "PNL_S44"], ["b44", "S44_BUB2"],
            ["p45a", "PNL_S45A"], ["b45h", "S45_BUB_HAIR"], ["p45b", "PNL_S45B"],
            ["ka", "S45_KA"], ["p45c", "PNL_S45C"], ["b45s", "S45_BUB_SHY"],
            ["rb", "S45_RIBBON"], ["hdr", "HDR_MANGA_TOPLEFT"],
            ["contc", "CONT_CL_FULL"], ["contd", "CONT_DS_FULL"],
            ["silc2", "CONT_CL_SIL"], ["sild2", "CONT_DS_SIL"],
            ["paper", "BASE_PAPER"], ["silc", "CONT_CL_SIL"], ["sild", "CONT_DS_SIL"]];
        for (i = 1; i <= cam.numLayers; i++) {
            nm = cam.layer(i).name;
            for (var k = 0; k < picks.length; k++) {
                if (idx[picks[k][0]] === undefined && nm.indexOf(picks[k][1]) === 0) idx[picks[k][0]] = i;
            }
        }
        var ok = true;
        function above(a, b, msg) {
            if (idx[a] === undefined || idx[b] === undefined) {
                log(CUR + " ZORDER SKIP " + msg + " (missing layer)"); failures++; ok = false; return;
            }
            if (!(idx[a] < idx[b])) {
                log(CUR + " ZORDER FAIL " + msg + " (" + idx[a] + " vs " + idx[b] + ")"); failures++; ok = false;
            }
        }
        if (tag === 'A') {
            above("b22", "p22", "S22 bubble above its panel");
            above("b23", "p23", "S23 bubble above its panel");
            above("b24", "p24", "S24 bubble above its panel");
            above("b25", "p25", "S25 bubble above the sky panel");
            above("qed", "contc", "S25 QED column above the CL chorus body");
            above("qed", "contd", "S25 QED glyph beam above the DS chorus body");
            // v2.6 Fix 6 - strict interlude z-order stack
            above("qdot", "tritl", "Q. on VERY TOP above top-left blue triangle");
            above("qdot", "t2a", "Q. on VERY TOP above S29 final text");
            above("tritl", "dshang", "Top-left blue triangle ABOVE 20s DeepSeek");
            above("tribr", "clpipe", "Bottom-right blue triangle ABOVE 22s Claude");
            above("prove", "clpipe", "\\PROVE/ ABOVE 22s Claude");
            above("prove", "tribr", "\\PROVE/ ABOVE bottom-right blue triangle");
            above("qdot", "prove", "Q. above \\PROVE/");
            above("qdot", "hdr", "Q. above the magazine header");
            above("silc2", "contc", "CL venetian silhouette above its own full-colour body");
            above("sild2", "contd", "DS venetian silhouette above its own full-colour body");
            above("boom", "afro", "S26 explosion clouds above the in-place afro heads");
            above("smoke", "afro", "S27 coloured smoke pop above the afro heads (covers the lf372 cut)");
            above("dssit", "cams27", "S27 sinking DS_S01_SIT above the bottom mathematician row");
            above("clsit", "dssit", "S27 CL_S01_SIT above the DS_S01_SIT span");
            above("sci27", "clsit", "S27 scissors above the sinking Claude");
            above("panic27", "clsit", "S27 panicking DS above the sinking Claude");
            above("hdr", "p22", "magazine header above the manga panel");
            above("hard", "deep", "S28 orange hard line above the blue deep line");
            above("box", "panicL", "S28 race box above the peeking DS");
            above("t1a", "ds29", "S29 line 1 above the panicking DS");
            above("t2a", "shock", "S29 line 3 above the shock lines");
            above("t2a", "glass29", "S29 line 3 above the glass CL");
        } else {
            above("b43", "p43", "S43 bubble above its panel");
            above("b44", "p44", "S44 bubble above its panel");
            above("b45h", "p45a", "S45 hair bubble above the magnet panel");
            above("p45c", "p45b", "S45 shy sub panel above the hero panel");
            above("hdr", "p45b", "magazine header above the hero panel");
            above("b45s", "p45c", "S45 shy bubble above the sub panel");
        }
        above("silc", "paper", "CL silhouette above the paper plate");
        above("sild", "paper", "DS silhouette above the paper plate");
        above("contc", "paper", "CL chorus body above the paper plate");
        above("contd", "paper", "DS chorus body above the paper plate");
        if (ok) { log(CUR + " ZORDER GATE OK: paper < silhouettes < chorus bodies < panels < bubbles < stickers"); }
    }

    // Every frame of every lip-sync panel must show EXACTLY one mouth layer at 100%
    // and the other four at 0%; this catches linear interpolation ghosting numerically.
    // v2.6 Fix 1: three rig modes are audited -
    //   'cycle'  the v2.5 vowel cycle (sing0..sing1, CLOSED strictly outside)
    //   'track'  an exact single-frame syllable track: CLOSED must be 100 % on every frame
    //            BEFORE the first open key and from the last close key to f1
    //   'static' CLOSED 100 % / A,O,E,U 0 % on EVERY frame (unused open mouths are fine)
    function auditMouths() {
        var g, q, f, bad = 0, frames = 0, total = 0, seq = ["CLOSED", "A", "O", "E", "U"];
        var detail = [];
        for (g = 0; g < MOUTH_GROUPS.length; g++) {
            var gr = MOUTH_GROUPS[g], used = [0, 0, 0, 0, 0], localBad = 0;
            var mode = gr.mode || "cycle";
            if (gr.layers.length !== 5) {
                detail.push(gr.tag + " has " + gr.layers.length + " mouths"); bad++; continue;
            }
            for (q = 0; q < 5; q++) {
                var ly = gr.layers[q];
                var par = null;
                try { par = ly.parent; } catch (epp) { par = null; }
                if (!par || par.name !== gr.port.name) {
                    detail.push(gr.tag + " " + seq[q] + " parent=" + (par ? par.name : "null"));
                    bad++;
                }
                if (!(ly.index < gr.port.index)) {
                    detail.push(gr.tag + " " + seq[q] + " below portrait");
                    bad++;
                }
            }
            for (f = gr.f0; f <= gr.f1; f++) {
                var on = 0, partial = 0, onName = "", t = f / FPS;
                for (q = 0; q < 5; q++) {
                    var v = 999;
                    try { v = gr.layers[q].property("Opacity").valueAtTime(t, false); }
                    catch (ev) { detail.push("READ FAIL " + gr.tag + "/" + seq[q]); bad++; v = 0; }
                    if (v >= 99.99) { on++; onName = seq[q]; used[q]++; }
                    else if (v > 0.01) partial++;
                    if (mode === "static") {
                        // 100 % CLOSED, 0 % every open mouth, on EVERY frame
                        if (q === 0 && v < 99.99) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " STATIC CLOSED=" + Math.round(v) + "% (need 100)");
                        }
                        if (q !== 0 && v > 0.01) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " " + seq[q] + "=" + Math.round(v) + "% moving (need 0)");
                        }
                    } else if (mode === "track") {
                        if (q === 0 && (f < gr.firstOpen || f > gr.lastClose) && v < 99.99) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " CLOSED=" + Math.round(v) + "% outside track " + gr.firstOpen + ".." + gr.lastClose);
                        }
                        if (q !== 0 && (f < gr.firstOpen || f > gr.lastClose) && v > 0.01) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " " + seq[q] + "=" + Math.round(v) + "% visible outside track");
                        }
                    } else {
                        // v2.5 Upgrade 6 strict gate: CLOSED must be 100 % on every frame
                        // strictly BEFORE sing0 and strictly AFTER sing1 (mouth snaps shut
                        // the instant the vocal phrase ends).
                        if (q === 0 && (f < gr.sing0 || f > gr.sing1) && v < 99.99) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " CLOSED=" + Math.round(v) + "% outside sing " + gr.sing0 + ".." + gr.sing1);
                        }
                        if (q !== 0 && (f < gr.sing0 || f > gr.sing1) && v > 0.01) {
                            localBad++;
                            if (localBad <= 3) detail.push(gr.tag + " f" + f + " " + seq[q] + "=" + Math.round(v) + "% visible outside sing");
                        }
                    }
                }
                frames++;
                if (on !== 1 || partial) {
                    localBad++;
                    if (localBad <= 3) {
                        detail.push(gr.tag + " f" + f + " on=" + on + (onName ? "(" + onName + ")" : "") +
                            " partial=" + partial);
                    }
                }
            }
            total += 5;
            var need = [0];
            if (mode === "cycle") need = [0, 1, 2, 3, 4];
            else if (mode === "track") {
                for (q = 0; q < gr.track.length; q++) {
                    var st0 = gr.track[q][1], seen = false;
                    for (var nq = 0; nq < need.length; nq++) if (need[nq] === st0) seen = true;
                    if (!seen) need.push(st0);
                }
            }
            for (q = 0; q < 5; q++) {
                var want0 = false;
                for (var nq2 = 0; nq2 < need.length; nq2++) if (need[nq2] === q) want0 = true;
                if (want0 && !used[q]) {
                    detail.push(gr.tag + " never-on " + seq[q]); bad++;
                }
            }
            if (mode === "static") {
                if (used[0] !== (gr.f1 - gr.f0 + 1)) {
                    detail.push(gr.tag + " STATIC CLOSED not on all " + (gr.f1 - gr.f0 + 1) + " frames");
                    bad++;
                } else {
                    log(CUR + " MOUTH STATIC OK " + gr.tag + " f" + gr.f0 + "..f" + gr.f1
                        + " CLOSED=100% A/O/E/U=0% on every frame");
                }
            }
            if (mode === "track") {
                log(CUR + " MOUTH TRACK OK " + gr.tag + " f" + gr.f0 + "..f" + gr.f1
                    + " keys=" + gr.track.length + " firstOpen=" + gr.firstOpen
                    + " lastClose=" + gr.lastClose + " CLOSED 100% before/after, exclusive inside");
            }
            if (localBad) bad += localBad;
        }
        if (bad || total !== 25) {
            failures++;
            log("ALL MOUTH GATE FAIL: groups=" + MOUTH_GROUPS.length + " mouths=" + total +
                " frames=" + frames + " bad=" + bad + " :: " + detail.slice(0, 8).join(" | "));
        } else {
            log("ALL MOUTH GATE OK: " + MOUTH_GROUPS.length + " portraits x 5 mouths = " + total +
                " layers; exactly one at 100%/four at 0% across " + frames + " panel frames; all parented to portrait");
        }
    }

    // ================================================================ main
    function build() {
        SPEC = readJSON(v2dir + "/step3_v2_spec.json");
        MANI = readJSON(v2dir + "/step3_assets_manifest.json");
        NORM = readJSON(root + "/assets_norm/norm_manifest.json");
        if (!SPEC || !MANI || !NORM) { log("FATAL missing json"); return; }
        FPS = SPEC.meta.fps;
        W = SPEC.meta.width;
        H = SPEC.meta.height;
        BPM = SPEC.meta.bpm;
        BEAT = 60.0 / BPM;
        ST = SPEC.stage;
        HO = SPEC.handoff;

        app.beginSuppressDialogs();
        app.newProject();
        proj = app.project;
        try { proj.bitsPerChannel = 8; } catch (e0) { log("BPC note " + e0.toString()); }

        var cfg = {
            A: { total: SPEC.slices["3a"].total_frames, dur: SPEC.slices["3a"].duration_sec,
                secs: SPEC.slices["3a"].sections, cam: SPEC.slices["3a"].cam_comp,
                stage: SPEC.slices["3a"].stage_comp, master: SPEC.slices["3a"].comp,
                silF: 5, silOut: 372, f0: 0, f1: SPEC.slices["3a"].total_frames - 1,
                punches: [24, 46, 95, 104, 128, 180, 188, 208, 251, 256, 266, 288, 296,
                            313, 326, 337, 366, 372, 395, 423, 477, 496, 528, 540, 556,
                            607, 627, 648, 656, 671, 705, 714],
                  // v2.5 Upgrade 9: NO punch / slam in lf574..606 -> ZERO camera shake + ZERO zoom punch during A S A P !
                  slams: [296, 326, 477, 648, 705] },
            B: { total: SPEC.slices["3b"].total_frames, dur: SPEC.slices["3b"].duration_sec,
                secs: SPEC.slices["3b"].sections, cam: SPEC.slices["3b"].cam_comp,
                stage: SPEC.slices["3b"].stage_comp, master: SPEC.slices["3b"].comp,
                silF: null, silOut: null, f0: 0, f1: SPEC.slices["3b"].total_frames - 1,
                // v2.6 Fix 4: ZERO camera shake + ZERO zoom punches on ALL 330 frames of 3B.
                // buildStageWrap then emits exactly ONE Scale key (100,100) and ONE Position
                // key (960,540) -> the whole 3B stage is rock-steady.
                punches: [],
                slams: [] }
        };
        var tags = ['A', 'B'], t;
        for (t = 0; t < tags.length; t++) {
            var tag = tags[t], c = cfg[tag];
            CUR = tag;
            TOTAL = c.total;
            DUR = c.dur;
            PUNCHES = c.punches;
            SLAMS = c.slams;
            SPANS = [];
            log(CUR + " spec slice frames=" + TOTAL + " dur=" + DUR + " sections=" + c.secs.length);

            CAMS[tag] = proj.items.addComp(c.cam, W, H, 1, DUR, FPS);
            CAMS[tag].bgColor = [1, 1, 1];
            CAMS[tag].motionBlur = true;
            CAMS[tag].shutterAngle = 120;
            STAGES[tag] = proj.items.addComp(c.stage, W, H, 1, DUR, FPS);
            STAGES[tag].bgColor = [1, 1, 1];
            MASTERS[tag] = proj.items.addComp(c.master, W, H, 1, DUR, FPS);
            MASTERS[tag].bgColor = [0, 0, 0];

            buildStage(CAMS[tag], tag, c.f0, c.f1, c.silF, c.silOut);
            buildStageWrap(STAGES[tag], CAMS[tag]);
            buildMaster(MASTERS[tag], tag);
            auditSections(c.secs);
            auditZOrder(CAMS[tag], tag);
        }
        CUR = 'ALL';
        auditMouths();

        MASTERS['A'].openInViewer();
        var outFile = new File(v2dir + "/step3_v2.aep");
        proj.save(outFile);
        log("SAVED " + outFile.fsName + " bytes=" + outFile.length);
        log("BUILD_RESULT layersA=" + (CAMS.A.numLayers + STAGES.A.numLayers + MASTERS.A.numLayers) +
            " layersB=" + (CAMS.B.numLayers + STAGES.B.numLayers + MASTERS.B.numLayers) +
            " failures=" + failures +
            " camA=" + CAMS.A.numLayers + " camB=" + CAMS.B.numLayers);
    }

    log("START " + new Date().toString());
    try { build(); } catch (e) { log("FATAL " + e.toString() + " @line " + e.line); failures++; }
    log("END failures=" + failures);
    try { app.endSuppressDialogs(false); } catch (e4) {}
    app.quit();
})();
