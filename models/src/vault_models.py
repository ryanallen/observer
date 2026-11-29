"""The vault's models, built in Blender by script at real measurements (metres, Z up, front toward -Y).

Each builder makes its parts at the origin under one empty and returns (root, dims), dims being the measured numbers
the sheet draws (name -> (p0, p1, label)). Used by build_vault.py (the room) and sheet_vault_models.py (the sheets).

Measurements (models/preview/vault/refs/measurements.md has the sources):
  chair    Gothic Revival hall chair c.1870-90: seat 450 mm high, 500 wide, 460 deep; back 1500 mm to the arch's apex,
           finials to 1620; legs 50 mm square, back posts 55 mm; stretchers at 150 mm; seat pad 45 mm
  pillar   seven-sided, 1150 mm high; shaft 340 mm across flats; top slab 440 across flats, so the box (220 across
           flats) stands on it with 110 mm round it; base 560 across flats in three steps
  statue   hooded robed figure 2000 mm on a plinth 450 high and 520 square (2450 overall); shoulders 540 wide
  skeleton adult male, standing height 1720 mm: skull 190 long, 145 wide, 150 high (with jaw 225); femur 455; tibia
           380; humerus 330; radius 245; spine C1 to sacrum 610; ribcage 280 wide, 200 deep; pelvis 280 wide.
           Seated on the floor against the corner, legs out, the right knee up, the head fallen to his left
  bowler   crown 125 high, 210 long; brim 300 x 270
  notebook 1890s reporter's pocket notebook 95 x 155 x 15 mm
"""
import math
import os
import bmesh
import bpy
from mathutils import Vector, Matrix, Quaternion, Euler

TAU = math.tau


def _link(ob, col=None):
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def bm_obj(name, bm, parent=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = _link(bpy.data.objects.new(name, me))
    if parent:
        ob.parent = parent
    return ob


def empty(name, parent=None, loc=(0, 0, 0)):
    e = _link(bpy.data.objects.new(name, None))
    e.location = loc
    if parent:
        e.parent = parent
    return e


def box(name, size, loc, rot=(0, 0, 0), bevel=.004, segs=2, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = bm_obj(name, bm, parent)
    ob.location, ob.rotation_euler = loc, rot
    if bevel:
        m = ob.modifiers.new("bv", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, segs, "ANGLE"
    return ob


def lathe(name, prof, seg=24, loc=(0, 0, 0), parent=None, sx=1.0, sy=1.0):
    """A turned piece from a profile of (radius, z), bottom to top."""
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        if r <= 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * sx * math.cos(i * TAU / seg), r * sy * math.sin(i * TAU / seg), z)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(seg):
                bm.faces.new((a[0], b[i], b[(i + 1) % seg]))
        elif len(b) == 1:
            for i in range(seg):
                bm.faces.new((a[i], b[0], a[(i + 1) % seg]))
        else:
            for i in range(seg):
                j = (i + 1) % seg
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if len(rings[0]) > 1:
        bm.faces.new(rings[0][::-1])
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bm_obj(name, bm, parent)
    ob.location = loc
    return ob


def ngon_prism(name, apothem, z0, z1, n=7, rot0=0.0, a_top=None, parent=None, bevel=.004):
    """An n-sided prism measured across flats (apothem = half that); rot0 puts a flat's middle at that angle."""
    a_top = apothem if a_top is None else a_top
    rc0, rc1 = apothem / math.cos(math.pi / n), a_top / math.cos(math.pi / n)
    bm = bmesh.new()
    off = rot0 + math.pi / n
    b = [bm.verts.new((rc0 * math.cos(off + i * TAU / n), rc0 * math.sin(off + i * TAU / n), z0)) for i in range(n)]
    t = [bm.verts.new((rc1 * math.cos(off + i * TAU / n), rc1 * math.sin(off + i * TAU / n), z1)) for i in range(n)]
    bm.faces.new(b[::-1])
    bm.faces.new(t)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((b[i], b[j], t[j], t[i]))
    ob = bm_obj(name, bm, parent)
    if bevel:
        m = ob.modifiers.new("bv", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
    return ob


def tube(name, pts, radii, bevel=1.0, parent=None, res=6, closed_caps=True):
    """A tapered tube through points (each with its own radius): bones, limbs, sleeves, ribs."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution = bevel, res // 2
    cu.use_fill_caps = closed_caps
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, q, r in zip(sp.points, pts, radii):
        p.co = (*q, 1)
        p.radius = r
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(pts))
    sp.resolution_u = 6
    ob = _link(bpy.data.objects.new(name, cu))
    if parent:
        ob.parent = parent
    return ob


def ellipsoid(name, size, loc, rot=(0, 0, 0), parent=None, seg=24):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = bm_obj(name, bm, parent)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def boolean(target, cutter, op="DIFFERENCE", solver="EXACT"):
    m = target.modifiers.new("bool", "BOOLEAN")
    m.operation, m.object = op, cutter
    try:
        m.solver = solver
    except TypeError:
        m.solver = "EXACT"
    cutter.hide_render = True
    cutter.hide_viewport = True
    cutter["cutter"] = True
    return m


def metaball_mesh(name, elems, res=.02, parent=None):
    """Organic forms from metaballs, turned to a mesh. elems: (type, co, radius, size xyz or None, rotation euler)."""
    mb = bpy.data.metaballs.new(name + "MB")
    mb.resolution = mb.render_resolution = res
    mb.threshold = .6
    for t, co, r, size, rot in elems:
        e = mb.elements.new(type=t)
        e.co, e.radius = co, r
        if size:
            e.size_x, e.size_y, e.size_z = size
        if rot:
            e.rotation = Euler(rot).to_quaternion()
    ob = _link(bpy.data.objects.new(name + "MBob", mb))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.metaballs.remove(mb)
    out = _link(bpy.data.objects.new(name, me))
    if parent:
        out.parent = parent
    return out


def displace(ob, tex_type, strength, scale=(1, 1, 1), mid=.5, group=None, **kw):
    t = bpy.data.textures.new(ob.name + "_d", tex_type)
    for k, v in kw.items():
        setattr(t, k, v)
    m = ob.modifiers.new("disp", "DISPLACE")
    m.texture, m.strength, m.mid_level = t, strength, mid
    m.texture_coords = "LOCAL"
    if group:
        m.vertex_group = group
    # texture scale through an empty-free route: scale the local coordinates via the texture's own size
    if hasattr(t, "noise_scale") and "noise_scale" not in kw:
        t.noise_scale = scale[0]
    return m


def wear(ob, voxel=.004, amount=.002, scale=.03, remesh=True):
    """Wear in the geometry: remesh fine, then a small noise in and out and pitted chips; nothing ruler-true."""
    if remesh:
        r = ob.modifiers.new("remesh", "REMESH")
        r.mode, r.voxel_size, r.use_smooth_shade = "VOXEL", voxel, True
    t = bpy.data.textures.new(ob.name + "_w", "CLOUDS")
    t.noise_scale, t.noise_depth = scale, 3
    d = ob.modifiers.new("wear", "DISPLACE")
    d.texture, d.strength, d.mid_level, d.texture_coords = t, amount, .5, "GLOBAL"
    t2 = bpy.data.textures.new(ob.name + "_c", "VORONOI")
    t2.noise_scale = scale * 2.5
    d2 = ob.modifiers.new("chips", "DISPLACE")
    d2.texture, d2.strength, d2.mid_level, d2.texture_coords = t2, -amount * 1.2, .0, "GLOBAL"
    return ob


def sag_box(name, size, loc, sag, parent=None, cuts=8):
    """A cushion: subdivided and rounded, its top sagging in the middle."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        x, y, z = v.co
        v.co = Vector((x * size[0], y * size[1], z * size[2]))
        if z > 0:
            v.co.z -= sag * (1 - (2 * x) ** 2) * (1 - (2 * y) ** 2)
    ob = bm_obj(name, bm, parent)
    ob.location = loc
    m = ob.modifiers.new("sub", "SUBSURF")
    m.levels = m.render_levels = 2
    return ob


def weight_by(ob, name, fn):
    vg = ob.vertex_groups.new(name=name)
    for v in ob.data.vertices:
        w = max(0.0, min(1.0, fn(v.co)))
        if w > 0:
            vg.add([v.index], w, "REPLACE")
    return name


def tag_all(root, tag):
    for o in [root] + list(root.children_recursive):
        o["tag"] = tag
        o["part"] = o.get("part", tag)


# ======================================================================== the chair
def build_chair(name="chair", mats=None):
    """A Gothic Revival hall chair, oak, the seat upholstered; front toward -Y, back posts at +Y."""
    root = empty(name)
    SH, SW, SD = .450, .500, .460         # seat height, width, depth (outside the frame)
    LEG, POST = .050, .055
    BACK = 1.500                          # floor to the arch's apex
    FIN = .120                            # the finials over the posts
    RAKE = math.radians(7)                # the back posts lean back
    ps = []
    def P(o, m):
        o.parent = root
        o["part"] = m
        ps.append(o)
        return o
    # front legs, turned below the apron: square at the top, a turned taper to a small foot
    for sx in (-1, 1):
        x = sx * (SW / 2 - LEG / 2)
        P(box(f"{name}_frontleg_sq", (LEG, LEG, .12), (x, -SD / 2 + LEG / 2, SH - .06), bevel=.003), "wood")
        P(lathe(f"{name}_frontleg_turn", [(.018, 0), (.022, .012), (.016, .03), (.02, .12), (.024, .2), (.018, .26), (.023, .3), (.026, .33)],
                16, (x, -SD / 2 + LEG / 2, 0)), "wood")
    # back posts: one piece from the floor to the finial, raked back above the seat
    post_top = BACK - .05
    for sx in (-1, 1):
        x = sx * (SW / 2 - POST / 2)
        y0 = SD / 2 - POST / 2
        P(box(f"{name}_backleg", (POST, POST, SH), (x, y0, SH / 2), bevel=.003), "wood")
        hgt = post_top - SH
        o = P(box(f"{name}_backpost", (POST, POST, hgt), (x, y0 + math.sin(RAKE) * hgt / 2, SH + hgt / 2 * math.cos(RAKE)), (-RAKE, 0, 0), .009, 1), "wood")
        top = Vector((x, y0 + math.sin(RAKE) * hgt, SH + hgt * math.cos(RAKE)))
        P(lathe(f"{name}_finial", [(.03, 0), (.032, .012), (.022, .02), (.026, .035), (.03, .05), (.02, .065), (.012, .08), (.004, FIN - .005), (0, FIN)], 16, tuple(top)), "wood")
    # seat frame: rails and the apron with a shallow pointed cusp in front
    for sy, w in ((-1, SW - 2 * LEG), (1, SW - 2 * POST)):
        P(box(f"{name}_rail_fb", (w, .024, .075), (0, sy * (SD / 2 - .012), SH - .0375), bevel=.002), "wood")
    for sx in (-1, 1):
        P(box(f"{name}_rail_side", (.024, SD - .1, .075), (sx * (SW / 2 - .012), 0, SH - .0375), bevel=.002), "wood")
    # stretchers: an H at 150 mm
    for sx in (-1, 1):
        P(box(f"{name}_str_side", (.022, SD - .08, .028), (sx * (SW / 2 - .025), 0, .15), bevel=.002), "wood")
    P(box(f"{name}_str_mid", (SW - .06, .022, .028), (0, .02, .15), bevel=.002), "wood")
    # the seat board and its pad (horsehair under velvet, close-nailed)
    P(box(f"{name}_seatboard", (SW + .016, SD + .016, .022), (0, 0, SH + .011), bevel=.004), "wood")
    P(sag_box(f"{name}_pad", (SW - .03, SD - .05, .05), (0, -.008, SH + .022 + .022), .014), "velvet")
    for i in range(23):
        x = -SW / 2 + .03 + i * (SW - .06) / 22
        P(ellipsoid(f"{name}_nail", (.005, .005, .004), (x, -SD / 2 + .02, SH + .04), seg=8), "brass")
    # the back: between the raked posts, a lower rail, a pointed equilateral arch, a trefoil in the arch, a velvet panel
    def on_back(x, z):
        """A point in the plane of the raked back at height z (from the seat) and x."""
        h = z - SH
        return Vector((x, SD / 2 - POST / 2 + math.sin(RAKE) * h, SH + h * math.cos(RAKE)))
    a = SW / 2 - POST        # half the span inside the posts
    z_spring = BACK - .05 - 1.732 * a * math.cos(RAKE) - .02   # the arch springs so its apex is at BACK - 50
    z_spring = BACK - 1.732 * a - .015
    rail_lo = SH + .2
    for z, hgt in ((rail_lo, .06), (z_spring - .03, .05)):
        c = on_back(0, z)
        P(box(f"{name}_backrail", (2 * a + .01, .03, hgt), tuple(c), (-RAKE, 0, 0), .003), "wood")
    for side in (-1, 1):
        pts, rad = [], []
        for i in range(13):
            th = math.radians(180 - 60 * i / 12)
            xl = a + 2 * a * math.cos(th)
            zl = 2 * a * math.sin(th)
            pts.append(tuple(on_back(-side * xl if side > 0 else xl, z_spring + zl)))
            rad.append(1.0)
        if side > 0:
            pts = [tuple(on_back(-(a + 2 * a * math.cos(math.radians(180 - 60 * i / 12))), z_spring + 2 * a * math.sin(math.radians(180 - 60 * i / 12)))) for i in range(13)]
        P(tube(f"{name}_arch", pts, rad, .016), "wood")
    apex = on_back(0, z_spring + 1.732 * a)
    P(lathe(f"{name}_crocket", [(.018, 0), (.012, .03), (.004, .06), (0, .07)], 10, tuple(apex)), "wood")
    # the trefoil: three rings round a point in the arch
    tc_z = z_spring + .62 * a
    for k in range(3):
        an = math.radians(90 + 120 * k)
        cx, cz = math.cos(an) * .045, math.sin(an) * .045
        pts = [tuple(on_back(cx + .04 * math.cos(t * TAU / 16), tc_z + cz + .04 * math.sin(t * TAU / 16))) for t in range(17)]
        P(tube(f"{name}_trefoil", pts, [1] * 17, .006), "wood")
    # the pierced back below the arch: a mullion and two lancets with pointed cusped heads, as the Gothic Revival
    # side chairs have it, and a boss where they meet under the arch's rail
    lan_top = z_spring - .035
    lan_bot = rail_lo + .03
    P(box(f"{name}_mullion", (.022, .026, lan_top - lan_bot), tuple(on_back(0, (lan_top + lan_bot) / 2)), (-RAKE, 0, 0), .003), "wood")
    for sx in (-1, 1):
        cx, ha = sx * a / 2, a / 2 - .016
        hgt = 1.732 * ha
        spring = lan_top - hgt - .01
        for side in (-1, 1):
            pts = []
            for i in range(9):
                th = math.radians(180 - 60 * i / 8)
                xl = ha + 2 * ha * math.cos(th)
                pts.append(tuple(on_back(cx - side * xl, spring + 2 * ha * math.sin(th))))
            P(tube(f"{name}_lancet_head", pts, [1] * 9, .008), "wood")
            P(box(f"{name}_lancet_jamb", (.016, .02, spring - lan_bot), tuple(on_back(cx + side * ha, (spring + lan_bot) / 2)), (-RAKE, 0, 0), .003), "wood")
        P(ellipsoid(f"{name}_cusp", (.012, .01, .012), tuple(on_back(cx, spring + hgt * .55)), (-RAKE, 0, 0), seg=10), "wood")
    P(ellipsoid(f"{name}_boss", (.022, .016, .022), tuple(on_back(0, lan_top - .01)), (-RAKE, 0, 0), seg=14), "wood")
    # spindles in the arch below the trefoil: three
    for x in (-a * .55, 0, a * .55):
        b0, b1 = on_back(x, z_spring - .005), on_back(x, z_spring + .2 * (1 - abs(x) / a) + .05)
        P(tube(f"{name}_spindle", [tuple(b0), tuple(b0.lerp(b1, .5)), tuple(b1)], [1, 1.5, 1], .009), "wood")
    tag_all(root, "chairs")
    for o in ps:
        o["tag"] = "chairs"
    dims = {
        "seat_h": (Vector((-SW / 2 - .06, -SD / 2, 0)), Vector((-SW / 2 - .06, -SD / 2, SH)), "450 mm seat"),
        "seat_w": (Vector((-SW / 2, -SD / 2 - .08, 0)), Vector((SW / 2, -SD / 2 - .08, 0)), "500 mm wide"),
        "seat_d": (Vector((SW / 2 + .08, -SD / 2, 0)), Vector((SW / 2 + .08, SD / 2, 0)), "460 mm deep"),
        "back": (Vector((SW / 2 + .1, SD / 2, 0)), Vector((SW / 2 + .1, SD / 2, BACK)), "1500 mm to apex"),
        "finial": (Vector((-SW / 2 - .12, SD / 2, 0)), Vector((-SW / 2 - .12, SD / 2, post_top * math.cos(RAKE) + FIN + SH * (1 - math.cos(RAKE)))), "finials %d mm" % round((post_top * math.cos(RAKE) + FIN + SH * (1 - math.cos(RAKE))) * 1000)),
    }
    return root, dims


# ======================================================================== the pillar
def ngon_profile(name, prof, n=7, rot0=0.0, parent=None):
    """A seven-sided moulded piece from a profile of (apothem, z), bottom to top (a torus, a scotia, an ogee...)."""
    bm = bmesh.new()
    off = rot0 + math.pi / n
    rings = []
    for ap, z in prof:
        rc = ap / math.cos(math.pi / n)
        rings.append([bm.verts.new((rc * math.cos(off + i * TAU / n), rc * math.sin(off + i * TAU / n), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    ob = bm_obj(name, bm, parent)
    m = ob.modifiers.new("bv", "BEVEL")
    m.width, m.segments, m.limit_method, m.angle_limit = .003, 2, "ANGLE", math.radians(40)
    return ob


def build_pillar(name="pillar", face0=math.radians(270), worn=True):
    """Seven-sided, 1150 mm high, a flat's middle toward face0. Base: a plinth, a torus and a scotia; the shaft with a
    sunk panel on each face and signs cut into them; the capital an ogee under an abacus the box stands on."""
    import random
    rnd = random.Random(7)
    root = empty(name)
    H = 1.150
    def P(o):
        o.parent = root
        o["part"] = "pillar"
        return o
    rot = face0
    def ogee(a0, a1, z0, z1, k=10):
        return [(a0 + (a1 - a0) * (.5 - .5 * math.cos(math.pi * i / k)), z0 + (z1 - z0) * i / k) for i in range(k + 1)]
    base = [(.280, 0), (.280, .085), (.262, .09), (.262, .1)]
    base += [(.205 + .05 * math.sin(math.pi * i / 8), .1 + .07 * i / 8) for i in range(9)]     # the torus
    base += [(.2 - .018 * math.sin(math.pi * i / 6), .17 + .025 * i / 6) for i in range(7)]      # the scotia
    base += [(.186, .2), (.18, .205)]
    pb = P(ngon_profile(f"{name}_base", base, rot0=rot))
    shaft = P(ngon_prism(f"{name}_shaft", .170, .2, H - .13, rot0=rot, bevel=0))
    bm = bmesh.new()
    bm.from_mesh(shaft.data)
    side = [f for f in bm.faces if abs(f.normal.z) < .1]
    bmesh.ops.inset_individual(bm, faces=side, thickness=.026, depth=0)
    for f in side:
        for v in f.verts:
            v.co -= f.normal * .011
    bm.to_mesh(shaft.data)
    bm.free()
    m = shaft.modifiers.new("bv", "BEVEL")
    m.width, m.segments, m.limit_method = .004, 2, "ANGLE"
    # the signs: an alien script cut into the sunk panels (strokes, hooks, rings), seven to a face, never the same
    # twice, and the three-lobed eye on the face toward the room. Carved into the remeshed shaft vertex by vertex:
    # each vertex on a panel is pushed in by how close it lies to a stroke, so the cuts are clean V-grooves
    r = shaft.modifiers.new("remesh", "REMESH")
    r.mode, r.voxel_size = "VOXEL", .0022
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(shaft.evaluated_get(dg))
    shaft.modifiers.clear()
    shaft.data = me
    AP = .170 - .011                       # the panels' plane
    strokes = {}
    for k in range(7):
        segs = []
        for j, z in enumerate((.3, .4, .5, .6, .7, .8, .9)):
            if k == 0 and j == 2:
                for q in range(3):
                    an = math.radians(90 + 120 * q)
                    cx, cz = math.cos(an) * .02, z + math.sin(an) * .02
                    pts = [(cx + .018 * math.cos(an) * math.cos(i * TAU / 20) - .011 * math.sin(an) * math.sin(i * TAU / 20),
                            cz + .018 * math.sin(an) * math.cos(i * TAU / 20) + .011 * math.cos(an) * math.sin(i * TAU / 20)) for i in range(21)]
                    segs += list(zip(pts, pts[1:]))
                segs += [((-.004, z), (.004, z))]
                continue
            for st in range(rnd.randint(2, 4)):
                if rnd.random() < .6:
                    L = rnd.uniform(.02, .045)
                    ang = math.radians(rnd.choice((0, 90, 45, -45, 30, -60)) + rnd.uniform(-6, 6))
                    u0, z0 = rnd.uniform(-.02, .02), z + rnd.uniform(-.022, .022)
                    segs.append(((u0 - math.cos(ang) * L / 2, z0 - math.sin(ang) * L / 2), (u0 + math.cos(ang) * L / 2, z0 + math.sin(ang) * L / 2)))
                else:
                    rr = rnd.uniform(.01, .02)
                    u0, z0 = rnd.uniform(-.015, .015), z + rnd.uniform(-.018, .018)
                    sweep, a0 = rnd.choice((1.0, .6, .75)), rnd.uniform(0, TAU)
                    pts = [(u0 + rr * math.cos(a0 + i * TAU * sweep / 14), z0 + rr * math.sin(a0 + i * TAU * sweep / 14)) for i in range(15)]
                    segs += list(zip(pts, pts[1:]))
        strokes[k] = segs
    W2, DEPTH = .0042, .005
    def dseg(u, z, a, b):
        ax, az = a
        bx, bz = b
        dx, dz = bx - ax, bz - az
        h = max(0.0, min(1.0, ((u - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz + 1e-12)))
        return math.hypot(u - ax - dx * h, z - az - dz * h)
    for v in shaft.data.vertices:
        p = v.co
        if p.z < .25 or p.z > .95:
            continue
        ang = math.atan2(p.y, p.x) - rot
        k = round(ang / (TAU / 7)) % 7
        a = rot + k * TAU / 7
        n = Vector((math.cos(a), math.sin(a), 0))
        t = Vector((-math.sin(a), math.cos(a), 0))
        if abs(p.dot(n) - AP) > .002:
            continue
        u = p.dot(t)
        d = min(dseg(u, p.z, s0, s1) for s0, s1 in strokes[k])
        if d < W2:
            p -= n * DEPTH * (1 - (d / W2) ** 2)
    cap = [(.172, H - .13), (.176, H - .125)] + ogee(.176, .214, H - .125, H - .06) + [(.222, H - .058), (.222, H - .005), (.218, H)]
    pc = P(ngon_profile(f"{name}_capital", cap, rot0=rot))
    if worn:
        wear(pb, .004, .0025, .05)
        wear(shaft, .0025, .0011, .04, remesh=False)
        wear(pc, .004, .0025, .05)
    empty("box_spot", root, (0, 0, H))
    tag_all(root, "pillar")
    flat_mid = Vector((math.cos(rot), math.sin(rot), 0))
    t = Vector((-math.sin(rot), math.cos(rot), 0))
    dims = {
        "height": (flat_mid * .3 + t * .36, flat_mid * .3 + t * .36 + Vector((0, 0, H)), "1150 mm"),
        "top": (t * .222 + Vector((0, 0, H + .02)) + flat_mid * .3, -t * .222 + Vector((0, 0, H + .02)) + flat_mid * .3, "440 mm top"),
        "shaft": (flat_mid * .25 + t * .17 + Vector((0, 0, .62)), flat_mid * .25 - t * .17 + Vector((0, 0, .62)), "340 mm shaft"),
        "base": (flat_mid * .45 + t * .28, flat_mid * .45 - t * .28, "560 mm base"),
    }
    return root, dims


# ======================================================================== the statue
def build_statue(name="statue"):
    """A black stone idol: a tall hooded robed figure, arms folded in its sleeves, the hood's mouth dark, a
    three-lobed eye cut on its breast; on a plinth 520 square and 450 high. 2450 mm overall."""
    root = empty(name)
    PH, PW = .450, .520
    pl = box(f"{name}_plinth", (PW, PW, PH - .06), (0, 0, (PH - .06) / 2), bevel=.01, parent=root)
    pl["part"] = "pillar"
    cap = box(f"{name}_plinth_cap", (PW + .04, PW + .04, .06), (0, 0, PH - .03), bevel=.012, parent=root)
    cap["part"] = "pillar"
    z0 = PH
    E = []
    # the robe: a long bell falling to the plinth, wider at the hem, the back flat-ish
    for z, rx, ry in ((.06, .30, .25), (.3, .285, .23), (.6, .26, .2), (.9, .245, .185), (1.15, .24, .18)):
        E.append(("ELLIPSOID", (0, .01, z0 + z), .9, (rx, ry, .2), None))
    # the hem spreading on the plinth
    E.append(("ELLIPSOID", (0, -.03, z0 + .03), .9, (.34, .29, .06), None))
    # chest and shoulders (540 wide)
    E.append(("ELLIPSOID", (0, .01, z0 + 1.42), .9, (.24, .16, .24), None))
    for sx in (-1, 1):
        E.append(("ELLIPSOID", (sx * .2, .02, z0 + 1.55), .9, (.1, .12, .09), None))
        # the wide sleeves hanging from the shoulders to the folded arms
        E.append(("CAPSULE", (sx * .19, -.06, z0 + 1.36), .9, (.13, .085, .085), (0, math.radians(sx * 70), 0)))
    # the folded arms: the sleeves meeting across the body, hands hidden in them
    E.append(("CAPSULE", (0, -.15, z0 + 1.24), .9, (.17, .085, .08), (0, 0, 0)))
    # the hood: high and peaked, a little forward; the cowl round the neck onto the shoulders
    E.append(("ELLIPSOID", (0, -.01, z0 + 1.80), .9, (.14, .165, .19), None))
    E.append(("ELLIPSOID", (0, .03, z0 + 1.93), .9, (.08, .1, .08), None))
    E.append(("ELLIPSOID", (0, .04, z0 + 1.63), .9, (.2, .17, .1), None))
    body = metaball_mesh(f"{name}_robe", E, .018, root)
    body["part"] = "statue"
    # drapery: long vertical folds, deeper toward the hem
    weight_by(body, "folds", lambda c: (1.6 - (c.z - z0)) / 1.4)
    displace(body, "WOOD", .028, group="folds", wood_type="BANDNOISE", noise_basis_2="SIN", noise_scale=.07, turbulence=2.0)
    body.modifiers["disp"].direction = "NORMAL"
    sub = body.modifiers.new("smooth", "SMOOTH")
    sub.factor, sub.iterations = .5, 3
    # the hood's mouth: a deep cavity, the face lost in it
    cav = ellipsoid(f"{name}_hoodcut", (.1, .14, .145), (0, -.15, z0 + 1.77), parent=root)
    boolean(body, cav)
    # the three-lobed eye cut into the breast
    for q in range(3):
        an = math.radians(90 + 120 * q)
        c = ellipsoid(f"{name}_eyecut", (.028, .03, .048), (math.cos(an) * .04, -.165, z0 + 1.47 + math.sin(an) * .04), (0, an - math.pi / 2, 0), parent=root)
        c.rotation_euler = (math.radians(90), an - math.pi / 2, 0)
        boolean(body, c)
    tag_all(root, "statues")
    dims = {
        "overall": (Vector((.4, 0, 0)), Vector((.4, 0, z0 + 2.0)), "2450 mm overall"),
        "figure": (Vector((-.42, 0, z0)), Vector((-.42, 0, z0 + 2.0)), "figure 2000 mm"),
        "plinth": (Vector((-PW / 2, -PW / 2 - .1, 0)), Vector((PW / 2, -PW / 2 - .1, 0)), "plinth 520 mm"),
        "shoulders": (Vector((-.27, -.3, z0 + 1.6)), Vector((.27, -.3, z0 + 1.6)), "shoulders 540 mm"),
    }
    return root, dims


# ======================================================================== the skeleton
def build_skeleton(name="skeleton"):
    """Edwin Lillibridge: a skeleton, 1720 mm standing, in a rotted 1890s three-piece tweed suit, sitting on the floor
    with his back in the corner (-Y), legs out toward +Y... the front of the model is -Y as everywhere else, so here he
    faces -Y: his back toward +Y, his legs out toward -Y."""
    root = empty(name)
    parts = []
    def P(o, m):
        o.parent = root
        o["part"] = m
        parts.append(o)
        return o
    V = lambda x, y, z: Vector((x, -y, z))       # written facing +Y, mirrored to face -Y
    # the joints (seated against the wall behind at y = -.14)
    pel = V(0, .02, .13)
    sacrum = V(0, -.06, .17)
    t12 = V(0, -.1, .4)
    c7 = V(.0, -.08, .66)
    neck = V(.02, -.04, .72)
    head = V(.075, .04, .82)
    sh = {s: V(s * .185, -.07, .62) for s in (-1, 1)}
    el = {-1: V(-.24, .04, .38), 1: V(.25, .03, .40)}
    wr = {-1: V(-.07, .2, .27), 1: V(.13, .3, .33)}
    hip = {s: V(s * .09, .06, .12) for s in (-1, 1)}
    kn = {-1: V(-.12, .5, .11), 1: V(.13, .38, .40)}
    an = {-1: V(-.14, .88, .08), 1: V(.15, .64, .09)}
    # --- bones that show: skull, jaw, neck, the hands' bones and wrists, a few ribs, the shins' ends at the boots
    # the skull: cranium 190 long, 145 wide, 150 high; face below; orbits and the nose cut; tipped to his left, fallen
    sk = empty(f"{name}_head", root)
    sk.location = head
    sk.rotation_euler = (math.radians(18), math.radians(-28), math.radians(-14))
    cran = ellipsoid(f"{name}_cranium", (.0725, .095, .075), (0, -.01, .03), parent=sk, seg=32)
    cran["part"] = "bone"
    face = ellipsoid(f"{name}_face", (.055, .045, .055), (0, .065, -.03), parent=sk, seg=24)
    face["part"] = "bone"
    for sx in (-1, 1):
        cheek = ellipsoid(f"{name}_cheek", (.02, .03, .015), (sx * .05, .06, -.02), parent=sk, seg=12)
        cheek["part"] = "bone"
        o = ellipsoid(f"{name}_orbit", (.019, .03, .017), (sx * .029, .1, .005), parent=sk, seg=16)
        boolean(face, o)
        boolean(cran, o)
    nose = ellipsoid(f"{name}_nasal", (.011, .03, .016), (0, .11, -.028), (math.radians(-10), 0, 0), parent=sk, seg=12)
    boolean(face, nose)
    # the jaw: a U of bone, dropped a little open
    jaw_pts = [(-.048, .0, -.06), (-.045, .05, -.085), (-.02, .09, -.1), (0, .095, -.102), (.02, .09, -.1), (.045, .05, -.085), (.048, .0, -.06)]
    jaw = tube(f"{name}_jaw", [tuple(Vector(p) + Vector((0, 0, -.006))) for p in jaw_pts], [1.2, 1.1, 1, 1, 1, 1.1, 1.2], .012, sk)
    jaw["part"] = "bone"
    for i in range(10):
        x = -.025 + i * .0055
        t = box(f"{name}_tooth", (.005, .006, .009), (x, .1, -.062), bevel=.001, parent=sk)
        t["part"] = "bone"
    for o in [sk] + list(sk.children):
        parts.append(o)
    # the neck: seven vertebrae from c7 to under the skull
    for i in range(7):
        p = c7.lerp(neck, i / 6)
        P(lathe(f"{name}_vert", [(.0, -.009), (.016, -.008), (.018, 0), (.016, .008), (0, .009)], 10, tuple(p), sx=1.4), "bone")
    # the ribs: twelve pairs on the spine, arcs round to the sternum, showing where the shirt is torn open
    spine_pts = [sacrum, sacrum.lerp(t12, .5), t12, t12.lerp(c7, .5), c7]
    P(tube(f"{name}_spine", [tuple(p) for p in spine_pts], [1.3, 1.1, 1, .9, .8], .016), "bone")
    for i in range(10):
        f = i / 9
        sp = t12.lerp(c7, .2 + .75 * (1 - f))
        w = .13 * (.55 + .45 * math.sin(math.pi * (.25 + .75 * f)))
        d = .1 * (.6 + .4 * math.sin(math.pi * (.2 + .8 * f)))
        for s in (-1, 1):
            pts = []
            for j in range(9):
                t = j / 8
                ang = math.pi * t
                pts.append(tuple(sp + V(s * w * math.sin(ang), d * (1 - math.cos(ang)) * .9 + .01, -.03 * t - .02 * f * t)))
            P(tube(f"{name}_rib", pts, [1] * 9, .0055), "bone")
    P(box(f"{name}_sternum", (.03, .012, .15), tuple(t12.lerp(c7, .62) + V(0, .19, -.03)), (math.radians(-12), 0, 0), .004), "bone")
    # the hands: carpals, five metacarpals and phalanges each, curled loosely, out of the cuffs
    def hand(s, w, fwd, up):
        fwd, up = fwd.normalized(), up.normalized()
        side = fwd.cross(up).normalized() * s
        P(ellipsoid(f"{name}_carpals", (.022, .02, .01), tuple(w + fwd * .02), parent=None, seg=10), "bone")
        for k in range(5):
            o = (k - 2) * .012
            base = w + fwd * .03 + side * o
            if k == 0:  # the thumb, off to the side and down
                pts = [base, base + fwd * .025 + side * .02, base + fwd * .045 + side * .025 - up * .012, base + fwd * .06 + side * .02 - up * .025]
            else:
                L = .065 + (.012 if k in (2, 3) else 0)
                pts = [base, base + fwd * L * .55, base + fwd * L * .85 - up * .015, base + fwd * L - up * .04]
            P(tube(f"{name}_finger", [tuple(p) for p in pts], [1.2, 1, .9, .75], .0055), "bone")
    hand(-1, wr[-1], V(.45, .4, -.2) - V(0, 0, 0), V(0, 0, 1))
    hand(1, wr[1], V(-.2, .5, .1) - V(0, 0, 0), V(0, 0, 1))
    # the wrists between cuff and hand: radius and ulna
    for s in (-1, 1):
        a = el[s].lerp(wr[s], .7)
        for o in (-.008, .008):
            P(tube(f"{name}_forearm_bone", [tuple(a + Vector((o, 0, 0))), tuple(wr[s] + Vector((o, 0, 0)))], [1, 1.2], .007), "bone")
    # --- the suit: trousers, jacket, waistcoat, collar; rotted, torn, sagging on the bones
    for s in (-1, 1):
        # trousers: hip to knee to the boot top, baggy, the hem torn
        boot_top = kn[s].lerp(an[s], .82)
        P(tube(f"{name}_trouser", [tuple(hip[s] + V(0, -.02, .02)), tuple(hip[s].lerp(kn[s], .5)), tuple(kn[s]), tuple(kn[s].lerp(boot_top, .55)), tuple(boot_top)],
               [1.25, 1.1, .95, .85, .9], .068), "tweed")
        # the shin bone just showing above the boot where the cloth has rotted
        P(tube(f"{name}_tibia_end", [tuple(boot_top), tuple(an[s])], [1, 1.2], .013), "bone")
        # boots: high lace boots, 280 long, heel 30
        d = an[s] - kn[s]
        fwd = Vector((d.x, d.y, 0)).normalized() if s < 0 else Vector((0, -1, 0))
        toe = an[s] + fwd * .2 + Vector((0, 0, -.04))
        heel = an[s] - fwd * .05 + Vector((0, 0, -.05))
        P(tube(f"{name}_boot_shaft", [tuple(an[s] + Vector((0, 0, .1))), tuple(an[s])], [1, 1.05], .048), "leather")
        P(tube(f"{name}_boot_foot", [tuple(heel), tuple(an[s] + fwd * .05 + Vector((0, 0, -.03))), tuple(toe)], [1, 1.05, .75], .045), "leather")
    # the seat of the trousers on the floor
    P(ellipsoid(f"{name}_seat", (.19, .14, .09), tuple(pel + V(0, -.02, -.02)), seg=20), "tweed")
    # the jacket and waistcoat: a metaball body round the spine, open at the throat, slumped
    J = []
    for t, rx, ry in ((0, .19, .13), (.3, .19, .13), (.6, .2, .12), (.85, .21, .11)):
        p = sacrum.lerp(c7, t)
        J.append(("ELLIPSOID", tuple(p + V(0, .05, 0)), .9, (rx, ry, .1), None))
    for s in (-1, 1):
        J.append(("ELLIPSOID", tuple(sh[s] + V(0, .01, 0)), .9, (.07, .07, .06), None))
    # the jacket's skirts falling over the hips onto the floor
    J.append(("ELLIPSOID", tuple(pel + V(0, .0, .03)), .9, (.23, .17, .07), None))
    jacket = metaball_mesh(f"{name}_jacket", J, .015, root)
    jacket["part"] = "tweed"
    parts.append(jacket)
    # the shirt torn open over the breastbone: cut the jacket's front between the lapels, so the ribs show
    cut = ellipsoid(f"{name}_opencut", (.075, .08, .14), tuple(t12.lerp(c7, .62) + V(.01, .18, .0)), parent=root)
    boolean(jacket, cut)
    displace(jacket, "CLOUDS", .02, noise_scale=.05)
    # lapels: two flat wedges either side of the opening
    for s in (-1, 1):
        a0 = c7 + V(s * .06, .12, -.02)
        a1 = t12.lerp(c7, .25) + V(s * .1, .18, 0)
        P(tube(f"{name}_lapel", [tuple(a0), tuple(a0.lerp(a1, .5) + V(s * .02, .02, 0)), tuple(a1)], [1, 1.2, .6], .018), "tweed")
    # sleeves: shoulder to elbow to a ragged cuff short of the wrist
    for s in (-1, 1):
        cuff = el[s].lerp(wr[s], .7)
        P(tube(f"{name}_sleeve", [tuple(sh[s]), tuple(sh[s].lerp(el[s], .5)), tuple(el[s]), tuple(el[s].lerp(cuff, .5)), tuple(cuff)],
               [1.1, 1, .95, .9, .95], .055), "tweed")
    # the collar and the rag of a tie
    P(tube(f"{name}_collar", [tuple(c7 + V(-.06, .02, .02)), tuple(c7 + V(0, .08, .0)), tuple(c7 + V(.06, .02, .02))], [1, 1, 1], .018), "linen")
    # the bowler fallen by his right hip, crown 125 high, brim 300 x 270, the press card in its band
    hat = empty(f"{name}_hat", root)
    hat.location = V(.36, .14, 0)
    hat.rotation_euler = (math.radians(4), math.radians(-6), math.radians(30))
    hb = lathe(f"{name}_bowler", [(.15, .0), (.152, .006), (.145, .012), (.12, .018), (.098, .024), (.1, .05), (.098, .09), (.085, .115), (.05, .135), (0, .14)], 32, parent=hat, sx=1.0, sy=.9)
    hb["part"] = "felt"
    band = lathe(f"{name}_hatband", [(.101, .022), (.103, .025), (.103, .045), (.101, .048)], 32, parent=hat, sy=.9)
    band["part"] = "leather"
    card = box(f"{name}_presscard", (.05, .002, .03), (0, -.093, .045), (0, 0, 0), .001, parent=hat)
    card["part"] = "paper"
    parts += [hat, hb, band, card]
    # his notebook in his lap under the left hand, its brass clasp what shines
    nb = box(f"{name}_notebook", (.095, .155, .015), tuple(wr[-1] + V(.06, .02, -.03)), (math.radians(8), math.radians(-6), math.radians(25)), .003, parent=root)
    nb["part"] = "leather"
    clasp = box(f"{name}_shine", (.012, .03, .004), (0, 0, .0095), (0, 0, 0), .001, parent=nb)
    clasp.location = (.045, 0, .0)
    clasp["part"] = "brass"
    parts += [nb, clasp]
    sp_ = empty("notes_spot", nb, (.045, 0, .01))
    tag_all(root, "skeleton")
    lo = .0
    dims = {
        "seated": (V(-.45, -.14, 0), V(-.45, -.14, head.z + .1), "seated %d mm" % round((head.z + .1) * 1000)),
        "legs": (V(-.3, -.14, -.0), V(-.3, an[-1].y + .22, 0), "%d mm to the toe" % round((an[-1].y + .22 + .14) * 1000)),
        "skull": (head + V(.1, 0, -.1), head + V(.1, 0, .08), "skull + jaw 225 mm"),
        "femur": (hip[-1] + V(0, 0, .12), kn[-1] + V(0, 0, .12), "femur %d mm" % round((kn[-1] - hip[-1]).length * 1000)),
        "tibia": (kn[1] + V(.12, 0, 0), an[1] + V(.12, 0, 0), "tibia %d mm" % round((an[1] - kn[1]).length * 1000)),
        "humerus": (sh[1] + V(.1, 0, 0), el[1] + V(.1, 0, 0), "humerus %d mm" % round((el[1] - sh[1]).length * 1000)),
    }
    return root, dims


def realize(root):
    """Apply every modifier and turn curves into meshes under root, deleting the boolean cutters."""
    obs = [root] + list(root.children_recursive)
    dg = bpy.context.evaluated_depsgraph_get()
    for o in obs:
        if o.get("cutter"):
            continue
        if o.type in ("MESH", "CURVE"):
            ev = o.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(ev)
            if o.type == "CURVE":
                n = bpy.data.objects.new(o.name, me)
                bpy.context.scene.collection.objects.link(n)
                n.parent, n.matrix_parent_inverse = o.parent, o.matrix_parent_inverse.copy()
                n.location, n.rotation_euler, n.scale = o.location, o.rotation_euler, o.scale
                for k in o.keys():
                    n[k] = o[k]
                bpy.data.objects.remove(o, do_unlink=True)
            else:
                o.modifiers.clear()
                o.data = me
    for o in [x for x in bpy.data.objects if x.get("cutter")]:
        bpy.data.objects.remove(o, do_unlink=True)


# ======================================================================== sculpted forms from TRELLIS.2 (the model3d skill)
def import_sculpt(path, name, height, front_rot=0.0, voxel=None, faces=None, keep_tex=False):
    """A sculpted organic form made with model3d (TRELLIS.2) from the reference picture: imported, scaled to its
    measured height, stood on the floor at the origin, turned so its front is -Y; remeshed and decimated cleanly."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    root = empty(name)
    bpy.context.view_layer.update()
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in meshes:
        for v in o.data.vertices:
            w = o.matrix_world @ v.co
            mn = Vector(map(min, mn, w))
            mx = Vector(map(max, mx, w))
    s = height / (mx.z - mn.z)
    c = (mn + mx) / 2
    for o in meshes:
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
        o.data.transform(Matrix.Rotation(front_rot, 4, "Z") @ Matrix.Diagonal((s, s, s, 1)) @ Matrix.Translation(Vector((-c.x, -c.y, -mn.z))))
        o.parent = root
        o["part"] = name
        if voxel:
            r = o.modifiers.new("remesh", "REMESH")
            r.mode, r.voxel_size = "VOXEL", voxel
        if faces:
            d = o.modifiers.new("dec", "DECIMATE")
            n_est = max(1, len(o.data.polygons))
            d.ratio = 1.0
            o["dec_faces"] = faces
    for o in new:
        if o.type != "MESH" and o is not root and not o.children:
            bpy.data.objects.remove(o, do_unlink=True)
    return root, [o for o in root.children if o.type == "MESH"]


def build_skeleton_sculpt(name="skeleton"):
    """Edwin Lillibridge sculpted with model3d from the reference picture (skeleton_clean.png), scaled to sit
    950 mm high (his skull's crown), notebook and brass clasp and the notes' spot added in Blender."""
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "preview" / "vault" / "skeleton_raw.glb"
    root, meshes = import_sculpt(path, name, .95, front_rot=float(os.environ.get("SKEL_ROT", "0")))
    tag_all(root, "skeleton")
    dims = {"seated": (Vector((-.6, 0, 0)), Vector((-.6, 0, .95)), "seated 950 mm")}
    bpy.context.view_layer.update()
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in meshes:
        for v in o.data.vertices:
            mn = Vector(map(min, mn, v.co))
            mx = Vector(map(max, mx, v.co))
    dims["length"] = (Vector((mn.x, mn.y - .08, 0)), Vector((mn.x, mx.y, 0)) + Vector((0, 0, 0)), "%d mm deep" % round((mx.y - mn.y) * 1000))
    dims["width"] = (Vector((mn.x, mn.y - .12, 0)), Vector((mx.x, mn.y - .12, 0)), "%d mm wide" % round((mx.x - mn.x) * 1000))
    return root, dims


def build_statue_sculpt(name="statue"):
    """The black stone idol sculpted with model3d from Codex's reference (statue_clean.png), its own square plinth
    with it, scaled to 2450 overall."""
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "preview" / "vault" / "statue_raw.glb"
    root, meshes = import_sculpt(path, name, 2.45, front_rot=float(os.environ.get("STATUE_ROT", "0")))
    for o in meshes:
        o["part"] = "statue"
    tag_all(root, "statues")
    bpy.context.view_layer.update()
    mn, mx = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in meshes:
        for v in o.data.vertices:
            mn = Vector(map(min, mn, v.co))
            mx = Vector(map(max, mx, v.co))
    dims = {"overall": (Vector((mx.x + .15, 0, 0)), Vector((mx.x + .15, 0, 2.45)), "2450 mm overall"),
            "width": (Vector((mn.x, mn.y - .15, 0)), Vector((mx.x, mn.y - .15, 0)), "%d mm wide" % round((mx.x - mn.x) * 1000))}
    return root, dims
