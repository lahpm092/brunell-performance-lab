/* The dossier — the investor summary. Every number on this page is read from
   store/metrics.json (or the manifest's inlined copy) and carries provenance;
   a metric the pipeline could not measure renders as an em dash with its
   reason, never as zero. */
import { el, put, frag, chip, panel, stat, kv, fmt, scrim, tc } from "../bits.js";
import { data } from "../store.js";

const MOVE_COLS = [
  ["minutes_observed", "min on film", 1, "derived"],
  ["distance_m", "distance", 0, "derived"],
  ["v_max_ms", "v max", 1, "derived"],
  ["sprints", "sprints", 0, "derived"],
  ["accels_over_2", "accels", 0, "derived"],
  ["decels_under_-2", "decels", 0, "derived"],
  ["touches", "touches", 0, "derived"],
  ["passes", "passes", 0, "derived"],
  ["shots", "shots", 0, "derived"],
];

const UNITS = { distance_m: "m", v_max_ms: "m/s", v_p95_ms: "m/s",
  accel_peak_ms2: "m/s²", decel_peak_ms2: "m/s²", minutes_observed: "min" };

/** null → "—" + why (title + why text); never zero for a gap. */
function cellVal(row, key, digits) {
  const v = row ? row[key] : null;
  const b = el("b");
  if (v == null) {
    b.append("—");
    const why = row && row.why_null && row.why_null[key];
    if (why) b.title = why;
  } else {
    b.append(fmt(v, digits));
    if (UNITS[key]) b.append(el("span", "u", UNITS[key]));
  }
  return b;
}

const median = (xs) => {
  const v = xs.filter((x) => x != null).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = v.length >> 1;
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
};

export async function render(mount) {
  const man = await data("brunell.json");
  let metrics = man.metrics || null;
  try { metrics = await data("metrics.json"); } catch { /* inline copy stands */ }
  const p = man.player;
  const agg = metrics && metrics.brunell ? metrics.brunell.aggregate : null;
  const perClip = metrics && metrics.brunell ? metrics.brunell.per_clip || [] : [];

  const age = p.age != null ? p.age
    : p.dob ? Math.floor((Date.now() - Date.parse(p.dob)) / 31557600000) : null;

  // ---------- header
  put(mount,
    el("div", "kicker", "one player · five clips · one identity law",
      " ", chip("shirt 37 ocr + kit gate + event anchors", "dim")),
    el("div", "h-title", `${p.name} · #${p.shirt}`),
    el("div", "h-sub",
      `${p.position === "MF" ? "Midfielder" : p.position} · `,
      Object.values(p.teams).join(" and "), ". ",
      "Everything below is read off screen-recorded broadcast footage by the pipeline — ",
      "SAM 3 masks, per-frame homography, jersey-number identity. ",
      el("em", "", "What the film cannot support is withheld, with the reason.")));

  const idrow = el("div", "stats");
  put(idrow,
    stat("position", p.position),
    stat("age", age != null ? String(age) : null),
    stat("height", p.height_m != null ? fmt(p.height_m, 2) : null, "m"),
    stat("clips on film", String(man.clips.length)),
    stat("film observed", agg && agg.minutes_observed != null ? fmt(agg.minutes_observed, 1) : null, "min"));
  put(mount, el("div", "section-head",
    el("span", "t", "The player"),
    el("span", "m", Object.entries(p.teams).map(([k, v]) => `${k} · ${v}`).join("  —  "))),
    idrow);

  // ---------- the numbers
  put(mount, el("div", "section-head",
    el("span", "t", "The numbers"),
    el("span", "m", "aggregate over every identified second · derived from tracks")));

  if (!agg) {
    put(mount, panel("aggregate", chip("pending", "dim"),
      scrim("metrics not yet built — the pipeline writes store/metrics.json")));
  } else {
    const stats = el("div", "stats");
    put(stats,
      stat("v max", agg.v_max_ms != null ? fmt(agg.v_max_ms, 1) : null, "m/s"),
      stat("distance", agg.distance_m != null ? fmt(agg.distance_m, 0) : null, "m"),
      stat("sprints", agg.sprints != null ? String(agg.sprints) : null),
      stat("peak accel", agg.accel_peak_ms2 != null ? fmt(agg.accel_peak_ms2, 1) : null, "m/s²"),
      stat("peak decel", agg.decel_peak_ms2 != null ? fmt(agg.decel_peak_ms2, 1) : null, "m/s²"),
      stat("touches", agg.touches != null ? String(agg.touches) : null),
      stat("passes", agg.passes != null
        ? `${agg.passes}${agg.passes_completed != null ? " / " + agg.passes_completed + " c" : ""}` : null),
      stat("shots", agg.shots != null ? String(agg.shots) : null));
    put(mount, stats);
    if (agg.why_null && Object.keys(agg.why_null).length) {
      const d = el("details", "withheld",
        el("summary", "", `withheld, and why · ${Object.keys(agg.why_null).length}`));
      for (const [k, why] of Object.entries(agg.why_null)) {
        d.append(el("div", "wrow", el("span", "k", k.replaceAll("_", " ")), el("span", "", why)));
      }
      put(mount, d);
    }
  }

  // ---------- percentiles: Brunell against everyone the film tracked
  const grid = el("div", "grid grid-2");
  const pctPanel = (() => {
    if (!metrics || !metrics.percentiles) {
      return panel("against the film's population", chip("pending", "dim"),
        scrim("percentiles not yet built"));
    }
    const body = el("div", "");
    for (const [key, v] of Object.entries(metrics.percentiles)) {
      if (v == null || typeof v !== "number") continue;
      const track = el("div", "pcttrack");
      track.append(Object.assign(el("i", "is-brunell"),
        { style: `width: calc(${(v * 100).toFixed(1)}% - 2px);` }));
      body.append(el("div", "pctrow",
        el("span", "lab", key.replaceAll("_", " ")),
        track,
        el("span", "val", `p${Math.round(v * 100)}`)));
    }
    return panel("against the film's population",
      frag(chip("derived", "dim"), chip(`${(metrics.teammates || []).length + (metrics.opponents || []).length} tracked players`, "dim")),
      body,
      el("div", "kv", el("span", "", "reference"),
        el("span", "why", "brunell vs every tracked player across the five clips — the same footage, the same tracker, the same caveats")));
  })();

  const cmpPanel = (() => {
    if (!metrics || !(metrics.teammates || []).length) {
      return panel("brunell · teammates · opponents", chip("pending", "dim"),
        scrim("comparison cohort not yet built"));
    }
    const rows = el("div", "");
    const KEYS = [["v_max_ms", "v max", "m/s", 1], ["v_p95_ms", "v p95", "m/s", 1],
      ["accel_peak_ms2", "peak accel", "m/s²", 1], ["sprints", "sprints", "", 0]];
    for (const [key, label, unit, digits] of KEYS) {
      const bv = agg ? agg[key] : null;
      const tm = median(metrics.teammates.map((r) => r[key]));
      const op = median(metrics.opponents.map((r) => r[key]));
      const lim = Math.max(bv || 0, tm || 0, op || 0) * 1.15 || 1;
      const track = el("div", "pcttrack");
      track.style.height = "17px";
      const bar = (v, cls, top) => {
        if (v == null) return;
        const i = el("i", cls);
        i.style.width = `calc(${((v / lim) * 100).toFixed(1)}% - 2px)`;
        i.style.top = top; i.style.bottom = "auto"; i.style.height = "4px";
        track.append(i);
      };
      bar(bv, "is-brunell", "1px");
      bar(tm, "is-mates", "6px");
      bar(op, "is-opps", "11px");
      const val = el("span", "val");
      if (bv == null) {
        val.append("—");
        const why = agg && agg.why_null && agg.why_null[key];
        if (why) val.title = why;
      } else {
        val.append(fmt(bv, digits));
        if (unit) val.append(el("span", "u", unit));
      }
      rows.append(el("div", "pctrow", el("span", "lab", label), track, val));
    }
    const legend = el("div", "pctlegend",
      el("span", "", Object.assign(el("i", "sw"), { style: "background: var(--amber)" }), "brunell"),
      el("span", "", Object.assign(el("i", "sw"), { style: "background: var(--team-a); opacity:.8" }), "teammates · median"),
      el("span", "", Object.assign(el("i", "sw"), { style: "background: var(--team-b); opacity:.8" }), "opponents · median"));
    return panel("brunell · teammates · opponents",
      frag(chip("derived", "dim"), chip("same footage, same tracker", "dim")),
      rows, legend);
  })();

  put(mount, el("div", "section-head",
    el("span", "t", "Where he sits"),
    el("span", "m", "movement percentiles · population = everyone the film tracked")),
    put(grid, pctPanel, cmpPanel));

  // ---------- per-clip ledger
  put(mount, el("div", "section-head",
    el("span", "t", "Clip by clip"),
    el("span", "m", "click a row to open it in the film · — is withheld, hover for the reason")));

  const byClip = Object.fromEntries(perClip.map((r) => [r.clip, r]));
  const cols = `minmax(0, 1.6fr) repeat(${MOVE_COLS.length}, minmax(52px, 76px))`;
  const table = el("div", "");
  const head = el("div", "tr tr--h", el("span", "", "clip"),
    ...MOVE_COLS.map(([, label]) => el("span", "", label)));
  head.style.gridTemplateColumns = cols;
  table.append(head);
  for (const c of man.clips) {
    const r = byClip[c.id] || null;
    const row = el("div", "tr is-link");
    row.style.gridTemplateColumns = cols;
    row.append(
      el("span", "name", c.label || c.id,
        " ", c.highlight ? chip("highlight", "accent") : null,
        " ", chip(c.team || "—", "dim")),
      ...MOVE_COLS.map(([key, , digits]) => cellVal(r, key, digits)));
    row.addEventListener("click", () => { location.hash = "#/highlights/" + c.id; });
    table.append(row);
  }
  put(mount, table,
    el("div", "kv", el("span", "", "provenance"),
      el("span", "why",
        (metrics && metrics.generated ? metrics.generated + " · " : "")
        + "positions derived from per-frame homography of a screen-recorded broadcast; "
        + "speeds and counts derive from those tracks; nothing on this page is measured by an instrument")));

  // ---------- kicks the geodesic scored
  const kicks = metrics && metrics.kicks ? metrics.kicks : [];
  if (kicks.length) {
    put(mount, el("div", "section-head",
      el("span", "t", "Kicks, judged"),
      el("span", "m", "the kick sphere's verdict · open the clip to see it computed live")));
    const kcols = "minmax(0,1.4fr) 70px 90px 110px 90px";
    const kt = el("div", "");
    const kh = el("div", "tr tr--h", el("span", "", "clip · kick"), el("span", "", "kind"),
      el("span", "", "ball speed"), el("span", "", "chosen vs ideal"), el("span", "", "p(ideal)"));
    kh.style.gridTemplateColumns = kcols;
    kt.append(kh);
    for (const k of kicks) {
      const row = el("div", "tr is-link");
      row.style.gridTemplateColumns = kcols;
      row.append(
        el("span", "name", `${k.clip} · k${k.kick_idx}`),
        el("span", "", chip(k.kind, k.kind === "shot" ? "accent" : "dim")),
        cellVal(k, "ball_speed_ms", 1),
        el("b", "", k.chosen_vs_ideal_deg != null ? fmt(k.chosen_vs_ideal_deg, 1) + "°" : "—"),
        el("b", "", k.ideal && k.ideal.value != null ? fmt(k.ideal.value, 2) : "—"));
      row.addEventListener("click", () => { location.hash = "#/highlights/" + k.clip; });
      kt.append(row);
    }
    put(mount, kt);
  }
}
