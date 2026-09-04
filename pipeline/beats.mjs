// The buildup judged at its beats: median sphere values over stable windows.
import { readFileSync, writeFileSync } from "node:fs";
import { icosphere } from "../web/src/geodesic/icosphere.js";
import { kickField } from "../web/src/geodesic/kickfield.js";
const win = JSON.parse(readFileSync("store/windows/skc-broadcast.json", "utf8"));
const SPH = icosphere(3);
const RUN = { o: { vmax: 7.5, accel: 4.5, reach: 0.9, up: 2.3 },
              g: { vmax: 6.5, accel: 5.0, reach: 1.4, up: 2.4 } };
const med = (a) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.floor(s.length / 2)] : null; };
function evalAt(t0, t1, carrierId, mode, receiverId) {
  const vals = [];
  for (const fr of win.frames) {
    if (fr.t < t0 || fr.t > t1) continue;
    const carrier = fr.players.find((p) => p.id === carrierId);
    if (!carrier) continue;
    if (mode === "shot" && !fr.players.some((p) => p.gk)) continue;  // no keeper tracked = no honest shot value
    const players = fr.players.filter((p) => p !== carrier).map((p) => {
      const r = p.gk ? RUN.g : RUN.o;
      return { id: p.id, team: p.team, p: p.p,
               v: [(p.v?.[0] || 0) * 0.5, (p.v?.[1] || 0) * 0.5],
               vmax: r.vmax, accel: r.accel, reach: r.reach, up: r.up, gk: !!p.gk };
    });
    const from = fr.ball && Math.hypot(fr.ball[0]-carrier.p[0], fr.ball[1]-carrier.p[1]) < 3
      ? [fr.ball[0], fr.ball[1]] : carrier.p;
    const f = kickField(SPH, { from, players, kickerTeam: carrier.team, speed: 24,
      goal: win.attack.goal, mode, receiverId });
    vals.push(f.best ? f.best.value : 0);
  }
  return { v: med(vals), n: vals.length };
}
const beats = [
  { t: "0'07\"5", label: "Minoungou receives wide",       shot: evalAt(7.2, 7.9, -33, "shot"),  pass37: evalAt(7.2, 7.9, -33, "pass", 37) },
  { t: "0'08\"8", label: "he drives at the box",          shot: evalAt(8.4, 9.1, -33, "shot"),  pass37: evalAt(8.4, 9.1, -33, "pass", 37) },
  { t: "0'09\"5", label: "at the end line, cutback on",   shot: evalAt(9.3, 9.9, -33, "shot"),  pass37: evalAt(9.3, 9.9, -33, "pass", 37) },
  { t: "0'10\"3", label: "Brunell receives, first touch", shot: evalAt(10.1, 10.6, 37, "shot"), pass37: null },
];
writeFileSync("work/beats.json", JSON.stringify(beats, null, 1));
console.log(JSON.stringify(beats, null, 1));
