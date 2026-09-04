/* The body — SAM 3D Body windows, in three.js. The store schema is the
   performance lab's exactly: 24-joint subset, frames as mm ints, root-centred,
   y DOWN, nulls preserved. Display re-references to the RANSAC ground plane
   (alignUp, the same Rodrigues rotation the family viewer uses) and negates y
   for three's y-up world. Bones draw as amber lines, joints as small bone
   spheres; a joint the cleaning rules removed takes its bones with it, and a
   withheld frame shows the scrim and a red tick — absent, never guessed. */
import * as THREE from "three";
import { OrbitControls } from "../../vendor/OrbitControls.js";
import { el, put, frag, chip, panel, fmt, scrim, REDUCED } from "../bits.js";
import { data } from "../store.js";
import { T } from "../core/theme.js";

/* 1 m grid segments on the fitted plane — mm, in the aligned (y-down) frame.
   Direct port of the family viewer's gridLines. */
function gridLines(ground) {
  if (!ground || !ground.n || !ground.p0) return null;
  let [nx, ny, nz] = ground.n;
  const nl = Math.hypot(nx, ny, nz) || 1;
  nx /= nl; ny /= nl; nz /= nl;
  const a = Math.abs(ny) < 0.9 ? [0, 1, 0] : [1, 0, 0];
  let ux = ny * a[2] - nz * a[1], uy = nz * a[0] - nx * a[2], uz = nx * a[1] - ny * a[0];
  const ul = Math.hypot(ux, uy, uz) || 1;
  ux /= ul; uy /= ul; uz /= ul;
  const vx = ny * uz - nz * uy, vy = nz * ux - nx * uz, vz = nx * uy - ny * ux;
  const p0 = ground.p0.map((v) => v * 1000);   // m → mm like the joints
  const R = 4, S = 1000, lines = [];
  for (let i = -R; i <= R; i++) {
    lines.push([
      [p0[0] + ux * i * S - vx * R * S, p0[1] + uy * i * S - vy * R * S, p0[2] + uz * i * S - vz * R * S],
      [p0[0] + ux * i * S + vx * R * S, p0[1] + uy * i * S + vy * R * S, p0[2] + uz * i * S + vz * R * S]]);
    lines.push([
      [p0[0] + vx * i * S - ux * R * S, p0[1] + vy * i * S - uy * R * S, p0[2] + vz * i * S - uz * R * S],
      [p0[0] + vx * i * S + ux * R * S, p0[1] + vy * i * S + uy * R * S, p0[2] + vz * i * S + uz * R * S]]);
  }
  return lines;
}

/* Re-reference display space to the fitted pitch: the RANSAC ground normal
   becomes straight up (display up is (0,-1,0) — y is down in the export), so
   the skeleton stands relative to the pitch instead of the tilted camera.
   Pure display transform of measured data; no ground plane → space unchanged.
   Rodrigues rotation, ported verbatim from the family viewer. */
function alignUp(d) {
  const g0 = d.ground;
  if (!g0 || !g0.n || !g0.p0) return d;
  let [nx, ny, nz] = g0.n;
  const nl = Math.hypot(nx, ny, nz) || 1;
  nx /= nl; ny /= nl; nz /= nl;
  const p0 = g0.p0.map((v) => v * 1000);
  if (-(p0[0] * nx + p0[1] * ny + p0[2] * nz) < 0) { nx = -nx; ny = -ny; nz = -nz; }
  const c = -ny;                       // cos to display up (0,-1,0): y is down
  let ax = -nz, ay = 0, az = nx;       // n x up
  const al = Math.hypot(ax, ay, az);
  if (al < 1e-6) return d;
  ax /= al; ay /= al; az /= al;
  const s = al;
  const rot = (p) => {
    const [x, y, z] = p;
    const dd = ax * x + ay * y + az * z;
    return [x * c + (ay * z - az * y) * s + ax * dd * (1 - c),
            y * c + (az * x - ax * z) * s + ay * dd * (1 - c),
            z * c + (ax * y - ay * x) * s + az * dd * (1 - c)];
  };
  return {
    ...d,
    frames: d.frames.map((F) => F && F.map((j) => j && rot(j))),
    ground: { ...g0, n: [0, -1, 0], p0: rot(p0).map((v) => v / 1000) },
  };
}

/* mm (y-down, aligned) → three.js world metres (y-up). */
const toThree = (p) => [p[0] / 1000, -p[1] / 1000, p[2] / 1000];

export async function render(mount) {
  let index = null, why = null;
  try { index = await data("skel3d/index.json"); } catch (e) { why = e.message; }

  put(mount,
    el("div", "kicker", "sam 3d body · mhr rig · monocular",
      " ", chip("depth is model-inferred", "dim")),
    el("div", "h-title", "The body, reconstructed"),
    el("div", "h-sub",
      "Brunell's crops, pushed through SAM 3D Body frame by frame: 24 joints in ",
      "millimetres, root-centred, cleaned by rule. The ground plane is RANSAC-fitted ",
      "and the display stands the skeleton on it. ",
      el("em", "", "A red tick is a frame the cleaning rules withheld — absent, never guessed.")));

  if (!index || !index.length) {
    put(mount, el("div", "section-head", el("span", "t", "The reconstruction"),
      el("span", "m", "pending")),
      panel("the reconstruction", chip("pending", "dim"),
        scrim("skel3d store not built yet" + (why ? " — " + why : ""))));
    return;
  }

  // ---------- three.js viewer
  const wrap = el("div", "viewer3d");
  const withheldScrim = el("div", "withheld-scrim",
    "frame withheld — dropped by the cleaning rules");
  wrap.append(withheldScrim);

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  wrap.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(T.coal2);
  const camera = new THREE.PerspectiveCamera(38, 16 / 10, 0.05, 100);
  camera.position.set(2.4, 1.2, 3.2);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, 0.1, 0);
  controls.enableDamping = !REDUCED;
  controls.minDistance = 0.8;
  controls.maxDistance = 14;
  controls.autoRotate = !REDUCED;
  controls.autoRotateSpeed = 0.7;
  controls.addEventListener("start", () => { controls.autoRotate = false; });
  controls.update();

  scene.add(new THREE.HemisphereLight("#4a3f2e", "#0a0703", 0.9));
  const key = new THREE.DirectionalLight("#e8c98f", 1.1);
  key.position.set(2, 4, 3);
  scene.add(key);

  const owned = [];   // geometries/materials this view must free

  // bones: one preallocated LineSegments, amber
  const MAXB = 64;
  const boneGeo = new THREE.BufferGeometry();
  const bonePos = new THREE.BufferAttribute(new Float32Array(MAXB * 6), 3);
  bonePos.setUsage(THREE.DynamicDrawUsage);
  boneGeo.setAttribute("position", bonePos);
  const boneMat = new THREE.LineBasicMaterial({ color: T.amber, transparent: true, opacity: 0.95 });
  const bones = new THREE.LineSegments(boneGeo, boneMat);
  bones.frustumCulled = false;
  scene.add(bones);
  owned.push(boneGeo, boneMat);

  // joints: instanced small bone spheres
  const MAXJ = 32;
  const jGeo = new THREE.SphereGeometry(0.022, 10, 8);
  const jMat = new THREE.MeshStandardMaterial({
    color: T.bone, roughness: 0.5, metalness: 0.05,
    emissive: T.amber2, emissiveIntensity: 0.15,
  });
  const joints = new THREE.InstancedMesh(jGeo, jMat, MAXJ);
  joints.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  joints.frustumCulled = false;
  scene.add(joints);
  owned.push(jGeo, jMat);
  const M4 = new THREE.Matrix4();
  const HIDE = new THREE.Matrix4().makeScale(0, 0, 0);

  // grid: rebuilt per window
  let gridObj = null;
  const setGrid = (lines) => {
    if (gridObj) {
      scene.remove(gridObj);
      gridObj.geometry.dispose(); gridObj.material.dispose();
      gridObj = null;
    }
    if (!lines) return;
    const pos = new Float32Array(lines.length * 6);
    let o = 0;
    for (const [a, b] of lines) {
      const ta = toThree(a), tb = toThree(b);
      pos[o++] = ta[0]; pos[o++] = ta[1]; pos[o++] = ta[2];
      pos[o++] = tb[0]; pos[o++] = tb[1]; pos[o++] = tb[2];
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    const mat = new THREE.LineBasicMaterial({ color: T.coalHair, transparent: true, opacity: 0.9 });
    gridObj = new THREE.LineSegments(geo, mat);
    gridObj.frustumCulled = false;
    scene.add(gridObj);
  };

  // ---------- playback state
  let cur = null;            // {frames, bones, fps, n, clean, ground}
  let fi = 0, acc = 0, playing = !REDUCED;

  const slider = el("input");
  slider.type = "range"; slider.min = "0"; slider.step = "1"; slider.value = "0";
  const rail = el("div", "scenerail", slider);
  const playBtn = el("button", "fbtn", playing ? "pause" : "play");
  playBtn.addEventListener("click", () => {
    playing = !playing; playBtn.textContent = playing ? "pause" : "play";
  });
  slider.addEventListener("input", () => { fi = +slider.value; acc = 0; drawFrame(); });
  const clock = el("span", "flabel", "—");
  const pickLab = el("div", "strip-lab", "—");

  const drawFrame = () => {
    if (!cur) return;
    const F = cur.frames[fi];
    withheldScrim.classList.toggle("is-on", !F);
    if (F) {
      let nb = 0;
      const arr = bonePos.array;
      for (const [a, b] of cur.bones) {
        const ja = F[a], jb = F[b];
        if (!ja || !jb || nb >= MAXB) continue;  // a removed joint takes its bones
        const ta = toThree(ja), tb = toThree(jb);
        arr[nb * 6] = ta[0]; arr[nb * 6 + 1] = ta[1]; arr[nb * 6 + 2] = ta[2];
        arr[nb * 6 + 3] = tb[0]; arr[nb * 6 + 4] = tb[1]; arr[nb * 6 + 5] = tb[2];
        nb++;
      }
      boneGeo.setDrawRange(0, nb * 2);
      bonePos.needsUpdate = true;
      bones.visible = nb > 0;
      let nj = 0;
      for (const j of F) {
        if (nj >= MAXJ) break;
        if (j) {
          const tj = toThree(j);
          joints.setMatrixAt(nj, M4.makeTranslation(tj[0], tj[1], tj[2]));
        } else {
          joints.setMatrixAt(nj, HIDE);
        }
        nj++;
      }
      for (let k = nj; k < MAXJ; k++) joints.setMatrixAt(k, HIDE);
      joints.instanceMatrix.needsUpdate = true;
      joints.visible = true;
    } else {
      bones.visible = false;
      joints.visible = false;
    }
    clock.textContent =
      `t +${(fi / cur.fps).toFixed(2)} s / ${(cur.n / cur.fps).toFixed(1)} s · `
      + `${fmt(cur.fps, 1)} fps · ${fmt(cur.clean && cur.clean.pct_joints_dropped, 1)}% joints removed`;
  };

  const loadSkel = async (file, label) => {
    try {
      const d = alignUp(await data(file));
      cur = { frames: d.frames, bones: d.bones, fps: d.fps || 25, n: d.n, clean: d.clean };
      setGrid(gridLines(d.ground));
      // ground plane world height for the orbit target
      const gy = d.ground && d.ground.p0 ? -d.ground.p0[1] : -0.95;
      controls.target.set(0, (0 + gy) / 2 + 0.35, 0);
      fi = 0; acc = 0;
      slider.max = String(Math.max(d.n - 1, 0)); slider.value = "0";
      rail.querySelectorAll(".tick").forEach((t) => t.remove());
      d.frames.forEach((F, i) => {
        if (F != null) return;
        const t = el("span", "tick tick--fail");
        t.style.left = ((i / Math.max(d.n - 1, 1)) * 100).toFixed(2) + "%";
        t.title = "frame withheld by the cleaning rules";
        rail.append(t);
      });
      pickLab.textContent = label + (d.ground
        ? ` · ground plane ${Math.round(d.ground.inlier_frac * 100)}% inliers`
        : " · no ground plane fitted");
      drawFrame();
    } catch (e) {
      cur = null;
      bones.visible = joints.visible = false;
      withheldScrim.classList.remove("is-on");
      pickLab.textContent = "this reconstruction is missing — " + e.message;
    }
  };

  // ---------- picker table
  const cols = "36px minmax(0, 1.5fr) minmax(0, 1fr) 64px 64px";
  const pickRows = el("div", "");
  const pickHead = el("div", "tr tr--h", el("span", "", "#"), el("span", "", "window"),
    el("span", "", "clip"), el("span", "", "length"), el("span", "", "fps"));
  pickHead.style.gridTemplateColumns = cols;
  pickRows.append(pickHead);
  let selRow = null;
  index.forEach((r, i) => {
    const row = el("div", "tr is-link");
    row.style.gridTemplateColumns = cols;
    row.append(
      el("b", "", r.shirt || "37"),
      el("span", "name", r.label || r.name || r.file),
      el("span", "", r.clip || "—"),
      el("b", "", r.seconds != null ? fmt(r.seconds, 1) : "—", el("span", "u", "s")),
      el("b", "", r.fps != null ? fmt(r.fps, 1) : "—"));
    row.addEventListener("click", () => {
      if (selRow) selRow.classList.remove("is-sel");
      selRow = row; row.classList.add("is-sel");
      loadSkel(r.file, r.label || r.name || r.file);
    });
    pickRows.append(row);
    if (i === 0) { selRow = row; row.classList.add("is-sel"); }
  });
  loadSkel(index[0].file, index[0].label || index[0].name || index[0].file);

  // ---------- loop
  let raf = 0, lastTs = 0, disposed = false;
  const step = (ts) => {
    if (disposed || !renderer.domElement.isConnected) return;
    raf = requestAnimationFrame(step);
    const dt = lastTs ? Math.min((ts - lastTs) / 1000, 0.1) : 0;
    lastTs = ts;
    if (cur && playing) {
      acc += dt * cur.fps;
      if (acc >= 1) {
        fi = (fi + Math.floor(acc)) % cur.n;
        acc -= Math.floor(acc);
        slider.value = String(fi);
        drawFrame();
      }
    }
    controls.update();
    renderer.render(scene, camera);
  };
  raf = requestAnimationFrame(step);

  const ro = new ResizeObserver(() => {
    const w = wrap.clientWidth, h = wrap.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  });
  ro.observe(wrap);

  const viewerPanel = panel("the reconstruction",
    frag(chip("modelled · 3d", "dim"), chip(`${index.length} window${index.length === 1 ? "" : "s"}`, "dim")),
    pickLab, wrap,
    el("div", "timerow", playBtn, rail, clock),
    el("div", "kv", el("span", "", "drag to orbit"),
      el("span", "why",
        "monocular depth is model-inferred; the export is root-centred so the pitch position comes from the tracker, not from here; a red tick is a frame the cleaning rules withheld")));

  const grid = el("div", "grid grid-side");
  grid.append(panel("published windows", chip("identity-verified crops only", "dim"), pickRows), viewerPanel);
  put(mount, el("div", "section-head",
    el("span", "t", "The reconstruction"),
    el("span", "m", "24-joint subset · mm · root-centred · ground-plane aligned")),
    grid);

  return () => {
    disposed = true;
    cancelAnimationFrame(raf);
    ro.disconnect();
    controls.dispose();
    setGrid(null);
    scene.remove(bones, joints);
    joints.dispose();
    for (const o of owned) o.dispose();
    renderer.dispose();
    renderer.domElement.remove();
  };
}
