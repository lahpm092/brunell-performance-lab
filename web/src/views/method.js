/* Method — what this instrument actually is, stated plainly. The audience is
   an investor being asked to trust numbers read off phone-recorded broadcast
   footage; the page's job is to say exactly how far that trust should go. */
import { el, put, chip, panel, kv } from "../bits.js";

const sect = (t, m) => el("div", "section-head", el("span", "t", t),
  m ? el("span", "m", m) : null);

const para = (...kids) => {
  const p = el("div", "h-sub", ...kids);
  p.style.marginTop = "0";
  return p;
};

export async function render(mount) {
  put(mount,
    el("div", "kicker", "method · read before trusting a single number"),
    el("div", "h-title", "How this was made, honestly"),
    el("div", "h-sub",
      "Five clips of phone-recorded, screen-recorded broadcast footage. No tracking ",
      "system, no wearables, no club data feed. Everything on these pages is read off ",
      "those pixels by a model pipeline, and every value carries its class: ",
      el("em", "", "measured, derived, modelled — or absent, with the reason.")));

  // ---------------- the pipeline
  put(mount, sect("The pipeline", "sam 3 → sam 3.1 concepts → sam 3d body"),
    panel("stages", null,
      kv("00 · ingest", "ffmpeg", null, "normalise the five phone captures; probe fps, trim app chrome and bezels where possible"),
      kv("10 · segmentation", "SAM 3", null, "box-prompted masks per player and ball, propagated through time; the burned-in render is what the film page plays"),
      kv("11 · concepts", "SAM 3.1", null, "concept-prompted segmentation (\"player in green kit\", \"referee\") to gate identity by kit colour"),
      kv("20 · identity", "OCR + anchors", null, "jersey-number OCR (37) + kit-colour gate + event anchors: goal captions, the substitution caption, recap descriptions. face used only as manual check on the celebration close-up"),
      kv("30 · calibration", "homography", null, "best-effort per-frame homography from pitch lines; the screen-in-screen capture is absorbed into it. this is the weakest link and every derived number inherits it"),
      kv("40 · metrics", "tracks → numbers", null, "positions, velocities, distances, sprint/accel counts, touch attribution — derived from the calibrated tracks"),
      kv("50 · 3d body", "SAM 3D Body", null, "monocular 3D skeletons from identity-verified crops; 24-joint subset, cleaned by rule, root-centred — depth is model-inferred")));

  // ---------------- the classes
  put(mount, sect("What each number is", "measured · derived · modelled · absent"),
    el("div", "grid grid-2",
      panel("measured", chip("pixels", "dim"),
        para("Only what is literally in the frame: mask geometry, jersey digits, caption text, scoreboard state, frame timestamps. Nothing else on these pages is measured.")),
      panel("derived", chip("arithmetic on measured", "dim"),
        para("Pitch positions (mask footpoint through the homography), velocities and accelerations (finite differences of those positions), distances, sprint counts, touch and pass attribution. Correct exactly insofar as the calibration is.")),
      panel("modelled", chip("a model's opinion", "accent"),
        para("SAM 3D Body depth — the third dimension of every skeleton is inferred, not observed. The kick sphere's fields: runner ceilings are one honest population prior (outfield 7.5 m/s, GK 6.5 m/s), not per-player ratings; its verdicts are the model's, clearly flagged.")),
      panel("absent", chip("withheld, with the reason", "fail"),
        para("A frame without a positive identity has no Brunell — the rail shows a red tick, the pitch shows a gap. An unobserved ball is null, never interpolated across the hole. A metric the film cannot support renders as an em dash with its reason. Zero is a measurement; a dash is not."))));

  // ---------------- the caveats
  put(mount, sect("Known limits", "stated, not buried"),
    panel("caveats", null,
      kv("capture", "phone → monitor → app", null, "three of five clips are a phone filming a screen: moiré, rolling shutter, app chrome, scrubbing jumps in the replays — all upstream of every stage"),
      kv("calibration", "per-frame homography", null, "broadcast cameras pan and zoom; line-based fits drift at the far touchline and fail in close-ups. speeds carry that error band and are floors/estimates, not lab measurements"),
      kv("identity", "intermittent by design", null, "the 37 is only readable some frames; the identity law keeps gaps rather than guessing, so minutes-on-film understate minutes played"),
      kv("depth", "model-inferred", null, "SAM 3D Body is monocular: limb depth is a learned prior. joint angles are plausible, not certified"),
      kv("sample", "five clips", null, "aggregate numbers describe these windows, not a season. percentiles compare brunell only against players tracked in the same footage"),
      kv("kick sphere", "counterfactual model", null, "the ideal direction is the argmax of a race model with population priors — a decision aid, not a claim about what the player saw")));

  put(mount, sect("Identity law", "the fight lab rule"),
    panel("who counts as brunell", null,
      para("Identity authority = jersey-number OCR (37) + kit-colour gate + event anchors ",
        "(goal captions, the 74′57″ substitution caption, official recap descriptions). ",
        "The face is used only as a manual verification on the celebration close-up. ",
        el("em", "", "A frame without positive identity is absent, not guessed."))));
}
