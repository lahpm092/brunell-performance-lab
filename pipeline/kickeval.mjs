// Evaluate each annotated kick with the app's own geodesic instrument.
import { readFileSync, writeFileSync } from "node:fs";
import { icosphere, angleBetween } from "../web/src/geodesic/icosphere.js";
import { kickField } from "../web/src/geodesic/kickfield.js";

const RUNNER = { outfield: { vmax: 7.5, accel: 4.5, reach: 0.9, up: 2.3 },
                 gk: { vmax: 6.5, accel: 5.0, reach: 1.4, up: 2.4 } };
const win = JSON.parse(readFileSync("store/windows/skc-broadcast.json", "utf8"));
const SPH = icosphere(3);
const out = [];
for (const [ki, kick] of win.kicks.entries()) {
  const fr = win.frames[kick.frame];
  if (!fr) continue;
  const kicker = fr.players.find((p) => p.id === kick.kicker);
  if (!kicker) { out.push({ kick: ki, why_null: "kicker not tracked at kick frame" }); continue; }
  const players = fr.players.filter((p) => p !== kicker).map((p) => {
    const r = p.gk ? RUNNER.gk : RUNNER.outfield;
    return { id: p.id, team: p.team, p: p.p, v: p.v || [0, 0],
             vmax: r.vmax, accel: r.accel, reach: r.reach, up: r.up, gk: !!p.gk };
  });
  const from = fr.ball ? [fr.ball[0], fr.ball[1]] : kicker.p;
  const ctx = { from, players, kickerTeam: kicker.team,
                speed: kick.speedEst || 26,
                goal: win.attack.goal,
                mode: kick.kind === "shot" ? "shot" : "pass",
                receiverId: kick.kind === "pass" ? kick.receiverId : undefined };
  const field = kickField(SPH, ctx);
  // chosen direction: toward the recorded outcome
  let chosen = null;
  if (kick.kind === "shot") {
    const dx = win.attack.goal.x - from[0], dy = 37.0 - from[1], dz = 0.9;
    const n = Math.hypot(dx, dy, dz);
    chosen = [dx / n, dy / n, dz / n];
  } else {
    const rec = fr.players.find((p) => p.id === kick.receiverId);
    if (rec) {
      const dx = rec.p[0] - from[0], dy = rec.p[1] - from[1];
      const n = Math.hypot(dx, dy, 0.05);
      chosen = [dx / n, dy / n, 0.05 / n];
    }
  }
  const sep = chosen && field.best ? angleBetween(chosen, field.best.dir) * 180 / Math.PI : null;
  out.push({
    clip: "skc-broadcast", kick_idx: ki, kind: kick.kind, label: kick.label,
    ball_speed_ms: kick.speedEst,
    ideal: field.best ? { dir: field.best.dir.map((v) => +v.toFixed(3)),
                          value: +field.best.value.toFixed(3),
                          outcome: field.best.outcome } : null,
    chosen_dir: chosen ? chosen.map((v) => +v.toFixed(3)) : null,
    chosen_vs_ideal_deg: sep === null ? null : +sep.toFixed(1),
    outcome: kick.outcome,
    n_players_in_field: players.length,
  });
}
writeFileSync("work/kickeval.json", JSON.stringify(out, null, 1));
console.log(JSON.stringify(out, null, 1));
