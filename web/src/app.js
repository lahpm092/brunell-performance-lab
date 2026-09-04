/* Router. Views render into a mount and may return a dispose() — the router
   always calls the previous view's dispose before mounting the next, so rAF
   loops, videos and three.js resources never outlive their route. */
import { el, chip, scrim } from "./bits.js";
import { data, MOCK } from "./store.js";
import { render as renderOverview } from "./views/overview.js";
import { render as renderHighlights } from "./views/highlights.js";
import { render as renderSkel3d } from "./views/skel3d.js";
import { render as renderMethod } from "./views/method.js";

const routes = {
  overview: renderOverview,
  highlights: renderHighlights,
  skel3d: renderSkel3d,
  method: renderMethod,
};

let disposeView = null;

async function route() {
  const hash = location.hash.replace(/^#\/?/, "");
  const [rawName, ...rest] = hash.split("/");
  const name = routes[rawName] ? rawName : "overview";
  const arg = rest.join("/") || null;
  const fn = routes[name];

  if (disposeView) { try { disposeView(); } catch {} disposeView = null; }
  const view = document.getElementById("view");
  view.replaceChildren(scrim("reading the store"));
  document.querySelectorAll("#nav a").forEach((a) => {
    a.classList.toggle("is-on", a.dataset.r === name);
  });
  const mount = el("div", "");
  try {
    const d = await fn(mount, { arg, params: new URLSearchParams(hash.split("?")[1] || "") });
    if (typeof d === "function") disposeView = d;
    view.replaceChildren(mount);
    window.scrollTo(0, 0);
  } catch (e) {
    view.replaceChildren(scrim("not yet built — " + e.message));
  }
}

async function boot() {
  try {
    const j = await data("brunell.json");
    const p = j.player;
    document.getElementById("slug").textContent =
      `${p.name} · #${p.shirt} · ${Object.keys(p.teams).join(" / ")}`
      + (MOCK ? " · mock" : "");
    const col = document.getElementById("colophon");
    col.append(
      el("span", "", `${j.clips.length} clips on film`),
      el("span", "", "identity: shirt 37 OCR + kit gate + event anchors, never a model guess"),
      el("span", "", "every number carries measured / derived / modelled — a gap stays a gap"),
      MOCK ? el("span", "", chip("mock store — demonstration data, not measurements", "accent")) : null,
    );
  } catch { /* colophon is decoration; the router surfaces real errors */ }
  window.addEventListener("hashchange", route);
  route();
}

boot();
