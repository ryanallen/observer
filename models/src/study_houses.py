"""No bullshit squares (the owner, models skill): the outside of Blake's study modelled as the real things, after the
references in models/preview/study2/refs/ (College Hill's clapboard houses: 112 Benefit St, 135 Benefit St; a New England
fieldstone wall; George St in snow).

- The neighbours: two-and-a-half-storey clapboard houses, gable roofs with real overhangs, fascia and rake boards, cornice
  returns; 6/6 sash windows let into the walls (reveals), with casings, sloped sills and cap mouldings, muntins, louvered
  shutters hung a little askew; a door surround with pilasters and an entablature over granite steps; brick chimneys
  with corbelled caps; a granite underpinning; gutters and downspouts; the ridge sagging a little. About a third of the
  windows lit, curtains drawn to the sides.
- The garden walls: coursed fieldstone, every stone its own (bevelled, uneven, some proud), recessed mortar, granite
  coping slabs, a little out of line.
- Blake's porch: a flat-roofed portico on turned Tuscan columns, a moulded entablature, pilasters at the wall.

Exec'd by build_study.py after study_outside.py and before study_outside2.py (whose snow caps then sit on the copings).
Material keys by name: __nwall, __ntrim, __nglass, __nlit, __ncurt, __nshut, __nroof, __nchim, __nfound, __ndoor, gwall_.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

rh_ = random.Random(1926)


class MB:
    """Collects bevelled boxes (and other parts) into one bmesh, then one object."""

    def __init__(self):
        self.bm = bmesh.new()

    def box(self, x0, y0, z0, x1, y1, z1, bev=.008, jitter=0.0, rot=None, pivot=None, rr=None):
        """A box, its 8 corners nudged by up to jitter (so it is never quite square), then its edges bevelled."""
        bm = self.bm
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        rr = rr or rh_
        res = bmesh.ops.create_cube(bm, size=1.0)
        vs = res["verts"]
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        s = Vector((x1 - x0, y1 - y0, z1 - z0))
        for v in vs:
            v.co = Vector((v.co.x * s.x, v.co.y * s.y, v.co.z * s.z)) + c
            if jitter:
                v.co += Vector((rr.uniform(-jitter, jitter), rr.uniform(-jitter, jitter), rr.uniform(-jitter, jitter)))
            if rot is not None:
                v.co = (rot @ (v.co - pivot)) + pivot
        if bev > 0 and min(s) > bev * 2.5:
            edges = list({e for v in vs for e in v.link_edges})
            bmesh.ops.bevel(bm, geom=list(vs) + edges, offset=bev, segments=2, affect="EDGES", profile=.5, clamp_overlap=True)
        for v in bm.verts:
            v.tag = True
        return self

    def add_mesh(self, verts, faces):
        vs = [self.bm.verts.new(v) for v in verts]
        for f in faces:
            self.bm.faces.new([vs[i] for i in f])
        for v in vs:
            v.tag = True
        return self

    def lathe(self, prof, base, seg=16):
        rings = []
        for r, z in prof:
            rings.append([self.bm.verts.new((base.x + r * math.cos(2 * math.pi * i / seg), base.y + r * math.sin(2 * math.pi * i / seg), base.z + z)) for i in range(seg)])
        for a, b in zip(rings, rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        self.bm.faces.new(list(reversed(rings[0])))
        self.bm.faces.new(rings[-1])
        for ring in rings:
            for v in ring:
                v.tag = True
        return self

    def obj(self, name, parent=None, smooth=False):
        me = bpy.data.meshes.new(name)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.to_mesh(me)
        self.bm.free()
        for p in me.polygons:
            p.use_smooth = smooth
        ob = bpy.data.objects.new(name, me)
        link(ob, "ext")                                                # noqa: F821
        if parent is not None:
            ob.parent = parent
        return ob


def _new(bm_cls=MB):
    m = bm_cls()
    return m


# ------------------------------------------------------------------ a window let into a wall (local frame of the wall's face)
def window(parts, F, u, z0, ww, wh, lit, shut, rr):
    """F(u, v, n) maps a point on a facade (u along it, v up, n out from the face, metres) to the house's local frame.
    The opening is cut by the caller; here its reveal lining, sash, glass (or lit room), casing, sill, cap and shutters."""
    def B(m, u0, v0, n0, u1, v1, n1, bev=.006, jitter=0.0):
        a, b = F(u0, v0, n0), F(u1, v1, n1)
        m.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=bev, jitter=jitter, rr=rr)
    tr, sh, gl, lt, cu = parts["ntrim"], parts["nshut"], parts["nglass"], parts["nlit"], parts["ncurt"]
    u0, u1, v0, v1 = u - ww / 2, u + ww / 2, z0, z0 + wh
    rec = -.16                                                         # the sash sits 160 mm back in the wall
    if lit:                                                            # a lit room: its back wall glowing, curtains to the sides
        B(lt, u0, v0, rec - .5, u1, v1, rec - .48, 0)
        cw = ww * rr.uniform(.18, .28)
        B(cu, u0 + .02, v0 + .05, rec - .1, u0 + cw, v1 - .02, rec - .06, 0, .006)
        B(cu, u1 - cw, v0 + .05, rec - .1, u1 - .02, v1 - .02, rec - .06, 0, .006)
        B(cu, u0, v1 - .12, rec - .1, u1, v1 - .02, rec - .07, 0)
    else:
        B(gl, u0, v0, rec - .02, u1, v1, rec - .01, 0)
    # the sash: frame, meeting rail, muntins 3 x 2 per sash (6 over 6)
    fw = .05
    for (a0, a1) in ((u0, u0 + fw), (u1 - fw, u1)):
        B(tr, a0, v0, rec, a1, v1, rec + .04)
    for (b0, b1) in ((v0, v0 + fw * 1.4), (v1 - fw, v1), ((v0 + v1) / 2 - .025, (v0 + v1) / 2 + .025)):
        B(tr, u0, b0, rec, u1, b1, rec + .04)
    for k in (1, 2):
        uk = u0 + (u1 - u0) * k / 3
        B(tr, uk - .012, v0, rec + .005, uk + .012, v1, rec + .03, .003)
    for half in (0, 1):
        hv0 = v0 + (v1 - v0) * half / 2
        vk = hv0 + (v1 - v0) / 4
        B(tr, u0, vk - .012, rec + .005, u1, vk + .012, rec + .03, .003)
    # the reveal lining, the casing round it, the sill (sloping out, its nose proud), the cap moulding over the head
    B(tr, u0 - .02, v0, rec, u0, v1, 0, .004)
    B(tr, u1, v0, rec, u1 + .02, v1, 0, .004)
    B(tr, u0 - .02, v1, rec, u1 + .02, v1 + .02, 0, .004)
    cs = .11
    B(tr, u0 - cs, v0 - .02, 0, u0, v1 + .02, .028)
    B(tr, u1, v0 - .02, 0, u1 + cs, v1 + .02, .028)
    B(tr, u0 - cs, v1, 0, u1 + cs, v1 + cs, .028)
    B(tr, u0 - cs - .04, v0 - .06, -.06, u1 + cs + .04, v0, .07, .012)
    B(tr, u0 - cs - .05, v1 + cs, 0, u1 + cs + .05, v1 + cs + .05, .06, .01)          # the cap: a fillet and a crown
    B(tr, u0 - cs - .08, v1 + cs + .05, 0, u1 + cs + .08, v1 + cs + .09, .095, .012)
    if shut:                                                           # louvered shutters, each a frame and slats, a little askew
        for side in (-1, 1):
            sx0 = u0 - cs - ww / 2 if side < 0 else u1 + cs
            sx1 = sx0 + ww / 2
            tilt = rr.uniform(-.012, .012)
            B(sh, sx0, v0 - .02, .03, sx1, v0 + .04, .06)
            B(sh, sx0, v1 - .04, .03, sx1, v1 + .02, .06)
            B(sh, sx0, v0, .03, sx0 + .05, v1, .06)
            B(sh, sx1 - .05, v0, .03, sx1, v1, .06)
            nsl = int((wh - .08) / .06)
            for k in range(nsl):
                vv = v0 + .04 + k * (wh - .08) / nsl + tilt * k
                B(sh, sx0 + .05, vv, .035, sx1 - .05, vv + .035, .055, .002)


def cutters(house_parts, F, u, z0, ww, wh):
    a, b = F(u - ww / 2, z0, -.16), F(u + ww / 2, z0 + wh, .3)
    house_parts["cut"].box(a.x, a.y, a.z, b.x, b.y, b.z, bev=0)


# ------------------------------------------------------------------ the neighbours
def real_house(e, w, d, h):
    rr = random.Random(hash(e.name) & 0xffff)
    for c in list(e.children_recursive):
        bpy.data.objects.remove(c, do_unlink=True)
    parts = {k: MB() for k in ("nwall", "ntrim", "nglass", "nlit", "ncurt", "nshut", "nroof", "nchim", "nfound", "ndoor", "cut")}
    pitch = math.radians(rr.uniform(34, 42))
    rise = d / 2 * math.tan(pitch)
    sag = rr.uniform(.02, .06)
    # walls: the box and its two gable ends; the openings cut below
    # the body: ONE closed solid (the walls with their gable ends, a pentagon run the length of the house), so the openings
    # cut cleanly and every wall stays whole round them
    W_ = parts["nwall"]
    prof = [(-d / 2, 0), (d / 2, 0), (d / 2, h), (0, h + rise - .05), (-d / 2, h)]
    vs = [(-w / 2, y, z) for y, z in prof] + [(w / 2, y, z) for y, z in prof]
    fs = [tuple(reversed(range(5))), tuple(range(5, 10))] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]
    W_.add_mesh(vs, fs)
    # the underpinning: dressed granite blocks above the snow
    Fd = parts["nfound"]
    x = -w / 2 - .06
    while x < w / 2 + .06:
        L = rr.uniform(.7, 1.3)
        for yy in (-d / 2 - .06, d / 2 + .06):
            Fd.box(x + .005, yy - .05, -.3, min(x + L, w / 2 + .06) - .005, yy + .05, .5, bev=.015, jitter=.006, rr=rr)
        x += L
    y = -d / 2 - .06
    while y < d / 2 + .06:
        L = rr.uniform(.7, 1.3)
        for xx in (-w / 2 - .06, w / 2 + .06):
            Fd.box(xx - .05, y + .005, -.3, xx + .05, min(y + L, d / 2 + .06) - .005, .5, bev=.015, jitter=.006, rr=rr)
        y += L
    T = parts["ntrim"]
    # corner boards, the water table, the floor band, the frieze board under the eaves
    for sx in (-1, 1):
        for sy in (-1, 1):
            T.box(sx * w / 2 - .1, sy * d / 2 - .1, .45, sx * w / 2 + .1, sy * d / 2 + .1, h - .25, bev=.01)
    T.box(-w / 2 - .04, -d / 2 - .04, .45, w / 2 + .04, d / 2 + .04, .62, bev=.012)
    for yy in (-1, 1):
        T.box(-w / 2 - .03, yy * d / 2 - .03 * yy, h - .32, w / 2 + .03, yy * d / 2 + .03 * yy, h - .02, bev=.01)
    # windows on every face: bays, two storeys, an attic window in each gable
    floors = [(1.05, 1.55), (1.05 + 2.95, 1.45)] + ([(1.05 + 5.8, 1.2)] if h > 8.0 else [])
    floors = [f for f in floors if f[0] + f[1] < h - .45]
    front_door_u = 0.0
    shut = rr.random() < .55
    faces = []
    for side in (-1, 1):                                               # long faces (y = -d/2 the front, +d/2 the back)
        yy = side * d / 2
        faces.append(("long", side, w, lambda u, v, n, yy=yy, side=side: Vector((u, yy + side * n, v))))
    for side in (-1, 1):
        xx = side * w / 2
        faces.append(("end", side, d, lambda u, v, n, xx=xx, side=side: Vector((xx + side * n, -u * side, v))))
    for kind, side, L, F in faces:
        nb = max(2, int(L / 2.4))
        us = [-L / 2 + L * (k + .5) / nb for k in range(nb)]
        for fi, (z0, wh) in enumerate(floors):
            for ui, u in enumerate(us):
                if kind == "long" and side < 0 and fi == 0 and ui == nb // 2:
                    front_door_u = u
                    continue                                           # the front door's bay
                ww = .9 if fi < 2 else .75
                cutters(parts, F, u, z0, ww, wh)
                window(parts, F, u, z0, ww, wh, rr.random() < .32, shut and kind == "long", rr)
        if kind == "end":                                              # the attic window in the gable
            cutters(parts, F, 0, h + .25, .7, .9)
            window(parts, F, 0, h + .25, .7, .9, rr.random() < .2, False, rr)
    # the front door: panelled, in a surround of pilasters and an entablature, over granite steps
    Ff = faces[0][3]
    u = front_door_u
    a, b = Ff(u - .5, .62, -.12), Ff(u + .5, 2.75, .3)
    parts["cut"].box(a.x, a.y, a.z, b.x, b.y, b.z, bev=0)
    D_ = parts["ndoor"]
    a, b = Ff(u - .5, .62, -.12), Ff(u + .5, 2.75, -.08)
    D_.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.01)
    for (pu, pv, ph) in ((-.3, .85, .8), (.08, .85, .8), (-.3, 1.85, .7), (.08, 1.85, .7)):   # raised panels
        a, b = Ff(u + pu, pv, -.08), Ff(u + pu + .22, pv + ph, -.05)
        D_.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.012)
    for s in (-1, 1):                                                  # pilasters with bases and capitals
        a, b = Ff(u + s * .62 - .09, .62, 0), Ff(u + s * .62 + .09, 2.9, .07)
        T.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.012)
        a, b = Ff(u + s * .62 - .12, .62, 0), Ff(u + s * .62 + .12, .78, .1)
        T.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.012)
    for (v0, v1, n1, ext) in ((2.9, 3.12, .09, .78), (3.12, 3.2, .14, .84), (3.2, 3.28, .2, .9)):   # architrave, frieze, cornice
        a, b = Ff(u - ext, v0, 0), Ff(u + ext, v1, n1)
        T.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.01)
    for k in range(3):                                                 # granite steps, the nosings worn round
        a, b = Ff(u - .85, .62 - .2 * (k + 1), 0), Ff(u + .85, .62 - .2 * k, .35 * (k + 1) + .02)
        Fd.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.03, jitter=.008, rr=rr)
    # the roof: two slopes with real thickness, eaves 0.35 m out, rakes 0.25 m, the ridge sagging a little
    R_ = parts["nroof"]
    ov_e, ov_r, th = .35, .25, .14
    for s in (-1, 1):
        n_ = 6
        verts, faces_ = [], []
        for i in range(n_ + 1):
            x = -w / 2 - ov_r + (w + 2 * ov_r) * i / n_
            sg = sag * math.sin(math.pi * i / n_)
            eave = Vector((x, s * (d / 2 + ov_e), h - ov_e * math.tan(pitch)))
            ridge = Vector((x, 0, h + rise - sg))
            verts += [eave, ridge, eave + Vector((0, 0, -th)), ridge + Vector((0, 0, -th))]
        for i in range(n_):
            a = 4 * i
            b = a + 4
            faces_ += [(a, b, b + 1, a + 1), (a + 2, a + 3, b + 3, b + 2), (a, a + 2, b + 2, b), (a + 1, b + 1, b + 3, a + 3)]
        faces_ += [(0, 1, 3, 2), (4 * n_, 4 * n_ + 2, 4 * n_ + 3, 4 * n_ + 1)]
        R_.add_mesh(verts, faces_ if s > 0 else [tuple(reversed(f)) for f in faces_])
        # the fascia along each eave, the rake boards up each gable, a ridge board
        T.box(-w / 2 - ov_r, s * (d / 2 + ov_e) - .03, h - ov_e * math.tan(pitch) - .22, w / 2 + ov_r, s * (d / 2 + ov_e) + .03, h - ov_e * math.tan(pitch) - .02, bev=.01)
        parts["nshut"].box(-w / 2 - ov_r, s * (d / 2 + ov_e) - .07 + .07 * s, h - ov_e * math.tan(pitch) - .14, w / 2 + ov_r, s * (d / 2 + ov_e) + .07 + .07 * s, h - ov_e * math.tan(pitch) - .03, bev=.02)   # the gutter
        for sx in (-1, 1):                                             # downspouts
            parts["nshut"].box(sx * (w / 2 + .14) - .04, s * (d / 2 + .1) - .04, 0, sx * (w / 2 + .14) + .04, s * (d / 2 + .1) + .04, h - .3, bev=.015)
    for sx in (-1, 1):
        x = sx * (w / 2 + ov_r)
        for s in (-1, 1):
            p0, p1 = Vector((x, s * (d / 2 + ov_e), h - ov_e * math.tan(pitch) - .02)), Vector((x, 0, h + rise + .01))
            dvec = p1 - p0
            ang = math.atan2(dvec.z, abs(dvec.y))
            L = dvec.length
            c = (p0 + p1) / 2
            m = MB()
            m.box(-.025, -L / 2, -.11, .025, L / 2, .02, bev=.008)
            ob_b = m.bm
            rot = Matrix.Rotation(-s * ang, 4, "X")
            for v in ob_b.verts:
                v.co = rot @ v.co + c
            ob_b.to_mesh(me_tmp := bpy.data.meshes.new("tmp"))
            ob_b.free()
            T.bm.from_mesh(me_tmp)
            bpy.data.meshes.remove(me_tmp)
            for v in T.bm.verts:
                v.tag = True
    # chimneys: brick, two corbelled courses and a cap at the top, on the ridge
    C_ = parts["nchim"]
    for cx in ((-w * .3, w * .3) if rr.random() < .5 else (w * rr.uniform(-.3, .3),)):
        top = h + rise + rr.uniform(.9, 1.4)
        C_.box(cx - .38, -.48, h + rise * .5, cx + .38, .48, top - .3, bev=.01, jitter=.004, rr=rr)
        C_.box(cx - .44, -.54, top - .3, cx + .44, .54, top - .18, bev=.01)
        C_.box(cx - .5, -.6, top - .18, cx + .5, .6, top - .06, bev=.01)
        T.box(cx - .46, -.56, top - .06, cx + .46, .56, top, bev=.015)
        for k in range(2):                                             # two clay pots
            parts["nchim"].lathe([(.1, 0), (.11, .02), (.08, .1), (.075, .32), (.09, .34), (.085, .36)], Vector((cx - .18 + .36 * k, 0, top)), 10)
    # the parts to objects; the walls get their openings
    obs = {}
    for k, m in parts.items():
        if not m.bm.verts:
            m.bm.free()
            continue
        obs[k] = m.obj(f"{e.name}__{k}", e)
    if "cut" in obs:
        bo = obs["nwall"].modifiers.new("open", "BOOLEAN")
        bo.operation, bo.solver, bo.object = "DIFFERENCE", "EXACT", obs["cut"]
        dg = bpy.context.evaluated_depsgraph_get()
        me_ = bpy.data.meshes.new_from_object(obs["nwall"].evaluated_get(dg))
        obs["nwall"].modifiers.clear()
        old = obs["nwall"].data
        obs["nwall"].data = me_
        bpy.data.meshes.remove(old)
        bpy.data.objects.remove(obs["cut"], do_unlink=True)
    return obs


n_h, n_drop = 0, 0
kept_boxes = []                                                        # world-space footprints (with eaves, steps) of the houses kept
for nm_ in [o.name for o in bpy.data.objects if o.type == "EMPTY" and (o.name.startswith(("neighbour_", "brow_house_")) or
            (o.name.startswith("town_house_") and o.matrix_world.translation.length < 40))]:
    e = bpy.data.objects[nm_]
    walls = next((c for c in e.children if c.name.endswith("_walls")), None)
    if walls is None:
        continue
    bb = [Vector(c) for c in walls.bound_box]
    w_, d_ = max(v.x for v in bb) - min(v.x for v in bb), max(v.y for v in bb) - min(v.y for v in bb)
    h_ = max(v.z for v in bb)
    # no two houses through each other: a house whose footprint (eaves, steps and a lane between) meets one already
    # standing is taken away, as no street would have it
    corners = [e.matrix_world @ Vector((sx * (w_ / 2 + .9), sy * (d_ / 2 + 1.6), 0)) for sx in (-1, 1) for sy in (-1, 1)]
    fb = (min(p.x for p in corners), max(p.x for p in corners), min(p.y for p in corners), max(p.y for p in corners))
    if any(fb[0] < k[1] and k[0] < fb[1] and fb[2] < k[3] and k[2] < fb[3] for k in kept_boxes):
        for c in list(e.children_recursive) + [e]:
            bpy.data.objects.remove(c, do_unlink=True)
        n_drop += 1
        continue
    kept_boxes.append(fb)
    real_house(e, w_, d_, h_)
    n_h += 1
print("HOUSES dropped for overlapping", n_drop)


# ------------------------------------------------------------------ the garden walls: coursed fieldstone, granite coping
def stone_wall(src, rr):
    bb = [src.matrix_world @ Vector(c) for c in src.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
    y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    z0, z1 = min(p.z for p in bb), max(p.z for p in bb)
    along_x = (x1 - x0) > (y1 - y0)
    L = (x1 - x0) if along_x else (y1 - y0)
    t = (y1 - y0) if along_x else (x1 - x0)
    def P(s, n, z):                                                    # s along, n across (0 = centre), z up
        return Vector((x0 + s, (y0 + y1) / 2 + n, z)) if along_x else Vector(((x0 + x1) / 2 + n, y0 + s, z))
    core = MB()
    a, b = P(0, -t / 2 + .03, z0), P(L, t / 2 - .03, z1 - .02)
    core.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=0)
    st = MB()
    for face in (-1, 1):
        z = z0 - .1
        while z < z1 - .12:
            ch = rr.uniform(.14, .38)
            s = rr.uniform(-.3, 0)
            while s < L:
                sw = rr.uniform(.2, .75)
                proud = rr.uniform(0, .03)
                a = P(max(0, s) + .012, face * (t / 2 - .07), z + .012)
                b = P(min(L, s + sw) - .012, face * (t / 2 + proud), min(z + ch, z1 - .1) - .012)
                if (b - a).length > .1:
                    st.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=rr.uniform(.035, .06), jitter=.028, rr=rr)   # fieldstone: rounded, never square
                s += sw
            z += ch
    for end in (0, L):                                                 # the ends: quoins, long and short
        z = z0 - .1
        k = 0
        while z < z1 - .12:
            ch = rr.uniform(.22, .3)
            ln = .5 if k % 2 else .3
            a, b = P(end - (ln if end else -ln) * 0 - (.02 if end else -.02), -t / 2 - .01, z + .01), P(end + ((-ln) if end else ln), t / 2 + .01, z + ch - .01)
            st.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.03, jitter=.01, rr=rr)
            z += ch
            k += 1
    cp = MB()
    s = 0.0
    while s < L:                                                       # granite coping slabs, chamfered, a little out of line
        sl = min(rr.uniform(.6, 1.1), L - s)
        off = rr.uniform(-.015, .015)
        a, b = P(s + .006, -t / 2 - .05 + off, z1 - .1), P(s + sl - .006, t / 2 + .05 + off, z1 + rr.uniform(-.01, .01))
        cp.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.025, jitter=.006, rr=rr)
        s += sl
    nm = src.name
    bpy.data.objects.remove(src, do_unlink=True)
    ob_core = core.obj(nm)                                             # keeps its name: the snow cap and the material find it
    st.obj(f"gwall_stones_{nm}")
    cp.obj(f"{nm}_coping")
    return ob_core


for nm_ in [o.name for o in bpy.data.objects if o.type == "MESH" and o.name in ("garden_wall_w", "garden_wall_s")]:
    stone_wall(bpy.data.objects[nm_], random.Random(len(nm_) * 31))


# ------------------------------------------------------------------ Blake's porch: a portico on turned Tuscan columns
pr0 = bpy.data.objects.get("house_porch_roof")
if pr0:
    bb = [pr0.matrix_world @ Vector(c) for c in pr0.bound_box]
    px0, px1 = min(p.x for p in bb), max(p.x for p in bb)              # x0 at the house wall, x1 out
    py0, py1 = min(p.y for p in bb), max(p.y for p in bb)
    pz0 = min(p.z for p in bb)
    for nm_ in [o.name for o in bpy.data.objects if o.name.startswith("house_porch_column_")]:
        bpy.data.objects.remove(bpy.data.objects[nm_], do_unlink=True)
    bpy.data.objects.remove(pr0, do_unlink=True)
    cols = MB()
    G_ = GROUND                                                        # noqa: F821
    top_step = G_ + .54
    for yc in (py0 + .14, py1 - .14):
        xc = px1 - .16
        cols.box(xc - .15, yc - .15, top_step, xc + .15, yc + .15, top_step + .07, bev=.01)                    # plinth
        H_ = pz0 - top_step - .07
        prof = [(.13, 0), (.135, .02), (.14, .045), (.12, .07), (.11, .09)]                                      # torus and fillet
        prof += [(.11 - .02 * (k / 8) ** 1.5, .09 + (H_ - .3) * k / 8) for k in range(1, 9)]                     # the shaft, tapering
        prof += [(.1, H_ - .2), (.108, H_ - .19), (.1, H_ - .17), (.1, H_ - .14), (.125, H_ - .09), (.135, H_ - .07)]   # astragal, neck, echinus
        cols.lathe(prof, Vector((xc, yc, top_step + .07)), 20)
        cols.box(xc - .16, yc - .16, pz0 - .07, xc + .16, yc + .16, pz0, bev=.008)                             # abacus
    ent = MB()
    # pilasters against the wall
    for yc in (py0 + .14, py1 - .14):
        ent.box(px0, yc - .12, top_step, px0 + .06, yc + .12, pz0, bev=.008)
    # architrave, frieze, cornice in steps outward, round the three open sides; a deck on top
    for (z0_, z1_, o_) in ((pz0, pz0 + .14, .0), (pz0 + .14, pz0 + .3, -.02), (pz0 + .3, pz0 + .36, .05), (pz0 + .36, pz0 + .42, .1)):
        ent.box(px0, py0 - o_, z0_, px1 + o_, py1 + o_, z1_, bev=.01)
    ent.box(px0, py0 + .2, pz0 - .02, px1 - .2, py1 - .2, pz0, bev=0)                                       # the soffit
    roof_ = ent.obj("house_porch_roof")                                  # keeps the name: study_outside2 heaps snow on its top
    cols.obj("house_porch_column_set", smooth=True)
print("HOUSES real", n_h)


# ------------------------------------------------------------------ Blake's own house: clapboards with real board thickness
# and shadow lines, corner boards, a water table, granite underpinning, and windows cased, capped, silled with a drip,
# 6/6 muntins over the lit glass, louvered shutters; granite steps with nosings, worn
def blake_house():
    rr = random.Random(1935)
    HXW_, HYW_, XW0, YW0 = HX1 + WT, HY1 + WT, X0 - WT, Y0 - WT             # noqa: F821
    G_ = GROUND                                                          # noqa: F821
    zb, zt = G_ + .5, CUT_H                                              # noqa: F821  the boards: water table to the cut
    wins = []                                                            # (face, u-centre, z0, w, h)
    for o in [o for o in bpy.data.objects if o.name.startswith(("house_low_window_n_", "house_low_window_e_")) and o.type == "MESH"]:
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        if o.name.startswith("house_low_window_n_"):
            wins.append(("n", (min(p.x for p in bb) + max(p.x for p in bb)) / 2, min(p.z for p in bb), max(p.x for p in bb) - min(p.x for p in bb), max(p.z for p in bb) - min(p.z for p in bb)))
        else:
            wins.append(("e", (min(p.y for p in bb) + max(p.y for p in bb)) / 2, min(p.z for p in bb), max(p.y for p in bb) - min(p.y for p in bb), max(p.z for p in bb) - min(p.z for p in bb)))
    door = bpy.data.objects.get("house_front_door")
    holes = {"n": [], "e": []}
    for f, u, z0, w, h in wins:
        holes[f].append((u - w / 2 - .12, u + w / 2 + .12, z0 - .08, z0 + h + .2))
    if door:
        bb = [door.matrix_world @ Vector(c) for c in door.bound_box]
        holes["e"].append((min(p.y for p in bb) - .3, max(p.y for p in bb) + .3, G_, G_ + 3.4))
    faces = {"n": (lambda u, v, n: Vector((u, HYW_ + n, v)), XW0, HXW_), "e": (lambda u, v, n: Vector((HXW_ + n, u, v)), YW0, HYW_)}
    cb = MB()
    tr = MB()
    for f, (F, u0, u1) in faces.items():
        k = 0
        z = zb
        while z < zt:
            z0b, z1b = z - .016, min(z + .11, zt)                         # each board laps 16 mm over the one below
            spans = [(u0 + .1, u1 - .1)]
            for (a, b, h0, h1) in holes[f]:
                if z1b > h0 and z0b < h1:
                    spans = [s for sp in spans for s in ((sp[0], min(sp[1], a)), (max(sp[0], b), sp[1])) if s[1] - s[0] > .02]
            for (a, b) in spans:
                lo, hi = F(a, z0b, .002), F(b, z1b, .006)
                p0, p1 = F(a, z0b, .022), F(b, z0b, .022)                # the board's thick butt: its shadow line
                p2, p3 = F(b, z1b, .006), F(a, z1b, .006)
                q0, q1 = F(a, z0b, .002), F(b, z0b, .002)
                q2, q3 = F(b, z1b, .002), F(a, z1b, .002)
                jit = rr.uniform(-.002, .002)
                cb.add_mesh([p0 + Vector((0, 0, jit)), p1 + Vector((0, 0, jit)), p2, p3, q0, q1, q2, q3],
                            [(0, 1, 2, 3), (4, 0, 3, 7), (1, 5, 6, 2), (4, 5, 1, 0), (3, 2, 6, 7)])
            z += .11
            k += 1
        # corner board, water table with a drip cap, underpinning of granite
        a, b = F(u1 - .14, zb - .02, 0), F(u1, zt, .03)
        tr.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.01)
        a, b = F(u0 + .1, zb - .16, 0), F(u1, zb, .035)
        tr.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.01)
        a, b = F(u0 + .1, zb, 0), F(u1, zb + .03, .06)
        tr.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.008)
    tr.box(HXW_ - .02, HYW_ - .02, zb - .02, HXW_ + .14, HYW_ + .14, zt, bev=.012)    # the corner board on the NE corner
    fd = MB()
    for f, (F, u0, u1) in faces.items():
        u = u0
        while u < u1 + .05:
            L = rr.uniform(.7, 1.2)
            a, b = F(u + .006, G_ - .3, -.02), F(min(u + L, u1 + .05) - .006, zb - .16, .07)
            fd.box(a.x, a.y, a.z, b.x, b.y, b.z, bev=.015, jitter=.006, rr=rr)
            u += L
    # the windows: casing, cap, sill with its drip, sash and muntins in front of the lit glass, louvered shutters
    for nm_ in [o.name for o in bpy.data.objects if o.name.startswith(("out_shutter_", "house_low_sill_"))]:
        bpy.data.objects.remove(bpy.data.objects[nm_], do_unlink=True)
    sh = MB()
    for f, u, z0, w, h in wins:
        F = faces[f][0]

        def B(m, a0, v0, n0, a1, v1, n1, bev=.006):
            p, q = F(u + a0, v0, n0), F(u + a1, v1, n1)
            m.box(p.x, p.y, p.z, q.x, q.y, q.z, bev=bev)
        cs = .11
        B(tr, -w / 2 - cs, z0 - .02, 0, -w / 2, z0 + h + .02, .09)
        B(tr, w / 2, z0 - .02, 0, w / 2 + cs, z0 + h + .02, .09)
        B(tr, -w / 2 - cs, z0 + h, 0, w / 2 + cs, z0 + h + cs, .09)
        B(tr, -w / 2 - cs - .05, z0 + h + cs, 0, w / 2 + cs + .05, z0 + h + cs + .05, .12, .01)
        B(tr, -w / 2 - cs - .08, z0 + h + cs + .05, 0, w / 2 + cs + .08, z0 + h + cs + .09, .15, .012)
        B(tr, -w / 2 - cs - .04, z0 - .07, 0, w / 2 + cs + .04, z0, .14, .012)          # the sill, its nose proud
        B(tr, -w / 2 - cs - .04, z0 - .085, .11, w / 2 + cs + .04, z0 - .07, .14, .004)  # the drip under its nose
        for a0 in (-w / 2, w / 2 - .05):
            B(tr, a0, z0, .06, a0 + .05, z0 + h, .1)
        for v0 in (z0, z0 + h / 2 - .025, z0 + h - .05):
            B(tr, -w / 2, v0, .06, w / 2, v0 + .05, .1)
        for k in (1, 2):
            B(tr, -w / 2 + w * k / 3 - .012, z0, .065, -w / 2 + w * k / 3 + .012, z0 + h, .09, .003)
        for half in (0, 1):
            B(tr, -w / 2, z0 + h * half / 2 + h / 4 - .012, .065, w / 2, z0 + h * half / 2 + h / 4 + .012, .09, .003)
        for side in (-1, 1):
            s0 = -w / 2 - cs - w / 2 - .02 if side < 0 else w / 2 + cs + .02
            s1 = s0 + w / 2
            B(sh, s0, z0 - .02, .02, s1, z0 + .05, .06)
            B(sh, s0, z0 + h - .05, .02, s1, z0 + h + .02, .06)
            B(sh, s0, z0, .02, s0 + .05, z0 + h, .06)
            B(sh, s1 - .05, z0, .02, s1, z0 + h, .06)
            nsl = int((h - .1) / .06)
            for k in range(nsl):
                vv = z0 + .05 + k * (h - .1) / nsl
                B(sh, s0 + .05, vv, .025, s1 - .05, vv + .035, .05, .002)
    cb.obj("house_clapboards_blake")
    tr.obj("house_trim__ntrim_blake")
    fd.obj("house_found__nfound_blake")
    sh.obj("house_shutters__nshut_blake")
    # the porch steps: granite treads, each two stones, nosings proud and worn round, risers set back
    pc = bpy.data.objects.get("house_porch_step_0")
    if pc:
        bbs = []
        for nm_ in [o.name for o in bpy.data.objects if o.name.startswith("house_porch_step_")]:
            o = bpy.data.objects[nm_]
            bbs.append([o.matrix_world @ Vector(c) for c in o.bound_box])
            bpy.data.objects.remove(o, do_unlink=True)
        st = MB()
        for bb in bbs:
            x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
            y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
            z1 = max(p.z for p in bb)
            ym = (y0 + y1) / 2 + rr.uniform(-.25, .25)
            for (a, b) in ((y0, ym), (ym, y1)):
                st.box(x0, a + .004, G_ - .1, x1 - .03, b - .004, z1 - .05, bev=.01, jitter=.004, rr=rr)          # the riser block
                st.box(x0, a + .004, z1 - .07, x1 + .035, b - .004, z1, bev=.022, jitter=.006, rr=rr)             # the tread, its nosing proud
        st.obj("gwall_steps_blake")


blake_house()
print("HOUSES blake clapboards and steps")
