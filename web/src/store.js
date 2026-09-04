/* The only fetch layer. Everything the UI shows is a pre-built artifact under
   /store; the server is read-only. With ?mock=1 the hand-written demonstration
   set under /store/_mock is read first, falling back to the real store — so
   every page is demonstrable before the pipeline has finished writing. */

export const MOCK = new URLSearchParams(location.search).get("mock") === "1";

const cache = new Map();

async function getJson(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url.replace(/^\/store\/(_mock\/)?/, "") + ": " + r.status);
  return r.json();
}

export function data(path) {
  if (!cache.has(path)) {
    const p = MOCK
      ? getJson("/store/_mock/" + path).catch(() => getJson("/store/" + path))
      : getJson("/store/" + path);
    cache.set(path, p);
    p.catch(() => cache.delete(path));   // a 404 is retried on the next visit
  }
  return cache.get(path);
}

/** Media URL for a manifest-relative path like "media/x_seg.mp4". Mock media
    lives beside the mock JSON; a miss there falls back at the <video> level
    (the view listens for the error event). */
export function media(path) {
  return (MOCK ? "/store/_mock/" : "/store/") + path;
}
