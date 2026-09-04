#!/usr/bin/env node
// tests/selftest.mjs — holds the mock store to the contract and the pure
// modules to their word, in node, with no server and no browser.
//
//   node tests/selftest.mjs
//
// Sections: (a) store shapes vs docs/STORE_CONTRACT.md, (b) the router's
// pages exist and are wired, (c) the geodesic port really computes — and the
// float32-argmax bug really is fixed (score buffer is Float64).

import { readFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const P = (...xs) => path.join(ROOT, ...xs);
const J = (p) => JSON.parse(readFileSync(p, "utf8"));

let failures = 0;
let checks = 0;
const ok = (cond, msg) => {
  checks++;
  if (!cond) { failures++; console.error("  FAIL  " + msg); }
};
const section = (name) => console.log("· " + name);

// ---------------------------------------------------------------- (a) store
section("mock store vs contract");

const man = J(P("store/_mock/brunell.json"));
ok(man.player && man.player.name === "Snyder Brunell", "player.name");
ok(man.player.shirt === "37", "player.shirt is the string '37'");
ok(typeof man.player.height_m === "number", "player.height_m number");
ok(man.player.teams && Object.keys(man.player.teams).length >= 2, "player.teams");
ok(Array.isArray(man.clips) && man.clips.length === 2, "two mock clips");
for (const c of man.clips) {
  ok(typeof c.id === "string" && c.id, `clip id (${c.id})`);
  ok(typeof c.video === "string" && c.video.startsWith("media/"), `clip ${c.id} video path`);
  ok(typeof c.window === "string" && c.window.startsWith("windows/"), `clip ${c.id} window path`);
  ok(typeof c.fps === "number" && typeof c.dur_s === "number", `clip ${c.id} fps/dur`);
  ok(Array.isArray(c.skel3d), `clip ${c.id} skel3d list`);
}
ok(man.clips.some((c) => c.highlight === true), "one clip flagged highlight");
ok(man.metrics && man.metrics.brunell, "metrics inlined in the manifest");

const win = J(P("store/_mock/windows/skc-broadcast.json"));
ok(win.pitch && win.pitch.length === 105 && win.pitch.width === 68, "pitch 105x68");
ok(win.attack && win.attack.team && win.attack.goal, "attack block");
const g = win.attack.goal;
ok([g.x, g.y, g.halfWidth, g.height].every((v) => typeof v === "number"), "goal numbers");
ok(win.teams && win.teams.A && win.teams.B && win.teams.A.kit, "teams A/B with kits");
ok(win.brunell && win.brunell.id === 37 && (win.brunell.team === "A" || win.brunell.team === "B"),
  "brunell {team, id:37}");
ok(typeof win.fps === "number", "window fps");
ok(Array.isArray(win.frames) && win.frames.length >= 40, "~40+ frames");
{
  let mono = true, nullBalls = 0, no37 = 0, players22 = 0;
  for (let i = 0; i < win.frames.length; i++) {
    const f = win.frames[i];
    if (i > 0 && !(f.t > win.frames[i - 1].t)) mono = false;
    if (f.ball === null) nullBalls++;
    else ok(Array.isArray(f.ball) && f.ball.length === 3, `frame ${i} ball is [x,y,z]`);
    ok(Array.isArray(f.players) && f.players.length > 0, `frame ${i} players`);
    if (f.players.length === 22) players22++;
    let has37 = false;
    for (const q of f.players) {
      const good = typeof q.id === "number" && (q.team === "A" || q.team === "B")
        && typeof q.gk === "boolean"
        && Array.isArray(q.p) && q.p.length === 2
        && Array.isArray(q.v) && q.v.length === 2
        && q.p[0] >= 0 && q.p[0] <= 105 && q.p[1] >= 0 && q.p[1] <= 68;
      if (!good) ok(false, `frame ${i} player ${q.team}:${q.id} shape`);
      if (q.id === 37 && q.team === win.brunell.team) has37 = true;
    }
    if (!has37) no37++;
  }
  ok(mono, "frame t strictly increasing");
  ok(nullBalls > 0, "at least one honest null ball");
  ok(no37 > 0, "at least one frame without brunell (gap kept)");
  ok(players22 > 0, "some frames carry all 22 players");
}
ok(Array.isArray(win.kicks) && win.kicks.length === 2, "two kicks");
ok(win.kicks.some((k) => k.kind === "pass") && win.kicks.some((k) => k.kind === "shot"),
  "one pass, one shot");
for (const k of win.kicks) {
  ok(Number.isInteger(k.frame) && k.frame >= 0 && k.frame < win.frames.length,
    `kick frame ${k.frame} indexes frames[]`);
  ok(k.kind === "pass" || k.kind === "shot", "kick kind");
  ok(k.kind !== "pass" || k.receiverId != null, "pass carries receiverId");
}
ok(win.provenance && win.provenance.positions && win.provenance.ball, "provenance block");
ok((win.provenance.notes || []).some((n) => /mock/i.test(n)),
  "mock window admits it is a mock in provenance.notes");

const met = J(P("store/_mock/metrics.json"));
ok(met.brunell && Array.isArray(met.brunell.per_clip) && met.brunell.per_clip.length === 2,
  "metrics per_clip x2");
ok(met.brunell.aggregate && typeof met.brunell.aggregate.v_max_ms === "number", "aggregate");
{
  const tac = met.brunell.per_clip.find((r) => r.clip === "tac-por");
  ok(tac && tac.v_max_ms === null, "unbuilt clip metrics are null, not zero");
  ok(tac && tac.why_null && typeof tac.why_null.v_max_ms === "string",
    "null metric carries its why");
}
ok(Array.isArray(met.teammates) && met.teammates.length >= 5, "teammates cohort");
ok(Array.isArray(met.opponents) && met.opponents.length >= 5, "opponents cohort");
ok(met.percentiles && Object.values(met.percentiles).every((v) => v >= 0 && v <= 1),
  "percentiles in 0..1");
ok(Array.isArray(met.kicks) && met.kicks.length === 2, "metrics.kicks x2");

const skIndex = J(P("store/_mock/skel3d/index.json"));
ok(Array.isArray(skIndex) && skIndex.length >= 1 && skIndex[0].file, "skel3d index");
const sk = J(P("store/_mock/skel3d/" + path.basename(skIndex[0].file)));
ok(Array.isArray(sk.names) && sk.names.length === 24, "24 joint names");
ok(Array.isArray(sk.bones) && sk.bones.every(([a, b]) => a >= 0 && a < 24 && b >= 0 && b < 24),
  "bones index the 24 joints");
ok(sk.n === sk.frames.length && sk.n >= 28, "~30 frames, n consistent");
{
  let nullFrames = 0, nullJoints = 0, ints = true;
  for (const F of sk.frames) {
    if (F === null) { nullFrames++; continue; }
    ok(F.length === 24, "frame has 24 joint slots");
    for (const j of F) {
      if (j === null) { nullJoints++; continue; }
      if (!(j.length === 3 && j.every(Number.isInteger))) ints = false;
    }
  }
  ok(ints, "joints are mm int triples");
  ok(nullFrames >= 2, "withheld frames preserved as null");
  ok(nullJoints >= 2, "withheld joints preserved as null");
}
ok(sk.ground && Array.isArray(sk.ground.n) && Array.isArray(sk.ground.p0)
  && typeof sk.ground.inlier_frac === "number", "ground {n, p0, inlier_frac}");
ok(sk.clean && typeof sk.clean.pct_joints_dropped === "number", "clean stats");
ok(typeof sk.fps === "number", "skel3d fps");

ok(existsSync(P("store/_mock/media/skc-broadcast_seg.mp4")), "mock media present");

// ---------------------------------------------------------------- (b) app
section("router pages and shell");

const app = readFileSync(P("web/src/app.js"), "utf8");
for (const r of ["overview", "highlights", "skel3d", "method"]) {
  ok(app.includes(`views/${r}.js`), `app wires views/${r}.js`);
  ok(existsSync(P(`web/src/views/${r}.js`)), `views/${r}.js exists`);
}
const html = readFileSync(P("web/index.html"), "utf8");
ok(html.includes("importmap") && html.includes("/vendor/three.module.js"),
  "importmap maps bare 'three'");
ok(html.includes("styles/main.css") && html.includes("src/app.js"), "shell wiring");
for (const v of ["three.module.js", "three.core.js", "OrbitControls.js", "BufferGeometryUtils.js"]) {
  ok(existsSync(P("web/vendor/" + v)), "vendor/" + v);
}
ok(!readFileSync(P("web/src/kernel/pitch.js"), "utf8").includes("three/examples"),
  "pitch.js import vendored");
ok(!readFileSync(P("web/src/kernel/pieces.js"), "utf8").match(/^import.*three\/examples/m),
  "pieces.js static import vendored");
ok(existsSync(P("lab/server.py")) && readFileSync(P("lab/server.py"), "utf8").includes("Content-Range"),
  "server has Range support");

// ---------------------------------------------------------------- (c) pure modules
section("geodesic port computes (and in float64)");

const { icosphere } = await import(P("web/src/geodesic/icosphere.js"));
const { kickField } = await import(P("web/src/geodesic/kickfield.js"));
const fieldctx = await import(P("web/src/fieldctx.js"));

ok(fieldctx.RUNNER.outfield.vmax === 7.5 && fieldctx.RUNNER.outfield.accel === 4.5
  && fieldctx.RUNNER.outfield.reach === 0.9, "RUNNER outfield 7.5/4.5/0.9");
ok(fieldctx.RUNNER.gk.vmax === 6.5 && fieldctx.RUNNER.gk.accel === 5.0
  && fieldctx.RUNNER.gk.reach === 1.4, "RUNNER gk 6.5/5.0/1.4");
ok(fieldctx.DEFAULT_KICK_SPEED === 26, "DEFAULT_KICK_SPEED 26");

const SPH = icosphere(3);
ok(SPH.nV === 642 && SPH.nF === 1280, "icosphere subdiv 3 = 642/1280");

const shot = win.kicks.find((k) => k.kind === "shot");
const ctx = fieldctx.fieldCtxFor(win, shot.frame, shot);
ok(ctx && ctx.mode === "shot" && ctx.speed === shot.speedEst, "shot ctx from mock frame");
ok(ctx.players.length === win.frames[shot.frame].players.length - 1,
  "ctx excludes the kicker");
const field = kickField(SPH, ctx);
ok(field.score instanceof Float64Array, "score buffer is Float64Array (bug fix)");
ok(field.best && field.best.value > 0 && field.best.value <= 1, "shot field has a best");
ok(field.best.outcome === 2, "best outcome of a shot-mode field is a shot");
{
  const d = field.best.dir;
  ok(Math.abs(Math.hypot(d[0], d[1], d[2]) - 1) < 1e-6, "best.dir is unit");
  ok(d[0] > 0.5, "best shot direction points at the goal (+x)");
}

const pass = win.kicks.find((k) => k.kind === "pass");
const pctx = fieldctx.fieldCtxFor(win, pass.frame, pass);
ok(pctx && pctx.receiverId === 37, "pass ctx restricted to receiver 37");
const pfield = kickField(SPH, pctx);
ok(pfield.best && pfield.best.outcome === 1, "pass field's best is a pass");
ok(pfield.best.receiver && pfield.best.receiver.id === 37, "best receiver is 37");

const dir = fieldctx.actualKickDir(win, shot);
ok(dir && Math.abs(Math.hypot(...dir) - 1) < 1e-6, "actual shot direction readable");
ok(fieldctx.arcDeg(dir, field.best.dir) < 45, "taken vs ideal within a sane arc");

const st = fieldctx.stateAtTime(win, win.frames[3].t + 0.05);
ok(st && st.ball === null, "interp over a null-ball frame stays null");
const st0 = fieldctx.stateAtTime(win, 0.1);
ok(st0 && !st0.players.some((q) => q.id === 37 && q.team === win.brunell.team),
  "brunell absent early frames stays absent");

// ---------------------------------------------------------------- verdict
console.log(checks + " checks, " + failures + " failures");
process.exit(failures ? 1 : 0);
