// The frozen-state logic of the highlights viewer, kept pure — no DOM, no
// three.js — so tests/selftest.mjs can hold it to account in node against the
// same store files the browser loads. Ported from the Decision Lab's
// match/replay.js and adapted to the windows/<clipid>.json contract.
//
// Units and frame follow the kernel: metres, seconds; pitch x 0..L, y 0..W,
// z up. Directions are unit vectors in that frame.

// Runner ceilings for real-match players. The broadcast gives positions and
// velocities but not athletic attributes, so the race runs on one honest
// population prior rather than an invented per-player rating.
export const RUNNER = {
  outfield: { vmax: 7.5, accel: 4.5, reach: 0.9, up: 2.3 },
  gk: { vmax: 6.5, accel: 5.0, reach: 1.4, up: 2.4 },
};

/** Fallback strike speed when the pipeline could not estimate one. */
export const DEFAULT_KICK_SPEED = 26;

const norm3 = (v) => {
  const l = Math.hypot(v[0], v[1], v[2]);
  return l > 1e-9 ? [v[0] / l, v[1] / l, v[2] / l] : null;
};

/** Resolve a kicker id to an index in frame.players; the kicker's own team
 *  wins an id tie (shirt numbers repeat across teams). */
export function resolveKicker(frame, kickerId, team) {
  let byId = -1;
  for (let i = 0; i < frame.players.length; i++) {
    const q = frame.players[i];
    if (q.id !== kickerId) continue;
    if (team == null || q.team === team) return i;
    if (byId < 0) byId = i;
  }
  return byId;
}

/**
 * The frozen state handed to geodesic/kickField for one kick: every OTHER
 * player from the frame with their measured v and the population runner
 * ceilings, launch point at the ball (kicker's feet when the ball is
 * withheld), speed from kick.speedEst or the default, mode from kick.kind,
 * receiverId for passes, and the goal the kicker's team attacks —
 * win.attack's goal, mirrored when the kicker turns out to be defending it.
 * @param {object} win   windows/<clipid>.json
 * @param {number} fi    frame index
 * @param {object} kick  entry of win.kicks
 * @returns {object|null} ctx for kickField (plus fromZ, kickerIdx), or null
 *   when the kicker is not identified in the frame — no kicker, no sphere.
 */
export function fieldCtxFor(win, fi, kick) {
  const frame = win.frames[fi];
  if (!frame || !Array.isArray(frame.players)) return null;
  const brunellTeam = win.brunell ? win.brunell.team : win.attack.team;
  const kickerTeamGuess = kick.kicker === (win.brunell && win.brunell.id)
    ? brunellTeam : null;
  const ki = resolveKicker(frame, kick.kicker, kickerTeamGuess);
  if (ki < 0) return null;
  const kicker = frame.players[ki];

  const players = [];
  for (let i = 0; i < frame.players.length; i++) {
    if (i === ki) continue;
    const q = frame.players[i];
    const r = q.gk ? RUNNER.gk : RUNNER.outfield;
    players.push({
      id: q.id, team: q.team, p: [q.p[0], q.p[1]], v: [q.v[0], q.v[1]],
      vmax: r.vmax, accel: r.accel, reach: r.reach, up: r.up, gk: !!q.gk,
    });
  }
  const g = win.attack.goal;
  const mirrored = kicker.team !== win.attack.team;
  const goal = mirrored
    ? { x: win.pitch.length - g.x, y: g.y, halfWidth: g.halfWidth, height: g.height }
    : { x: g.x, y: g.y, halfWidth: g.halfWidth, height: g.height };
  return {
    from: frame.ball ? [frame.ball[0], frame.ball[1]]
                     : [kicker.p[0], kicker.p[1]],
    fromZ: frame.ball ? frame.ball[2] : 0.11,
    players,
    kicker,
    kickerIdx: ki,
    kickerTeam: kicker.team,
    speed: kick.speedEst != null ? kick.speedEst : DEFAULT_KICK_SPEED,
    goal,
    mode: kick.kind === "shot" ? "shot" : kick.kind === "pass" ? "pass" : "auto",
    receiverId: kick.kind === "pass" && kick.receiverId != null ? kick.receiverId : null,
  };
}

/** The kicker's facing: their velocity, or square at the goal if planted. */
export function facingOf(ctx) {
  const v = ctx.kicker.v;
  const s = Math.hypot(v[0], v[1]);
  if (s > 0.3) return [v[0] / s, v[1] / s, 0];
  return norm3([ctx.goal.x - ctx.from[0], ctx.goal.y - ctx.from[1], 0]) || [1, 0, 0];
}

/**
 * Interpolated scene state at time `t` (seconds — video.currentTime IS t).
 * Players lerp p and v between the bracketing frames (matched by team + id);
 * a player present only in the earlier frame holds their measured position; a
 * player absent from it is absent — never invented. The ball lerps only when
 * BOTH sides have one, and nothing at all is drawn across a hole in the frame
 * clock wider than `maxGap` — the gap stays a gap.
 * @returns {{t, ball, players, frame: number}|null}
 */
export function stateAtTime(win, t, maxGap = null) {
  const frames = win.frames;
  const n = frames.length;
  if (!n) return null;
  const fps = win.fps || 15;
  const gap = maxGap != null ? maxGap : 1.6 / fps;

  // binary search: last i with frames[i].t <= t
  let lo = 0, hi = n - 1;
  if (t <= frames[0].t) {
    return frames[0].t - t <= gap ? snapshot(frames[0], 0) : null;
  }
  if (t >= frames[n - 1].t) {
    return t - frames[n - 1].t <= gap ? snapshot(frames[n - 1], n - 1) : null;
  }
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (frames[mid].t <= t) lo = mid; else hi = mid;
  }
  const a = frames[lo], b = frames[hi];
  if (b.t - a.t > gap) {
    // a hole in the record: snap to the nearer honest frame if close enough
    if (t - a.t <= gap * 0.5) return snapshot(a, lo);
    if (b.t - t <= gap * 0.5) return snapshot(b, hi);
    return null;
  }
  const u = (t - a.t) / (b.t - a.t);
  const bByKey = new Map();
  for (const q of b.players) bByKey.set(q.team + ":" + q.id, q);
  const players = a.players.map((q) => {
    const q2 = bByKey.get(q.team + ":" + q.id);
    if (!q2) return { ...q, p: q.p.slice(), v: q.v.slice() };
    return {
      ...q,
      p: [q.p[0] + (q2.p[0] - q.p[0]) * u, q.p[1] + (q2.p[1] - q.p[1]) * u],
      v: [q.v[0] + (q2.v[0] - q.v[0]) * u, q.v[1] + (q2.v[1] - q.v[1]) * u],
    };
  });
  const ball = a.ball && b.ball
    ? [0, 1, 2].map((k) => a.ball[k] + (b.ball[k] - a.ball[k]) * u)
    : null;
  return { t, ball, players, frame: u < 0.5 ? lo : hi };
}

function snapshot(f, i) {
  return {
    t: f.t,
    ball: f.ball ? f.ball.slice() : null,
    players: f.players.map((q) => ({ ...q, p: q.p.slice(), v: q.v.slice() })),
    frame: i,
  };
}

/**
 * The kick that was taken: the ball's actual launch direction, read from the
 * first following frame where the ball has moved at least `minStep` metres.
 * Null when the ball is withheld around the kick — the comparison line then
 * shows an em dash, not a guess.
 */
export function actualKickDir(win, kick, minStep = 0.5) {
  const k = kick.frame;
  if (k == null || !win.frames[k]) return null;
  const b0 = win.frames[k].ball;
  if (!b0) return null;
  for (let j = k + 1; j < Math.min(win.frames.length, k + 9); j++) {
    const b = win.frames[j] && win.frames[j].ball;
    if (!b) continue;
    const d = [b[0] - b0[0], b[1] - b0[1], b[2] - b0[2]];
    if (Math.hypot(d[0], d[1], d[2]) >= minStep) return norm3(d);
  }
  return null;
}

/** Direction → azimuth/elevation in degrees, pitch frame (az 0 = +x). */
export function azElDeg(dir) {
  return {
    az: (Math.atan2(dir[1], dir[0]) * 180) / Math.PI,
    el: (Math.asin(Math.max(-1, Math.min(1, dir[2]))) * 180) / Math.PI,
  };
}

/** Great-arc angle between two unit vectors, degrees. */
export function arcDeg(a, b) {
  const d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  return (Math.acos(Math.max(-1, Math.min(1, d))) * 180) / Math.PI;
}

/**
 * Frames the record is honest about not having: a null ball, no players, no
 * identified Brunell. The rail draws these as withheld ticks.
 * @returns {{noBall: number[], noBrunell: number[]}} frame indices
 */
export function gapFrames(win) {
  const noBall = [], noBrunell = [];
  const bid = win.brunell ? win.brunell.id : 37;
  const bteam = win.brunell ? win.brunell.team : null;
  for (let i = 0; i < win.frames.length; i++) {
    const f = win.frames[i];
    if (!f.ball) noBall.push(i);
    const has = f.players.some((q) => q.id === bid && (bteam == null || q.team === bteam));
    if (!has) noBrunell.push(i);
  }
  return { noBall, noBrunell };
}
