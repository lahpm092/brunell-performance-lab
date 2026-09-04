#!/usr/bin/env python3
"""Generate deliverable/brunell-dossier.html v2 — videos, sim, replay, beats."""
import json
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
imgs = json.loads((HERE / "_imgs.json").read_text())
vids = json.loads((HERE / "_vids.json").read_text())
replay = (HERE / "_replay.json").read_text()
data = json.loads((ROOT / "work/idcheck/report_data.json").read_text())
metrics = json.loads((ROOT / "store/metrics.json").read_text())
beats = json.loads((ROOT / "work/beats.json").read_text())

C = {"coal": "#14100A", "coal2": "#1D1710", "coal3": "#2A2117", "hair": "#3A2F1F",
     "bone": "#EFE4CB", "bone2": "#B3A382", "amber": "#FFB454", "amber2": "#E89B3E",
     "slate": "#7C8B96", "sienna": "#C25E32", "sage": "#7FB98A"}


def img(name, alt, cap=""):
    c = f'<figcaption>{cap}</figcaption>' if cap else ""
    return (f'<figure><img src="data:image/jpeg;base64,{imgs[name]}" alt="{alt}" '
            f'loading="lazy">{c}</figure>')


def video(name, cap, attrs=""):
    return (f'<figure><video src="data:video/mp4;base64,{vids[name]}" '
            f'muted playsinline preload="auto" {attrs}></video>'
            f'<figcaption>{cap}</figcaption></figure>')


def speed_chart():
    s = data["speed_series"]
    W, H, L, R, T, B = 1080, 300, 56, 16, 18, 44
    t0, t1, v1 = 9.4, 15.5, 9.2
    def X(t): return L + (t - t0) / (t1 - t0) * (W - L - R)
    def Y(v): return T + (1 - v / v1) * (H - T - B)
    pts = " ".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in s)
    grid = "".join(
        f'<line x1="{L}" y1="{Y(v):.1f}" x2="{W-R}" y2="{Y(v):.1f}" class="grid"/>'
        f'<text x="{L-8}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v}</text>'
        for v in (0, 2, 4, 6, 8))
    xt = "".join(
        f'<text x="{X(t):.1f}" y="{H-B+18}" class="tick" text-anchor="middle">{t}s</text>'
        for t in (10, 11, 12, 13, 14, 15))
    strike = X(10.47); goal_t = X(10.95); celeb = X(12.2)
    return f'''<svg viewBox="0 0 {W} {H}" role="img" aria-label="Brunell speed, goal sequence">
<rect x="{L}" y="{T}" width="{celeb-L:.1f}" height="{H-T-B}" fill="{C['coal2']}"/>
<rect x="{celeb:.1f}" y="{T}" width="{W-R-celeb:.1f}" height="{H-T-B}" fill="{C['coal']}"/>
{grid}{xt}
<line x1="{strike:.1f}" y1="{T}" x2="{strike:.1f}" y2="{H-B}" stroke="{C['sienna']}" stroke-dasharray="4 4"/>
<text x="{strike-6:.1f}" y="{T+14}" class="note" text-anchor="end" fill="{C['sienna']}">strike 0'10"5</text>
<line x1="{goal_t:.1f}" y1="{T}" x2="{goal_t:.1f}" y2="{H-B}" stroke="{C['hair']}"/>
<text x="{goal_t+5:.1f}" y="{T+14}" class="note" fill="{C['bone2']}">ball in net</text>
<text x="{X(13.6):.1f}" y="{T+14}" class="note" text-anchor="middle" fill="{C['amber']}">celebration sprint &#8594; 8.7 m/s</text>
<text x="{X(9.9):.1f}" y="{H-B-10}" class="note" fill="{C['bone2']}">the held run</text>
<polyline points="{pts}" fill="none" stroke="{C['amber']}" stroke-width="2"/>
<text x="{L-40}" y="{T+2}" class="tick">m/s</text>
<line x1="{L}" y1="{H-B}" x2="{W-R}" y2="{H-B}" stroke="{C['hair']}"/>
</svg>'''


def beats_chart():
    W, H, L, R, T, B = 1080, 330, 60, 20, 26, 78
    n = len(beats)
    def X(i): return L + (i + 0.5) * (W - L - R) / n
    def Y(v): return T + (1 - v) * (H - T - B)
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="The buildup, judged beat by beat">']
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        out.append(f'<line x1="{L}" y1="{Y(v):.1f}" x2="{W-R}" y2="{Y(v):.1f}" class="grid"/>'
                   f'<text x="{L-8}" y="{Y(v)+4:.1f}" class="tick" text-anchor="end">{v:g}</text>')
    for i, b in enumerate(beats):
        x = X(i)
        sv = b["shot"]["v"] if b.get("shot") else None
        pv = b["pass37"]["v"] if b.get("pass37") else None
        if sv is not None:
            out.append(f'<line x1="{x-26:.1f}" y1="{Y(0):.1f}" x2="{x-26:.1f}" y2="{Y(sv):.1f}" stroke="{C["sienna"]}" stroke-width="7"><title>carrier&#39;s own best shot: {sv:.3f}</title></line>')
            out.append(f'<text x="{x-26:.1f}" y="{Y(sv)-8:.1f}" class="note" text-anchor="middle" fill="{C["sienna"]}">{sv:.2f}</text>')
        if pv is not None:
            out.append(f'<line x1="{x+26:.1f}" y1="{Y(0):.1f}" x2="{x+26:.1f}" y2="{Y(pv):.1f}" stroke="{C["amber"]}" stroke-width="7"><title>cutback to Brunell: {pv:.3f}</title></line>')
            out.append(f'<text x="{x+26:.1f}" y="{Y(pv)-8:.1f}" class="note" text-anchor="middle" fill="{C["amber"]}">{pv:.2f}</text>')
        out.append(f'<text x="{x:.1f}" y="{H-B+22}" class="tick" text-anchor="middle">{b["t"]}</text>')
        for j, word in enumerate(b["label"].split(" ", 2)):
            out.append(f'<text x="{x:.1f}" y="{H-B+40+j*14}" class="note" text-anchor="middle" fill="{C["bone2"]}">{word}</text>')
    out.append(f'<rect x="{W-330}" y="{T}" width="10" height="10" fill="{C["sienna"]}"/>'
               f'<text x="{W-314}" y="{T+10}" class="note" fill="{C["bone2"]}">carrier&#8217;s own best shot</text>'
               f'<rect x="{W-330}" y="{T+20}" width="10" height="10" fill="{C["amber"]}"/>'
               f'<text x="{W-314}" y="{T+30}" class="note" fill="{C["bone2"]}">the ball to Brunell</text>')
    out.append(f'<line x1="{L}" y1="{Y(0):.1f}" x2="{W-R}" y2="{Y(0):.1f}" stroke="{C["hair"]}"/>')
    out.append('</svg>')
    return "".join(out)


def strip_chart(title, tm_vals, op_vals, b_vals, unit, vmax_axis):
    """generic three-row dot strip: teammates / Brunell / opponents"""
    W, H, L, R = 1080, 190, 56, 16
    def X(v): return L + v / vmax_axis * (W - L - R)
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{title}">']
    ticks = [round(vmax_axis * k / 4, 1) for k in range(5)]
    for v in ticks:
        out.append(f'<line x1="{X(v):.1f}" y1="30" x2="{X(v):.1f}" y2="{H-28}" class="grid"/>'
                   f'<text x="{X(v):.1f}" y="{H-10}" class="tick" text-anchor="middle">{v:g} {unit}</text>')
    for t in tm_vals:
        out.append(f'<circle cx="{X(t):.1f}" cy="52" r="6" fill="{C["bone"]}" fill-opacity="0.85"><title>teammate: {t} {unit}</title></circle>')
    for t in op_vals:
        out.append(f'<rect x="{X(t)-5:.1f}" y="135" width="10" height="10" transform="rotate(45 {X(t):.1f} 140)" fill="{C["slate"]}" fill-opacity="0.9"><title>opponent: {t} {unit}</title></rect>')
    for lbl, v, ring in b_vals:
        if ring:
            out.append(f'<circle cx="{X(v):.1f}" cy="96" r="7" fill="none" stroke="{C["amber"]}" stroke-width="2.5"><title>{lbl}: {v} {unit}</title></circle>')
        else:
            out.append(f'<circle cx="{X(v):.1f}" cy="96" r="7" fill="{C["amber"]}"><title>{lbl}: {v} {unit}</title></circle>')
        out.append(f'<text x="{X(v):.1f}" y="82" class="note" text-anchor="middle" fill="{C["amber"]}">{lbl} {v:g}</text>')
    out.append(f'<text x="{L}" y="40" class="lab">TEAMMATES &#183; {len(tm_vals)} tracks</text>')
    out.append(f'<text x="{L}" y="84" class="lab" fill="{C["amber"]}">BRUNELL &#183; #37</text>')
    out.append(f'<text x="{L}" y="128" class="lab">OPPONENTS &#183; {len(op_vals)} tracks</text>')
    out.append('</svg>')
    return "".join(out)


tm_rows = metrics["cohorts"]["teammates"]
op_rows = metrics["cohorts"]["opponents"]
b_row = metrics["brunell"]["skc_goal_sequence"]
tm_a = [abs(r["d_peak"]) for r in tm_rows if r.get("d_peak") is not None]
op_a = [abs(r["d_peak"]) for r in op_rows if r.get("d_peak") is not None]
tm_i = [round(r["dist_m"] / r["obs_s"], 2) for r in tm_rows if r["obs_s"] > 0]
op_i = [round(r["dist_m"] / r["obs_s"], 2) for r in op_rows if r["obs_s"] > 0]
b_int = round(b_row["dist_m"] / b_row["obs_s"], 2)

kicks = metrics["kicks"]
shot = next(k for k in kicks if k["kind"] == "shot")
pss = next(k for k in kicks if k["kind"] == "pass")

html = f'''<title>The Brunell Dossier</title>
<style>
:root {{ color-scheme: dark; }}
body {{ background: {C['coal']}; color: {C['bone']}; margin: 0;
  font-family: "Iowan Old Style", Palatino, "Book Antiqua", Georgia, serif;
  font-variant-numeric: tabular-nums; line-height: 1.55; }}
.wrap {{ max-width: 1120px; margin: 0 auto; padding: clamp(20px,4vw,56px); }}
.mono, .lab, .tick, .note, figcaption, th, .chip, .kicker, .fbtn, .clock {{
  font-family: ui-monospace, "SF Mono", Menlo, monospace; }}
.kicker {{ font-size: 11px; letter-spacing: 0.24em; text-transform: uppercase;
  color: {C['amber']}; }}
h1 {{ font-size: clamp(40px,7vw,76px); font-weight: 400; margin: 8px 0 4px; }}
h2 {{ font-size: clamp(22px,3vw,30px); font-weight: 400; margin: 0; text-wrap: balance; }}
h3 {{ font-size: 18px; font-weight: 400; margin: 0 0 6px; }}
.sub {{ color: {C['bone2']}; font-size: 17px; max-width: 68ch; }}
section {{ margin-top: clamp(40px,6vw,72px); }}
.shead {{ display: flex; justify-content: space-between; align-items: baseline;
  border-bottom: 1px solid {C['hair']}; padding-bottom: 10px; margin-bottom: 22px; gap: 12px; }}
.shead .m {{ font-family: ui-monospace,"SF Mono",Menlo,monospace; font-size: 10px;
  letter-spacing: 0.18em; text-transform: uppercase; color: {C['bone2']}; text-align: right; }}
p {{ max-width: 72ch; }}
em {{ font-style: normal; color: {C['amber']}; }}
a {{ color: {C['amber']}; text-decoration: none; border-bottom: 1px solid {C['hair']}; }}
.facts {{ display: flex; flex-wrap: wrap; gap: 0 28px; border-top: 1px solid {C['hair']};
  border-bottom: 1px solid {C['hair']}; padding: 12px 0; margin-top: 22px; }}
.facts div {{ font-size: 14px; color: {C['bone2']}; }}
.facts b {{ color: {C['bone']}; font-weight: 400; }}
.stats {{ display: grid; grid-template-columns: repeat(auto-fit,minmax(150px,1fr));
  gap: 1px; background: {C['hair']}; border: 1px solid {C['hair']}; }}
.stat {{ background: {C['coal2']}; padding: 14px 16px; }}
.stat .v {{ font-size: 30px; }} .stat .v small {{ font-size: 14px; color: {C['bone2']}; }}
.stat .k {{ font-family: ui-monospace,"SF Mono",Menlo,monospace; font-size: 9.5px;
  letter-spacing: 0.16em; text-transform: uppercase; color: {C['bone2']}; margin-top: 2px; }}
.grid2 {{ display: grid; grid-template-columns: repeat(auto-fit,minmax(320px,1fr)); gap: 20px; }}
.threeviews {{ display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 10px; }}
@media (max-width: 760px) {{ .threeviews {{ grid-template-columns: minmax(0,1fr); }} }}
figure {{ margin: 0; border: 1px solid {C['hair']}; background: {C['coal2']}; }}
figure img, figure video {{ width: 100%; display: block; }}
figcaption {{ font-size: 10px; letter-spacing: 0.14em; text-transform: uppercase;
  color: {C['bone2']}; padding: 8px 10px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 14.5px; }}
th {{ text-align: left; font-size: 9.5px; letter-spacing: 0.16em; text-transform: uppercase;
  color: {C['bone2']}; font-weight: 400; padding: 8px 10px; border-bottom: 1px solid {C['hair']}; }}
td {{ padding: 9px 10px; border-bottom: 1px solid {C['coal3']}; vertical-align: top; }}
.tablewrap {{ overflow-x: auto; border: 1px solid {C['hair']}; background: {C['coal2']}; }}
.chip {{ display: inline-block; font-size: 9px; letter-spacing: 0.14em;
  text-transform: uppercase; padding: 2px 7px; border: 1px solid {C['hair']};
  color: {C['bone2']}; white-space: nowrap; }}
.chip.ok {{ color: {C['sage']}; border-color: {C['sage']}; }}
.chip.warn {{ color: {C['sienna']}; border-color: {C['sienna']}; }}
svg {{ width: 100%; height: auto; display: block; background: {C['coal2']};
  border: 1px solid {C['hair']}; }}
svg .grid {{ stroke: {C['coal3']}; }}
svg .tick {{ font-size: 11px; fill: {C['bone2']}; }}
svg .note {{ font-size: 11.5px; }}
svg .lab {{ font-size: 10px; letter-spacing: 0.14em; fill: {C['bone2']}; }}
.panel {{ border: 1px solid {C['hair']}; background: {C['coal2']}; padding: 18px 20px; }}
.why {{ color: {C['bone2']}; font-size: 13.5px; }}
.timerow {{ display: flex; align-items: center; gap: 8px; margin-top: 10px; }}
.fbtn {{ font-size: 10px; letter-spacing: 0.16em; text-transform: uppercase;
  background: {C['coal2']}; color: {C['bone']}; border: 1px solid {C['hair']};
  padding: 6px 12px; cursor: pointer; }}
.fbtn:focus-visible {{ outline: 2px solid {C['amber']}; }}
.fbtn.on {{ border-color: {C['amber']}; color: {C['amber']}; }}
.rail {{ position: relative; flex: 1; height: 26px; }}
.rail input {{ width: 100%; height: 26px; margin: 0; accent-color: {C['amber']}; background: transparent; }}
.rail .tickk {{ position: absolute; top: 0; width: 2px; height: 8px; background: {C['amber']}; pointer-events: none; }}
.clock {{ font-size: 11px; color: {C['bone2']}; min-width: 110px; text-align: right; }}
#pitchreplay {{ width: 100%; display: block; border: 1px solid {C['hair']};
  background: {C['coal2']}; margin-top: 10px; }}
.colophon {{ margin-top: 60px; border-top: 1px solid {C['hair']}; padding-top: 14px;
  font-family: ui-monospace,"SF Mono",Menlo,monospace; font-size: 10px;
  letter-spacing: 0.14em; text-transform: uppercase; color: {C['bone2']}; }}
ul {{ max-width: 74ch; }} li {{ margin-bottom: 6px; }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>
<div class="wrap">

<header>
  <div class="kicker">Kinesis Performance Lab &#183; Investor Dossier &#183; August 2026</div>
  <h1>Snyder Brunell</h1>
  <div class="sub">#37 &#183; midfielder &#183; Seattle Sounders FC &#183; five match videos read by
  SAM&nbsp;3, SAM&nbsp;3.1 and SAM&nbsp;3D Body into masks, tracks, field coordinates, a
  kick-direction sphere, and a 3D reconstruction of his body &#8212; playing below,
  not stills.</div>
  <div class="facts">
    <div>BORN <b>March 27, 2007 (19)</b></div>
    <div>HEIGHT <b>1.78 m</b></div>
    <div>SIGNED <b>Homegrown, through 2028 (+2029 opt.)</b></div>
    <div>PATH <b>Crossfire &#8594; Academy &#8594; Tacoma Defiance &#8594; First team</b></div>
  </div>
</header>

<section>
  <div class="shead"><h2>The film &#183; one clock, four reads</h2>
  <div class="m">segmentation &#183; pose &#183; 3D body &#183; tracked pitch &#8212; press play</div></div>
  <div class="threeviews">
    <figure><video id="v1" src="data:video/mp4;base64,{vids['pane1_seg']}" muted playsinline preload="auto"></video>
      <figcaption>I &#183; SAM 3 segmentation &#183; Brunell amber</figcaption></figure>
    <figure><video id="v2" src="data:video/mp4;base64,{vids['pane2_pose']}" muted playsinline preload="auto"></video>
      <figcaption>II &#183; pose estimation over the broadcast</figcaption></figure>
    <figure><video id="v3" src="data:video/mp4;base64,{vids['pane3_skel']}" muted playsinline preload="auto"></video>
      <figcaption>III &#183; SAM 3D Body &#183; ground-aligned, cleaned by rule</figcaption></figure>
  </div>
  <canvas id="pitchreplay" width="1050" height="700" aria-label="Tracked positions replayed on the pitch"></canvas>
  <div class="timerow">
    <button class="fbtn" id="play">Play</button>
    <button class="fbtn" id="s05">&#215;0.5</button>
    <button class="fbtn on" id="s1">&#215;1</button>
    <div class="rail"><input id="rail" type="range" min="0" max="15.8" step="0.033" value="0" aria-label="scrub"><div id="ticks"></div></div>
    <div class="clock" id="clock">0'00"0 / 0'15"8</div>
  </div>
  <p class="why">One transport drives all four reads (videos are slaved with dead-band
  seeks, the fight-lab pattern). IV replays the tracked window: bone dots Seattle,
  slate Sporting KC, amber Brunell, ring the keeper &#8212; a player the tracker lost
  disappears rather than being invented. Amber ticks on the rail are the two kicks;
  click anywhere to scrub.</p>
</section>

<section>
  <div class="shead"><h2>The simulation &#183; pieces, geodesics, ideal flight</h2>
  <div class="m">the decision-lab instrument on this window &#183; auto-plays</div></div>
  <figure><video src="data:video/mp4;base64,{vids['sim_pitch']}" muted playsinline preload="auto" autoplay loop controls></video>
  <figcaption>the tracked window on the darkroom pitch &#183; Brunell the amber knight &#183;
  the kick sphere opens around each kick &#183; sienna band = the geodesic section of
  directions that beat every defender &#183; dashed = the model&#8217;s ideal flight, amber = the taken one</figcaption></figure>
  <div style="height:20px"></div>
  <div class="grid2">
    {img("rep_sphere2", "Kick sphere at the strike, scoring corridor toward goal",
         "the strike, frozen &#183; sphere sections + geodesic sweet-spot band around the ideal trajectory")}
    <div class="panel"><h3>The two kicks, judged</h3>
    <div class="tablewrap"><table>
      <tr><th>kick</th><th>speed</th><th>ideal</th><th>taken vs ideal</th></tr>
      <tr><td>Minoungou cutback &#8594; Brunell</td><td>13.9 m/s <span class="chip ok">measured</span></td>
          <td>{pss["ideal"]["value"]:.2f} &#8212; to Brunell</td><td>{pss["chosen_vs_ideal_deg"]:.0f}&#176;</td></tr>
      <tr><td>Brunell one-touch finish</td><td>&#8776;24.5 m/s <span class="chip">derived</span></td>
          <td>{shot["ideal"]["value"]:.2f} &#8212; far corner</td><td>{shot["chosen_vs_ideal_deg"]:.0f}&#176; &#183; near post, <em>goal</em></td></tr>
    </table></div>
    <p class="why">642-direction geodesic sphere: ballistic flight with drag, a
    time-race against every defender&#8217;s reach, vMF accuracy halos. The model wanted
    the far corner; he beat the keeper on the guarded side with a first-time
    strike.</p></div>
  </div>
</section>

<section>
  <div class="shead"><h2>The buildup, judged beat by beat</h2>
  <div class="m">what each moment was worth &#183; keeper-tracked frames only &#183; medians</div></div>
  {beats_chart()}
  <p class="why">At every beat, the sphere scores the carrier&#8217;s <em>own best shot</em>
  (sienna) against <em>the ball to Brunell</em> (amber). Minoungou&#8217;s shot never rises
  above 0.11 &#8212; but as he reaches the end line, the cutback lane to Brunell&#8217;s held
  position opens at 0.98, and Brunell&#8217;s first touch is worth 0.999. He turned a
  0.11 moment into a near-certainty <em>by standing still in the right place</em>.
  That is the skill this dossier exists to document.</p>
</section>

<section>
  <div class="shead"><h2>His speed through the sequence</h2><div class="m">filtered field kinematics &#183; noise floor &#177;0.26 m/s</div></div>
  {speed_chart()}
  <div style="height:20px"></div>
  <div class="stats">
    <div class="stat"><div class="v">4.62 <small>m/s</small></div><div class="k">v-max &#183; in-play (held run)</div></div>
    <div class="stat"><div class="v">8.65 <small>m/s</small></div><div class="k">v-max &#183; celebration sprint</div></div>
    <div class="stat"><div class="v">&#8776;9.0 <small>m/s&#178;</small></div><div class="k">peak accel &#183; at cap, flagged</div></div>
    <div class="stat"><div class="v">{b_int:g} <small>m/s avg</small></div><div class="k">distance intensity &#183; in-play</div></div>
    <div class="stat"><div class="v">13.9 <small>m/s</small></div><div class="k">cutback he attacked &#183; measured</div></div>
    <div class="stat"><div class="v">24.5 <small>m/s</small></div><div class="k">his strike &#183; derived</div></div>
  </div>
</section>

<section>
  <div class="shead"><h2>Him against everyone tracked</h2><div class="m">21 player-tracks &#183; same footage, same pipeline, same gates</div></div>
  <h3>Top speed</h3>
  {strip_chart("Top speed", data["teammates_vmax"], data["opponents_vmax"],
               [("in-play", data["brunell_inplay_vmax"], False), ("sprint", data["brunell_celebration_vmax"], True)],
               "m/s", 9.2)}
  <div style="height:16px"></div>
  <h3>Peak deceleration &#8212; the braking that makes a held run possible</h3>
  {strip_chart("Peak deceleration", tm_a, op_a, [("brake", round(abs(b_row["d_peak"]), 1), False)], "m/s&#178;", 10.0)}
  <div style="height:16px"></div>
  <h3>Distance intensity while observed</h3>
  {strip_chart("Distance intensity", tm_i, op_i, [("intensity", b_int, False)], "m/s", 4.0)}
  <p class="why">His in-play dots sit mid-pack <em>because the goal asked for
  stillness</em>; the celebration ring out-runs every opponent track measured here.
  The deceleration mark is the quiet tell &#8212; arriving, checking, and holding a
  position is braking skill. All windows are seconds, not matches: directional,
  never definitive. Peak accelerations at the 9.5 m/s&#178; physical cap are flagged,
  not celebrated.</p>
</section>

<section>
  <div class="shead"><h2>The evidence</h2><div class="m">five clips &#183; identity: shirt 37 + event anchors, never a guess</div></div>
  <div class="tablewrap"><table>
    <tr><th>clip</th><th>match</th><th>contributes</th><th>Brunell identified</th></tr>
    <tr><td>skc&#8209;broadcast &#183; 15.8s</td><td>Seattle 5&#8211;2 Sporting KC (MLS, Aug 2025)</td>
        <td>the goal &#183; calibrated field &#183; masks &#183; ball &#183; 3D body</td>
        <td><span class="chip ok">event&#8209;anchored track</span></td></tr>
    <tr><td>skc&#8209;app &#183; 15.1s</td><td>same match, club-app angle</td>
        <td>finish + celebration close&#8209;up</td>
        <td><span class="chip ok">close&#8209;up confirmed</span></td></tr>
    <tr><td>galaxy&#8209;debut &#183; 14.1s</td><td>LA Galaxy 0&#8211;4 Seattle (Aug 10, 2025) &#8212; his debut</td>
        <td>team sequence before his 85&#8242; goal</td>
        <td><span class="chip">team level</span></td></tr>
    <tr><td>tac&#8209;por &#183; 133s</td><td>Tacoma Defiance 1&#8211;0 Timbers2 (NEXT Pro)</td>
        <td>sub caption &#8220;80 C. Aquino / 37 S. Brunell&#8221; 74:57</td>
        <td><span class="chip warn">on pitch; track not attributable</span></td></tr>
    <tr><td>tac&#8209;vcfc &#183; 186s</td><td>Tacoma Defiance vs Ventura County (NEXT Pro)</td>
        <td>team-level segmentation</td>
        <td><span class="chip">team level</span></td></tr>
  </table></div>
  <div style="height:20px"></div>
  <div class="grid2">
    {img("rep_celeb", "Celebration close-up from the club app", "the scorer, seconds later &#183; identity anchor")}
    {img("rep_calib", "Calibration check: projected pitch template on the broadcast frame",
         "calibration shown, not asserted &#183; FIFA template on the frame &#183; ridge RMS 2.4 px")}
  </div>
</section>

<section>
  <div class="shead"><h2>Method &#183; and what we refused to claim</h2><div class="m">measured / derived / modelled &#8212; a gap stays a gap</div></div>
  <div class="grid2">
    <div class="panel"><h3>Pipeline</h3><ul class="why">
      <li>RetinaNet detection, greedy-IoU tracks per camera segment.</li>
      <li>SAM&nbsp;3 box-prompted masks (mask k belongs to box k); SAM&nbsp;3.1 concept ball (109/110 frames; the player-UI dot filtered).</li>
      <li>SAM&nbsp;3D Body per frame; skeleton cleaned by rule.</li>
      <li>Field calibration: line-ridge solve (2.4&nbsp;px RMS) + grass-masked LK chaining with per-frame template re-anchoring (140 verified corrections).</li>
      <li>Kinematics: Butterworth-filtered positions; noise floors measured on static pitch marks (&#177;0.26&nbsp;m/s, &#177;0.52&nbsp;m/s&#178;).</li>
      <li>Kick model: geodesic sphere, drag ballistics, defender time-race, vMF halos. Beat values use keeper-tracked frames only.</li></ul></div>
    <div class="panel"><h3>Limits &#8212; stated, not hidden</h3><ul class="why">
      <li>Screen-recorded sources; the color cast defeated kit rules for opponents &#8212; cohort labels verified by hand against rendered frames.</li>
      <li>In-play movement window is 2.6&nbsp;s: enough for the case study, not per-90 claims. None are made.</li>
      <li>Tacoma clips: he is provably on from 74:57 (caption) but no track met the identity bar &#8212; team-level only.</li>
      <li>The strike is motion-blurred beyond ball detection; its speed is crossing-geometry, marked derived.</li>
      <li>SAM&nbsp;3D depth is model-inferred; the skeleton is a reconstruction, not a measurement.</li></ul></div>
  </div>
</section>

<section>
  <div class="shead"><h2>The public record</h2><div class="m">independently verifiable</div></div>
  <ul class="why">
    <li>Scored on MLS debut (Aug 10, 2025 at LA Galaxy, 4&#8211;0) &#8212; fourth Sounder ever, after de la Vega, Valdez, Montero. <a href="https://www.soundersfc.com/news/snyder-brunell-caps-dominant-win-with-debut-goal-as-sounders-development-machine-keeps-on-rolling">soundersfc.com</a></li>
    <li>The goal here: 61&#8242; vs Sporting KC in a 5&#8211;2 win, one-timed left-footed near-post from a Minoungou cutback &#8212; exactly as measured. <a href="https://www.soundersfc.com/news/recap-sounders-over-power-sporting-kansas-city-in-5-2-win-at-lumen-field">recap</a></li>
    <li>Homegrown deal July 29, 2025 through 2028 (+2029 option); 57 apps / 7 goals for Tacoma Defiance. <a href="https://www.soundersfc.com/news/sounders-fc-signs-midfielder-snyder-brunell">announcement</a> &#183; <a href="https://en.wikipedia.org/wiki/Snyder_Brunell">wikipedia</a></li>
    <li>2025 Leagues Cup winner; U.S. youth international (U18/U19).</li>
  </ul>
</section>

<div class="colophon">Kinesis Performance Lab &#183; 5 source videos &#183; SAM 3 &#183; SAM 3.1 &#183;
SAM 3D Body &#183; every number carries measured / derived / modelled provenance &#183;
identity: shirt 37 + event anchors &#183; a gap stays a gap</div>
</div>

<script>
const REPLAY = {replay};
(function () {{
  const vids = [document.getElementById("v1"), document.getElementById("v2"),
                document.getElementById("v3")];
  const rail = document.getElementById("rail");
  const clock = document.getElementById("clock");
  const playB = document.getElementById("play");
  const cv = document.getElementById("pitchreplay");
  const g = cv.getContext("2d");
  const DUR = 15.8;
  const tr = {{ t: 0, playing: false, speed: 1 }};
  const S = 10, PW = 105, PH = 68;   // canvas 1050x700: pitch + 20px margin
  const OX = 0, OY = 10;
  function fmt(t) {{
    const m = Math.floor(t / 60), s = t - m * 60;
    return m + "'" + String(Math.floor(s)).padStart(2, "0") + '"' + Math.floor((s % 1) * 10);
  }}
  function drawPitch(t) {{
    g.fillStyle = "{C['coal2']}"; g.fillRect(0, 0, cv.width, cv.height);
    g.strokeStyle = "rgba(179,163,130,0.35)"; g.lineWidth = 1.5;
    g.strokeRect(OX + 0.5, OY + 0.5, PW * S - 1, PH * S - 1);
    g.beginPath(); g.moveTo(OX + PW * S / 2, OY); g.lineTo(OX + PW * S / 2, OY + PH * S); g.stroke();
    g.beginPath(); g.arc(OX + PW * S / 2, OY + PH * S / 2, 9.15 * S, 0, Math.PI * 2); g.stroke();
    const bx = 16.5 * S, by = 40.32 * S;
    g.strokeRect(OX + 0.5, OY + (PH * S - by) / 2, bx, by);
    g.strokeRect(OX + PW * S - bx - 0.5, OY + (PH * S - by) / 2, bx, by);
    const i = Math.min(Math.max(Math.round(t * REPLAY.fps), 0), REPLAY.frames.length - 1);
    const fr = REPLAY.frames[i];
    if (!fr) return;
    for (const [id, x, y, isA, gk] of fr.p) {{
      const px = OX + x / 10 * S, py = OY + y / 10 * S;
      if (id === 37) {{
        g.fillStyle = "{C['amber']}";
        g.beginPath(); g.arc(px, py, 8, 0, Math.PI * 2); g.fill();
        g.fillStyle = "{C['coal']}"; g.font = "9px ui-monospace,Menlo,monospace";
        g.textAlign = "center"; g.fillText("37", px, py + 3);
      }} else {{
        g.fillStyle = isA ? "{C['bone']}" : "{C['slate']}";
        g.beginPath(); g.arc(px, py, 5, 0, Math.PI * 2); g.fill();
        if (gk) {{ g.strokeStyle = "{C['amber2']}"; g.lineWidth = 1.5;
          g.beginPath(); g.arc(px, py, 8, 0, Math.PI * 2); g.stroke(); }}
      }}
    }}
    if (fr.b) {{
      g.fillStyle = "{C['amber']}";
      g.beginPath(); g.arc(OX + fr.b[0] / 10 * S, OY + fr.b[1] / 10 * S, 3.4, 0, Math.PI * 2); g.fill();
    }} else {{
      g.fillStyle = "{C['bone2']}"; g.font = "11px ui-monospace,Menlo,monospace";
      g.textAlign = "left"; g.fillText("BALL WITHHELD - THE GAP STAYS A GAP", OX + 12, OY + PH * S - 12);
    }}
    g.fillStyle = "{C['bone2']}"; g.font = "10px ui-monospace,Menlo,monospace";
    g.textAlign = "left";
    g.fillText("IV - THE TRACKED WINDOW, REPLAYED", OX + 12, OY + 16);
  }}
  function sync() {{
    for (const v of vids) {{
      if (!v.duration) continue;
      const target = Math.min(tr.t, v.duration - 0.05);
      if (tr.playing) {{
        if (v.paused) v.play().catch(() => {{}});
        v.playbackRate = tr.speed;
        if (Math.abs(v.currentTime - target) > 0.15) v.currentTime = target;
      }} else {{
        if (!v.paused) v.pause();
        if (Math.abs(v.currentTime - target) > 0.05) v.currentTime = target;
      }}
    }}
  }}
  let last = performance.now();
  function loop(now) {{
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    if (tr.playing) {{
      tr.t += dt * tr.speed;
      if (tr.t >= DUR) tr.t = 0;
      if (document.activeElement !== rail) rail.value = String(tr.t);
    }}
    drawPitch(tr.t);
    clock.textContent = fmt(tr.t) + " / " + fmt(DUR);
    sync();
    requestAnimationFrame(loop);
  }}
  playB.addEventListener("click", () => {{
    tr.playing = !tr.playing;
    playB.textContent = tr.playing ? "Pause" : "Play";
    playB.classList.toggle("on", tr.playing);
  }});
  document.getElementById("s05").addEventListener("click", (e) => {{
    tr.speed = 0.5; e.target.classList.add("on"); document.getElementById("s1").classList.remove("on"); }});
  document.getElementById("s1").addEventListener("click", (e) => {{
    tr.speed = 1; e.target.classList.add("on"); document.getElementById("s05").classList.remove("on"); }});
  rail.addEventListener("input", () => {{ tr.t = parseFloat(rail.value); }});
  const ticks = document.getElementById("ticks");
  for (const k of REPLAY.kicks) {{
    const el = document.createElement("div");
    el.className = "tickk";
    el.style.left = (k.t / DUR * 100).toFixed(2) + "%";
    el.title = k.label;
    ticks.append(el);
  }}
  requestAnimationFrame(loop);
}})();
</script>
'''

out = HERE / "brunell-dossier.html"
out.write_text(html)
print(f"wrote {out} ({len(html)//1024} KB)")
