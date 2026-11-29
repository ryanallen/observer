"""Blake's field glasses, the finished geometry: a 1920s Porro prism pair, 7x50 class (about 190 mm long, 190 mm
across), brass and black pebbled leather. Shared by build_study.py (the rendered study) and the web model.

Local frame (metres): +Z the optical axis, out of the eyepieces; X across the pair; Y up off the hinge.
The objective fronts are at z = 0, the eyecups' fronts at z = EYE_Z. The left eyepiece glass is its own mesh,
`eyepiece_glass` (radius GLASS_R, disc UVs), its centre the empty `eyepiece_center`.

build_glasses(link, mats, parent) -> dict of named objects. `link(ob, tag)` links an object into the scene;
`mats` maps the zone names (brass, leather, enamel, ebonite, glass, lens, strap, steel) to materials.
"""
import math

import bmesh
import bpy
from mathutils import Vector

IPD, OBJ = .064, .118          # eyepiece and objective spacing (centre to centre)
YO = -.016                     # the objectives sit lower than the eyepieces (the Porro offset)
R_OBJ = .031                   # objective barrel radius (50 mm glass)
Z_BARREL, Z_PRISM0, Z_PRISM1 = .084, .088, .150
EYE_Z = .186                   # the eyecup's front
GLASS_R = .0126                # the eyepiece glass (the page's GLASS_R)
CUP_R = .0172                  # the eyecup's outer radius
SEG = 64


def _mesh_ob(name, bm, link, mat, parent, smooth=True, tag="glasses"):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    link(ob, tag)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    ob.parent = parent
    return ob


def lathe(name, prof, x, y, link, mat, parent, seg=SEG, cap=True, smooth=True):
    """Revolve (radius, z) about the axis through (x, y) along +Z."""
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new((x + r * math.cos(2 * math.pi * i / seg), y + r * math.sin(2 * math.pi * i / seg), z))
                      for i in range(seg)])
    for ra, rb in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if cap:
        if prof[0][0] > 1e-6:
            bm.faces.new(list(reversed(rings[0])))
        if prof[-1][0] > 1e-6:
            bm.faces.new(rings[-1])
    ob = _mesh_ob(name, bm, link, mat, parent, smooth)
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob


def knurl(name, x, y, z0, z1, r, link, mat, parent, n=160, depth=.00028, chamfer=.0005):
    """A knurled ring: n ridges round, chamfered at both ends."""
    bm = bmesh.new()
    zs = [(z0, r - depth - chamfer), (z0 + chamfer, r), (z1 - chamfer, r), (z1, r - depth - chamfer)]
    rings = []
    for z, rr in zs:
        ring = []
        for i in range(4 * n):                                     # flat-topped ridges: two verts up, two down
            a = 2 * math.pi * (i // 4 + (0, .3, .5, .8)[i % 4]) / n
            rad = rr if i % 4 < 2 else rr - depth
            ring.append(bm.verts.new((x + rad * math.cos(a), y + rad * math.sin(a), z)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        for i in range(4 * n):
            j = (i + 1) % (4 * n)
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return _mesh_ob(name, bm, link, mat, parent, smooth=False)


def _hull(pts):
    pts = sorted(set(pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def kidney(circles, n=48):
    pts = []
    for cx, cy, r in circles:
        for i in range(n):
            a = 2 * math.pi * i / n
            pts.append((round(cx + r * math.cos(a), 6), round(cy + r * math.sin(a), 6)))
    return _hull(pts)


def prism_body(name, outline, z0, z1, link, mat, parent, bevel=.004):
    """The outline extruded z0..z1, its edges rounded."""
    bm = bmesh.new()
    a = [bm.verts.new((u, v, z0)) for u, v in outline]
    b = [bm.verts.new((u, v, z1)) for u, v in outline]
    bm.faces.new(list(reversed(a)))
    bm.faces.new(b)
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    ob = _mesh_ob(name, bm, link, mat, parent, smooth=True)
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method, bv.angle_limit = bevel, 4, "ANGLE", math.radians(50)
    bv.harden_normals = True
    return ob


def offset_outline(outline, d):
    """Grow a convex outline by d (each vertex pushed along its bisector)."""
    n = len(outline)
    cx = sum(p[0] for p in outline) / n
    cy = sum(p[1] for p in outline) / n
    res = []
    for i in range(n):
        p0, p1, p2 = Vector(outline[i - 1]), Vector(outline[i]), Vector(outline[(i + 1) % n])
        e1 = (p1 - p0).normalized()
        e2 = (p2 - p1).normalized()
        n1 = Vector((e1.y, -e1.x))
        n2 = Vector((e2.y, -e2.x))
        nn = (n1 + n2).normalized()
        if nn.dot(p1 - Vector((cx, cy))) < 0:
            nn = -nn
        res.append((p1.x + nn.x * d, p1.y + nn.y * d))
    return res


def box(name, x0, y0, z0, x1, y1, z1, link, mat, parent, bevel=.0015):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    ob = _mesh_ob(name, bm, link, mat, parent, smooth=True)
    if bevel:
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments = bevel, 3
        bv.harden_normals = True
    return ob


def disc(name, x, y, z, r, link, mat, parent, seg=SEG):
    """A flat disc facing +Z with disc UVs (u, v = .5 + .5 * (x, y) / r)."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    c = bm.verts.new((x, y, z))
    ring = [bm.verts.new((x + r * math.cos(2 * math.pi * i / seg), y + r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)]
    for i in range(seg):
        f = bm.faces.new((c, ring[i], ring[(i + 1) % seg]))
        for lp in f.loops:
            lp[uvl].uv = (.5 + .5 * (lp.vert.co.x - x) / r, .5 + .5 * (lp.vert.co.y - y) / r)
    return _mesh_ob(name, bm, link, mat, parent, smooth=True)


def build_glasses(link, mats, parent):
    M = mats
    obs = {}
    for s in (-1, 1):
        lr = "lr"[s > 0]
        xo, xe = s * OBJ / 2, s * IPD / 2
        # the objective: brass front rim with a lip, the coated lens and its retaining ring, the leather barrel, a brass collar
        obs[f"fg_objective_rim_{lr}"] = lathe(f"fg_objective_rim_{lr}", [
            (R_OBJ - .0045, .0035), (R_OBJ - .002, .0012), (R_OBJ + .0006, 0), (R_OBJ + .0016, .0008), (R_OBJ + .0016, .0105),
            (R_OBJ + .0006, .0125), (R_OBJ - .0004, .0125), (R_OBJ - .0004, .0145), (R_OBJ - .0045, .0145)],
            xo, YO, link, M["brass"], parent, cap=False)
        lathe(f"fg_objective_ring_{lr}", [(R_OBJ - .0045, .0035), (R_OBJ - .0075, .0055), (R_OBJ - .0075, .0075), (R_OBJ - .0046, .0075)],
              xo, YO, link, M["enamel"], parent, cap=False)
        lathe(f"fg_objective_lens_{lr}", [(0, .0068), (R_OBJ - .0076, .0074), (R_OBJ - .0076, .0084), (0, .0086)],
              xo, YO, link, M["lens"], parent)
        lathe(f"fg_objective_inner_{lr}", [(R_OBJ - .0074, .009), (R_OBJ - .0074, .03), (0, .03)],
              xo, YO, link, M["ebonite"], parent, cap=False)
        lathe(f"fg_barrel_{lr}", [(R_OBJ - .001, .0125), (R_OBJ, .0135), (R_OBJ, Z_BARREL - .006), (R_OBJ - .001, Z_BARREL - .005)],
              xo, YO, link, M["leather"], parent, cap=False)
        lathe(f"fg_barrel_collar_{lr}", [(R_OBJ - .002, Z_BARREL - .007), (R_OBJ + .0012, Z_BARREL - .0065), (R_OBJ + .0014, Z_BARREL - .002),
                                         (R_OBJ + .0004, Z_BARREL + .0015), (R_OBJ - .003, Z_BARREL + .004)],
              xo, YO, link, M["brass"], parent, cap=False)
        # the prism housing: the kidney round both axes, leather on the sides, enamelled brass cover plates
        out = kidney([(xo, YO, R_OBJ + .0025), (xe, 0.0, .021)])
        obs[f"fg_prism_{lr}"] = prism_body(f"fg_prism_{lr}", out, Z_PRISM0 + .004, Z_PRISM1 - .004, link, M["leather"], parent, .003)
        for k, (z0, z1) in enumerate(((Z_PRISM0 - .0005, Z_PRISM0 + .0045), (Z_PRISM1 - .0045, Z_PRISM1))):
            prism_body(f"fg_prism_plate_{lr}_{k}", offset_outline(out, .0012), z0, z1, link, M["enamel"], parent, .0016)
        # screws in the cover plates (slotted brass heads)
        for k, a in enumerate((0.6, 2.6, 4.4)):
            px, py = xo + s * .021 * math.cos(a), YO + .021 * math.sin(a)
            lathe(f"fg_screw_{lr}_{k}", [(0, Z_PRISM0 - .0011), (.0016, Z_PRISM0 - .0011), (.0019, Z_PRISM0 - .0005), (0, Z_PRISM0 - .0005)],
                  px, py, link, M["brass"], parent, seg=16)
        for k, a in enumerate((1.1, 3.0, 5.2)):
            px, py = xe + s * .015 * math.cos(a), .015 * math.sin(a)
            lathe(f"fg_screw_top_{lr}_{k}", [(0, Z_PRISM1 + .0006), (.0015, Z_PRISM1 + .0006), (.0018, Z_PRISM1), (0, Z_PRISM1)],
                  px, py, link, M["brass"], parent, seg=16)
        # the eyepiece: a brass draw tube, the right one with its knurled dioptre ring and scale; an ebonite eyecup
        lathe(f"fg_eyetube_{lr}", [(.0175, Z_PRISM1), (.0175, Z_PRISM1 + .0025), (.0152, Z_PRISM1 + .004), (.0152, EYE_Z - .019),
                                   (.0158, EYE_Z - .018), (.0158, EYE_Z - .016)],
              xe, 0.0, link, M["brass"], parent, cap=False)
        if s > 0:
            knurl(f"fg_dioptre_{lr}", xe, 0.0, Z_PRISM1 + .006, Z_PRISM1 + .013, .0172, link, M["brass"], parent, n=170)
            for k in range(7):                                     # the dioptre scale's engraved ticks
                a = math.radians(70 + 8 * (k - 3))
                box(f"fg_dioptre_tick_{k}", xe + .01555 * math.cos(a) - .0003, .01555 * math.sin(a) - .0003, Z_PRISM1 + .0135,
                    xe + .01555 * math.cos(a) + .0003, .01555 * math.sin(a) + .0003, Z_PRISM1 + .0135 + (.0022 if k % 3 == 0 else .0014),
                    link, M["enamel"], parent, bevel=0)
        obs[f"fg_eyecup_{lr}"] = lathe(f"fg_eyecup_{lr}", [
            (.0158, EYE_Z - .0165), (CUP_R - .0004, EYE_Z - .016), (CUP_R, EYE_Z - .0145), (CUP_R, EYE_Z - .0025),
            (CUP_R - .0012, EYE_Z - .0002), (CUP_R - .0026, EYE_Z), (GLASS_R + .0028, EYE_Z), (GLASS_R + .0018, EYE_Z - .0008),
            (GLASS_R + .0016, EYE_Z - .0035)],
            xe, 0.0, link, M["ebonite"], parent, cap=False)
        # the brass rim round the eye lens, the lens itself
        lathe(f"fg_eyelens_rim_{lr}", [(GLASS_R + .0016, EYE_Z - .0035), (GLASS_R + .0012, EYE_Z - .0036), (GLASS_R + .0002, EYE_Z - .0042),
                                       (GLASS_R - .0002, EYE_Z - .0046), (GLASS_R - .0002, EYE_Z - .0052)],
              xe, 0.0, link, M["brass"], parent, cap=False)
        g = disc("eyepiece_glass" if s < 0 else "eyepiece_glass_r", xe, 0.0, EYE_Z - .0048, GLASS_R, link, M["glass"], parent)
        obs[g.name] = g
        lathe(f"fg_eyepiece_inner_{lr}", [(GLASS_R, EYE_Z - .0052), (GLASS_R, EYE_Z - .03), (0, EYE_Z - .03)],
              xe, 0.0, link, M["ebonite"], parent, cap=False)
        # strap lug on the housing's outer side
        lug = Vector((xo + s * (R_OBJ + .006), YO + .004, Z_PRISM0 + .012))
        box(f"fg_lug_base_{lr}", lug.x - .003, lug.y - .004, lug.z - .005, lug.x + .003, lug.y + .004, lug.z + .005, link, M["brass"], parent, .001)
        ring = bpy.data.curves.new(f"fg_lug_ring_{lr}", "CURVE")
        ring.dimensions, ring.bevel_depth, ring.bevel_resolution = "3D", .0011, 3
        sp = ring.splines.new("POLY")
        pts = [lug + Vector((s * (.0045 + .0042 * math.cos(2 * math.pi * i / 16)), 0, .0042 * math.sin(2 * math.pi * i / 16))) for i in range(17)]
        sp.points.add(len(pts) - 1)
        for p_, q in zip(sp.points, pts):
            p_.co = (*q, 1)
        ro = bpy.data.objects.new(f"fg_lug_ring_{lr}", ring)
        link(ro, "glasses")
        ro.data.materials.clear()
        ro.data.materials.append(M["brass"])
        ro.parent = parent
        obs[f"lug_{lr}"] = lug + Vector((s * .0087, 0, 0))
    # the hinge: a brass tube between the housings, three bridges, the knurled focus wheel and its bridge to the eyepieces
    YH = .005
    lathe("fg_hinge", [(.0085, Z_PRISM0 + .002), (.0095, Z_PRISM0 + .004), (.0095, Z_PRISM1 + .006), (.0085, Z_PRISM1 + .008)],
          0.0, YH, link, M["brass"], parent)
    lathe("fg_hinge_cap", [(0, Z_PRISM0 - .002), (.006, Z_PRISM0 - .002), (.0085, Z_PRISM0 + .002)], 0.0, YH, link, M["brass"], parent)
    for s in (-1, 1):
        lr = "lr"[s > 0]
        xe = s * IPD / 2
        for k, z in enumerate((Z_PRISM0 + .006, Z_PRISM1 - .012)):
            box(f"fg_bridge_{lr}_{k}", min(0, xe - s * .012), YH - .006, z, max(0, xe - s * .012), YH + .006, z + .009,
                link, M["brass"], parent, .0015)
        xa = xe - s * .0150
        box(f"fg_focus_arm_{lr}", min(0, xa), YH - .0035, EYE_Z - .0215, max(0, xa), YH + .0035, EYE_Z - .0175, link, M["brass"], parent, .0012)
        lathe(f"fg_focus_collar_{lr}", [(.0153, EYE_Z - .0222), (.0162, EYE_Z - .0218), (.0162, EYE_Z - .0172), (.0153, EYE_Z - .0168)],
              xe, 0.0, link, M["brass"], parent, cap=False)
    knurl("fg_focus_wheel", 0.0, YH, Z_PRISM1 + .003, Z_PRISM1 + .015, .0135, link, M["brass"], parent, n=150, depth=.0003)
    lathe("fg_focus_hub", [(0, Z_PRISM1 + .015), (.006, Z_PRISM1 + .015), (.0058, Z_PRISM1 + .02), (.0052, EYE_Z - .0175), (.0042, EYE_Z - .0165), (0, EYE_Z - .0165)],
          0.0, YH, link, M["brass"], parent)
    return obs


def strap_curve(name, pts, link, mat, parent=None, w=.012, t=.0022):
    """A flat leather strap along pts (world), lying flat where it touches the desk."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 24
    cu.twist_mode = "MINIMUM"
    prof = bpy.data.curves.new(name + "_prof", "CURVE")
    sp_ = prof.splines.new("POLY")
    sp_.points.add(3)
    for p_, q in zip(sp_.points, ((-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2))):
        p_.co = (q[0], q[1], 0, 1)
    sp_.use_cyclic_u = True
    po = bpy.data.objects.new(name + "_prof", prof)
    link(po, "node")
    po.hide_render = True
    po.hide_viewport = True
    cu.bevel_mode = "OBJECT"
    cu.bevel_object = po
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new(name, cu)
    link(ob, "glasses")
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return ob
