"""Stage 05: pitch calibration per camera segment.

Method: for each keyframe, named pitch lines get rough manual seed segments
(work/calib/seeds.json). Each seed is refined by snapping sample points to the
white-line ridge (perpendicular intensity profile centroid), then a robust 2D
line fit. Homography solved from intersections of refined image lines matched
to their world intersections (point DLT via cv2.findHomography), refined
against all ridge points. Per-frame homographies chained from the keyframe by
LK feature tracking + RANSAC inter-frame homography on field-region features.

The screen-in-screen capture (phone filming a monitor) composes with the
broadcast projection into a single pitch-plane homography per frame, so this
absorbs both. Reported: ridge RMS (px) and drift check between keyframes.

Output: work/calib/H_<clip>.json
  {"frames": {src_idx: [h00..h22 row-major world(m)->image(px)]},
   "quality": {...}}
"""
import itertools

import numpy as np

from common import CLIPS, STRIDE, WORK, frames_of, jdump, jload, video_path

L, Wp = 105.0, 68.0
# world line dictionary: name -> two world points (x toward attacked goal at x=L)
# 'R' prefix = attacking-right frame; mirror with mirror_world() for left.
WORLD_LINES = {
    "goal_line":      [[105.0, 0.0], [105.0, 68.0]],
    "pen_front":      [[88.5, 13.84], [88.5, 54.16]],
    "pen_far":        [[88.5, 54.16], [105.0, 54.16]],
    "pen_near":       [[88.5, 13.84], [105.0, 13.84]],
    "six_front":      [[99.5, 24.84], [99.5, 43.16]],
    "six_far":        [[99.5, 43.16], [105.0, 43.16]],
    "six_near":       [[99.5, 24.84], [105.0, 24.84]],
    "halfway":        [[52.5, 0.0], [52.5, 68.0]],
    "touch_far":      [[0.0, 68.0], [105.0, 68.0]],
    "touch_near":     [[0.0, 0.0], [105.0, 0.0]],
    "goal_line_left": [[0.0, 0.0], [0.0, 68.0]],
    "pen_front_left": [[16.5, 13.84], [16.5, 54.16]],
    "pen_far_left":   [[16.5, 54.16], [0.0, 54.16]],
    "pen_near_left":  [[16.5, 13.84], [0.0, 13.84]],
    "six_front_left": [[5.5, 24.84], [5.5, 43.16]],
    "six_far_left":   [[5.5, 43.16], [0.0, 43.16]],
    "six_near_left":  [[5.5, 24.84], [0.0, 24.84]],
}


def white_mask(fr, cv2):
    """white painted lines: bright relative to local grass, low saturation"""
    hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2].astype(np.float32)
    s = hsv[:, :, 1].astype(np.float32)
    local = cv2.blur(v, (31, 31))
    return ((v - local > 14) & (s < 110)).astype(np.uint8)


def grass_mask(fr, cv2, erode=9):
    """pitch region: green-dominant hue, used to keep LK features on the
    broadcast content instead of the monitor bezel / scoreboard / room"""
    hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
    m = ((hsv[:, :, 0] > 25) & (hsv[:, :, 0] < 95) &
         (hsv[:, :, 1] > 25) & (hsv[:, :, 2] > 40)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    m = cv2.erode(m, np.ones((erode, erode), np.uint8))
    return m * 255


def refine_line(fr, seed, cv2, half=9, n_samp=60):
    """snap a rough segment to the white ridge; return (pts Nx2, dir, point)"""
    m = white_mask(fr, cv2).astype(np.float32)
    p0, p1 = np.array(seed[0], float), np.array(seed[1], float)
    d = p1 - p0
    nrm = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
    pts = []
    for t in np.linspace(0, 1, n_samp):
        c = p0 + t * d
        offs = np.arange(-half, half + 1)
        xs = (c[0] + offs * nrm[0]).round().astype(int)
        ys = (c[1] + offs * nrm[1]).round().astype(int)
        ok = (xs >= 0) & (xs < fr.shape[1]) & (ys >= 0) & (ys < fr.shape[0])
        if ok.sum() < 5:
            continue
        w = m[ys[ok], xs[ok]]
        if w.sum() < 1.5:
            continue
        off = float((offs[ok] * w).sum() / w.sum())
        pts.append(c + off * nrm)
    if len(pts) < 10:
        return None
    pts = np.array(pts)
    # robust line fit: iterative reweighted total least squares
    for _ in range(3):
        mean = pts.mean(0)
        u, s_, vt = np.linalg.svd(pts - mean)
        direc = vt[0]
        resid = np.abs((pts - mean) @ np.array([-direc[1], direc[0]]))
        keep = resid < max(1.5, 2.5 * np.median(resid))
        if keep.sum() < 8:
            break
        pts = pts[keep]
    mean = pts.mean(0)
    u, s_, vt = np.linalg.svd(pts - mean)
    return pts, vt[0], mean


def line_params(direc, point):
    """homogeneous line through point with direction"""
    n = np.array([-direc[1], direc[0]])
    return np.array([n[0], n[1], -n @ point])


def solve_keyframe(fr, lines_spec, cv2):
    """lines_spec: {name: [[x0,y0],[x1,y1]] seeds}. Returns (H, quality)."""
    fitted = {}
    for name, seed in lines_spec.items():
        r = refine_line(fr, seed, cv2)
        if r is None:
            print(f"    line {name}: ridge fit FAILED, using seed")
            p0, p1 = np.array(seed[0], float), np.array(seed[1], float)
            d = (p1 - p0) / np.linalg.norm(p1 - p0)
            fitted[name] = (np.array([p0, p1]), d, (p0 + p1) / 2, False)
        else:
            fitted[name] = (*r, True)
    # image intersections of every line pair that also intersects in world
    img_pts, wld_pts = [], []
    names = list(fitted)
    for a, b in itertools.combinations(names, 2):
        wa = np.array(WORLD_LINES[a], float)
        wb = np.array(WORLD_LINES[b], float)
        la = np.cross([*wa[0], 1], [*wa[1], 1]).astype(float)
        lb = np.cross([*wb[0], 1], [*wb[1], 1]).astype(float)
        wx = np.cross(la, lb)
        if abs(wx[2]) < 1e-9:
            continue
        wxy = wx[:2] / wx[2]
        if not (-5 <= wxy[0] <= L + 5 and -5 <= wxy[1] <= Wp + 5):
            continue
        ia = line_params(fitted[a][1], fitted[a][2])
        ib = line_params(fitted[b][1], fitted[b][2])
        ix = np.cross(ia, ib)
        if abs(ix[2]) < 1e-9:
            continue
        img_pts.append(ix[:2] / ix[2])
        wld_pts.append(wxy)
    if len(img_pts) < 4:
        return None, {"error": f"only {len(img_pts)} intersections"}
    H, _ = cv2.findHomography(np.array(wld_pts), np.array(img_pts), 0)
    # quality: ridge points vs projected world lines (px RMS)
    errs = []
    for name in names:
        pts = fitted[name][0]
        wa = np.array(WORLD_LINES[name], float)
        w0 = H @ np.array([*wa[0], 1.0]); w0 = w0[:2] / w0[2]
        w1 = H @ np.array([*wa[1], 1.0]); w1 = w1[:2] / w1[2]
        d = (w1 - w0) / (np.linalg.norm(w1 - w0) + 1e-9)
        n = np.array([-d[1], d[0]])
        errs.extend(np.abs((pts - w0) @ n))
    rms = float(np.sqrt(np.mean(np.square(errs))))
    return H, {"n_lines": len(names), "n_pts": len(img_pts),
               "ridge_rms_px": round(rms, 2),
               "refined": {n: bool(fitted[n][3]) for n in names}}


CIRCLE_C, CIRCLE_R = (52.5, 34.0), 9.15


def circle_ridge_points(fr, ellipse_seed, cv2, n_ang=160, band=10):
    """white-ridge points in an annulus around a rough ellipse seed
    ellipse_seed: [[cx,cy],[rx,ry]] image px"""
    m = white_mask(fr, cv2).astype(np.float32)
    (cx, cy), (rx, ry) = ellipse_seed
    pts = []
    for a in np.linspace(0, 2 * np.pi, n_ang, endpoint=False):
        ux, uy = np.cos(a), np.sin(a)
        offs = np.arange(-band, band + 1)
        xs = (cx + (rx + offs) * ux).round().astype(int)
        ys = (cy + (ry + offs) * uy).round().astype(int)
        ok = (xs >= 0) & (xs < fr.shape[1]) & (ys >= 0) & (ys < fr.shape[0])
        if ok.sum() < 5:
            continue
        w = m[ys[ok], xs[ok]]
        if w.sum() < 1.5:
            continue
        off = float((offs[ok] * w).sum() / w.sum())
        pts.append([cx + (rx + off) * ux, cy + (ry + off) * uy])
    return np.array(pts) if pts else None


def solve_keyframe_lm(fr, kf, cv2):
    """Joint LM fit: named lines + optional center circle + optional point
    seeds. kf: {lines:{}, circle: [[cx,cy],[rx,ry]]?, points:{ "x,y":[px,py] }?}
    Needs an initial H: from lines if solvable, else from point seeds (>=4)."""
    from scipy.optimize import least_squares
    lines_spec = kf.get("lines", {})
    line_data = []   # (world p0, world p1, ridge pts Nx2)
    for name, seed in lines_spec.items():
        r = refine_line(fr, seed, cv2)
        if r is not None:
            line_data.append((np.array(WORLD_LINES[name][0], float),
                              np.array(WORLD_LINES[name][1], float), r[0]))
    circ_pts = None
    if kf.get("circle"):
        circ_pts = circle_ridge_points(fr, kf["circle"], cv2)
    pt_img, pt_wld = [], []
    for wkey, px in (kf.get("points") or {}).items():
        w = [float(v) for v in wkey.split(",")]
        pt_wld.append(w); pt_img.append(px)
    # initial H candidates: line solve, point seeds, and a coarse grid of
    # synthetic broadcast cameras aimed at the circle centre - the best
    # initial residual wins before LM refinement.
    H_cands = []
    if len(lines_spec) >= 4:
        Hc, _ = solve_keyframe(fr, lines_spec, cv2)
        if Hc is not None:
            H_cands.append(Hc)
    if len(pt_img) >= 4:
        Hc, _ = cv2.findHomography(np.array(pt_wld, float),
                                   np.array(pt_img, float), 0)
        if Hc is not None:
            H_cands.append(Hc)
    Hh, Wd = fr.shape[:2]
    for ax in (-20, -10, 0, 10, 20):
        for ay in (-8, 0, 8):
            for roll in (-0.10, 0.0, 0.10):
                for dist in (18, 30, 50):
                    for hgt in (6, 12, 24):
                        for f in (900, 1500, 2500, 4200):
                            C = np.array([52.5, -dist, hgt])
                            at = np.array([52.5 + ax, 34.0 + ay, 0.0])
                            fwd = at - C; fwd = fwd / np.linalg.norm(fwd)
                            right = np.cross(fwd, [0, 0, 1.0])
                            right /= np.linalg.norm(right)
                            up = np.cross(right, fwd)
                            cr, sr = np.cos(roll), np.sin(roll)
                            right2 = cr * right + sr * up
                            up2 = -sr * right + cr * up
                            R = np.stack([right2, -up2, fwd])
                            K = np.array([[f, 0, Wd / 2], [0, f, Hh / 2], [0, 0, 1.0]])
                            P = K @ np.concatenate([R, (-R @ C).reshape(3, 1)], 1)
                            H_cands.append(P[:, [0, 1, 3]])
    if not H_cands:
        return None, {"error": "no initial H"}
    # world circle polyline
    ang = np.linspace(0, 2 * np.pi, 240)
    circle_w = np.stack([CIRCLE_C[0] + CIRCLE_R * np.cos(ang),
                         CIRCLE_C[1] + CIRCLE_R * np.sin(ang)], 1)

    def project(H, w):
        p = np.concatenate([w, np.ones((len(w), 1))], 1) @ H.T
        return p[:, :2] / np.clip(p[:, 2:3], 1e-9, None)

    def resid(x):
        H = np.append(x, 1.0).reshape(3, 3)
        rs = []
        for w0, w1, pts in line_data:
            i0, i1 = project(H, np.array([w0]))[0], project(H, np.array([w1]))[0]
            d = i1 - i0
            n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
            rs.append((pts - i0) @ n)
        if circ_pts is not None and len(circ_pts):
            cw = project(H, circle_w)
            from scipy.spatial import cKDTree
            rs.append(cKDTree(cw).query(circ_pts)[0])
        if pt_img:
            pw = project(H, np.array(pt_wld, float))
            rs.append((pw - np.array(pt_img, float)).ravel() * 0.5)
        return np.concatenate(rs)

    def cost_of(H):
        H = H / (H[2, 2] if abs(H[2, 2]) > 1e-12 else 1e-12)
        r = resid(H.reshape(-1)[:8])
        r = np.clip(np.abs(r), 0, 80.0)
        return float(np.sqrt(np.mean(r ** 2)))

    H0 = min(H_cands, key=cost_of)
    x0 = (H0 / H0[2, 2]).reshape(-1)[:8]
    fit = least_squares(resid, x0, loss="soft_l1", f_scale=3.0, max_nfev=400)
    H = np.append(fit.x, 1.0).reshape(3, 3)
    r = resid(fit.x)
    q = {"n_lines": len(line_data),
         "n_circle_pts": 0 if circ_pts is None else len(circ_pts),
         "n_points": len(pt_img),
         "ridge_rms_px": round(float(np.sqrt(np.mean(r ** 2))), 2)}
    return H, q


def camera_from_H(H, wh=(1024, 576)):
    """Recover (C, f) from a ground-plane homography assuming square pixels
    and centered principal point (single-view Zhang with 1 unknown)."""
    W, Hh = wh
    Kinv_cols = np.linalg.inv(H)  # not used; keep signature simple
    # translate principal point to origin
    T = np.array([[1, 0, -W / 2], [0, 1, -Hh / 2], [0, 0, 1.0]])
    G = T @ H
    h1, h2 = G[:, 0], G[:, 1]
    # with K = diag(f,f,1): r1 = K^-1 h1 etc.; orthogonality gives f^2
    num = -(h1[0] * h2[0] + h1[1] * h2[1])
    den = h1[2] * h2[2]
    f2a = num / den if abs(den) > 1e-12 else None
    n2 = (h1[0] ** 2 + h1[1] ** 2) - (h2[0] ** 2 + h2[1] ** 2)
    d2 = h2[2] ** 2 - h1[2] ** 2
    f2b = n2 / d2 if abs(d2) > 1e-9 else None
    cands = [v for v in (f2a, f2b) if v is not None and v > 1e2]
    if not cands:
        return None
    f = float(np.sqrt(np.mean(cands)))
    Kinv = np.diag([1 / f, 1 / f, 1.0])
    r1 = Kinv @ h1
    lam = 1.0 / np.linalg.norm(r1)
    r1 = r1 * lam
    r2 = Kinv @ h2 * lam
    r3 = np.cross(r1, r2)
    t = Kinv @ G[:, 2] * lam
    R = np.stack([r1, r2, r3], 1)
    # orthonormalize
    u, _, vt = np.linalg.svd(R)
    R = u @ vt
    C = -R.T @ t
    return {"C": C, "f": f}


def solve_keyframe_fixedcam(fr, kf, cam, cv2):
    """Fit only (pan, tilt, roll, f) from a known camera centre `cam["C"]`.
    Constraints: named line ridges + optional circle ridge."""
    from scipy.optimize import least_squares
    from scipy.spatial import cKDTree
    line_data = []
    for name, seed in (kf.get("lines") or {}).items():
        r = refine_line(fr, seed, cv2)
        if r is not None:
            line_data.append((np.array(WORLD_LINES[name][0], float),
                              np.array(WORLD_LINES[name][1], float), r[0]))
    circ_pts = None
    if kf.get("circle"):
        circ_pts = circle_ridge_points(fr, kf["circle"], cv2)
    if not line_data and circ_pts is None:
        return None, {"error": "no constraints"}
    ang = np.linspace(0, 2 * np.pi, 240)
    circle_w = np.stack([CIRCLE_C[0] + CIRCLE_R * np.cos(ang),
                         CIRCLE_C[1] + CIRCLE_R * np.sin(ang)], 1)
    Hh, Wd = fr.shape[:2]
    C = np.asarray(cam["C"], float)

    def H_of(x):
        pan, tilt, roll, logf = x
        f = np.exp(logf)
        cp, sp = np.cos(pan), np.sin(pan)
        fwd0 = np.array([cp * np.cos(tilt), sp * np.cos(tilt), -np.sin(tilt)])
        fwd = fwd0 / np.linalg.norm(fwd0)
        right = np.cross(fwd, [0, 0, 1.0])
        if np.linalg.norm(right) < 1e-6:
            right = np.array([1.0, 0, 0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        cr, sr = np.cos(roll), np.sin(roll)
        right2 = cr * right + sr * up
        up2 = -sr * right + cr * up
        R = np.stack([right2, -up2, fwd])
        K = np.array([[f, 0, Wd / 2], [0, f, Hh / 2], [0, 0, 1.0]])
        P = K @ np.concatenate([R, (-R @ C).reshape(3, 1)], 1)
        return P[:, [0, 1, 3]]

    def project(H, w):
        p = np.concatenate([w, np.ones((len(w), 1))], 1) @ H.T
        return p[:, :2] / np.clip(p[:, 2:3], 1e-9, None)

    def resid(x):
        H = H_of(x)
        rs = []
        for w0, w1, pts in line_data:
            i0, i1 = project(H, np.array([w0]))[0], project(H, np.array([w1]))[0]
            d = i1 - i0
            n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
            rs.append((pts - i0) @ n)
        if circ_pts is not None and len(circ_pts):
            cw = project(H, circle_w)
            rs.append(cKDTree(cw).query(circ_pts)[0])
        return np.concatenate(rs)

    best = None
    for pan in np.linspace(-1.2, 1.2, 9):
        for tilt in (0.1, 0.25, 0.45):
            for logf in np.log((900, 1600, 2800, 4500)):
                x0 = np.array([pan, tilt, 0.0, logf])
                r = np.clip(np.abs(resid(x0)), 0, 100)
                c = float(np.sqrt(np.mean(r ** 2)))
                if best is None or c < best[0]:
                    best = (c, x0)
    fit = least_squares(resid, best[1], loss="soft_l1", f_scale=3.0, max_nfev=300)
    H = H_of(fit.x)
    r = resid(fit.x)
    q = {"mode": "fixedcam", "n_lines": len(line_data),
         "n_circle_pts": 0 if circ_pts is None else len(circ_pts),
         "ridge_rms_px": round(float(np.sqrt(np.mean(r ** 2))), 2)}
    return H / H[2, 2], q


def struct_cuts(clip, seg, stride, cv2, thresh=45.0):
    """camera switches the histogram cut detector missed: spikes in mean
    absolute gray difference of consecutive processed frames"""
    from common import frames_of as fo
    prev = None
    cuts = []
    for i, fr in fo(video_path(clip), seg["f0"], seg["f1"], stride):
        g = cv2.resize(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), (128, 72)).astype(np.float32)
        if prev is not None:
            d = float(np.mean(np.abs(g - prev)))
            if d > thresh:
                cuts.append(i)
        prev = g
    return cuts


def visible_template(H, wh=(1024, 576), margin=3):
    """world lines with enough on-screen extent under H -> {name: seed_seg}"""
    W, Hh = wh
    out = {}
    for name, (w0, w1) in WORLD_LINES.items():
        pts = []
        for t in np.linspace(0, 1, 25):
            w = np.array([w0[0] + (w1[0] - w0[0]) * t,
                          w0[1] + (w1[1] - w0[1]) * t, 1.0])
            p = H @ w
            if p[2] <= 1e-6:
                continue
            q = p[:2] / p[2]
            if margin <= q[0] < W - margin and margin <= q[1] < Hh - margin:
                pts.append(q)
        if len(pts) >= 6:
            out[name] = [list(pts[0]), list(pts[-1])]
    return out


def visible_circle(H, wh=(1024, 576)):
    """projected centre-circle ellipse seed if enough of it is on screen"""
    W, Hh = wh
    ang = np.linspace(0, 2 * np.pi, 60)
    pts = []
    for a in ang:
        w = np.array([CIRCLE_C[0] + CIRCLE_R * np.cos(a),
                      CIRCLE_C[1] + CIRCLE_R * np.sin(a), 1.0])
        p = H @ w
        if p[2] <= 1e-6:
            continue
        q = p[:2] / p[2]
        if 0 <= q[0] < W and 0 <= q[1] < Hh:
            pts.append(q)
    if len(pts) < 15:
        return None
    pts = np.array(pts)
    c = pts.mean(0)
    r = pts - c
    return [[float(c[0]), float(c[1])],
            [float(np.percentile(np.abs(r[:, 0]), 90)),
             float(np.percentile(np.abs(r[:, 1]), 90))]]


def reanchor(fr, H, cv2, rms_accept=8.0, move_accept=8.0):
    """template-alignment correction: snap projected pitch lines to ridges,
    LM-refine from H. Returns (H_new, rms) or (None, why)."""
    kf = {"lines": visible_template(H), "points": {}}
    circ = visible_circle(H)
    if circ is not None:
        kf["circle"] = circ
    from scipy.optimize import least_squares
    from scipy.spatial import cKDTree
    line_data = []
    for name, seed in kf["lines"].items():
        r = refine_line(fr, seed, cv2, half=7)
        if r is not None and len(r[0]) >= 12:
            line_data.append((np.array(WORLD_LINES[name][0], float),
                              np.array(WORLD_LINES[name][1], float), r[0]))
    circ_pts = circle_ridge_points(fr, circ, cv2, band=7) if circ else None
    n_c = 0 if circ_pts is None else len(circ_pts)
    weak = len(line_data) < 2 and n_c < 30
    if weak and not line_data and n_c < 15:
        return None, "few-ridges"
    ang = np.linspace(0, 2 * np.pi, 200)
    circle_w = np.stack([CIRCLE_C[0] + CIRCLE_R * np.cos(ang),
                         CIRCLE_C[1] + CIRCLE_R * np.sin(ang)], 1)

    def project(Hm, w):
        p = np.concatenate([w, np.ones((len(w), 1))], 1) @ Hm.T
        return p[:, :2] / np.clip(p[:, 2:3], 1e-9, None)

    def resid(x):
        Hm = np.append(x, 1.0).reshape(3, 3)
        rs = []
        for w0, w1, pts in line_data:
            i0, i1 = project(Hm, np.array([w0]))[0], project(Hm, np.array([w1]))[0]
            d = i1 - i0
            n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
            rs.append((pts - i0) @ n)
        if circ_pts is not None and len(circ_pts):
            rs.append(cKDTree(project(Hm, circle_w)).query(circ_pts)[0])
        return np.concatenate(rs)

    if weak:
        # under-determined view: similarity-only image-space nudge S.H with a
        # stay-close prior; corrects offset/scale drift, leaves the rest to LK
        H0 = H / H[2, 2]

        def resid_w(x):
            tx, ty, ds, dr = x
            c, s = np.cos(dr), np.sin(dr)
            Sm = np.array([[ (1 + ds) * c, -(1 + ds) * s, tx],
                           [ (1 + ds) * s,  (1 + ds) * c, ty],
                           [0, 0, 1.0]])
            base = resid((Sm @ H0).reshape(-1)[:8] / (Sm @ H0)[2, 2])
            prior = np.array([tx / 40.0, ty / 40.0, ds * 8.0, dr * 8.0])
            return np.concatenate([base, prior * np.sqrt(max(len(base), 1))])

        fitw = least_squares(resid_w, np.zeros(4), loss="soft_l1", f_scale=2.5,
                             max_nfev=60)
        tx, ty, ds, dr = fitw.x
        c, s = np.cos(dr), np.sin(dr)
        Sm = np.array([[ (1 + ds) * c, -(1 + ds) * s, tx],
                       [ (1 + ds) * s,  (1 + ds) * c, ty], [0, 0, 1.0]])
        Hn = Sm @ H0
        Hn = Hn / Hn[2, 2]
        r = resid(Hn.reshape(-1)[:8])
    else:
        x0 = (H / H[2, 2]).reshape(-1)[:8]
        fit = least_squares(resid, x0, loss="soft_l1", f_scale=2.5, max_nfev=120)
        Hn = np.append(fit.x, 1.0).reshape(3, 3)
        r = resid(fit.x)
    rms = float(np.sqrt(np.mean(np.minimum(np.abs(r), 50.0) ** 2)))
    if rms > rms_accept:
        return None, f"rms{rms:.0f}"
    # the correction must be a nudge, not a jump
    try:
        c0 = np.linalg.inv(H) @ np.array([512.0, 288.0, 1.0])
        c1 = np.linalg.inv(Hn) @ np.array([512.0, 288.0, 1.0])
        move = np.linalg.norm(c0[:2] / c0[2] - c1[:2] / c1[2])
        if move > move_accept:
            return None, f"jump{move:.0f}m"
    except np.linalg.LinAlgError:
        return None, "singular"
    return Hn, rms


REANCHOR_EVERY = 1   # template-alignment correction every processed frame


def chain_segment(clip, seg, stride, anchors, cv2):
    """anchors: {frame_idx: H}. LK-chain with periodic template re-anchoring."""
    feat_par = dict(maxCorners=400, qualityLevel=0.01, minDistance=8, blockSize=7)
    lk_par = dict(winSize=(21, 21), maxLevel=3,
                  criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    barriers = set(struct_cuts(clip, seg, stride, cv2))
    if barriers:
        print(f"    seg@{seg['f0']}: {len(barriers)} structural cuts (chain barriers)")
    out = {}
    inter = {}
    prev_gray, prev_idx = None, None
    H = None
    since = 0
    n_re, n_refail = 0, 0
    fail_run = 0
    first_anchor = None
    prev_mask = None
    for i, fr in frames_of(video_path(clip), seg["f0"], seg["f1"], stride):
        gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        if i in barriers:
            prev_gray = None
            H = None
        Hi = None
        if prev_gray is not None:
            p0 = cv2.goodFeaturesToTrack(prev_gray, mask=prev_mask, **feat_par)
            Hi = np.eye(3)
            if p0 is not None and len(p0) >= 12:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, p0, None, **lk_par)
                okm = st.reshape(-1) == 1
                if okm.sum() >= 12:
                    Hi2, inl = cv2.findHomography(p0[okm], p1[okm], cv2.RANSAC, 2.0)
                    # a low-inlier homography is worse than assuming the view
                    # held still: identity keeps H recoverable by re-anchoring
                    if Hi2 is not None and inl is not None and inl.sum() >= 15:
                        Hi = Hi2
            inter[i] = (prev_idx, Hi)
        if i in anchors:
            H = anchors[i].copy()
            since = 0
            if first_anchor is None:
                first_anchor = i
            out[i] = (0, H.copy())
        elif H is not None and Hi is not None:
            H = Hi @ H
            since += 1
            if since % REANCHOR_EVERY == 0:
                # drift grows while unverified: the longer the blind stretch,
                # the more the template correction is trusted over the chain
                allow = 6.0 + 0.6 * since
                Hn, why = reanchor(fr, H, cv2, move_accept=allow)
                if Hn is not None:
                    H = Hn
                    since = 0
                    n_re += 1
                else:
                    n_refail += 1
            if H is not None:
                out[i] = (since, H.copy())
        prev_gray, prev_idx = gray, i
        prev_mask = grass_mask(fr, cv2)
    # backward fill before the first anchor (plain inverse chaining, no reanchor)
    if first_anchor is not None:
        H = anchors[first_anchor].copy()
        j = first_anchor
        hops = 0
        for i in sorted((k for k in inter if k <= first_anchor), reverse=True):
            pi, Hi = inter[i]
            if i != j:
                continue
            try:
                H = np.linalg.inv(Hi) @ H
            except np.linalg.LinAlgError:
                break
            hops += 1
            if pi not in out:
                out[pi] = (hops, H.copy())
            j = pi
    print(f"    seg@{seg['f0']}: reanchors ok={n_re} fail={n_refail}")
    # sanity gates
    kept = {}
    for i, (since_c, Hx) in out.items():
        Hn = Hx / (Hx[2, 2] if abs(Hx[2, 2]) > 1e-12 else 1e-12)
        try:
            Hinv = np.linalg.inv(Hn)
        except np.linalg.LinAlgError:
            continue
        c = Hinv @ np.array([512.0, 288.0, 1.0])
        if abs(c[2]) < 1e-9:
            continue
        cw = c[:2] / c[2]
        if not (-60 <= cw[0] <= 165 and -60 <= cw[1] <= 128):
            continue
        p0 = Hn @ np.array([cw[0], cw[1], 1.0])
        p1 = Hn @ np.array([cw[0] + 1.0, cw[1], 1.0])
        if abs(p0[2]) < 1e-9 or abs(p1[2]) < 1e-9:
            continue
        scale = np.linalg.norm(p1[:2] / p1[2] - p0[:2] / p0[2])
        if not (0.5 <= scale <= 200.0):
            continue
        kept[i] = (since_c, Hn)
    return kept


def run(clip):
    import cv2
    seeds = jload(WORK / "calib" / "seeds.json", {})
    spec = seeds.get(clip["id"])
    if not spec:
        print(f"[05] {clip['id']}: no seeds")
        return
    cuts = jload(WORK / "cuts" / f"{clip['id']}.json")
    stride = STRIDE[clip["id"]]
    out = {"frames": {}, "quality": {}}
    cap = cv2.VideoCapture(str(video_path(clip)))
    anchors_by_seg = {}
    cam = None
    kfs = sorted(spec["keyframes"], key=lambda k: bool(k.get("fixedcam")))
    for kf in kfs:
        # snap to the processed-frame lattice of its segment so chaining links
        seg0 = next(s for s in cuts["segments"]
                    if s["f0"] <= kf["frame"] < s["f1"])
        kf["frame"] = seg0["f0"] + round((kf["frame"] - seg0["f0"]) / stride) * stride
        cap.set(cv2.CAP_PROP_POS_FRAMES, kf["frame"])
        ok, fr = cap.read()
        if not ok:
            continue
        if kf.get("fixedcam"):
            if cam is None:
                print(f"[05] {clip['id']} kf@{kf['frame']}: no reference camera yet")
                continue
            H, q = solve_keyframe_fixedcam(fr, kf, cam, cv2)
        elif kf.get("circle") or kf.get("points"):
            H, q = solve_keyframe_lm(fr, kf, cv2)
        else:
            H, q = solve_keyframe(fr, kf["lines"], cv2)
        if H is not None and cam is None and not kf.get("fixedcam"):
            cam = camera_from_H(H)
            if cam is not None:
                print(f"[05] {clip['id']}: camera C={cam['C'].round(1)} f={cam['f']:.0f}")
        print(f"[05] {clip['id']} kf@{kf['frame']}: {q}")
        if H is None:
            continue
        seg = next(s for s in cuts["segments"]
                   if s["f0"] <= kf["frame"] < s["f1"])
        anchors_by_seg.setdefault(seg["f0"], {})[kf["frame"]] = H
        out["quality"][str(kf["frame"])] = q
    cap.release()
    for seg in cuts["segments"]:
        anchors = anchors_by_seg.get(seg["f0"])
        if not anchors:
            continue
        Hs = chain_segment(clip, seg, stride, anchors, cv2)
        for i, (hops, H) in Hs.items():
            out["frames"][str(i)] = [round(float(v), 6) for v in H.reshape(-1)]
            out.setdefault("hops", {})[str(i)] = hops
    jdump(out, WORK / "calib" / f"H_{clip['id']}.json")
    print(f"[05] {clip['id']}: {len(out['frames'])} calibrated frames")


if __name__ == "__main__":
    import sys
    for cid in sys.argv[1:] or [c["id"] for c in CLIPS["clips"]]:
        run(next(c for c in CLIPS["clips"] if c["id"] == cid))
