# Camera fit for the FRP clips, shared by mech_frp.py (to score scene
# orientations) and mech_frp_render.py (to place anim.py's camera). numpy only,
# so it runs under py -3 and inside Blender.
#
# anim.py (via common.camera) fits atom CENTRES with a 1.08 margin, which left
# 0-7 px between a sphere or a radical's ember and the frame edge. This fit pads
# every atom by its drawn ball-and-stick radius (anim.py BS) and every radical by
# its ember and halo (drawn 1.0 A out along the orbital, halo radius 0.62 A), keeps
# MARGIN_PX clear on every side over the whole --orbit sweep, and centres the
# frame on the projected extents rather than the 3D bounding box.
import numpy as np

CAM = np.array([0.32, -1.0, 0.18])       # anim.py's camera direction
RAD = {"H": 0.20, "C": 0.30, "N": 0.30, "O": 0.30}   # anim.py ball-and-stick radii (BS)
EMBER_OUT, HALO = 1.0, 0.67
MARGIN_PX = 64

def ember_dir(st, i):
    """anim.py orbital_dir at the state's own geometry (bond-list order matters)."""
    P = lambda j: np.array(st["atoms"][j][1:4], float)
    nb = [P(b if a == i else a) - P(i) for a, b, _ in st["bonds"] if i in (a, b)]
    if not nb: return np.array([0, 0, 1.0])
    s = sum(v / np.linalg.norm(v) for v in nb)
    if len(nb) >= 2:
        n = np.cross(nb[0], nb[1])
        if np.linalg.norm(n) > 1e-6 and np.linalg.norm(s) < 0.6: return n / np.linalg.norm(n)
    return -s / np.linalg.norm(s) if np.linalg.norm(s) > 1e-6 else np.array([0, 0, 1.0])

def pads(states):
    """Every drawn object as (centre, radius): atoms of every state, plus embers."""
    X, r = [], []
    for st in states:
        for v in st["atoms"].values():
            X.append(v[1:4]); r.append(RAD.get(v[0], 0.30))
        for i in st["radicals"]:
            X.append(np.array(st["atoms"][i][1:4], float) + EMBER_OUT * ember_dir(st, i)); r.append(HALO)
    return np.array(X, float), np.array(r, float)

def basis(d):
    d = d / np.linalg.norm(d)
    right = np.cross(-d, [0, 0, 1.0]); right /= np.linalg.norm(right)
    return right, np.cross(right, -d), d

def rotz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])

def fit(X, r, d0=CAM, orbit=0.0, W=1280, H=720, lens=40, margin_px=MARGIN_PX):
    """Return (centre, distance, px per angstrom at the centre)."""
    tan_h = 18.0 / lens; tan_v = tan_h * H / W
    c3 = (X.min(0) + X.max(0)) / 2
    d0 = np.asarray(d0, float) / np.linalg.norm(d0)
    right, up, d = basis(d0)
    xs, ys = (X - c3) @ right, (X - c3) @ up
    centre = c3 + right * ((xs + r).max() + (xs - r).min()) / 2 + up * ((ys + r).max() + (ys - r).min()) / 2
    fx, fy = tan_h * (1 - 2 * margin_px / W), tan_v * (1 - 2 * margin_px / H)
    def distance(centre):
        dist = 0.0
        for k in np.linspace(-0.5, 0.5, 5):                 # anim.py orbits about z by orbit*(t-0.5)
            right, up, d = basis(rotz(np.radians(orbit) * k) @ d0)
            V = X - centre; x, y, z = V @ right, V @ up, V @ d
            dist = max(dist, np.max((np.abs(x) + r) / fx + z + r), np.max((np.abs(y) + r) / fy + z + r))
        return dist
    for _ in range(4):                                       # centre the PERSPECTIVE extents (near atoms look bigger)
        dist = distance(centre)
        right, up, d = basis(d0)
        V = X - centre; x, y, z = V @ right, V @ up, V @ d; depth = dist - z
        cx = ((x + r) / depth).max() + ((x - r) / depth).min(); cy = ((y + r) / depth).max() + ((y - r) / depth).min()
        centre = centre + (right * cx + up * cy) / 2 * dist
    dist = distance(centre)
    return centre, dist, (W / 2) / (tan_h * dist)

if __name__ == "__main__":   # self-check: a 10 A line across the view keeps exactly the margin
    X = np.array([[-5, 0, 0], [5, 0, 0.0]]); r = np.array([0.5, 0.5])
    c, dist, s = fit(X, r, d0=np.array([0, -1.0, 0]))
    assert abs(c[0]) < 1e-9 and abs((5.5 * s) - (640 - MARGIN_PX)) < 0.5 * s, (c, dist, s)
    print("ok", round(dist, 2), round(s, 1), "px/A")
