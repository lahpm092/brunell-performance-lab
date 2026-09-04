/* The film — the centrepiece. Two synchronized reads of the same seconds:
   the SAM 3 segmentation render on the left, and on the right the same window
   replayed on the family's darkroom pitch — chess pieces on the tracked
   positions, Brunell amber and labelled 37, the amber ball, and around every
   kick THE SPHERE: the kick field of the frozen frame, its sweet-spot rings,
   the amber needle at the ideal, the sienna ghost of the ideal flight beside
   the amber track of what the record says actually happened.

   One transport owns time; the video and the 3D scene are both slaves.
   video.currentTime IS the window's t. A player the tracker lost disappears;
   a null ball leaves the pitch dark — the gap stays a gap. */
import * as THREE from "three";
import { OrbitControls } from "../../vendor/OrbitControls.js";
import { el, put, frag, chip, panel, fmt, tc, scrim, REDUCED } from "../bits.js";
import { data, media } from "../store.js";
import { Transport } from "../transport.js";
import { T } from "../core/theme.js";
import { createPitch, toWorld } from "../kernel/pitch.js";
import { makePiece } from "../kernel/pieces.js";
import { traceFlight, BALL, aimSigma } from "../kernel/aiming.js";
import { icosphere } from "../geodesic/icosphere.js";
import { kickField } from "../geodesic/kickfield.js";
import { createKickSphere } from "../spherevis/spherevis.js";
import {
  fieldCtxFor, facingOf, stateAtTime, actualKickDir, azElDeg, arcDeg,
  gapFrames, DEFAULT_KICK_SPEED,
} from "../fieldctx.js";

const TEAM_TINT = { mates: "#EFE6D2", opps: "#7C8B96", brunell: "#FFB454" };
const OUTCOME = ["nothing", "pass", "shot"];
const FIELD_HZ = 5;              // sphere recompute ceiling while scrubbing
const KICK_WINDOW_S = 0.4;       // ±s of a kick where the sphere takes over

const fmtDeg = (x) => (x == null || !Number.isFinite(x) ? "—"
  : `${x < 0 ? "−" : "+"}${Math.abs(x).toFixed(1)}°`);

export async function render(mount, ctx) {
  const man = await data("brunell.json");
  const clip = man.clips.find((c) => c.id === ctx.arg)
    || man.clips.find((c) => c.highlight) || man.clips[0];
  if (!clip) { put(mount, scrim("no clips in the manifest yet")); return; }

  let win = null, winWhy = null;
  try { win = await data(clip.window); } catch (e) { winWhy = e.message; }

  // ---------- header + clip switcher
  put(mount,
    el("div", "kicker", "the film · one clock, two reads",
      " ", chip(clip.team || "—", "dim"),
      win && win.provenance ? frag(
        " ", chip(`positions ${win.provenance.positions}`, "dim"),
        " ", chip(`ball ${win.provenance.ball}`, win.provenance.ball === "none" ? "fail" : "dim"))
        : null),
    el("div", "h-title", clip.label || clip.id),
    el("div", "h-sub", clip.match || "", " — ",
      "left, the segmentation render the pipeline burned from the broadcast; right, the same seconds ",
      "replayed from the tracked window on the darkroom pitch. ",
      el("em", "", "Pause on a kick and the sphere scores every direction he could have hit.")));

  const switcher = el("div", "filters");
  for (const c of man.clips) {
    const b = el("button", "fbtn" + (c.id === clip.id ? " is-on" : ""), c.id);
    b.addEventListener("click", () => { location.hash = "#/highlights/" + c.id; });
    switcher.append(b);
  }
  put(mount, el("div", "section-head",
    el("span", "t", "The window"),
    el("span", "m", `${clip.dur_s != null ? fmt(clip.dur_s, 1) + " s · " : ""}`
      + (win ? `${win.frames.length} frames at ${fmt(win.fps, 1)} fps` : "window pending"))),
    switcher);

  // ---------- the two panes
  const video = el("video");
  video.muted = true; video.playsInline = true; video.preload = "auto";
  video.src = media(clip.video);
  const videoPane = el("div", "viewpane", video,
    el("div", "cap", el("span", "", "i · segmentation"),
      el("span", "", "sam 3 masks · brunell amber · burned in")));
  video.addEventListener("error", () => {
    videoPane.prepend(el("div", "medialoss",
      "segmentation render not in the store yet — the pipeline writes media/"
      + clip.id + "_seg.mp4 · the 3d read still plays"));
  });

  const pane3d = el("div", "pane3d");
  const scenePane = el("div", "viewpane", pane3d,
    el("div", "cap", el("span", "", "ii · the pitch, reconstructed"),
      el("span", "", "tracked window · gaps stay gaps")));
  put(mount, el("div", "twoviews", videoPane, scenePane));

  // ---------- transport (one authoritative clock)
  const dur = clip.dur_s != null ? clip.dur_s
    : win && win.frames.length ? win.frames[win.frames.length - 1].t : 10;
  const tr = new Transport(dur);

  const kicks = win ? (win.kicks || []) : [];
  const kickT = kicks.map((k) =>
    win.frames[k.frame] ? win.frames[k.frame].t : k.frame / (win.fps || 15));
  const ticks = kicks.map((k, i) => ({
    t: kickT[i],
    title: `${tc(kickT[i])} · ${k.kind}${k.kicker != null ? " · " + k.kicker : ""}`
      + (k.outcome ? " · " + k.outcome : ""),
  }));
  if (win) {
    const gaps = gapFrames(win);
    for (const i of gaps.noBrunell) {
      ticks.push({ t: win.frames[i].t, kind: "fail", title: "brunell not identified this frame" });
    }
    for (const i of gaps.noBall) {
      ticks.push({ t: win.frames[i].t, kind: "dim", title: "ball withheld this frame" });
    }
  }
  const uiRow = tr.ui(ticks);
  put(mount, uiRow);
  const gapNote = el("span", "flabel", "");
  gapNote.style.color = "var(--fail)";
  uiRow.append(gapNote);

  // ---------- three.js scene (only when the window exists)
  let disposeScene = () => {};
  let applyState = () => {};
  let sphereApi = null;   // {showKick, scheduleKick, hide}
  const verdict = buildVerdict();

  if (win) {
    const three = buildScene(pane3d, win, verdict, gapNote);
    disposeScene = three.dispose;
    applyState = three.applyState;
    sphereApi = three.sphereApi;
    // a kick tick on the rail is an explicit ask: freeze there, sphere up —
    // even mid-playback (Transport's own tick handler only seeks). The first
    // kicks.length ticks are the kick ticks, in order.
    [...uiRow.querySelectorAll(".scenerail .tick")].slice(0, kicks.length)
      .forEach((tickEl, i) => tickEl.addEventListener("click", () => {
        tr.playing = false;
        tr.seek(kickT[i]);
        sphereApi.showKick(i);
      }));
  } else {
    pane3d.append(scrim("window not yet built — " + winWhy));
  }

  // ---------- kick ledger + verdict
  const grid = el("div", "kickgrid");
  const ledger = el("div", "");
  if (kicks.length) {
    const cols = "70px 70px 70px 90px 110px minmax(0, 1.4fr)";
    const head = el("div", "tr tr--h", el("span", "", "clock"), el("span", "", "kind"),
      el("span", "", "kicker"), el("span", "", "speed"), el("span", "", "outcome"),
      el("span", "", "the record says"));
    head.style.gridTemplateColumns = cols;
    ledger.append(head);
    kicks.forEach((k, i) => {
      const row = el("div", "tr is-link",
        el("b", "", tc(kickT[i])),
        el("span", "", chip(k.kind, k.kind === "shot" ? "accent" : "dim")),
        el("b", "", k.kicker != null ? String(k.kicker) : "—"),
        el("b", "", k.speedEst != null ? fmt(k.speedEst, 1) : "—",
          k.speedEst != null ? el("span", "u", "m/s") : null),
        el("span", "", k.outcome || "—"),
        el("span", "name", k.label || "—"));
      row.style.gridTemplateColumns = cols;
      row.addEventListener("click", () => {
        tr.playing = false;
        tr.seek(kickT[i]);
        if (sphereApi) sphereApi.showKick(i);
      });
      ledger.append(row);
    });
  } else {
    ledger.append(el("div", "kv", el("span", "", "kicks"),
      el("span", "why", win ? "no kicks recorded in this window" : "window pending")));
  }
  put(mount, el("div", "section-head",
    el("span", "t", "The kicks"),
    el("span", "m", "click a row — the transport freezes on the frame and the sphere speaks")),
    put(grid, panel("recorded kicks", chip(String(kicks.length), "dim"), ledger), verdict.panelEl));

  // ---------- sync: transport authoritative, video slaved, scene follows
  const syncVideo = () => {
    if (!video.duration) return;
    const target = Math.min(tr.t, video.duration - 0.05);
    if (tr.playing) {
      if (video.paused) video.play().catch(() => {});
      video.playbackRate = tr.speed;
      if (Math.abs(video.currentTime - target) > 0.15) video.currentTime = target;
    } else {
      if (!video.paused) video.pause();
      if (Math.abs(video.currentTime - target) > 0.05) video.currentTime = target;
    }
  };

  // kick auto-pause latch: entering ±KICK_WINDOW_S of a kick pauses once;
  // pressing play inside the window disarms it until the clock leaves.
  const disarmed = new Set();
  const nearKick = (t) => {
    let best = -1, bestD = Infinity;
    for (let i = 0; i < kickT.length; i++) {
      const d = Math.abs(t - kickT[i]);
      if (d < bestD) { bestD = d; best = i; }
    }
    return best >= 0 && bestD <= KICK_WINDOW_S ? best : -1;
  };

  // pressing play while frozen on a kick is the user's choice to play through
  // it — that kick stays disarmed until the clock leaves its window. The
  // transport's play button dispatches through tr.toggle, so the patch holds.
  const origToggle = tr.toggle.bind(tr);
  tr.toggle = () => {
    if (!tr.playing) {
      const ki = nearKick(tr.t);
      if (ki >= 0) disarmed.add(ki);
    }
    origToggle();
  };

  const onTransport = () => {
    syncVideo();
    applyState(tr.t);
    const ki = nearKick(tr.t);
    for (const i of [...disarmed]) {
      if (Math.abs(tr.t - kickT[i]) > KICK_WINDOW_S * 1.5) disarmed.delete(i);
    }
    if (!sphereApi) return;
    if (tr.playing) {
      sphereApi.hide();
    } else if (ki >= 0) {
      sphereApi.scheduleKick(ki);         // paused or scrubbing near a kick
    } else {
      sphereApi.hide();
    }
  };
  tr.on(onTransport);

  let raf = 0, last = performance.now(), disposed = false;
  const loop = (now) => {
    if (disposed) return;
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    const prevT = tr.t;
    tr.tick(dt);
    if (!tr.playing) syncVideo();
    if (tr.playing && sphereApi) {
      // freeze exactly on a kick the clock just crossed — video frame and
      // sphere then describe the same instant
      for (let i = 0; i < kickT.length; i++) {
        if (disarmed.has(i)) continue;
        if (prevT < kickT[i] && tr.t >= kickT[i]) {
          tr.playing = false;
          disarmed.add(i);
          tr.seek(kickT[i]);
          sphereApi.showKick(i);
          break;
        }
      }
    }
    raf = requestAnimationFrame(loop);
  };
  raf = requestAnimationFrame(loop);

  // land on the first kick, sphere up — the page opens on its thesis
  if (kicks.length && sphereApi) {
    tr.seek(kickT[0]);
    disarmed.add(0);
    sphereApi.showKick(0);
  } else {
    tr.emit();
  }

  return () => {
    disposed = true;
    cancelAnimationFrame(raf);
    video.pause(); video.removeAttribute("src"); video.load();
    disposeScene();
  };

  // ======================================================== verdict panel
  function buildVerdict() {
    const row = (label, why) => {
      const b = el("b", "", "—");
      const r = el("div", "kv", el("span", "", label), el("span", "", b));
      if (why) r.append(el("span", "why", why));
      return { r, b };
    };
    const state = el("div", "kicker", "no kick frozen");
    const took = row("the kick that was taken");
    const want = row("the kick the sphere wanted");
    const sep = row("separation", "great arc, taken vs wanted");
    const spd = row("strike speed");
    const out = row("outcome · record");
    const rx = row("receiver");
    const note = el("div", "kv", el("span", "", "how"),
      el("span", "why", "field recomputed only on pause and scrub, ≤ 5 hz; sienna dashed = ideal flight, amber = recorded ball"));
    const panelEl = panel("the verdict", chip("kick sphere", "accent"),
      state, took.r, want.r, sep.r, spd.r, out.r, rx.r, el("div", "rule"), note);
    const clear = () => {
      state.textContent = "no kick frozen — pause on a tick";
      for (const x of [took, want, sep, spd, out, rx]) x.b.textContent = "—";
    };
    clear();
    return { panelEl, state, took, want, sep, spd, out, rx, clear };
  }

  // ======================================================== the 3D read
  function buildScene(wrap, win, verdict, gapNote) {
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
    wrap.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.1, 700);

    const L = win.pitch.length, W = win.pitch.width;
    const dirX = win.attack.goal.x > L / 2 ? 1 : -1;
    const tx = L / 2 + dirX * L * 0.30;
    camera.position.set(tx - dirX * 30, 26, W / 2 + 46);

    const pitchH = createPitch(scene, { atmosphere: true, lights: true, goals: true });
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(tx, 1.0, W / 2);
    controls.enableDamping = !REDUCED;
    controls.maxPolarAngle = Math.PI * 0.49;
    controls.minDistance = 8;
    controls.maxDistance = 220;
    controls.update();

    // pieces — one per body the record ever saw. Brunell is the amber knight
    // labelled 37; the GK is the king; every other track an honest pawn.
    const bid = win.brunell ? win.brunell.id : 37;
    const bteam = win.brunell ? win.brunell.team : win.attack.team;
    const mateTeam = bteam;
    const reg = new Map();
    for (const f of win.frames) {
      for (const q of f.players) {
        const key = q.team + ":" + q.id;
        if (!reg.has(key)) reg.set(key, { team: q.team, id: q.id, gk: q.gk });
      }
    }
    for (const r of reg.values()) {
      const isB = r.id === bid && r.team === bteam;
      r.piece = makePiece(isB ? "knight" : r.gk ? "king" : "pawn", {
        color: isB ? TEAM_TINT.brunell
          : r.team === mateTeam ? TEAM_TINT.mates : TEAM_TINT.opps,
        side: r.team === mateTeam ? "a" : "b",
        label: isB ? String(bid) : "",
      });
      if (isB) r.piece.setHighlight(true);
      r.piece.visible = false;
      scene.add(r.piece);
    }

    // the ball — small amber sphere with a soft additive glow
    const ballGeo = new THREE.SphereGeometry(0.11, 20, 14);
    const ballMat = new THREE.MeshStandardMaterial({
      color: T.amber, emissive: T.amber2, emissiveIntensity: 0.55,
      roughness: 0.4, metalness: 0.0,
    });
    const ballMesh = new THREE.Mesh(ballGeo, ballMat);
    const glowCanvas = document.createElement("canvas");
    glowCanvas.width = glowCanvas.height = 64;
    {
      const g = glowCanvas.getContext("2d");
      const rad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
      rad.addColorStop(0, "rgba(255,255,255,0.9)");
      rad.addColorStop(0.4, "rgba(255,255,255,0.28)");
      rad.addColorStop(1, "rgba(255,255,255,0)");
      g.fillStyle = rad;
      g.fillRect(0, 0, 64, 64);
    }
    const glowTex = new THREE.CanvasTexture(glowCanvas);
    const glowMat = new THREE.SpriteMaterial({
      map: glowTex, color: T.amber, transparent: true, opacity: 0.55,
      depthWrite: false, blending: THREE.AdditiveBlending,
    });
    const glow = new THREE.Sprite(glowMat);
    glow.scale.set(0.9, 0.9, 1);
    const ballG = new THREE.Group();
    ballG.add(ballMesh, glow);
    scene.add(ballG);

    // the sphere + ghost lines
    const SPH = icosphere(3);
    const vis = createKickSphere({ radius: 2.6, subdiv: 3 });
    vis.group.visible = false;
    scene.add(vis.group);
    const ghost = { lines: [], kick: -1 };  // built per kick, disposed on swap

    const applyState = (t) => {
      const st = stateAtTime(win, t);
      const seen = new Set();
      if (st) {
        for (const q of st.players) {
          const key = q.team + ":" + q.id;
          const r = reg.get(key);
          if (!r) continue;
          seen.add(key);
          r.piece.visible = true;
          r.piece.position.set(q.p[0], 0, q.p[1]);
          const s = Math.hypot(q.v[0], q.v[1]);
          if (s > 0.4) r.piece.setHeading(Math.atan2(q.v[1], q.v[0]));
        }
      }
      for (const [key, r] of reg) if (!seen.has(key)) r.piece.visible = false;
      if (st && st.ball) {
        ballG.visible = true;
        ballG.position.copy(toWorld([st.ball[0], st.ball[1]], st.ball[2]));
        gapNote.textContent = "";
      } else {
        ballG.visible = false;
        gapNote.textContent = st ? "· ball withheld — the gap stays a gap"
          : "· no frames at this clock — nothing is drawn";
      }
    };

    // ---- kick sphere machinery: recompute only on pause/scrub, ≤ FIELD_HZ
    let lastFieldAt = 0, fieldTimer = 0, shownKick = -1;

    const clearGhost = () => {
      for (const g of ghost.lines) {
        scene.remove(g.line); g.geo.dispose(); g.mat.dispose();
      }
      ghost.lines = [];
      ghost.kick = -1;
    };
    const mkLine = (pts, color, dashed) => {
      const geo = new THREE.BufferGeometry().setFromPoints(pts);
      const mat = dashed
        ? new THREE.LineDashedMaterial({ color, dashSize: 0.5, gapSize: 0.35,
            transparent: true, opacity: 0.9 })
        : new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.85 });
      const line = new THREE.Line(geo, mat);
      if (dashed) line.computeLineDistances();
      scene.add(line);
      ghost.lines.push({ line, geo, mat });
      return line;
    };
    const buildGhost = (ki, fctx, best) => {
      clearGhost();
      ghost.kick = ki;
      // sienna dashed: the ideal flight, flown by the same integrator that
      // scored it; a wanted shot ends its story just past the goal line
      if (best) {
        const wpts = [];
        const v0 = best.dir.map((c) => c * fctx.speed);
        const gx = fctx.goal ? fctx.goal.x : null;
        const gs = gx != null ? Math.sign(gx - fctx.from[0]) || 1 : 0;
        traceFlight([fctx.from[0], fctx.from[1], Math.max(fctx.fromZ, BALL.radius)], v0, 0, {
          dt: 0.02, maxT: 2.6,
          onStep: (p) => {
            wpts.push(toWorld([p[0], p[1]], p[2]).clone());
            return !(best.outcome === 2 && gx != null && (p[0] - gx) * gs > 0.5);
          },
        });
        if (wpts.length > 1) mkLine(wpts, T.sienna2, true);
      }
      // amber solid: the recorded ball track, where the record has a ball
      const apts = [];
      const f0 = kicks[ki].frame;
      const span = Math.round(2.6 * (win.fps || 15));
      for (let i = f0; i < Math.min(win.frames.length, f0 + span); i++) {
        const b = win.frames[i].ball;
        if (b) apts.push(toWorld([b[0], b[1]], b[2]).clone());
      }
      if (apts.length > 1) mkLine(apts, T.amber, false);
    };

    const computeKick = (ki) => {
      lastFieldAt = performance.now();
      const kick = kicks[ki];
      const fi = Math.max(0, Math.min(win.frames.length - 1, kick.frame));
      const fctx = fieldCtxFor(win, fi, kick);
      if (!fctx) {
        vis.group.visible = false;
        clearGhost();
        verdict.clear();
        verdict.state.textContent = `k${ki} · kicker not identified in the frame — no sphere, no guess`;
        shownKick = ki;
        return;
      }
      const field = kickField(SPH, fctx);
      const best = field.best;
      // dispersion: the kernel's aim model at this range — the halo is what
      // his foot delivers of the field, not a claim about this one strike
      let dist = 18;
      if (kick.kind === "shot" && fctx.goal) {
        dist = Math.hypot(fctx.goal.x - fctx.from[0], fctx.goal.y - fctx.from[1]);
      } else if (fctx.receiverId != null) {
        const q = fctx.players.find((p) => p.id === fctx.receiverId && p.team === fctx.kickerTeam);
        if (q) dist = Math.hypot(q.p[0] - fctx.from[0], q.p[1] - fctx.from[1]);
      }
      const sigma = aimSigma({}, kick.kind === "shot" ? "shot" : "pass", dist);

      vis.group.visible = true;
      vis.group.position.copy(toWorld(fctx.from, Math.max(fctx.fromZ, 0.11)));
      vis.update(field, { facing: facingOf(fctx), sigma: sigma.az, level: 0.7 });
      buildGhost(ki, fctx, best);
      shownKick = ki;

      // verdict
      verdict.state.textContent =
        `k${ki} · frame ${fi} · ${tc(win.frames[fi].t)} · ${kick.kind}`;
      const takenDir = actualKickDir(win, kick);
      verdict.took.b.textContent = takenDir
        ? (() => { const a = azElDeg(takenDir); return `az ${fmtDeg(a.az)} · el ${fmtDeg(a.el)}`; })()
        : "— · ball withheld around the kick";
      if (best) {
        const a = azElDeg(best.dir);
        verdict.want.b.textContent =
          `${OUTCOME[best.outcome]} · az ${fmtDeg(a.az)} · el ${fmtDeg(a.el)} · p ${fmt(best.value, 2)}`;
      } else {
        verdict.want.b.textContent = "— · no direction scores";
      }
      verdict.sep.b.textContent = takenDir && best
        ? arcDeg(takenDir, best.dir).toFixed(1) + "°" : "—";
      verdict.spd.b.textContent = kick.speedEst != null
        ? fmt(kick.speedEst, 1) + " m/s"
        : DEFAULT_KICK_SPEED + " m/s · kernel default";
      verdict.out.b.textContent = kick.outcome || "—";
      verdict.rx.b.textContent = kick.receiverId != null
        ? String(kick.receiverId)
        : best && best.receiver ? `${best.receiver.id} · sphere's pick` : "—";
    };

    const sphereApi = {
      showKick: (ki) => { clearTimeout(fieldTimer); computeKick(ki); },
      scheduleKick: (ki) => {
        if (shownKick === ki && vis.group.visible) return;
        const wait = Math.max(0, 1000 / FIELD_HZ - (performance.now() - lastFieldAt));
        clearTimeout(fieldTimer);
        fieldTimer = setTimeout(() => { if (!disposed3) computeKick(ki); }, wait);
      },
      hide: () => {
        clearTimeout(fieldTimer);
        if (vis.group.visible || ghost.lines.length) {
          vis.group.visible = false;
          clearGhost();
        }
        if (shownKick >= 0) { shownKick = -1; verdict.clear(); }
      },
    };

    // render loop — rAF dies with the canvas
    let raf3 = 0, disposed3 = false;
    const tick3 = () => {
      if (disposed3 || !renderer.domElement.isConnected) return;
      raf3 = requestAnimationFrame(tick3);
      controls.update();
      renderer.render(scene, camera);
    };
    raf3 = requestAnimationFrame(tick3);

    const ro = new ResizeObserver(() => {
      const w = wrap.clientWidth, h = wrap.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    });
    ro.observe(wrap);

    const dispose = () => {
      disposed3 = true;
      cancelAnimationFrame(raf3);
      clearTimeout(fieldTimer);
      ro.disconnect();
      controls.dispose();
      for (const r of reg.values()) { scene.remove(r.piece); r.piece.dispose(); }
      scene.remove(ballG);
      ballGeo.dispose(); ballMat.dispose(); glowMat.dispose(); glowTex.dispose();
      clearGhost();
      scene.remove(vis.group); vis.dispose();
      pitchH.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    };

    return { applyState, sphereApi, dispose };
  }
}
