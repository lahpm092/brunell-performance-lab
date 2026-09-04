// Chance quality through the buildup: for every ball-tracked frame, the
// carrier's best-direction value from the kick sphere (mode auto).
import { readFileSync, writeFileSync } from "node:fs";
import { icosphere } from "../web/src/geodesic/icosphere.js";
import { kickField } from "../web/src/geodesic/kickfield.js";
const win = JSON.parse(readFileSync("store/windows/skc-broadcast.json", "utf8"));
const SPH = icosphere(2);   // 162 verts: cheap sweep, ranking is what matters
const RUN = { o: { vmax: 7.5, accel: 4.5, reach: 0.9, up: 2.3 },
              g: { vmax: 6.5, accel: 5.0, reach: 1.4, up: 2.4 } };
const out = [];
for (const fr of win.frames) {
  if (!fr.ball || fr.players.length < 8) continue;
  let carrier = null, dmin = 1e9;
  for (const p of fr.players) {
    const d = Math.hypot(p.p[0] - fr.ball[0], p.p[1] - fr.ball[1]);
    if (d < dmin) { dmin = d; carrier = p; }
  }
  if (!carrier || dmin > 3.0) continue;
  const players = fr.players.filter((p) => p !== carrier).map((p) => {
    const r = p.gk ? RUN.g : RUN.o;
    return { id: p.id, team: p.team, p: p.p, v: p.v || [0, 0], vmax: r.vmax,
             accel: r.accel, reach: r.reach, up: r.up, gk: !!p.gk };
  });
  const f = kickField(SPH, { from: [fr.ball[0], fr.ball[1]], players,
    kickerTeam: carrier.team, speed: 24, goal: win.attack.goal, mode: "auto" });
  const fs = kickField(SPH, { from: [fr.ball[0], fr.ball[1]], players,
    kickerTeam: carrier.team, speed: 24, goal: win.attack.goal, mode: "shot" });
  out.push({ t: fr.t, carrier: carrier.id, team: carrier.team,
             dball: +dmin.toFixed(2),
             best: f.best ? +f.best.value.toFixed(3) : 0,
             bestShot: fs.best ? +fs.best.value.toFixed(3) : 0 });
}
writeFileSync("work/danger.json", JSON.stringify(out, null, 1));
console.log(out.length, "carrier frames");
for (const r of out) if (r.bestShot > 0.3) console.log(r);
