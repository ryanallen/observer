"""The modelled pieces of the church inside (build_churchin.py), at real measurements, each a function that builds one
piece at the origin under an empty and returns it. Exec'd into a build script's globals: needs link, mesh_ob, prism,
lathe, cyl, curve, empty, bevel, arch_pts, G/g (the material groups) from build_churchin.py.

Measurements (metres) from the references in models/preview/churchin/refs/:
  pew        seat 0.44 high, 0.40 deep, back top 0.92, book rest 0.80, kneeler 0.16; row pitch 0.95; ends 0.065 oak
             with a poppyhead rising to 1.08
  altar      1.04 high to the mensa top, 2.4 long, 0.85 deep, a 0.10 mensa with a chamfered edge; three cusped panels
  ankh       1.60 high: the loop 0.52 high x 0.40 wide, the arms 0.92 across flaring to 0.17 at the tips, the stem
             flaring from 0.11 to 0.22 at the foot, 0.07 thick, on a two-step base
  bookcase   3.10 high, 0.38 deep, bays 0.95-1.25 wide, shelves 0.025 thick with a rounded nosing, an ogee cornice
  books      octavo 0.23 x 0.15, quarto 0.30 x 0.24, folio 0.40 x 0.27; boards 3-4 mm proud of the text block; rounded
             spines with four raised bands
  ledger     0.40 x 0.27 x 0.075, brass corner pieces and a strap clasp
  stair      1.90 m across the drum, newel 0.24, 18 treads a turn rising 0.19, 0.03 nosing
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def _sweep(name, prof, L, axis="y", tag="room", smooth=False):
    """A 2D profile (a, b) swept straight L long along axis. axis 'y': profile in (x, z), from y -L/2 to L/2."""
    bm = bmesh.new()
    def P(a, b, d):
        return {"y": (a, d, b), "x": (d, a, b), "z": (a, b, d)}[axis]
    f0 = [bm.verts.new(P(a, b, -L / 2)) for a, b in prof]
    f1 = [bm.verts.new(P(a, b, L / 2)) for a, b in prof]
    n = len(prof)
    bm.faces.new(f0)
    bm.faces.new(list(reversed(f1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f0[i], f0[j], f1[j], f1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = link(bpy.data.objects.new(name, me), tag)            # noqa: F821
    return ob


def _round_rect(w, h, r, n=4, cx=0.0, cy=0.0):
    pts = []
    for (sx, sy, a0) in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ccx, ccy = cx + sx * (w / 2 - r), cy + sy * (h / 2 - r)
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def _box(name, x0, y0, z0, x1, y1, z1, bev=.003, seg=2, tag="room"):
    ob = cube(name, x0, y0, z0, x1, y1, z1, tag)              # noqa: F821
    if bev:
        bevel(ob, bev, seg)                                    # noqa: F821
    return ob


def _par(ob, root, grp):
    g(grp, ob)                                                # noqa: F821
    ob.parent = root
    return ob


def _curve2d(name, splines, extrude, bev, tag="room"):
    """A flat filled 2D curve (outer outline and holes, each a list of (x, y)) in the XY plane, extruded +-extrude with a
    rounded bevel: an object with soft, cast-looking edges."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = extrude, bev, 3
    for pts in splines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p_, q in zip(sp.points, pts):
            p_.co = (q[0], q[1], 0, 1)
        sp.use_cyclic_u = True
    return link(bpy.data.objects.new(name, cu), tag)          # noqa: F821


# ------------------------------------------------------------------ the pew
def make_pew(name, L):
    """A Victorian oak pew L long (along y), facing -x (to the altar): moulded seat with a rounded front, a panelled back
    with a capping rail, a book rest behind, a padded kneeler, and two shaped ends with poppyheads."""
    root = empty(name, (0, 0, 0), "pew")                      # noqa: F821
    T = .065
    Li = L - 2 * T
    # the seat: 30 mm board with a bull-nosed front edge, on two bearers
    seat = [(-.20, .425), (.20, .425), (.20, .455)] + [(-.20 + .015 * math.cos(a), .44 + .015 * math.sin(a)) for a in [math.radians(d) for d in range(90, 271, 30)]]
    seat = [(-.20, .425), (.20, .425), (.20, .455), (-.185, .455)] + [(-.185 - .015 * math.sin(math.radians(d)), .44 + .015 * math.cos(math.radians(d))) for d in range(0, 181, 30)][1:]
    _par(_sweep(f"{name}_seat", seat, Li), root, "oak")
    _par(_box(f"{name}_apron", -.17, -Li / 2, .36, -.15, Li / 2, .425, .004), root, "oak")
    # the back: raked 8 degrees, a bottom rail, vertical boards with beads, a capping rail moulded on top
    back = empty(f"{name}_backframe", (.19, 0, .455), "node", root)   # noqa: F821
    back.rotation_euler.y = math.radians(-8)
    _par(_box(f"{name}_back_low", -.012, -Li / 2, 0, .012, Li / 2, .08, .004), back, "oak")
    nb = max(3, int(Li / .16))
    for k in range(nb):
        y0 = -Li / 2 + Li * k / nb
        _par(_box(f"{name}_back_bd_{k}", -.009, y0 + .002, .08, .009, y0 + Li / nb - .002, .42, .003), back, "oak")
    cap = [(-.03, .42), (.04, .42), (.04, .43), (.032, .436), (.036, .446), (.03, .455)] +           [(.03 * math.cos(math.radians(d)), .455 + .016 * math.sin(math.radians(d))) for d in range(0, 181, 20)] +           [(-.03, .455), (-.036, .446), (-.032, .436), (-.04, .43), (-.04, .42)]
    _par(_sweep(f"{name}_cap", cap, Li), back, "oak")
    # the book rest on the back of the pew in front: it hangs off this pew's back, facing +x (the row behind)
    rest = [(.235, .76), (.35, .79), (.355, .805), (.235, .785)]
    _par(_sweep(f"{name}_rest", rest, Li), root, "oak")
    _par(_box(f"{name}_rest_lip", .345, -Li / 2, .79, .36, Li / 2, .83, .003), root, "oak")
    for k in range(int(Li / .9) + 1):                          # its brackets
        yb = -Li / 2 + .05 + k * (Li - .1) / max(1, int(Li / .9))
        _par(prism(f"{name}_rest_br_{k}", [(.235, .62), (.235, .78), (.34, .79)], "y", yb, .022), root, "oak")
    # the kneeler: a padded board on two blocks, in front (west)
    kn = _round_rect(.17, .07, .025, 3, -.53, .13)
    _par(_sweep(f"{name}_kneel", kn, Li - .06, smooth=True), root, "cloth_red")
    _par(_box(f"{name}_kneel_board", -.62, -Li / 2 + .02, .06, -.44, Li / 2 - .02, .095, .004), root, "oak")
    # the ends: a shaped board with a poppyhead (three lobes on a neck), a sunk panel and a chamfered edge
    end = [(-.30, 0), (.31, 0), (.31, .06), (.27, .08), (.27, .93)]
    for a in range(0, 181, 15):                                # the poppyhead's round crown
        r_ = .09
        end.append((.18 + r_ * math.cos(math.radians(a)), .99 + r_ * .9 * math.sin(math.radians(a))))
    end += [(.09, .99), (.065, .93), (.04, .80), (-.12, .76), (-.22, .74), (-.28, .70), (-.30, .62)]
    poppy = []
    for k_, (cx_, cz_, r_) in enumerate(((.18, 1.12, .035), (.135, 1.08, .03), (.225, 1.08, .03))):
        poppy.append((cx_, cz_, r_))
    for e, yy in enumerate((-L / 2 + T / 2, L / 2 - T / 2)):
        pe = prism(f"{name}_end_{e}", end, "y", yy, T)          # noqa: F821
        bevel(pe, .008, 2)                                     # noqa: F821
        _par(pe, root, "oak")
        sgn = 1 if e else -1
        # the sunk panel on the outer face: a raised frame round it (four mouldings)
        for k_, (a0, b0, a1, b1) in enumerate(((-.24, .1, .22, .13), (-.24, .5, .22, .53), (-.24, .1, -.21, .53), (.19, .1, .22, .53))):
            _par(_box(f"{name}_end_{e}_mould_{k_}", a0, yy + sgn * T / 2, b0, a1, yy + sgn * (T / 2 + .012), b1, .004), root, "oak")
        # the finial: a carved foliate poppyhead (as pew_4, pew_5): a bud of four leaves swelling from a moulded collar,
        # each leaf lobed and turned over at its tip, twisting as it rises to a point
        fi = foliate(f"{name}_finial_{e}", .32, .22)
        fi.location = (.18, yy, 1.05)
        _par(fi, root, "oak")
        _par(_box(f"{name}_collar_{e}", .12, yy - T * .55, 1.03, .24, yy + T * .55, 1.065, .008), root, "oak")
        # the sunk trefoil-headed panel on the outer face (its frame proud round the cusped opening)
        a0_, a1_, zs_ = -.22, .2, .42
        rr = (a1_ - a0_) * .28
        hd = cusped([(a0_ + rr, zs_, rr), ((a0_ + a1_) / 2, zs_ + rr * 1.05, rr), (a1_ - rr, zs_, rr)], ((a0_ + a1_) / 2, zs_), 30)
        h2 = len(hd) // 2
        for j, poly in enumerate(([(a0_ - .03, .12), (a0_, .12)] + hd[:h2 + 1] + [((a0_ + a1_) / 2, .72), (a0_ - .03, .66)],
                                  [((a0_ + a1_) / 2, .72)] + hd[h2:] + [(a1_, .12), (a1_ + .03, .12), (a1_ + .03, .74)])):
            f_ = prism(f"{name}_endframe_{e}_{j}", poly, "y", yy + sgn * (T / 2 + .006), .012)   # noqa: F821
            bevel(f_, .003, 1)                                 # noqa: F821
            _par(f_, root, "oak")
    return root


def foliate(name, Hf, Wf, lobes=4, rings=22, seg=48):
    """A carved foliate finial Hf tall, Wf across: rings whose radius swells and narrows up the height, cut into `lobes`
    leaves by a sharp angular modulation (the gaps between leaves deep, the leaves' own ribs and serrations shallow), the
    whole twisting as it rises; the leaf tips turn out near the top."""
    bm = bmesh.new()
    rows = []
    for i in range(rings + 1):
        t = i / rings
        prof = (math.sin(math.pi * min(1, t * 1.15)) ** .8) * (1 - t) ** .35 * .5 + .5 * (1 - t) ** 1.6 * (1 - math.exp(-t * 12))
        r0 = Wf / 2 * max(.04, prof)
        tw = t * 1.1
        row = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            ph = (a * lobes / (2 * math.pi) + tw) % 1.0
            leaf = 1 - abs(ph - .5) * 2                        # 0 in the gap between leaves, 1 on a leaf's rib
            lobe = .62 + .38 * leaf ** .5
            serr = 1 + .06 * math.sin(a * lobes * 5 + t * 30) * leaf
            curl = 1 + .35 * math.exp(-((t - .72) / .1) ** 2) * leaf ** 3     # the tips turned out
            r = r0 * lobe * serr * curl
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), Hf * t)))
        rows.append(row)
    for ra, rb in zip(rows, rows[1:]):
        for j in range(seg):
            k = (j + 1) % seg
            bm.faces.new((ra[j], ra[k], rb[k], rb[j]))
    top = bm.verts.new((0, 0, Hf * 1.02))
    for j in range(seg):
        bm.faces.new((rows[-1][j], rows[-1][(j + 1) % seg], top))
    bm.faces.new(list(reversed(rows[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))                  # noqa: F821
    ob.scale = (1, .62, 1)                                      # flattened to the end board's thickness, as carved
    return ob


def _ball_mesh(name, r, seg=14):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    return me


# ------------------------------------------------------------------ books
def make_book(name, H, Wd, T, grp="books", ang=0.0, bands=4, open_=0.0, corners=False, clasp=False, cover_grp=None):
    """A bound book standing on its tail at the origin: spine facing +x, fore-edge to -x, boards in the y faces.
    H tall, Wd deep (spine to fore-edge), T thick. open_ 0 shut to 1 lying open flat (boards swung about the spine).
    Boards 3.5 mm thick, 3 mm proud of the text block on three sides; a rounded spine with raised bands."""
    root = empty(name, (0, 0, 0), "node")                     # noqa: F821
    bt, sq = min(.0035, T * .12), .003
    tb = T - 2 * bt                                            # the text block's thickness
    cg = cover_grp or grp
    # the text block, in two halves (one with each board, so the book opens at its middle); its fore-edge a little
    # concave (the round of the spine pushes it in), the spine side convex
    halves = []
    nfe = 6
    for s_ in (-1, 1):
        ys = [s_ * tb / 2 * i / nfe for i in range(nfe + 1)]
        prof = [(-Wd + sq + .004 * math.cos(math.pi * y / tb), y) for y in ys]
        prof += [(-.006 - .004 * math.cos(math.pi * y / tb), y) for y in reversed(ys)]
        blk = _sweep(f"{name}_block_{'ab'[s_ > 0]}", prof, H - 2 * sq, "z")
        blk.location.z = H / 2
        halves.append(blk)
    # the spine: a curved leather back, bands raised across it
    sp_prof = []
    for i in range(13):
        a = math.pi * (i / 12 - .5)
        sp_prof.append((-.004 + .006 * math.cos(a) + (T * .18) * math.cos(a), (T / 2) * math.sin(a)))
    for i in range(12, -1, -1):
        a = math.pi * (i / 12 - .5)
        sp_prof.append((-.004 + .006 * math.cos(a) + (T * .18 - .0025) * math.cos(a), (T / 2 - .0025) * math.sin(a)))
    spn = _sweep(f"{name}_spine", sp_prof, H, "z", smooth=True)
    spn.location.z = H / 2
    _par(spn, root, cg)
    for k in range(bands):
        z = H * (.2 + .6 * k / max(1, bands - 1))
        bd = []
        for i in range(13):
            a = math.pi * (i / 12 - .5)
            bd.append((-.004 + (T * .18 + .009) * math.cos(a), (T / 2 + .0015) * math.sin(a)))
        for i in range(12, -1, -1):
            a = math.pi * (i / 12 - .5)
            bd.append((-.004 + (T * .18 + .002) * math.cos(a), (T / 2 - .001) * math.sin(a)))
        bb = _sweep(f"{name}_band_{k}", bd, .006, "z", smooth=True)
        bb.location.z = z
        _par(bb, root, cg)
    # the boards, hinged at the spine's edges, swung open about the joint
    for s in (-1, 1):
        hinge = empty(f"{name}_hinge_{'ab'[s > 0]}", (-.004, s * (T / 2 - bt / 2), 0), "node", root)   # noqa: F821
        bd_ = _box(f"{name}_board_{'ab'[s > 0]}", -Wd, -bt / 2, 0, 0, bt / 2, H, .0012, 2)
        _par(bd_, hinge, cg)
        blk = halves[0 if s < 0 else 1]
        g("paper", blk)                                        # noqa: F821
        blk.parent = hinge
        blk.location = (.004, -s * (T / 2 - bt / 2), H / 2)
        hinge.rotation_euler.z = -s * math.radians(90 * open_ * (1 if s > 0 else 1))
        if corners:                                            # brass corner pieces folded over the fore-edge corners
            for top in (False, True):
                zc = H if top else 0.0
                dz = -.045 if top else .045
                c = mesh_ob(f"{name}_corner_{'ab'[s > 0]}_{int(top)}",                                    # noqa: F821
                            [(-Wd - .0015, -bt / 2 - .0012, zc), (-Wd + .045, -bt / 2 - .0012, zc), (-Wd - .0015, -bt / 2 - .0012, zc + dz),
                             (-Wd - .0015, bt / 2 + .0012, zc), (-Wd + .045, bt / 2 + .0012, zc), (-Wd - .0015, bt / 2 + .0012, zc + dz)],
                            [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
                _par(c, hinge, "brass")
    if clasp:
        cl = _box(f"{name}_clasp", -Wd - .006, -T / 2 - .002, H / 2 - .02, -Wd + .03, T / 2 + .002, H / 2 + .02, .002)
        _par(cl, root, "brass")
        cl.hide_render = open_ > 0
    root.rotation_euler.x = ang
    return root


# ------------------------------------------------------------------ the ankh
def make_ankh(name, Hh=1.6, thick=.07):
    """The ankh, cast and gilt: a teardrop loop over a cross bar whose arms flare to the tips, and a stem flaring to the
    foot, all with rounded edges, standing on a two-step moulded base. Faces +x (east, to the nave)."""
    root = empty(name, (0, 0, 0), "node")                     # noqa: F821
    base_h = .25
    sc_ = Hh / 1.6
    def S(p):
        return (p[0] * sc_, p[1] * sc_)
    bar_z, bar_h = 1.02, .12                                   # the bar's bottom and its height at the middle
    top = bar_z + bar_h
    # the loop: a teardrop, narrow at its foot where it meets the bar, 0.40 wide, 0.54 high
    def tear(w, h, z0, n=48):
        pts = []
        for i in range(n):
            t = 2 * math.pi * i / n                            # from the bottom, anticlockwise
            y = -math.cos(t)
            x = w / 2 * math.sin(t) * ((.5 + .5 * ((y + 1) / 1.3) ** .7) if y < .3 else 1.0)
            pts.append((x, z0 + h / 2 + h / 2 * y))
        return pts
    outer = tear(.40, .56, top - .05)
    inner = tear(.24, .38, top + .045)
    # one outline round the whole silhouette: up the stem's left, out along the left arm, round the loop over the top,
    # back along the right arm, down the stem's right (the loop's outer above the bar's top only)
    sil = [(-.11, 0), (-.075, .25), (-.058, bar_z - .02), (-.10, bar_z), (-.40, bar_z + .012), (-.46, bar_z - .035), (-.465, top + .035),
           (-.40, top - .012), (-.12, top)]
    loop_pts = [p for p in outer if p[1] > top + .005]
    left = [p for p in loop_pts if p[0] < 0]
    right = [p for p in loop_pts if p[0] >= 0]
    left.sort(key=lambda p: p[1])
    right.sort(key=lambda p: -p[1])
    sil += left + right
    sil += [(.12, top), (.40, top - .012), (.465, top + .035), (.46, bar_z - .035), (.40, bar_z + .012), (.10, bar_z), (.058, bar_z - .02), (.075, .25), (.11, 0)]
    thick = .085
    c = _curve2d(f"{name}_cast", [[S(p) for p in sil], [S(p) for p in inner]], thick / 2 - .026, .026)
    c.data.bevel_resolution = 5
    parts = [c]
    # a raised bead round the border on both faces, set in from the edge, and round the loop's eye
    for side in (-1, 1):
        for k_, sp in enumerate((sil, inner)):
            bd = bpy.data.curves.new(f"{name}_bead_{side}_{k_}", "CURVE")
            bd.dimensions = "2D"
            bd.fill_mode = "NONE"
            bd.bevel_depth, bd.bevel_resolution = .009, 3
            bd.offset = -.038 if k_ == 0 else .03
            spl = bd.splines.new("POLY")
            spl.points.add(len(sp) - 1)
            for p_, q in zip(spl.points, sp):
                q2 = S(q)
                p_.co = (q2[0], q2[1], 0, 1)
            spl.use_cyclic_u = True
            bo = link(bpy.data.objects.new(f"{name}_bead_{side}_{k_}", bd))   # noqa: F821
            bo.location.z = side * thick / 2
            parts.append(bo)
    # relief glyphs down the stem and across the arms, on both faces: angular strokes like the cipher's
    import random as _r
    rg = _r.Random(7)
    def glyph(cx, cy, sz):
        pts = []
        for _ in range(rg.choice((2, 3))):
            a_ = (cx + rg.uniform(-.4, .4) * sz, cy + rg.uniform(-.5, .5) * sz)
            b_ = (cx + rg.uniform(-.4, .4) * sz, cy + rg.uniform(-.5, .5) * sz)
            m_ = ((a_[0] + b_[0]) / 2 + rg.uniform(-.25, .25) * sz, (a_[1] + b_[1]) / 2 + rg.uniform(-.25, .25) * sz)
            pts.append([a_, m_, b_])
        return pts
    spots = [(0, z_) for z_ in [.14 + .085 * i for i in range(10)]] + [(x_, bar_z + bar_h / 2) for x_ in (-.36, -.28, -.2, .2, .28, .36)]
    for side in (-1, 1):
        for gi, (gx, gy) in enumerate(spots):
            for si_, st_ in enumerate(glyph(gx, gy, .075 if gy < bar_z else .07)):
                cu_ = curve(f"{name}_glyph_{side}_{gi}_{si_}", [(S(q)[0], S(q)[1], side * (thick / 2 - .001)) for q in st_], .007)   # noqa: F821
                cu_.data.bevel_resolution = 1
                parts.append(cu_)
    for o_ in parts:
        o_.rotation_euler = (math.radians(90), 0, math.radians(90))         # the curve's XY to the world's YZ, facing +x
        o_.location = (o_.location.z, 0, base_h)                          # local z (a face's offset) is the world's x
        _par(o_, root, "brass")
    # the base: a moulded plinth on four turned bun feet, a moulded step on it, a cavetto collar for the foot
    for k, (w, d, prof) in enumerate(((.62, .36, [(.36, 0), (.36, .03), (.34, .045), (.34, .075), (.32, .085), (.29, .1), (.27, .11), (0, .11)]),
                                      (.44, .26, [(.36, 0), (.36, .025), (.33, .04), (.33, .06), (.3, .075), (.26, .09), (0, .09)]))):
        z0_ = .05 if k == 0 else .16
        b = lathe(f"{name}_base_{k}", prof, (0, 0, z0_), (0, 0, z0_ + 1), 4, smooth=False)   # noqa: F821
        b.data.transform(Matrix.Rotation(math.radians(45), 4, "Z"))
        b.data.transform(Matrix.Diagonal((d / (.36 * math.sqrt(2)), w / (.36 * math.sqrt(2)), 1, 1)))
        bevel(b, .004, 2)                                      # noqa: F821
        _par(b, root, "brass")
    for k, (fx, fy) in enumerate(((-.14, -.26), (.14, -.26), (-.14, .26), (.14, .26))):
        ft = lathe(f"{name}_foot_{k}", [(0, 0), (.03, 0), (.045, .015), (.05, .03), (.04, .045), (.03, .05), (.035, .055), (0, .055)], (fx, fy, 0), (fx, fy, 1), 14)   # noqa: F821
        _par(ft, root, "brass")
    return root


def cusped(circles, centre, n=40):
    """The outline of a union of circles (a trefoil or quatrefoil head) seen from `centre`, left to right over the top:
    for each direction the farthest point still inside a circle, so the cusps come out sharp where the lobes meet."""
    cx, cz = centre
    out = []
    for i in range(n + 1):
        th = math.pi * (1 - i / n)
        dx, dz = math.cos(th), math.sin(th)
        best = 0.0
        for (ux, uz, r) in circles:
            # the far intersection of the ray with this circle
            fx, fz = cx - ux, cz - uz
            b_ = fx * dx + fz * dz
            c_ = fx * fx + fz * fz - r * r
            disc = b_ * b_ - c_
            if disc >= 0:
                t = -b_ + math.sqrt(disc)
                if t > best:
                    best = t
        out.append((cx + dx * best, cz + dz * best))
    return out


# ------------------------------------------------------------------ the altar
def make_altar(name, L=2.4, D=.85, Hh=1.04):
    """A stone altar: a moulded plinth, a front of three cusped (trefoil-headed) sunk panels between shafts, a mensa
    0.10 thick with a chamfered edge. Front faces +x."""
    root = empty(name, (0, 0, 0), "node")                     # noqa: F821
    m = .1
    plinth = [(-D / 2 - .06, 0), (D / 2 + .06, 0), (D / 2 + .06, .08), (D / 2 + .03, .11), (D / 2, .14), (-D / 2, .14), (-D / 2 - .03, .11), (-D / 2 - .06, .08)]
    _par(_sweep(f"{name}_plinth", plinth, L + .12, "y"), root, "stone")
    _par(_box(f"{name}_body", -D / 2, -L / 2, .14, D / 2, L / 2, Hh - m, .006), root, "stone")
    mensa = [(-D / 2 - .06, Hh - m), (D / 2 + .03, Hh - m), (D / 2 + .07, Hh - m + .04), (D / 2 + .07, Hh), (-D / 2 - .06, Hh)]
    _par(_sweep(f"{name}_mensa", mensa, L + .14, "y"), root, "stone")
    # the front: three panels, each a sunk trefoil-headed arch with a shaft between
    pw = (L - .2) / 3
    for k in range(3):
        y0 = -L / 2 + .1 + k * pw
        a0, a1 = y0 + .07, y0 + pw - .07
        zs = .62
        w = a1 - a0
        r_ = w * .28
        circles = [(a0 + r_, zs, r_), ((a0 + a1) / 2, zs + r_ * 1.05, r_), (a1 - r_, zs, r_)]
        head = cusped(circles, ((a0 + a1) / 2, zs), 40)
        # the panel's face set back 30 mm; a frame standing proud round it whose inner edge is the cusped trefoil
        top_ = Hh - m - .06
        back = prism(f"{name}_panel_{k}", [(a0, .26), (a1, .26), (a1, top_), (a0, top_)], "x", D / 2 - .02, .02)   # noqa: F821
        _par(back, root, "stone")
        h2 = len(head) // 2
        fl = [(a0 - .03, .26), (a0, .26)] + head[:h2 + 1] + [((a0 + a1) / 2, top_ + .02), (a0 - .03, top_ + .02)]
        fr_ = [((a0 + a1) / 2, top_ + .02)] + head[h2:] + [(a1, .26), (a1 + .03, .26), (a1 + .03, top_ + .02)]
        for j, poly in enumerate((fl, fr_)):
            f_ = prism(f"{name}_frame_{k}_{j}", poly, "x", D / 2 + .005, .05)   # noqa: F821
            bevel(f_, .005, 2)                                 # noqa: F821
            _par(f_, root, "stone")
        rail = _box(f"{name}_rail_{k}", D / 2 - .02, a0 - .03, .2, D / 2 + .03, a1 + .03, .26, .005)
        _par(rail, root, "stone")
        if k:
            sh = cyl(f"{name}_shaft_{k}", .028, (D / 2 + .02, y0, .16), (D / 2 + .02, y0, Hh - m - .02), 12)   # noqa: F821
            _par(sh, root, "stone")
    for s in (-1, 1):
        sh = cyl(f"{name}_shaft_end_{'ab'[s > 0]}", .034, (D / 2 + .02, s * (L / 2 - .02), .16), (D / 2 + .02, s * (L / 2 - .02), Hh - m - .02), 12)   # noqa: F821
        _par(sh, root, "stone")
    return root


# ------------------------------------------------------------------ the bookcase bay
def make_case(name, Wb, Hc=3.1, Dc=.38, shelves=(1.0, 1.4, 1.8, 2.2, 2.6), base_h=.92):
    """One bay of the vestry's oak bookcase (as vestry_2, vestry_5, bookcase_1): front faces +x, back at x -Dc, y from
    -Wb/2 to Wb/2. A cupboard base standing 80 mm proud with two fielded-panel doors on a moulded plinth; open shelves
    above with rounded nosings and a boarded back; reeded stiles at the sides; a frieze with dentils, a deep cornice,
    and a cresting of pointed Gothic arches along the top."""
    root = empty(name, (0, 0, 0), "node")                     # noqa: F821
    x0 = -Dc
    P = .08                                                    # the base's projection
    plinth = [(x0, 0), (P + .015, 0), (P + .015, .09), (P + .005, .1), (P - .005, .12), (x0, .12)]
    _par(_sweep(f"{name}_plinth", plinth, Wb, "y"), root, "oak_dark")
    _par(_box(f"{name}_base_carcass", x0, -Wb / 2, .12, P - .02, Wb / 2, base_h - .04, .004), root, "oak_dark")
    top_ = [(x0, base_h - .04), (P + .03, base_h - .04), (P + .03, base_h - .01), (P + .02, base_h), (x0, base_h)]
    _par(_sweep(f"{name}_base_top", top_, Wb + .02, "y"), root, "oak_dark")
    dw = (Wb - .1) / 2
    for k in range(2):
        y0 = -Wb / 2 + .05 + k * dw
        fr = _box(f"{name}_door_{k}", P - .02, y0 + .004, .16, P, y0 + dw - .004, base_h - .08, .004)
        _par(fr, root, "oak_dark")
        # the fielded panel: raised, its edges bevelled down to the frame
        fy0, fy1, fz0, fz1 = y0 + .07, y0 + dw - .07, .24, base_h - .16
        pn = mesh_ob(f"{name}_panel_{k}", [(P, fy0, fz0), (P, fy1, fz0), (P, fy1, fz1), (P, fy0, fz1),                       # noqa: F821
                                           (P + .018, fy0 + .035, fz0 + .035), (P + .018, fy1 - .035, fz0 + .035),
                                           (P + .018, fy1 - .035, fz1 - .035), (P + .018, fy0 + .035, fz1 - .035)],
                     [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)])
        _par(pn, root, "oak_dark")
        kb = lathe(f"{name}_knob_{k}", [(0, 0), (.012, 0), (.008, .012), (.016, .022), (.012, .032), (0, .034)], (P, 0, 0), (P + 1, 0, 0), 12)   # noqa: F821
        kb.location = (P, y0 + (dw - .045 if k == 0 else .045), (base_h + .12) / 2)
        _par(kb, root, "brass")
    for s_ in (-1, 1):
        sd = _box(f"{name}_side_{'ab'[s_ > 0]}", x0, s_ * Wb / 2 - .025, base_h, 0, s_ * Wb / 2 + .025, Hc, .004)
        _par(sd, root, "oak_dark")
        for r_ in range(3):                                    # reeds down the stile's face
            yy = s_ * Wb / 2 + (r_ - 1) * .014
            rd = cyl(f"{name}_reed_{'ab'[s_ > 0]}_{r_}", .006, (.002, yy, base_h + .02), (.002, yy, Hc - .2), 8)   # noqa: F821
            _par(rd, root, "oak_dark")
    nbd = max(3, int(Wb / .14))
    for k in range(nbd):
        y0 = -Wb / 2 + Wb * k / nbd
        _par(_box(f"{name}_back_{k}", x0, y0 + .001, base_h, x0 + .018, y0 + Wb / nbd - .001, Hc - .05, .003), root, "oak_dark")
    for z in shelves[1:]:
        sh = [(x0 + .018, z - .025), (-.012, z - .025), (-.004, z - .022), (0, z - .0125), (-.004, z - .003), (-.012, z), (x0 + .018, z)]
        _par(_sweep(f"{name}_shelf_{z:.2f}", sh, Wb - .05, "y"), root, "oak_dark")
    # the frieze with a row of dentils, then the cornice: cavetto, fillet, ovolo, a wide crown
    fz = Hc - .2
    _par(_box(f"{name}_frieze", x0, -Wb / 2 - .03, fz, .02, Wb / 2 + .03, Hc - .06, .003), root, "oak_dark")
    nd = int((Wb + .06) / .045)
    for k in range(nd):
        yy = -Wb / 2 - .03 + .0225 + k * (Wb + .06) / nd
        _par(_box(f"{name}_dentil_{k}", .02, yy - .011, Hc - .1, .045, yy + .011, Hc - .06, .002), root, "oak_dark")
    corn = [(x0, Hc - .06), (.05, Hc - .06), (.05, Hc - .045), (.06, Hc - .04)]
    for i in range(7):                                         # the ovolo
        a_ = math.radians(-90 + 90 * i / 6)
        corn.append((.06 + .035 * math.cos(a_), Hc - .005 + .035 * math.sin(a_)))
    corn += [(.1, Hc + .03), (.1, Hc + .045), (.115, Hc + .06)]
    for i in range(7):                                         # the cavetto of the crown
        a_ = math.radians(180 + 90 * i / 6)
        corn.append((.115 + .04 + .04 * math.cos(a_), Hc + .1 + .04 * math.sin(a_)))
    corn += [(.17, Hc + .1), (.17, Hc + .13), (x0, Hc + .13)]
    _par(_sweep(f"{name}_cornice", corn, Wb + .1, "y"), root, "oak_dark")
    # the cresting: a pierced band of pointed arches standing on the cornice
    n_ar = max(2, int(Wb / .2))
    aw = (Wb + .04) / n_ar
    for k in range(n_ar):
        u0 = -Wb / 2 - .02 + k * aw
        ar = arch_pts(u0 + .02, u0 + aw - .02, Hc + .17, 6, .8)   # noqa: F821
        poly = [(u0, Hc + .13), (u0 + .02, Hc + .13), (u0 + .02, Hc + .17)] + ar[1:-1] + [(u0 + aw - .02, Hc + .17), (u0 + aw - .02, Hc + .13),
                                                                                       (u0 + aw, Hc + .13), (u0 + aw, Hc + .33), (u0 + aw / 2, Hc + .38), (u0, Hc + .33)]
        cr = prism(f"{name}_crest_{k}", poly, "x", .08, .03)    # noqa: F821
        bevel(cr, .003, 1)                                     # noqa: F821
        _par(cr, root, "oak_dark")
    return root


# ------------------------------------------------------------------ the spiral stair
def make_stair(name, turns=1.5, R_=.95, rn=.12, rise=.19, per_turn=18):
    """A stone newel stair going down (anticlockwise as it descends): each tread a wedge 0.05 thick with a 0.03 nosing,
    its own drum of the newel, solid stone beneath (a soffit stepping down); the round wall of the stairwell outside."""
    root = empty(name, (0, 0, 0), "node")                     # noqa: F821
    n = int(turns * per_turn)
    da = 2 * math.pi / per_turn
    for k in range(n):
        a0 = -k * da
        a1 = a0 - da - .02
        z = -k * rise
        pts = []
        for i in range(6):
            a = a0 + (a1 - a0) * i / 5
            pts.append((R_ * math.cos(a), R_ * math.sin(a)))
        inner = [(rn * math.cos(a1), rn * math.sin(a1)), (rn * math.cos(a0), rn * math.sin(a0))]
        poly = [inner[1]] + pts + [inner[0]]
        # nosing: the leading edge (at a0) pushed out 3 cm
        vs, fs = [], []
        top = [(x, y, z) for x, y in poly]
        bot = [(x, y, z - rise - .05) for x, y in poly]
        npl = len(poly)
        vs = top + bot
        fs.append(tuple(range(npl)))
        fs.append(tuple(range(2 * npl - 1, npl - 1, -1)))
        for i in range(npl):
            j = (i + 1) % npl
            fs.append((i, i + npl, j + npl, j))
        st = mesh_ob(f"{name}_tread_{k}", vs, fs)               # noqa: F821
        bevel(st, .012, 2)                                     # noqa: F821
        _par(st, root, "stone")
        nose = cyl(f"{name}_nose_{k}", .022, (rn * math.cos(a0), rn * math.sin(a0), z - .022), (R_ * math.cos(a0), R_ * math.sin(a0), z - .022), 10)   # noqa: F821
        _par(nose, root, "stone")
    _par(cyl(f"{name}_newel", rn + .005, (0, 0, -n * rise - .5), (0, 0, .9), 20), root, "stone")   # noqa: F821
    _par(lathe(f"{name}_newel_cap", [(rn + .03, 0), (rn + .03, .04), (rn + .01, .06), (.06, .12), (0, .14)], (0, 0, .9), (0, 0, 1.9), 20), root, "stone")   # noqa: F821
    wall = lathe(f"{name}_wall", [(R_ + .02, 0), (R_ + .02, n * rise + 3.0)], (0, 0, -n * rise - .5), (0, 0, 1), 40, cap=False)   # noqa: F821
    _par(wall, root, "ashlar")
    return root
