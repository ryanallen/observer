"""The study's finished props, built by script (exec'd into build_study.py's globals; uses its link, cube, lbox, cyl,
lathe, empty helpers): real books (boards, spine, page block, one object each), the typewriter (an Underwood No. 5 of
the 1920s), the wing armchair.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def _bm_box(bm, x0, y0, z0, x1, y1, z1, mat_index=0):
    vs = [bm.verts.new((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    for f in fs:
        face = bm.faces.new([vs[i] for i in f])
        face.material_index = mat_index


def mesh_from(name, bm, tag, mats=(), parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    for m_ in mats:
        ob.data.materials.append(m_)
    link(ob, tag)                                                         # noqa: F821
    if parent:
        ob.parent = parent
    return ob


BOOK_MATS = []                                                            # [cover, pages], set by build_study before any book


def book(name, w, d, h, loc, rot=(0, 0, 0), tag="books", parent=None, lying=False):
    """A cloth- or leather-bound book, its centre at loc. Local: X its thickness, Y its depth (the spine on +Y), Z its
    height. lying=True lays it flat (its thickness up). The boards overhang the page block by 3 mm."""
    bt, ov = .0028, .003
    bm = bmesh.new()
    _bm_box(bm, -w / 2, -d / 2, -h / 2, -w / 2 + bt, d / 2, h / 2, 0)
    _bm_box(bm, w / 2 - bt, -d / 2, -h / 2, w / 2, d / 2, h / 2, 0)
    _bm_box(bm, -w / 2, d / 2 - bt, -h / 2, w / 2, d / 2, h / 2, 0)
    _bm_box(bm, -w / 2 + bt, -d / 2 + ov, -h / 2 + ov, w / 2 - bt, d / 2 - bt, h / 2 - ov, 1)
    ob = mesh_from(name, bm, tag, BOOK_MATS, parent)
    ob.location = loc
    if lying:
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = (0, math.radians(-90), 0)
        ob.rotation_euler.rotate(Matrix.Rotation(rot[2], 3, "Z").to_euler())
    else:
        ob.rotation_euler = rot
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method = .0008, 2, "ANGLE"
    return ob


def prism_xz(name, parent, pts, y0, y1, tag, bevel=.002):
    """A profile in the (x, z) plane extruded y0..y1, in the parent's frame."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[j], a[i], b[i], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    ob = mesh_from(name, bm, tag, parent=parent)
    if bevel:
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments, bv.limit_method = bevel, 3, "ANGLE"
        bv.harden_normals = True
    return ob


def lpart(fn, parent, *a, **k):
    ob = fn(*a, **k)
    ob.parent = parent
    return ob


def typewriter(tw):
    """An Underwood No. 5 in the empty tw's frame: +X towards the typist, Y across, Z up from the desk. About 300 wide,
    330 deep, 170 high (the carriage 400 wide), black enamel, nickel, a sheet in the platen."""
    T = "typewriter"
    side = [(.15, 0), (.152, .02), (.115, .045), (.03, .1), (-.06, .118), (-.135, .12), (-.158, .1), (-.162, .02), (-.158, 0)]
    for s in (-1, 1):
        prism_xz(f"tw_frame_{'lr'[s > 0]}", tw, side, s * .135 - .008, s * .135 + .008, T, .003)
    lbox("tw_base", tw, -.158, -.128, 0, .148, .128, .012, T)
    lbox("tw_foot_back", tw, -.15, -.14, -.004, -.12, .14, .004, T)
    lbox("tw_foot_front", tw, .12, -.14, -.004, .15, .14, .004, T)
    # the keyboard bed sloping up to the segment, a nameplate on its front
    prism_xz("tw_bed", tw, [(.148, .012), (.148, .022), (.03, .078), (.0, .078), (.0, .012)], -.127, .127, T, .002)
    lbox("tw_nameplate", tw, .148, -.07, .014, .151, .07, .021, T)
    # the back deck (the ribbon cover) and the segment's open top
    prism_xz("tw_deck", tw, [(-.155, .1), (-.03, .1), (-.03, .112), (-.06, .118), (-.135, .12), (-.155, .112)], -.127, .127, T, .003)
    for k in range(44):                                                   # the typebars, fanned into the segment
        a = math.radians(-78 + k * 156 / 43)
        o_ = Vector((-.035, 0, .1))
        p0 = o_ + Vector((.072 * math.cos(a), .072 * math.sin(a) * 1.25, -.022))
        p1 = o_ + Vector((.03 * math.cos(a), .03 * math.sin(a) * 1.2, -.004))
        c = cyl(f"tw_typebar_{k}", .0011, p0, p1, 4, T)                  # noqa: F821
        c.parent = tw
    seg = lathe("tw_segment", [(.03, -.006), (.037, -.006), (.037, .004), (.03, .004)], (-.035, 0, .096), (-.035, 0, 1.096), 40, T)   # noqa: F821
    seg.parent = tw
    # the keys: four banked rows of glass-topped keys on their levers, nickel rims; the space bar
    for r in range(4):
        n_ = 11 if r < 3 else 10
        xk = .132 - r * .021
        zk = .036 + r * .0125
        for c_ in range(n_):
            yk = -.112 + c_ * .0222 + (r % 2) * .009 + (r == 3) * .006
            lever = cyl(f"tw_key_lever_{r}_{c_}", .0012, (xk, yk, zk - .006), (xk - .02, yk, zk - .03), 4, T)   # noqa: F821
            lever.parent = tw
            rim = lathe(f"tw_key_rim_{r}_{c_}", [(.0055, 0), (.0068, .0005), (.0068, .0032), (.0058, .0036), (.0058, .002), (0, .002)],   # noqa: F821
                        (xk, yk, zk), (xk + .25, yk, zk + 1), 16, T)
            rim.parent = tw
            top = lathe(f"tw_key_top_{r}_{c_}", [(0, .0022), (.0057, .0022), (.0057, .0031), (0, .0033)], (xk, yk, zk), (xk + .25, yk, zk + 1), 16, T)   # noqa: F821
            top.parent = tw
    lbox("tw_spacebar", tw, .148, -.085, .028, .158, .085, .035, T)
    for s in (-1, 1):
        c = cyl(f"tw_spacebar_arm_{s}", .0018, (.153, s * .07, .03), (.12, s * .07, .02), 6, T)   # noqa: F821
        c.parent = tw
    # the carriage: rails, the platen and its knobs, the paper table, the bail, the line-space lever
    lbox("tw_carriage_rail", tw, -.165, -.2, .118, -.118, .2, .13, T)
    lbox("tw_carriage_rail_front", tw, -.12, -.2, .124, -.108, .2, .134, T)
    for s in (-1, 1):
        lbox(f"tw_carriage_end_{s}", tw, -.17, s * .2 - .006, .118, -.11, s * .2 + .006, .18, T)
        k_ = lathe(f"tw_platen_knob_{s}", [(0, 0), (.016, 0), (.019, .004), (.019, .018), (.016, .022), (0, .022)],   # noqa: F821
                   (-.14, s * .206, .16), (-.14, s * 1.206, .16), 28, T)
        k_.parent = tw
    pl_ = lathe("tw_platen", [(0, -.19), (.021, -.19), (.022, -.186), (.022, .186), (.021, .19), (0, .19)], (-.14, 0, .16), (-.14, 1, .16), 32, T)   # noqa: F821
    pl_.parent = tw
    c = cyl("tw_bail", .0018, (-.118, -.19, .175), (-.118, .19, .175), 8, T)  # noqa: F821
    c.parent = tw
    for s in (-1, 1):
        c = lathe(f"tw_bail_roller_{s}", [(0, 0), (.004, 0), (.004, .012), (0, .012)], (-.118, s * .05 - .006, .175), (-.118, s * 1.05, .175), 10, T)   # noqa: F821
        c.parent = tw
    prism_xz("tw_paper_table", tw, [(-.158, .17), (-.152, .17), (-.2, .25), (-.206, .25)], -.15, .15, T, .001)
    lbox("tw_scale", tw, -.118, -.15, .148, -.113, .15, .153, T)
    lever = curve("tw_return_lever", [(-.125, -.2, .17), (-.1, -.23, .19), (-.06, -.245, .2), (-.02, -.245, .195)], .0028, T)   # noqa: F821
    lever.parent = tw
    # the ribbon spools under their nickel cups, the ribbon between
    for s in (-1, 1):
        sp_ = lathe(f"tw_spool_cup_{s}", [(0, 0), (.032, 0), (.034, .004), (.033, .014), (.028, .017), (0, .017)],   # noqa: F821
                    (-.09, s * .085, .117), (-.09, s * .085, 1.117), 32, T)
        sp_.parent = tw
    lbox("tw_ribbon", tw, -.093, -.06, .119, -.087, .06, .124, T)
    # the sheet in the platen: up out of the paper table, curling back
    me = bpy.data.meshes.new("tw_paper")
    bm = bmesh.new()
    nu, nv = 14, 4
    vs = []
    for i in range(nu + 1):
        t = i / nu
        a = math.radians(-60 + 150 * min(1, t * 2.2))
        if t < .45:
            x = -.14 + .0225 * math.cos(a)
            z = .16 + .0225 * math.sin(a)
        else:
            u = (t - .45) / .55
            x = -.14 + .0225 * math.cos(math.radians(90)) - .07 * u - .03 * u * u
            z = .1825 + .2 * u
        vs.append([bm.verts.new((x, -.108 + .216 * j / nv, z)) for j in range(nv + 1)])
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
    ob = mesh_from("tw_paper", bm, T, parent=tw, smooth=True)
    ob.modifiers.new("t", "SOLIDIFY").thickness = .0004


def wing_armchair(ac):
    """A leather wing armchair in the empty ac's frame (it faces -Y, the fire): sprung seat, cushion, rolled arms,
    wings, buttoned back, turned feet. About 760 wide, 800 deep, 1120 high."""
    T = "chair"

    def soft(name, x0, y0, z0, x1, y1, z1, r=.03, sub=2):
        ob = lbox(name, ac, x0, y0, z0, x1, y1, z1, T)                    # noqa: F821
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments = r, 4
        sd = ob.modifiers.new("sub", "SUBSURF")
        sd.levels = sd.render_levels = sub
        for p in ob.data.polygons:
            p.use_smooth = True
        return ob
    soft("armchair_seat", -.3, -.3, .2, .3, .32, .42, .04)
    soft("armchair_cushion", -.27, -.32, .41, .27, .3, .52, .05)
    soft("armchair_back", -.33, .26, .25, .33, .44, 1.08, .06)
    soft("armchair_back_top", -.32, .25, 1.0, .32, .45, 1.12, .05)
    for s in (-1, 1):
        lr = "lr"[s > 0]
        x0_, x1_ = (.29, .39) if s > 0 else (-.39, -.29)
        soft(f"armchair_arm_{lr}", x0_, -.3, .2, x1_, .4, .6, .035)
        roll = cyl(f"armchair_armroll_{lr}", .065, (s * .35, -.36, .6), (s * .35, .4, .6), 24, T)   # noqa: F821
        roll.parent = ac
        for p in roll.data.polygons:
            p.use_smooth = True
        cap_ = lathe(f"armchair_armcap_{lr}", [(0, 0), (.066, 0), (.07, .015), (.06, .03), (0, .035)],   # noqa: F821
                     (s * .35, -.36, .6), (s * .35, -1.36, .6), 24, T)
        cap_.parent = ac
        wx0, wx1 = (.29, .38) if s > 0 else (-.38, -.29)
        soft(f"armchair_wing_{lr}", wx0, .02, .58, wx1, .44, 1.07, .04)
        for k, fy in enumerate((-.25, .38)):
            ft = lathe(f"armchair_foot_{lr}{k}", [(0, 0), (.018, 0), (.022, .02), (.03, .07), (.026, .12), (.032, .15), (.032, .2), (0, .2)],   # noqa: F821
                       (s * .33, fy, 0), (s * .33, fy, 1), 14, T)
            ft.parent = ac
    for k in range(12):                                                    # the buttons in the back's tufting
        bx = -.22 + (k % 4) * .147
        bz = .55 + (k // 4) * .16
        b_ = ball(f"armchair_button_{k}", .008, (bx, .255, bz), (1, .6, 1), T, 8)   # noqa: F821
        b_.parent = ac
