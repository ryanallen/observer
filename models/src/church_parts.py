"""Modelled parts for the Starry Wisdom church (build_church_clay.py, build_church_cellar.py, the sheets): the open cellar
window and the churchyard railings, built from the references in models/preview/church2/refs/ (board.png) at real
measurements. No primitive stands in for anything: every member has its profile, every edge is bevelled, and the
wear is in the geometry (sags, twists, chips, a broken pane, bent bars).

Units are metres; each builder takes a world matrix M whose X runs along the wall/fence, Y out of it, Z up, origin at
the opening's (or the panel's) bottom centre on the outer face.

Measurements (19th-c. New England practice, and the references):
  cellar window: rough opening 900 x 760 mm in a 620 mm brownstone foundation; plank frame 45 x 110 mm, rebated;
  side-hung casement 818 x 690 mm, stiles 52 x 42, top rail 52, bottom rail 72, glazing bars 22 x 42 with a lamb's
  tongue, two lights wide and three high (about 333 x 166 mm each), 3 mm glass bedded in a 12 mm putty bead;
  two wrought strap hinges 220 x 32 x 5 mm on pintles; a turnbutton. Dressed sill 1150 x 240 x 130 with a weathered
  top and a drip; drafted lintel 1250 x 260 x 200.
  railings: 19 mm square wrought bars at 125 mm centres, 1500 mm clear above the plinth; flat rails 50 x 12 mm top and
  bottom, the bars through them; cast spear heads 105 mm with a collar; standards 38 mm square every panel with
  a cast urn-and-spear finial; plinth (dressed coping) 400 wide, 380 high, its top weathered both ways, the bars leaded
  in; gate posts 300 mm square stone with caps.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

IN = .0254


# ------------------------------------------------------------------ mesh helpers
def _new_ob(name, bm, tag, coll=None, bevel=.0025, seg=2, angle=35):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    ob["tag"] = tag
    if bevel:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width, md.segments, md.limit_method = bevel, seg, "ANGLE"
        md.angle_limit = math.radians(angle)
        md.harden_normals = False
    return ob


def loft(bm, prof, p0, p1, up, M=Matrix.Identity(4), twist=0.0, cap=True):
    """Extrude a closed 2D profile [(u, v)] along p0->p1 (local), u across (side = dir x up), v along up."""
    p0, p1, up = Vector(p0), Vector(p1), Vector(up).normalized()
    d = (p1 - p0).normalized()
    side = d.cross(up).normalized()
    up = side.cross(d).normalized()
    rings = []
    for k, p in enumerate((p0, p1)):
        a = twist * k
        s_, u_ = side * math.cos(a) + up * math.sin(a), up * math.cos(a) - side * math.sin(a)
        rings.append([bm.verts.new(M @ (p + s_ * u + u_ * v)) for u, v in prof])
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[1])
    return rings


def block(bm, x0, y0, z0, x1, y1, z1, M=Matrix.Identity(4), jit=0.0, rng=None):
    """A hexahedron from its bounds, each corner nudged by up to jit (worn, not machined)."""
    r = rng or random
    vs = []
    for x in (x0, x1):
        for y in (y0, y1):
            for z in (z0, z1):
                vs.append(bm.verts.new(M @ Vector((x + r.uniform(-jit, jit), y + r.uniform(-jit, jit), z + r.uniform(-jit, jit)))))
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])
    return vs


def lathe(bm, prof, base, axis_up=Vector((0, 0, 1)), seg=12, M=Matrix.Identity(4)):
    """Turn a profile [(r, z)] about the local Z through base (finials, collars, knuckles)."""
    q = Vector((0, 0, 1)).rotation_difference(axis_up).to_matrix().to_4x4()
    rings = []
    for r, z in prof:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ring.append(bm.verts.new(M @ (Vector(base) + (q @ Vector((r * math.cos(a), r * math.sin(a), z))))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if prof[0][0] > 0:
        bm.faces.new(list(reversed(rings[0])))
    if prof[-1][0] > 0:
        bm.faces.new(rings[-1])


def chips(bm, rng, amount=.004, frac=.25):
    """Knock a few corners: pull some verts in a little (chipped arrises on stone and old wood)."""
    for v in bm.verts:
        if rng.random() < frac:
            v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * amount


# ------------------------------------------------------------------ profiles
def rect_prof(w, h, ch=0.0):
    """A w x h section centred on its axis, its arrises chamfered by ch."""
    a, b = w / 2, h / 2
    if not ch:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [(-a + ch, -b), (a - ch, -b), (a, -b + ch), (a, b - ch), (a - ch, b), (-a + ch, b), (-a, b - ch), (-a, -b + ch)]


def bar_prof(w, t, mould=.006):
    """A glazing bar / sash member seen end on: width w across the glass, depth t; a lamb's tongue on the room side
    and the outside face, a rebate for the glass and putty at the outside."""
    a, m = w / 2, mould
    return [(-a, 0), (a, 0), (a, t * .45), (a - m * .5, t * .62), (a * .45, t), (-a * .45, t), (-a + m * .5, t * .62), (-a, t * .45)]


# ------------------------------------------------------------------ the cellar window
CW_OPEN = (.90, .76)               # rough opening, m


def cellar_window(M, sash_deg=100.0, seed=7, coll=None, broken=True, name="cellar"):
    """The open cellar window in the north foundation. M: world matrix of the opening's bottom centre on the wall's
    outer face (X along the wall to the east, Y out (north), Z up). sash_deg: the casement about its west hinge
    (0 shut, + swung out). Returns {part: object}."""
    rng = random.Random(seed)
    W, H = CW_OPEN
    obs = {}
    # dressed sill: weathered top falling 8 deg outward, a 50 mm projection, a drip groove under the nose, chipped
    bm = bmesh.new()
    sl, sh = 1.15, .13
    # (u, v) = (out of the wall, up): 190 mm back into the reveal, 50 mm proud; the top falls 12 mm to the nose; a drip
    prof = [(-.19, -sh), (.025, -sh), (.025, -sh + .012), (.035, -sh + .012), (.035, -sh), (.05, -sh), (.05, -.012), (-.19, 0.0)]
    loft(bm, prof, (sl / 2, 0, 0), (-sl / 2, 0, 0), (0, 0, 1), M)
    chips(bm, rng, .006, .3)
    obs["sill"] = _new_ob(f"{name}_sill", bm, "foundation", coll, .006, 2)
    # drafted lintel: a plain dressed block with a 30 mm chisel draft round the face and a hairline crack (a notch)
    bm = bmesh.new()
    ll, lh, ld = 1.25, .26, .2
    z0 = H
    # a flat arch of three stones: two springers and a keystone dropped a little below them, 15 mm joints
    for a_, b_, dz in ((-ll / 2, -.2, 0.0), (-.2 + .015, .2 - .015, -.035), (.2, ll / 2, 0.0)):
        rock_block(bm, a_ + .008, z0 + dz, b_ - .008, z0 + lh + (.02 if dz else 0), ld, M @ Matrix.Translation((0, .03, 0)), rng,
                   boss=.04, irr=.015, weather=.05)
    chips(bm, rng, .005, .3)
    obs["lintel"] = _new_ob(f"{name}_lintel", bm, "foundation", coll, .008, 2)
    # the plank frame, rebated for the casement (head, jambs, a sloped timber sill), set 60 mm back in the reveal
    bm = bmesh.new()
    ft, fd, y0 = .045, .11, -.005                                  # the frame at the face, so the casement swings flat back
    block(bm, -W / 2, y0 - fd, .02, -W / 2 + ft, y0, H - .005, M, .002, rng)          # west jamb
    block(bm, W / 2 - ft, y0 - fd, .02, W / 2, y0, H - .005, M, .002, rng)            # east jamb
    block(bm, -W / 2, y0 - fd, H - ft, W / 2, y0, H, M, .002, rng)                 # head
    block(bm, -W / 2, y0 - fd, 0, W / 2, y0 + .01, .03, M, .002, rng)              # timber sill
    obs["frame"] = _new_ob(f"{name}_frame", bm, "cellar_sashwood", coll, .004, 2)
    # the casement: built shut in its own frame (X east from the west hinge, Y out, Z up), then swung about the hinge
    sw, shh = W - 2 * ft - .006, H - ft - .03 - .006
    st, tr, br, gb, t = .052, .052, .072, .022, .042
    hinge = Vector((-W / 2 + ft * .5, y0 + .012, .03 + .003))        # the knuckles stand just proud of the face
    sag = math.radians(rng.uniform(.6, 1.2))                         # the meeting stile has dropped
    R = Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(sash_deg), 4, "Z") @ Matrix.Rotation(-sag, 4, "Y")
    MS = M @ R
    bm = bmesh.new()
    # stiles and rails, moulded (bar_prof), running full length; the glazing bars between
    loft(bm, bar_prof(st, t), (st / 2, 0, 0), (st / 2, 0, shh), (0, -1, 0), MS)                        # hanging stile
    loft(bm, bar_prof(st, t), (sw - st / 2, 0, 0), (sw - st / 2, 0, shh), (0, -1, 0), MS)              # meeting stile
    loft(bm, bar_prof(tr, t), (0, 0, shh - tr / 2), (sw, 0, shh - tr / 2), (0, -1, 0), MS)
    loft(bm, bar_prof(br, t), (0, 0, br / 2), (sw, 0, br / 2), (0, -1, 0), MS)
    loft(bm, bar_prof(gb, t * .9), (sw / 2, 0, br), (sw / 2, 0, shh - tr), (0, -1, 0), MS)              # the upright bar
    lh_ = (shh - tr - br - 2 * gb) / 3
    rows = [br + i * (lh_ + gb) for i in range(4)]
    for i in (1, 2):                                                                                     # cross bars
        z = rows[i] - gb / 2
        loft(bm, bar_prof(gb, t * .9), (st, 0, z), (sw - st, 0, z), (0, -1, 0), MS)
    chips(bm, rng, .0015, .2)
    obs["sash"] = _new_ob(f"{name}_sash", bm, "cellar_sashwood", coll, .003, 2)
    # glass, 3 mm, each light a little out of flat; the lower light by the hinge broken out, shards left in the putty
    bmg, bmp = bmesh.new(), bmesh.new()
    lw = (sw - 2 * st - gb) / 2
    for r_ in range(3):
        for c_ in range(2):
            x0 = st + c_ * (lw + gb) - .004
            z0_ = rows[r_] + (0 if r_ == 0 else gb / 2) - .004
            x1, z1 = x0 + lw + .008, z0_ + lh_ + (gb / 2 if r_ == 0 else 0) + .008 - (gb / 2 if r_ == 2 else 0)
            # putty: a triangular bead round the light on the outside
            for (a, b) in (((x0, z0_), (x1, z0_)), ((x1, z0_), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0_))):
                loft(bmp, [(-.006, 0), (.006, 0), (0, .009)], (a[0], -.012, a[1]), (b[0], -.012, b[1]), (0, 1, 0), MS)
            if broken and (r_, c_) == (0, 0):
                for pts in (((x0, z0_), (x0 + .1, z0_), (x0, z0_ + .14)), ((x1, z1), (x1 - .13, z1), (x1, z1 - .07)),
                            ((x1, z0_), (x1, z0_ + .1), (x1 - .07, z0_ + .02)), ((x0, z1), (x0 + .05, z1), (x0, z1 - .11))):
                    vs = [bmg.verts.new(MS @ Vector((p[0], -.016, p[1]))) for p in pts]
                    vs2 = [bmg.verts.new(MS @ Vector((p[0], -.013, p[1]))) for p in pts]
                    bmg.faces.new(vs)
                    bmg.faces.new(vs2[::-1])
                    for k in range(3):
                        bmg.faces.new((vs[k], vs[(k + 1) % 3], vs2[(k + 1) % 3], vs2[k]))
                continue
            tilt = Matrix.Rotation(rng.uniform(-.01, .01), 4, "X")
            v = [bmg.verts.new(MS @ (tilt @ Vector((x, y, z)))) for y in (-.016, -.013) for (x, z) in ((x0, z0_), (x1, z0_), (x1, z1), (x0, z1))]
            for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                bmg.faces.new([v[i] for i in f])
    obs["glass"] = _new_ob(f"{name}_glass", bmg, "cellar_glass", coll, 0)
    obs["putty"] = _new_ob(f"{name}_putty", bmp, "cellar_putty", coll, 0)
    # ironmongery: two strap hinges with their knuckles on pintles in the jamb, a turnbutton on the east jamb
    bm = bmesh.new()
    for zh in (.11, shh - .11):
        loft(bm, rect_prof(.032, .005, .0012), (0, .0025, zh), (.22, .0025, zh), (0, 1, 0), MS)              # strap on the sash
        lathe(bm, [(.0, -.035), (.009, -.035), (.009, .035), (.0, .035)], (-.006, .008, zh), Vector((0, 0, 1)), 10, MS)
        loft(bm, rect_prof(.03, .006, .0012), (-.006, .008, zh - .02), (-.006, -.08, zh - .02), (0, 0, 1), M @ Matrix.Translation(hinge))
        for k in range(3):                                                                                     # nail heads
            lathe(bm, [(.0, 0), (.006, 0), (.005, .003), (.0, .004)], (.06 + k * .065, .005, zh), Vector((0, 1, 0)), 6, MS)
    tb = Vector((W / 2 - ft / 2, y0 + .004, H * .5))
    lathe(bm, [(.0, 0), (.008, 0), (.008, .012), (.0, .012)], tb, Vector((0, 1, 0)), 8, M)
    loft(bm, rect_prof(.022, .008, .002), tb + Vector((0, .012, -.04)), tb + Vector((0, .012, .05)), (0, 1, 0), M)
    obs["iron"] = _new_ob(f"{name}_iron", bm, "cellar_iron", coll, .0012, 1)
    return obs


def boarded_window(M, w=.9, h=.62, seed=1, coll=None, name="cellar_boarded"):
    """A boarded cellar window: dressed sill and lintel as the open one's, three rough planks nailed across, gapped,
    split at an end, one hanging off true."""
    rng = random.Random(seed)
    obs = {}
    bm = bmesh.new()
    block(bm, -w / 2 - .12, 0, -.12, w / 2 + .12, .17, 0, M, .004, rng)
    chips(bm, rng, .006, .3)
    obs["sill"] = _new_ob(f"{name}_sill", bm, "foundation", coll, .006, 2)
    bm = bmesh.new()
    rock_block(bm, -w / 2 - .16, h, w / 2 + .16, h + .2, .15, M @ Matrix.Translation((0, .03, 0)), rng, boss=.02, irr=.015, weather=.03)
    chips(bm, rng, .005, .3)
    obs["lintel"] = _new_ob(f"{name}_lintel", bm, "foundation", coll, .008, 2)
    bm = bmesh.new()
    for j in range(3):
        z = .06 + j * (h - .1) / 3
        a = rng.uniform(-.05, .05) + (.12 if j == 2 and seed % 2 else 0)
        Mj = M @ Matrix.Translation((rng.uniform(-.02, .02), .035, z + .08)) @ Matrix.Rotation(a, 4, "Y")
        block(bm, -w / 2 - .06, -.012, -.075, w / 2 + .06 - rng.uniform(0, .05), .012, .075, Mj, .004, rng)
    chips(bm, rng, .004, .3)
    obs["boards"] = _new_ob(f"{name}_boards", bm, "cellar_wood", coll, .004, 2)
    return obs


# ------------------------------------------------------------------ the churchyard railings
RAIL = dict(pitch=.125, bar=.019, clear=1.5, rail=(.05, .012), spear=.105, plinth=(.40, .38), standard=.038)


def spear(bm, base, M, h=.105, seed=0):
    """A cast spear head on a bar: a collar, a waisted neck and a four-sided leaf blade."""
    lathe(bm, [(.0, 0), (.014, 0), (.016, .008), (.014, .016), (.009, .02), (.008, .03)], base, Vector((0, 0, 1)), 8, M)
    b = Vector(base) + Vector((0, 0, .03))
    pts = [(0, 0, 0), (.022, 0, .03), (0, 0, h - .03), (-.022, 0, .03), (0, .009, .03), (0, -.009, .03)]
    vs = [bm.verts.new(M @ (b + Vector(p))) for p in pts]
    for f in ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)):
        bm.faces.new([vs[i] for i in f])


def urn_finial(bm, base, M):
    """The standard's cast finial: a bead, an urn and a spear."""
    lathe(bm, [(.0, 0), (.026, 0), (.028, .012), (.02, .02), (.03, .045), (.034, .07), (.024, .095), (.012, .1),
               (.016, .108), (.008, .118), (.0, .12)], base, Vector((0, 0, 1)), 12, M)
    spear(bm, Vector(base) + Vector((0, 0, .118)), M, .13)


def railing_panel(M, length, seed=0, coll=None, name="railing", bent=None, plinth=True, missing=(), lean=0.0):
    """One run of railings between standards, built along +X from its start standard. M: world matrix of the run's
    start at ground on the fence line. bent: None or (index, angle) to push bars apart for the gap. missing: bar indices
    gone. lean: the whole run's lean out of true (rad)."""
    rng = random.Random(seed)
    p = RAIL
    pw, ph = p["plinth"]
    obs = {}
    if plinth:
        bm = bmesh.new()
        # a rock-faced base course (the street face pitched, the back dressed), and on it the dressed coping, 120 mm,
        # weathered both ways from a 40 mm flat with a 20 mm projection and a throat; joints every 0.9-1.25 m
        cz = ph - .12
        x = 0.0
        while x < length - .01:
            l = min(length - x, rng.uniform(.5, .95))
            t_ = cz - .006 - (rng.uniform(.02, .07) if rng.random() < .35 else 0)
            rock_block(bm, x + .01, rng.uniform(0, .02), x + l - .01, t_, pw / 2, M @ Matrix.Translation((0, pw / 2, 0)), rng, boss=.035, irr=.025)
            rock_block(bm, -(x + l - .01), rng.uniform(0, .02), -(x + .01), t_, pw / 2, M @ Matrix.Translation((0, -pw / 2, 0)) @ Matrix.Rotation(math.pi, 4, "Z"), rng, boss=.035, irr=.025)
            if t_ < cz - .03:                                     # a pinning stone in the gap under the coping
                rock_block(bm, x + l * .2, t_ + .006, x + l * .7, cz - .006, pw * .45, M @ Matrix.Translation((0, pw * .45, 0)), rng, boss=.01, irr=.006)
            x += l
        prof = [(-pw / 2 - .04, 0), (pw / 2 + .04, 0), (pw / 2 + .04, .09), (.03, .17), (-.03, .17), (-pw / 2 - .04, .09)]   # a bold coping
        x = 0.0
        while x < length - .01:
            l = min(length - x, rng.uniform(.9, 1.25))
            Mk = M @ Matrix.Translation((0, 0, cz + rng.uniform(-.004, .003))) @ Matrix.Rotation(rng.uniform(-.004, .004), 4, "X")
            loft(bm, prof, (x + .004, 0, 0), (x + l - .004, 0, 0), (0, 0, 1), Mk)
            x += l
        chips(bm, rng, .008, .25)
        obs["plinth"] = _new_ob(f"{name}_plinth", bm, "fence_stone", coll, .01, 2)
    base = ph if plinth else 0.0
    Ml = M @ Matrix.Rotation(lean, 4, "X")
    bm = bmesh.new()
    n = max(2, int(round(length / p["pitch"])))
    rw, rt = p["rail"]
    top = base + p["clear"]
    for z in (base + .1, top - .1):                                       # flat rails, a little sagged mid-run
        sag = rng.uniform(.004, .012)
        loft(bm, rect_prof(rt, rw, .002), (0, 0, z), (length * .5, 0, z - sag), (0, 0, 1), Ml)
        loft(bm, rect_prof(rt, rw, .002), (length * .5, 0, z - sag), (length, 0, z), (0, 0, 1), Ml)
    for i in range(1, n):
        if i in missing:
            continue
        x = i * length / n + rng.uniform(-.004, .004)
        lean_i, dx = 0.0, 0.0
        if bent and abs(i - bent[0]) <= 1 and i != bent[0]:
            lean_i = bent[1] * (1 if i > bent[0] else -1)
        if bent and i == bent[0]:
            continue
        if not lean_i and rng.random() < .2:                         # knocked out of true
            lean_i = rng.uniform(-.025, .025)
        hb = top + rng.uniform(-.006, .006)
        tip = Vector((x + math.sin(lean_i) * (hb - base), rng.uniform(-.004, .004), base + math.cos(lean_i) * (hb - base)))
        bow = Vector((rng.uniform(-.012, .012), rng.uniform(-.015, .015), 0)) if rng.random() < .3 else Vector()
        mid = (Vector((x, 0, base - .02)) + tip) / 2 + bow
        tw = rng.uniform(-.06, .06)
        loft(bm, rect_prof(p["bar"], p["bar"], .0025), (x, 0, base - .02), mid, (0, 1, 0), Ml, twist=tw / 2)
        loft(bm, rect_prof(p["bar"], p["bar"], .0025), mid, tip, (0, 1, 0), Ml, twist=tw / 2)
        if rng.random() < .07:                                       # the spear head snapped off: a jagged stub
            lathe(bm, [(.0, 0), (.011, 0), (.009, .012), (.004, .02), (.0, .016)], tip, Vector((0, 0, 1)), 5, Ml)
        else:
            spear(bm, tip, Ml @ Matrix.Translation(tip) @ Matrix.Rotation(lean_i, 4, "Y") @ Matrix.Translation(-tip), p["spear"])
        r_ = rng.uniform(.015, .021)                                 # rust bloat where the bar is leaded into the coping
        lathe(bm, [(.0, 0), (r_, 0), (r_ * 1.1, .008), (r_ * .8, .02), (.011, .03), (.0, .03)], (x, 0, base), Vector((0, 0, 1)), 6, Ml)
    obs["bars"] = _new_ob(f"{name}_bars", bm, "fence_iron", coll, .0015, 1)
    return obs


def standard(M, seed=0, coll=None, name="railing_std"):
    """A standard (post) of the railings: 38 mm square, its foot leaded into the coping, a raked stay behind, the urn
    finial on top."""
    rng = random.Random(seed)
    p = RAIL
    ph = p["plinth"][1]
    bm = bmesh.new()
    s = p["standard"]
    top = ph + p["clear"] + .05
    loft(bm, rect_prof(s, s, .004), (0, 0, ph - .03), (0, 0, top), (0, 1, 0), M)
    lathe(bm, [(.0, 0), (.04, 0), (.036, .02), (.026, .03), (.0, .03)], (0, 0, ph - .005), Vector((0, 0, 1)), 8, M)    # lead
    urn_finial(bm, (0, 0, top), M)
    loft(bm, rect_prof(.02, .02, .002), (0, -.02, ph + .9), (0, -.55, ph - .02), (1, 0, 0), M)                  # the stay
    obs = {"std": _new_ob(f"{name}", bm, "fence_iron", coll, .002, 1)}
    return obs


def gate_pier(M, seed=0, coll=None, name="gate_pier", h=2.3):
    """A brownstone gate pier: a moulded plinth (a chamfered base and a roll), a rock-faced shaft 450 square in three
    courses, a projecting moulded cap (necking, ovolo, weathered top) and a ball on a short neck."""
    rng = random.Random(seed)
    bm = bmesh.new()
    Mq = M @ Matrix.Rotation(math.pi / 4, 4, "Z")                    # a 4-sided lathe turned 45 deg: square sections
    k2 = math.sqrt(2) / 2                                            # half-side -> lathe radius
    sq = lambda half: half / k2
    lathe(bm, [(.0, 0), (sq(.29), 0), (sq(.29), .26), (sq(.275), .3), (sq(.255), .32), (sq(.262), .345), (sq(.245), .37), (.0, .37)],
          (0, 0, 0), Vector((0, 0, 1)), 4, Mq)
    zc, ztop = .37, h - .34
    hs = (ztop - zc) / 3
    for f in range(4):
        Mf = M @ Matrix.Rotation(f * math.pi / 2, 4, "Z") @ Matrix.Translation((0, .225, 0))
        for c in range(3):
            off = (.04 if (c + f) % 2 else -.04)
            rock_block(bm, -.225 + (0 if off < 0 else .01), zc + c * hs + .008, .225 - (0 if off > 0 else .01), zc + (c + 1) * hs - .008, .225, Mf,
                       rng, boss=.03, irr=.01)
    lathe(bm, [(.0, ztop - .01), (sq(.235), ztop - .01), (sq(.24), ztop + .03), (sq(.255), ztop + .05), (sq(.3), ztop + .12), (sq(.31), ztop + .17),
               (sq(.31), ztop + .2), (sq(.2), ztop + .26), (.0, ztop + .27)], (0, 0, 0), Vector((0, 0, 1)), 4, Mq)
    lathe(bm, [(.0, 0), (.07, 0), (.06, .03), (.05, .05)] + [(.13 * math.sin(math.pi * k / 12), .05 + .13 - .13 * math.cos(math.pi * k / 12)) for k in range(1, 12)]
          + [(.0, .31)], (0, 0, ztop + .26), Vector((0, 0, 1)), 16, M)
    chips(bm, rng, .006, .2)
    return {"pier": _new_ob(f"{name}", bm, "fence_stone", coll, .008, 2)}


def gate_leaf(M, width, seed=0, coll=None, name="gate_leaf", swing=0.0):
    """A gate leaf: a frame of 50 x 12 flats, bars with spear heads at 125, dog bars below, a scroll at the top
    corner; hung on its pier at x = 0. Chained shut by default (swing 0)."""
    rng = random.Random(seed)
    p = RAIL
    Mg = M @ Matrix.Rotation(swing, 4, "Z")
    bm = bmesh.new()
    top = 1.75
    for z in (.08, .5, top - .08):
        loft(bm, rect_prof(.012, .05, .002), (0, 0, z), (width, 0, z), (0, 0, 1), Mg)
    for x in (.02, width - .02):
        loft(bm, rect_prof(.03, .03, .003), (x, 0, .02), (x, 0, top + .02), (0, 1, 0), Mg)
    n = int(round(width / p["pitch"]))
    for i in range(1, n):
        x = i * width / n
        loft(bm, rect_prof(p["bar"], p["bar"], .0025), (x, 0, .08), (x, 0, top), (0, 1, 0), Mg)
        spear(bm, (x, 0, top), Mg, p["spear"])
        if i % 2:
            loft(bm, rect_prof(.012, .012, .002), (x + width / n / 2, 0, .08), (x + width / n / 2, 0, .5), (0, 1, 0), Mg)
    for k in range(14):                                                    # a C-scroll in the top corner
        a0, a1 = k / 14 * 1.6 * math.pi, (k + 1) / 14 * 1.6 * math.pi
        r0, r1 = .16 * (1 - k / 22), .16 * (1 - (k + 1) / 22)
        c = Vector((width - .2, 0, top - .25))
        loft(bm, rect_prof(.012, .02, .002), c + Vector((r0 * math.cos(a0), 0, r0 * math.sin(a0))), c + Vector((r1 * math.cos(a1), 0, r1 * math.sin(a1))), (0, 1, 0), Mg)
    return {"leaf": _new_ob(f"{name}", bm, "fence_iron", coll, .0015, 1)}


# ------------------------------------------------------------------ rock-faced brownstone ashlar (the foundation round the window)
def rock_block(bm_out, x0, z0, x1, z1, depth, M, rng, boss=.045, cuts=None, irr=.012, weather=0.0):
    """One rock-faced block as the mason pitches it: the face a cluster of flat-ish facets left by the pitching tool
    (the lowest of several tilted planes), bulging up to 45 mm out of the joint, falling to the arris all round; the
    arrises chipped; the outline itself a little out of square."""
    bm = bmesh.new()
    j = irr
    vs = block(bm, x0, -depth, z0, x1, 0, z1, Matrix.Identity(4), 0, rng)
    for v in vs:                                                       # out of square
        v.co.x += rng.uniform(-j, j)
        v.co.z += rng.uniform(-j, j)
    front = [f for f in bm.faces if f.calc_center_median().y > -.001]
    wx, wz = x1 - x0, z1 - z0
    nx, nz = cuts or max(6, int(wx / .045)), max(5, int(wz / .045))
    edges = list({e for f in front for e in f.edges})
    # subdivide the front into a grid: cut the edges along x and along z separately
    ex = [e for e in edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-3 * 50 and abs(e.verts[0].co.x - e.verts[1].co.x) > .01]
    ez = [e for e in edges if abs(e.verts[0].co.x - e.verts[1].co.x) < .03 and abs(e.verts[0].co.z - e.verts[1].co.z) > .01]
    bmesh.ops.subdivide_edges(bm, edges=ex, cuts=nx, use_grid_fill=False)
    front = [f for f in bm.faces if f.calc_center_median().y > -.001]
    edges = list({e for f in front for e in f.edges})
    ez = [e for e in edges if abs(e.verts[0].co.x - e.verts[1].co.x) < .03 and abs(e.verts[0].co.z - e.verts[1].co.z) > .01]
    bmesh.ops.subdivide_edges(bm, edges=ez, cuts=nz, use_grid_fill=True)
    planes = []
    for _ in range(rng.randint(6, 11)):                               # many small, gently tilted facets
        px_, pz_ = rng.uniform(x0, x1), rng.uniform(z0, z1)
        planes.append((px_, pz_, boss * rng.uniform(.8, 1.1), rng.uniform(-.2, .2), rng.uniform(-.2, .2)))
    fall = rng.uniform(.035, .07)                                      # how far in from the arris the face rises
    for v in bm.verts:
        if v.co.y < -.001:
            continue
        x, z = v.co.x, v.co.z
        e = min(x - x0, x1 - x, z - z0, z1 - z)
        if e < .004:                                                   # the arris: chipped back here and there
            if rng.random() < .35:
                v.co.y -= rng.uniform(.004, .018)
            continue
        h = min(p[2] + p[3] * (x - p[0]) + p[4] * (z - p[1]) for p in planes)
        h = max(h, boss * .15)
        t = min(1.0, e / fall)
        v.co.y += h * (t * t * (3 - 2 * t)) + rng.uniform(-.0015, .0015)
    if weather:                                                        # a weathered top: falling to the front, pitched, its arris broken
        top = [f for f in bm.faces if f.normal.z > .7 and f.calc_center_median().z > z1 - j - .01 and len(f.verts) == 4]
        if top:                                                        # (only a clean quad: an n-gon fans into a starburst)
            te = list({e for f in top for e in f.edges})
            bmesh.ops.subdivide_edges(bm, edges=te, cuts=max(4, int((x1 - x0) / .05)), use_grid_fill=True)
        tplanes = [(rng.uniform(x0, x1), rng.uniform(-depth, 0), boss * .7 * rng.uniform(.7, 1.1), rng.uniform(-.2, .2), rng.uniform(-.2, .2))
                   for _ in range(rng.randint(5, 9))]
        for v in bm.verts:
            if v.co.z > z1 - j - .004:
                f_ = (v.co.y + depth) / depth
                v.co.z -= weather * f_ + (rng.uniform(0, weather * .5) if f_ > .9 else 0)
                e_ = min(v.co.x - x0, x1 - v.co.x, v.co.y + depth, -v.co.y)
                if e_ > .006:
                    h_ = max(min(p[2] + p[3] * (v.co.x - p[0]) + p[4] * (v.co.y - p[1]) for p in tplanes), boss * .1)
                    t_ = min(1.0, e_ / .05)
                    v.co.z += h_ * t_ * t_ * (3 - 2 * t_) + rng.uniform(-.001, .001)
    bm.normal_update()
    mp = {v: bm_out.verts.new(M @ v.co) for v in bm.verts}
    for f in bm.faces:
        try:
            nf = bm_out.faces.new([mp[v] for v in f.verts])
            nf.smooth = bool((f.calc_center_median().y > -.002 and f.normal.y > .25) or (weather and f.normal.z > .5))   # pitched faces smooth, arrises crisp
        except ValueError:
            pass
    bm.free()


def ashlar(M, x0, x1, z0, z1, depth, holes=(), seed=3, coll=None, name="ashlar", courses=(.32, .24, .36, .28, .3), tag="foundation",
           lens=(.4, 1.15)):
    """Coursed rock-faced ashlar from x0 to x1, z0 to z1 (local), skipping blocks that would cross a hole (x0, z0, x1, z1)."""
    rng = random.Random(seed)
    bm = bmesh.new()
    z, k = z0, 0
    while z < z1 - .02:
        h = min(courses[k % len(courses)] * rng.uniform(.95, 1.05), z1 - z)
        x = x0 - (k % 2) * rng.uniform(.2, .45)
        while x < x1 - .01:
            l = rng.uniform(*lens)
            a, b = max(x, x0), min(x + l, x1)
            hit = [hh for hh in holes if a < hh[2] and b > hh[0] and z < hh[3] and z + h > hh[1]]
            jt = lambda: rng.uniform(.008, .016)                         # joints 16-32 mm, uneven
            top = z + h - jt() - (rng.uniform(0, .03) if rng.random() < .4 else 0)
            if hit:
                hh = hit[0]
                for (aa, bb) in ((a, min(b, hh[0])), (max(a, hh[2]), b)):     # cut the course at the hole's jambs
                    if bb - aa > .08:
                        rock_block(bm, aa + jt(), z + jt(), bb - jt(), top, depth, M, rng)
            elif b - a > .05:
                rock_block(bm, a + jt(), z + jt(), b - jt(), top, depth, M, rng)
            x += l
        z += h
        k += 1
    # the mortar bed behind the joints, 12 mm back from the arrises
    pieces = [(x0, z0, x1, z1)]
    for hx0, hz0, hx1, hz1 in holes:
        nxt = []
        for (a0, c0, a1, c1) in pieces:
            if a0 < hx1 and a1 > hx0 and c0 < hz1 and c1 > hz0:
                nxt += [(a0, c0, hx0, c1), (hx1, c0, a1, c1), (max(a0, hx0), c0, min(a1, hx1), hz0), (max(a0, hx0), hz1, min(a1, hx1), c1)]
            else:
                nxt.append((a0, c0, a1, c1))
        pieces = [q for q in nxt if q[2] - q[0] > .001 and q[3] - q[1] > .001]
    for (a0, c0, a1, c1) in pieces:
        block(bm, a0, -depth, c0, a1, -.07, c1, M)                      # the mortar, raked 70 mm back: deep dark joints
    chips(bm, rng, .004, .15)
    return _new_ob(name, bm, tag, coll, .006, 1)


def rock_course(M, x0, x1, z0, z1, depth, holes=(), seed=5, coll=None, name="rock_course", tag="stone", weather=.06, lens=(.55, 1.0)):
    """One course of big rock-faced blocks with weathered tops (a water table or a plinth): faces out along local +Y."""
    rng = random.Random(seed)
    bm = bmesh.new()
    x = x0
    while x < x1 - .02:
        l = rng.uniform(*lens)
        a, b = x, min(x + l, x1)
        hit = [h for h in holes if a < h[2] and b > h[0]]
        segs = [(a, b)] if not hit else [(a, min(b, hit[0][0])), (max(a, hit[0][2]), b)]
        for aa, bb in segs:
            if bb - aa > .1:
                rock_block(bm, aa + rng.uniform(.008, .015), z0, bb - rng.uniform(.008, .015), z1 - rng.uniform(0, .02), depth, M, rng,
                           boss=.035, irr=.02, weather=weather)
        x += l
    chips(bm, rng, .005, .2)
    return _new_ob(name, bm, tag, coll, .006, 1)
