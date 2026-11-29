"""The rendered study: every object gets its finished material (by name, then by tag), boxes get bevelled edges,
the view out becomes a winter sunset over the lower town and Federal Hill with the church, the outside goes under
snow, and the room is lit by the sunset through the west windows, the cool sky and snow, the fire and a low floor
lamp. Exec'd by build_study.py after the scene is built and the clay render setup is made.
"""
import math
import random

import bpy
from mathutils import Vector

rb = random.Random(1936)

# ------------------------------------------------------------------ the palette of materials
M = {
    "walls": m_walls("study_walls"),                                       # noqa: F821
    "trim": m_paint("study_trim", (.11, .12, .1), .5, "trim"),                              # noqa: F821
    "window": m_paint("study_window_paint", (.16, .11, .07), .45, "trim"),                  # noqa: F821
    "floor": m_floor(),                                                                     # noqa: F821
    "slab": mat("floor_slab", (.03, .025, .02), .9),                                        # noqa: F821
    "mahogany": m_wood("mahogany", (.15, .055, .03), .35, "X"),                             # noqa: F821
    "mahogany_y": m_wood("mahogany_y", (.15, .055, .03), .35, "Y"),                         # noqa: F821
    "mahogany_z": m_wood("mahogany_z", (.15, .055, .03), .35, "Z"),                         # noqa: F821
    "oak": m_wood("oak_light", (.3, .17, .08), .45, "Z"),                                   # noqa: F821
    "walnut": m_wood("walnut", (.09, .05, .03), .4, "X"),                                   # noqa: F821
    "brass": m_brass("room_brass", (.6, .42, .2)),                                          # noqa: F821
    "nickel": m_brass("nickel", (.55, .54, .5)),                                            # noqa: F821
    "iron": m_paint("iron_black", (.025, .024, .023), .6, "blackpaint"),                    # noqa: F821
    "radiator": m_paint("radiator", (.33, .31, .27), .5, "iron"),                           # noqa: F821
    "leather_brown": m_leather("leather_brown", (.13, .05, .025), 260.0, (.3, .17, .09)),    # noqa: F821
    "leather_green": m_leather("leather_green", (.03, .07, .04), 600.0, (.1, .14, .08)),     # noqa: F821
    "felt": mat("felt_black", (.02, .02, .022), .95),                                       # noqa: F821
    "wool_coat": m_leather("wool_coat", (.035, .033, .04), 1600.0, (.08, .075, .08)),        # noqa: F821
    "paper": mat("paper", (.78, .72, .6), .8),                                              # noqa: F821
    "ceramic": mat("ceramic", (.8, .78, .72), .15),                                         # noqa: F821
    "wax": mat("wax", (.8, .74, .6), .4),                                                   # noqa: F821
    "stone": m_paint("hearth_stone", (.12, .12, .12), .7, "benchtop"),                       # noqa: F821
    "brick": m_paint("firebrick", (.05, .028, .02), .95, "cardboard"),                        # noqa: F821
    "soot": mat("soot", (.015, .013, .012), .95),                                           # noqa: F821
    "ember": m_emit("ember", (1, .32, .07), 6.0),                                           # noqa: F821
    "charred": mat("charred_log", (.03, .02, .015), .9),                                    # noqa: F821
    "idol": m_paint("idol_stone", (.03, .035, .03), .5, "blackpaint"),                       # noqa: F821
    "gilt": m_brass("gilt_frame", (.5, .36, .14)),                                          # noqa: F821
    "linen": mat("canvas_back", (.42, .36, .26), .9),                                       # noqa: F821
    "cardboard": m_paint("manuscript_box", (.3, .2, .11), .85, "cardboard"),                 # noqa: F821
    "string": mat("string", (.55, .48, .36), .9),                                           # noqa: F821
    "green_glass": mat("green_glass", (.02, .2, .07), .08),                                 # noqa: F821
    "shade": mat("lamp_shade", (.5, .38, .24), .8),                                        # noqa: F821
    "ink": mat("ink_glass", (.02, .02, .03), .05),                                          # noqa: F821
    "pencil": m_paint("pencil", (.55, .4, .05), .4, "enamel"),                               # noqa: F821
    "fur": m_fur(),                                                                         # noqa: F821
    "globe": mat("globe", (.5, .4, .25), .4),                                               # noqa: F821
    "tw_body": m_enamel("tw_enamel", (.45, .45, .46)),                                      # noqa: F821
    "tw_nickel": m_brass("tw_nickel", (.6, .6, .58)),                                       # noqa: F821
    "tw_rubber": mat("tw_rubber", (.02, .02, .02), .7),                                     # noqa: F821
    "key_top": mat("key_top", (.015, .015, .015), .1),                                      # noqa: F821
    "blotter": m_leather("blotter", (.04, .08, .05), 400.0, (.12, .14, .09)),               # noqa: F821
    "palette_wood": m_wood("palette", (.32, .2, .1), .5, "X"),                              # noqa: F821
    "paint_blob": mat("paint_blob", (.5, .1, .05), .3),                                     # noqa: F821
    "tube": m_brass("paint_tube", (.55, .55, .55)),                                         # noqa: F821
    "briar": m_wood("briar", (.12, .05, .025), .3, "Z", 3.0),                               # noqa: F821
    "tobacco_tin": m_paint("tobacco_tin", (.3, .06, .04), .4, "enamel"),                     # noqa: F821
    "bark": mat("bark", (.05, .04, .035), .9),                                              # noqa: F821
    "evergreen": mat("evergreen", (.02, .04, .025), .8),                                    # noqa: F821
    "snow": m_snow(),                                                                       # noqa: F821
    "snow_path": m_snow("snow_path", .7),                                                   # noqa: F821
    "clapboard": m_paint("clapboard", (.55, .54, .5), .6, "trim"),                          # noqa: F821
    "slate": mat("roof_slate", (.05, .05, .055), .7),                                       # noqa: F821
    "chimney": m_paint("chimney_brick", (.2, .08, .05), .9, "cardboard"),                    # noqa: F821
    "door": m_paint("front_door", (.04, .07, .05), .45, "enamel"),                          # noqa: F821
    "lit_window": m_emit("lit_window", (1, .58, .28), .35),                                  # noqa: F821
    "garden_wall": m_paint("garden_wall", (.25, .23, .21), .9, "benchtop"),
    "church": m_paint("church_stone", (.035, .033, .032), .8, "blackpaint"),
    "church_glass": mat("church_glass", (.01, .01, .012), .2),                  # noqa: F821
}
_tint_cols = {"paint_blob": None}
# the wallpaper dado below the rail a little darker; the cat's eyes closed
for k_ in ("clapboard", "slate", "chimney", "garden_wall", "bark", "evergreen", "door", "church"):
    snow_cap(M[k_], 1.0 if k_ != "door" else .0)                                            # noqa: F821
M["clapboard_out"] = M["clapboard"]


def _blocks(m_, scale=2.5, mortar=(.02, .02, .02)):
    """Coursed stone blocks over a material (object coords, metres): each block its own shade, dark mortar, a rough face."""
    nt = m_.node_tree
    bs = _bsdf(m_)                                                                           # noqa: F821
    tc = _n(nt, "ShaderNodeTexCoord")                                                        # noqa: F821
    br = _n(nt, "ShaderNodeTexBrick", inputs={"Scale": scale, "Mortar Size": .015, "Bias": 0.0, "Brick Width": .9, "Row Height": .4})   # noqa: F821
    br.inputs["Color1"].default_value = (1, 1, 1, 1)
    br.inputs["Color2"].default_value = (.55, .55, .55, 1)
    br.inputs["Mortar"].default_value = (*mortar, 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    c = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    nt.links.new(_mix(nt, c, br.outputs["Color"], 1.0, "MULTIPLY"), bs.inputs["Base Color"])  # noqa: F821
    _bump(nt, _math(nt, "SUBTRACT", 1.0, br.outputs["Fac"]), .5, .02)                       # noqa: F821


def _far_windows(m_):
    """Sash windows in a house's walls (its own object coords): dark glass, about one in four lit warm for the evening."""
    nt = m_.node_tree
    bs = _bsdf(m_)                                                                           # noqa: F821
    tc = _n(nt, "ShaderNodeTexCoord")                                                        # noqa: F821
    sp = _n(nt, "ShaderNodeSeparateXYZ")                                                     # noqa: F821
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    along = _math(nt, "ADD", sp.outputs["X"], sp.outputs["Y"])                              # noqa: F821
    fx = _math(nt, "FRACT", _math(nt, "DIVIDE", along, 2.3))                                # noqa: F821
    fz = _math(nt, "FRACT", _math(nt, "DIVIDE", _math(nt, "SUBTRACT", sp.outputs["Z"], .6), 2.9))   # noqa: F821
    win = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", fx, .32), _math(nt, "LESS_THAN", fx, .68)),   # noqa: F821
                _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", fz, .12), _math(nt, "LESS_THAN", fz, .66)))   # noqa: F821
    win = _math(nt, "MULTIPLY", win, _math(nt, "LESS_THAN", sp.outputs["Z"], 6.5))          # noqa: F821
    cell = _n(nt, "ShaderNodeCombineXYZ")                                                    # noqa: F821
    nt.links.new(_math(nt, "FLOOR", _math(nt, "DIVIDE", along, 2.3)), cell.inputs[0])        # noqa: F821
    nt.links.new(_math(nt, "FLOOR", _math(nt, "DIVIDE", sp.outputs["Z"], 2.9)), cell.inputs[1])   # noqa: F821
    wn = _n(nt, "ShaderNodeTexWhiteNoise", noise_dimensions="3D")                            # noqa: F821
    nt.links.new(cell.outputs[0], wn.inputs["Vector"])
    oi = _n(nt, "ShaderNodeObjectInfo")                                                      # noqa: F821
    nt.links.new(_math(nt, "ADD", cell.outputs[0] if False else oi.outputs["Random"], 0.0), wn.inputs["W"]) if False else None
    lit = _math(nt, "MULTIPLY", win, _math(nt, "GREATER_THAN", wn.outputs["Value"], .74))   # noqa: F821
    c = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    trim = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", fx, .27), _math(nt, "LESS_THAN", fx, .73)),   # noqa: F821
                 _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", fz, .08), _math(nt, "LESS_THAN", fz, .72)))   # noqa: F821
    trim = _math(nt, "MULTIPLY", trim, _math(nt, "LESS_THAN", sp.outputs["Z"], 6.7))        # noqa: F821
    c = _mix(nt, c, (.62, .6, .55, 1), trim)                                                # noqa: F821
    c = _mix(nt, c, (.025, .028, .035, 1), win)                                             # noqa: F821
    bar = _math(nt, "MULTIPLY", win, _math(nt, "MAXIMUM", _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", fx, .5)), .012, .006),   # noqa: F821
                                            _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", fz, .39)), .012, .006)))   # noqa: F821
    c = _mix(nt, c, (.55, .53, .5, 1), bar)                                                 # noqa: F821
    lit = _math(nt, "MULTIPLY", lit, _math(nt, "SUBTRACT", 1.0, bar))                       # noqa: F821
    lap = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SAW", inputs={"Scale": 1.0})   # noqa: F821
    mp_ = _n(nt, "ShaderNodeMapping")                                                       # noqa: F821
    mp_.inputs["Scale"].default_value = (1, 1, 1 / .11 * .16)
    nt.links.new(tc.outputs["Object"], mp_.inputs["Vector"])
    nt.links.new(mp_.outputs["Vector"], lap.inputs["Vector"])
    _bump(nt, _math(nt, "MULTIPLY", lap.outputs["Fac"], _math(nt, "SUBTRACT", 1.0, trim)), .5, .006)   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    bs.inputs["Emission Color"].default_value = (1, .58, .28, 1)
    nt.links.new(_math(nt, "MULTIPLY", lit, 2.2), bs.inputs["Emission Strength"])           # noqa: F821


_blocks(M["church"], 2.2)
import bmesh as _bmesh
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.endswith("_roof"):
        _b = _bmesh.new()
        _b.from_mesh(o.data)
        _bmesh.ops.recalc_face_normals(_b, faces=_b.faces[:])
        _b.to_mesh(o.data)
        _b.free()
        o.data.update()
M["far_walls"] = m_paint("far_clapboard", (.5, .48, .44), .6, "trim")                       # noqa: F821
_far_windows(M["far_walls"])

# the clapboards: horizontal laps every 110 mm
_nt = M["clapboard"].node_tree
_w = _n(_nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SAW", inputs={"Scale": 1.0 / .11 / 6.28 * 6.28})   # noqa: F821
_tc = _n(_nt, "ShaderNodeTexCoord")                                                         # noqa: F821
_mp = _n(_nt, "ShaderNodeMapping")                                                          # noqa: F821
_mp.inputs["Scale"].default_value = (1, 1, 1 / .11 * .16)
_nt.links.new(_tc.outputs["Object"], _mp.inputs["Vector"])
_nt.links.new(_mp.outputs["Vector"], _w.inputs["Vector"])
_bump(_nt, _w.outputs["Fac"], .6, .006)                                                     # noqa: F821

# books: cloth and leather bindings, each its own colour, the spine atlas where it lands; the page block aged
M["book_cover"] = mat("book_cover", (.2, .1, .06), .6)                                      # noqa: F821
_books(M["book_cover"], [(.26, .1, .05), (.16, .07, .04), (.3, .2, .1), (.09, .06, .05), (.22, .14, .09), (.08, .13, .26),   # noqa: F821
                         (.24, .06, .05), (.07, .16, .1), (.12, .1, .07), (.32, .22, .1)])
M["pages"] = mat("pages", (.72, .64, .48), .85)                                              # noqa: F821
_paper(M["pages"])                                                                          # noqa: F821
_paper(M["paper"])                                                                          # noqa: F821
_metal_scratches(M["green_glass"])                                                          # noqa: F821
BOOK_MATS[:] = [M["book_cover"], M["pages"]]                                                # noqa: F821
for o in bpy.data.objects:                                                                  # books built before the palette
    if o.type == "MESH" and len(o.data.materials) == 2 and o.data.materials[0] and o.data.materials[0].name.startswith("book_cover_tmp"):
        o.data.materials[0], o.data.materials[1] = M["book_cover"], M["pages"]

CANVAS = {}


def canvas_mat(key):
    if key not in CANVAS:
        pals = [((.03, .035, .05), (.15, .17, .2), (.4, .35, .28), (.55, .18, .06)),
                ((.02, .02, .025), (.22, .08, .05), (.5, .2, .08), (.7, .4, .15)),
                ((.04, .05, .04), (.12, .16, .12), (.3, .32, .25), (.45, .5, .4)),
                ((.03, .025, .04), (.12, .1, .2), (.3, .2, .35), (.6, .3, .2)),
                ((.05, .04, .03), (.2, .15, .1), (.45, .38, .25), (.25, .3, .35)),
                ((.02, .03, .04), (.08, .12, .16), (.25, .3, .35), (.5, .1, .05))]
        i_ = len(CANVAS)
        CANVAS[key] = m_canvas(f"canvas_{i_}", float(i_ % 6), pals[i_ % 6])                  # noqa: F821
    return CANVAS[key]


for _n_ in ("grate",):
    _g = bpy.data.objects.get(_n_)
    if _g:
        bpy.data.objects.remove(_g, do_unlink=True)
_gx0, _gx1, _gy0, _gy1 = FB0 + .12, FB1 - .12, Y0 + .12, Y0 + .32                               # noqa: F821
for k in range(5):                                                                           # front bars
    cube(f"grate_bar_{k}", _gx0, _gy1 - .012, .12 + k * .035, _gx1, _gy1, .132 + k * .035, "fireplace")   # noqa: F821
cube("grate_back", _gx0, _gy0, .1, _gx1, _gy0 + .012, .3, "fireplace")                      # noqa: F821
for k in range(7):                                                                           # the bed of bars under the fire
    xg = _gx0 + .01 + k * (_gx1 - _gx0 - .02) / 6
    cube(f"grate_bed_{k}", xg - .006, _gy0, .1, xg + .006, _gy1, .112, "fireplace")          # noqa: F821
for s_ in (0, 1):
    xg = (_gx0, _gx1 - .015)[s_]
    cube(f"grate_side_{s_}", xg, _gy0, .1, xg + .015, _gy1, .28, "fireplace")               # noqa: F821
# coals heaped in the basket
_rc = random.Random(5)
for k in range(26):
    ball(f"coal_{k}", _rc.uniform(.018, .03), (_rc.uniform(_gx0 + .03, _gx1 - .03), _rc.uniform(_gy0 + .03, _gy1 - .03), .13 + _rc.uniform(0, .05)),   # noqa: F821
         (1, 1, .7), "fireplace", 8)
# flames over the logs: emissive tongues, yellow at the root, red and fading at the tip
FLAME = bpy.data.materials.new("flame")
FLAME.use_nodes = True
_fn = FLAME.node_tree
_fn.nodes.clear()
_fo = _fn.nodes.new("ShaderNodeOutputMaterial")
_ftc = _fn.nodes.new("ShaderNodeTexCoord")
_fsp = _fn.nodes.new("ShaderNodeSeparateXYZ")
_fn.links.new(_ftc.outputs["Generated"], _fsp.inputs[0])
_fz = _fsp.outputs["Z"]
_framp = _fn.nodes.new("ShaderNodeValToRGB")
_framp.color_ramp.elements[0].color = (1, .55, .16, 1)
_framp.color_ramp.elements[1].color = (.9, .15, .02, 1)
_fn.links.new(_fz, _framp.inputs["Fac"])
_fvol = _fn.nodes.new("ShaderNodeVolumePrincipled")
_fvol.inputs["Density"].default_value = 0.0
_fn.links.new(_framp.outputs["Color"], _fvol.inputs["Emission Color"])
_fturb = _range(_fn, _noise(_fn, 9, _ftc.outputs["Object"], detail=6, dist=.6, stretch=(1.0, 1.0, .35)), .35, .7)   # noqa: F821
_fcore = _math(_fn, "MULTIPLY", _range(_fn, _fz, .0, 1.0, 1.0, 0.0), _fturb)                                       # noqa: F821
_fn.links.new(_math(_fn, "MULTIPLY", _fcore, float(os.environ.get("FLAME", 18.0))), _fvol.inputs["Emission Strength"])   # noqa: F821
_fn.links.new(_fvol.outputs[0], _fo.inputs["Volume"])
_fn.links.new(_fn.nodes.new("ShaderNodeBsdfTransparent").outputs[0], _fo.inputs["Surface"])
for i_, (fx, fh, lean) in enumerate(((.18, .2, .1), (.3, .27, -.05), (.4, .17, .15), (.5, .23, -.12), (.62, .15, .05))):
    p0 = Vector((FB0 + fx, Y0 + .22 + .02 * (i_ % 2), .3))                                 # noqa: F821
    fl = lathe(f"flame_{i_}", [(.0, 0), (.045, .0), (.052, fh * .25), (.036, fh * .6), (.016, fh * .88), (0, fh)],   # noqa: F821
               p0, p0 + Vector((lean, 0, 1)), 16, "fireplace")
    fl.data.materials.clear()
    fl.data.materials.append(FLAME)
    fl.visible_shadow = False

# name rules, first match wins: (substring tests, material key)
RULES = [
    (("flame_",), None),
    (("eyepiece_glass",), None), (("fg_",), None),                                          # the glasses keep their own
    (("tw_paper",), "paper"), (("tw_platen", "tw_bail_roller"), "tw_rubber"), (("tw_key_top",), "key_top"),
    (("tw_key_rim", "tw_typebar", "tw_spool", "tw_scale", "tw_return", "tw_bail", "tw_carriage_rail_front", "tw_segment",
      "tw_nameplate", "tw_spacebar_arm", "tw_key_lever"), "tw_nickel"),
    (("tw_",), "tw_body"),
    (("glasses_book",), None),
    (("church_lancet", "church_belfry_louvre", "church_tower_window", "church_tower_door"), "church_glass"),
    (("church_dead", "church_bush"), "bark"), (("church_fence", "church_gate"), "iron"),
    (("church_",), "church"), (("fed_hill",), "snow"),
    (("board_",), "floor"), (("floor_slab",), "slab"),
    (("skirting", "dado", "cornice", "arch_", "apron", "stool"), "trim"),
    (("_frame_", "_meet", "_mullion_", "_bar_"), "LOWFRAME"), (("house_low_window",), "lit_window"), (("house_front_door",), "door"), (("house_fanlight",), "lit_window"),
    (("house_porch", "house_low_sill"), "clapboard"),
    (("house_cornice", "house_sill_course", "house_corner_cap"), "trim"),
    (("_roof",), "slate"), (("_chimney",), "chimney"),
    (("neighbour_", "brow_house_", "town_house_", "town_far_", "fed_house_"), "far_walls"), (("_walls",), "clapboard"),
    (("house_wall_west_low", "house_wall_south_low", "house_wall_north_low", "house_wall_east_low"), "clapboard"),
    (("house_wall",), "walls"), (("wall_",), "walls"),
    (("shutter",), "window"),
    (("chimney_breast",), "walls"), (("firebox",), "brick"), (("surround", "mantel_shelf", "mantel_bed"), "trim"),
    (("coal_",), "charred"), (("hearth",), "stone"), (("fender",), "brass"), (("grate",), "iron"), (("log_",), "charred"),
    (("fire_irons_stand", "fire_irons_post"), "iron"), (("fire_iron_",), "brass"),
    (("candlestick",), "brass"), (("candle_",), "wax"), (("mantel_jar",), "ceramic"), (("mantel_idol",), "idol"),
    (("_frame_",), "gilt"), (("canvas_stack",), "CANVAS"), (("_canvas",), "CANVAS"),
    (("desk_knob",), "brass"), (("desk_blotter",), "blotter"), (("desk_lamp_shade",), "green_glass"),
    (("desk_lamp", "lamp_chain"), "brass"), (("manuscript_stack", "loose_sheet", "desk_page", "typewriter_paper"), "paper"),
    (("inkwell",), "ink"), (("pen",), "key_top"), (("pencil_cup",), "brass"), (("pencil_",), "pencil"),
    (("ashtray",), "brass"), (("coffee_cup", "saucer", "tea_cup", "teapot"), "ceramic"),
    (("desk_",), "mahogany"),
    (("desk_chair",), "oak"),
    (("armchair_foot", "armchair_button"), "walnut"), (("armchair",), "leather_brown"),
    (("clock_dial",), "paper"), (("clock_hand",), "iron"), (("clock_pendulum", "clock_finial", "clock_weight"), "brass"),
    (("clock_trunk", "clock_door", "clock_base"), "mahogany_z"), (("clock",), "mahogany_z"),
    (("palette",), "palette_wood"), (("paint_blob",), "paint_blob"), (("brush_jar",), "ink"), (("paint_tube",), "tube"),
    (("brush_",), "oak"), (("easel", "taboret"), "oak"),
    (("radiator",), "radiator"),
    (("bookcase",), "mahogany_z"),
    (("manuscript_box",), "cardboard"), (("manuscript_string",), "string"), (("manuscript_bundle",), "paper"),
    (("rug_fringe",), "string"),
    (("side_table",), "walnut"), (("pipe_bowl", "pipe_stem", "stand_pipe"), "briar"), (("pipe_stand",), "walnut"),
    (("tobacco_tin",), "tobacco_tin"), (("floor_lamp_shade",), "shade"), (("floor_lamp",), "brass"),
    (("cat_",), "fur"),
    (("globe_meridian",), "brass"), (("globe_cup",), "brass"), (("globe_leg",), "walnut"), (("globe",), "globe"),
    (("chest",), "walnut"), (("hat",), "felt"), (("footstool",), "leather_brown"),
    (("tea_table", "tea_tray"), "walnut"),
    (("coat_hook",), "brass"), (("coat", "scarf"), "wool_coat"),
    (("crumpled",), "paper"), (("wastebasket",), "walnut"),
    (("garden_path",), "snow_path"), (("ground_near", "terrace_"), "snow"),
    (("picket",), "clapboard"), (("garden_wall",), "garden_wall"), (("garden_shrub",), "evergreen"),
    (("tree_", "garden_tree"), "bark"),
]
TAG_DEFAULT = {"wall": "walls", "window": "window", "floor": "floor", "ext": "clapboard", "fireplace": "trim",
               "mantel": "ceramic", "desk": "mahogany", "chair": "oak", "clock": "mahogany_z", "easel": "oak",
               "radiator": "radiator", "books": "mahogany_z", "fireside": "walnut", "hover": "paper", "art": "linen",
               "typewriter": "tw_body", "glasses": "brass"}


def material_for(o):
    n = o.name
    for keys, mk in RULES:
        if any(k in n for k in keys):
            if mk is None:
                return None
            if mk == "LOWFRAME":
                if n.startswith("house_low_window"):
                    return M["clapboard"]
                mk = "CANVAS"
            if mk == "CANVAS":
                if "_frame_" in n:
                    return M["gilt"]
                return canvas_mat(n.split("_board")[0].split("_canvas")[0] + n.split("_canvas")[-1][:3])
            return M[mk]
    return M.get(TAG_DEFAULT.get(o.get("tag"), ""), None)


GLASS_M = mat("window_glass", (.92, .94, .93), 0.0)                                         # noqa: F821
_gb = _bsdf(GLASS_M)                                                                         # noqa: F821
_gb.inputs["Transmission Weight"].default_value = 1.0                                        # clear old glass: sharp to the hills
_gb.inputs["IOR"].default_value = 1.5
_gb.inputs["Specular IOR Level"].default_value = .03
n_set = 0
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE") or o.get("tag") == "view":
        continue
    if o.get("tag") == "glass":
        o.data.materials.clear()
        o.data.materials.append(GLASS_M)
        o.visible_shadow = False
        continue
    if o.name.startswith("rug") and not o.name.startswith("rug_fringe"):
        o.data.materials.clear()
        o.data.materials.append(RUG_M if o.name == "rug" else RUG_B)                        # noqa: F821
        continue
    m_ = material_for(o)
    if m_ is None:
        continue
    if len(o.data.materials) == 2 and o.data.materials[1] is not None and o.data.materials[1].name.startswith("pages"):
        continue                                                                            # a book keeps its cover and pages
    o.data.materials.clear()
    o.data.materials.append(m_)
    n_set += 1
print("STUDY materials set on", n_set)

def _bars(o):
    """Sash bars and a frame over a lower-storey window (a flat box on the house's face)."""
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
    y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    z0, z1 = min(p.z for p in bb), max(p.z for p in bb)
    thin_x = (x1 - x0) < (y1 - y0)
    lo_ = []
    for k in range(4):                                                   # the frame
        if thin_x:
            a = [(x0, y0 - .04, z0 - .04, x1 + .03, y1 + .04, z0 + .02), (x0, y0 - .04, z1 - .02, x1 + .03, y1 + .04, z1 + .06),
                 (x0, y0 - .04, z0, x1 + .03, y0 + .02, z1), (x0, y1 - .02, z0, x1 + .03, y1 + .04, z1)][k]
        else:
            a = [(x0 - .04, y0, z0 - .04, x1 + .04, y1 + .03, z0 + .02), (x0 - .04, y0, z1 - .02, x1 + .04, y1 + .03, z1 + .06),
                 (x0 - .04, y0, z0, x0 + .02, y1 + .03, z1), (x1 - .02, y0, z0, x1 + .04, y1 + .03, z1)][k]
        lo_.append(cube(f"{o.name}_frame_{k}", *a, "ext"))               # noqa: F821
    zm = (z0 + z1) / 2
    lo_.append(cube(f"{o.name}_meet", *((x0, y0, zm - .02, x1 + .025, y1, zm + .02) if thin_x else (x0, y0, zm - .02, x1, y1 + .025, zm + .02)), "ext"))   # noqa: F821
    for k in range(1, 3):
        if thin_x:
            yy = y0 + k * (y1 - y0) / 3
            lo_.append(cube(f"{o.name}_mullion_{k}", x0, yy - .01, z0, x1 + .02, yy + .01, z1, "ext"))   # noqa: F821
        else:
            xx = x0 + k * (x1 - x0) / 3
            lo_.append(cube(f"{o.name}_mullion_{k}", xx - .01, y0, z0, xx + .01, y1 + .02, z1, "ext"))   # noqa: F821
    for k in (1, 3):
        zz_ = z0 + k * (z1 - z0) / 4
        lo_.append(cube(f"{o.name}_bar_{k}", *((x0, y0, zz_ - .01, x1 + .02, y1, zz_ + .01) if thin_x else (x0, y0, zz_ - .01, x1, y1 + .02, zz_ + .01)), "ext"))   # noqa: F821
    return lo_


WIN_PARTS = []
for o in [o for o in bpy.data.objects if o.name.startswith("house_low_window_")]:
    WIN_PARTS += _bars(o)


def _twigs(name, p0, d0, length, r0, depth, rr_):
    """A bare winter limb that forks into thinner twigs."""
    p1 = p0 + d0.normalized() * length
    c = cyl(name, r0, p0, p1, 6 if depth > 1 else 4, "ext", r2=r0 * .6)  # noqa: F821
    c.visible_shadow = False
    if depth == 0:
        return
    for k in range(3 if depth > 1 else 2):
        q = Vector((rr_.uniform(-1, 1), rr_.uniform(-1, 1), rr_.uniform(.2, 1.1)))
        _twigs(f"{name}_{k}", p0 + (p1 - p0) * rr_.uniform(.5, 1.0), (d0.normalized() + q * .8), length * rr_.uniform(.45, .65),
               r0 * .55, depth - 1, rr_)


# no garden tree across the glasses' line of sight to the church
for o in [o for o in bpy.data.objects if o.name.startswith("tree_trunk_")]:
    i_ = o.name.split("_")[-1]
    p_ = o.matrix_world.translation
    rel = p_ - EYE                                                                           # noqa: F821
    t_ = rel.x * LOOK.x + rel.y * LOOK.y                                                     # noqa: F821
    dist_ = abs(rel.x * LOOK.y - rel.y * LOOK.x)                                             # noqa: F821
    if t_ > 0 and dist_ < 4.5:
        for q in [q for q in bpy.data.objects if q.name == o.name or q.name.startswith(f"tree_limb_{i_}_")]:
            bpy.data.objects.remove(q, do_unlink=True)
for e_ in [o for o in bpy.data.objects if o.type == "EMPTY" and o.name.startswith(("town_house_", "town_far_", "fed_house_", "brow_house_"))]:
    rel = e_.matrix_world.translation - EYE                                                  # noqa: F821
    t_ = rel.x * LOOK.x + rel.y * LOOK.y                                                     # noqa: F821
    if 0 < t_ < 330 and abs(rel.x * LOOK.y - rel.y * LOOK.x) < 9:                           # noqa: F821
        for q in list(e_.children_recursive) + [e_]:
            bpy.data.objects.remove(q, do_unlink=True)
_rt = random.Random(31)
for o in [o for o in bpy.data.objects if ("tree_limb_" in o.name)]:
    a_, b_ = o.matrix_world.translation, None
    me_ = o.data
    vs_ = [o.matrix_world @ v.co for v in me_.vertices]
    top_ = max(vs_, key=lambda v: v.z)
    bot_ = min(vs_, key=lambda v: v.z)
    _twigs(o.name + "_tw", top_ - (top_ - bot_) * .3, (top_ - bot_), (top_ - bot_).length * .5, .02, 2, _rt)


# ------------------------------------------------------------------ bevel every plain box (8 verts): no razor CG edges
for o in bpy.data.objects:
    if o.type == "MESH" and len(o.data.vertices) == 8 and o.get("tag") not in ("view", "ext", "glass") \
            and not o.name.startswith("board_") and not any(md.type == "BEVEL" for md in o.modifiers):
        dims = sorted(o.dimensions)
        w_ = min(.004, dims[0] * .3)
        if w_ < .0003:
            continue
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments = w_, 2
        bv.harden_normals = True
        for p in o.data.polygons:
            p.use_smooth = True
for o in bpy.data.objects:                                                                  # the floorboards' edges, eased
    if o.name.startswith("board_"):
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments = .0015, 1

# ------------------------------------------------------------------ the view out: a winter sunset over the town
def _gate(nt, sh):
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lp = nt.nodes.new("ShaderNodeLightPath")
    gt = _math(nt, "GREATER_THAN", lp.outputs["Transmission Depth"], .5)                    # noqa: F821
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(gt, mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(sh, mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])


def view_mat(kind):
    m_ = bpy.data.materials.new("view_" + kind)
    m_.use_nodes = True
    nt = m_.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs[0])
    v = sp.outputs["Y"]
    if kind == "sky":                                                    # orange at the hills, rose, then a cold violet-blue
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        els = ramp.color_ramp.elements
        els[0].position, els[0].color = 0.0, (1.0, .42, .12, 1)
        els[1].position, els[1].color = 1.0, (.05, .06, .16, 1)
        e_ = els.new(.18)
        e_.color = (.95, .3, .16, 1)
        e_ = els.new(.42)
        e_.color = (.42, .2, .28, 1)
        e_ = els.new(.7)
        e_.color = (.13, .12, .26, 1)
        nt.links.new(_range(nt, v, -.05, 1.1), ramp.inputs["Fac"])        # noqa: F821
        cl = _noise(nt, 2.5, tc.outputs["Object"], detail=6, stretch=(1.0, 4.0, 1.0))       # noqa: F821  bands of cloud
        c = _mix(nt, ramp.outputs["Color"], (.45, .25, .28, 1), _math(nt, "MULTIPLY", _range(nt, cl, .55, .75), .5))   # noqa: F821
        nt.links.new(c, em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.6
    elif kind == "sun":
        em.inputs["Color"].default_value = (1, .7, .4, 1)
        em.inputs["Strength"].default_value = 12
    else:                                                                # the town in silhouette, snow on it catching the sky,
        vor = nt.nodes.new("ShaderNodeTexVoronoi")                       # a few lit windows
        vor.inputs["Scale"].default_value = 90
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
        lit = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", vor.outputs["Distance"], .06), _math(nt, "GREATER_THAN", vor.outputs["Color"], .0))
        sel = _n(nt, "ShaderNodeSeparateColor")                          # noqa: F821
        nt.links.new(vor.outputs["Color"], sel.inputs[0])
        lit = _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", vor.outputs["Distance"], .07), _math(nt, "GREATER_THAN", sel.outputs["Red"], .82))   # noqa: F821
        c = _mix(nt, (.018, .02, .03, 1), (1, .6, .28, 1), lit)          # noqa: F821
        nt.links.new(c, em.inputs["Color"])
        nt.links.new(_mixf(nt, 1.0, 6.0, lit), em.inputs["Strength"])     # noqa: F821
    _gate(nt, em.outputs[0])
    return m_


VM = {k: view_mat(k) for k in ("sky", "sun", "land")}
for o in bpy.data.objects:
    if o.get("tag") == "view" and o.type == "MESH":
        k_ = "sky" if o.name.endswith("_sky") else ("sun" if o.name.endswith("_sun") else "land")
        o.data.materials.clear()
        o.data.materials.append(VM[k_])

# ------------------------------------------------------------------ lights: the sunset, the sky and the snow, the fire, a low lamp
sc.cycles.use_adaptive_sampling = True                                                      # noqa: F821
sc.cycles.adaptive_threshold = float(os.environ.get("ADAPTIVE", .005))                      # noqa: F821
sc.cycles.denoiser = "OPENIMAGEDENOISE"                                                     # noqa: F821
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"                                      # noqa: F821
sc.cycles.denoising_prefilter = "ACCURATE"                                                  # noqa: F821
sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces = 10, 5, 4       # noqa: F821
sc.cycles.transmission_bounces = 10                                                         # noqa: F821
sc.view_settings.view_transform = "AgX"                                                     # noqa: F821
sc.view_settings.look = "AgX - Medium High Contrast"                                        # noqa: F821
sc.view_settings.exposure = float(os.environ.get("EXPOSURE", .8))                          # noqa: F821
_wn = sc.world.node_tree                                                                    # noqa: F821
_wtc = _wn.nodes.new("ShaderNodeTexCoord")
_wsp = _wn.nodes.new("ShaderNodeSeparateXYZ")
_wn.links.new(_wtc.outputs["Generated"], _wsp.inputs[0])
_wr = _wn.nodes.new("ShaderNodeValToRGB")
_we = _wr.color_ramp.elements
_we[0].position, _we[0].color = 0.0, (.95, .42, .17, 1)
_we[1].position, _we[1].color = .6, (.07, .09, .22, 1)
_e = _we.new(.06)
_e.color = (.85, .36, .2, 1)
_e = _we.new(.18)
_e.color = (.42, .24, .32, 1)
_e = _we.new(.35)
_e.color = (.16, .16, .32, 1)
_wn.links.new(_math(_wn, "MAXIMUM", _wsp.outputs["Z"], 0.0), _wr.inputs["Fac"])               # noqa: F821
_wdot = _wn.nodes.new("ShaderNodeVectorMath")
_wdot.operation = "DOT_PRODUCT"
_wn.links.new(_wtc.outputs["Generated"], _wdot.inputs[0])
_wdot.inputs[1].default_value = tuple(sun_pos)                                               # noqa: F821
_glow = _math(_wn, "POWER", _math(_wn, "MAXIMUM", _wdot.outputs["Value"], 0.0), 24.0)          # noqa: F821
_wc = _mix(_wn, _wr.outputs["Color"], (1, .6, .3, 1), _glow, "ADD")                          # noqa: F821
_below = _range(_wn, _wsp.outputs["Z"], 0.0, -.05)                                           # noqa: F821
_wc = _mix(_wn, _wc, (.06, .06, .09, 1), _below)                                             # noqa: F821
_wn.links.new(_wc, bg.inputs["Color"])                                                       # noqa: F821
bg.inputs["Strength"].default_value = float(os.environ.get("SKY", .55))                     # noqa: F821
sd.energy = float(os.environ.get("SUN", 6.0))                                               # noqa: F821
sd.color = (1, .52, .26)                                                                    # noqa: F821  a low winter sun, orange
sd.angle = math.radians(1.5)                                                                # noqa: F821
fd.energy = 0                                                                               # noqa: F821  no flat fill: the sky does it
sun.visible_glossy = True                                                                   # noqa: F821


def light(name, kind, loc, energy, color, size=.1):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    ob = bpy.data.objects.new(name, d)
    sc.collection.objects.link(ob)                                                          # noqa: F821
    ob.location = loc
    return ob


# the fire: embers in the grate and a soft orange glow, flickerless (one frame)
for o in bpy.data.objects:
    if o.name.startswith("log_"):
        nt_ = M["charred"].node_tree
        break
_cn = M["charred"].node_tree
_cb = _cn.nodes["Principled BSDF"]
_crack = _range(_cn, _noise(_cn, 60, detail=6, dist=.8), .68, .74)                            # noqa: F821
_cn.links.new(_mix(_cn, (0, 0, 0, 1), (1, .3, .05, 1), _crack), _cb.inputs["Emission Color"])   # noqa: F821
_cb.inputs["Emission Strength"].default_value = float(os.environ.get("EMBER", 3.5))          # noqa: F821
light("fire", "POINT", ((FB0 + FB1) / 2, Y0 + .22, .42), float(os.environ.get("FIRE", 14)), (1, .4, .13), .12)   # noqa: F821
light("fire_glow", "AREA", ((FB0 + FB1) / 2, Y0 + .5, .5), float(os.environ.get("FIREGLOW", 10)), (1, .45, .18), .6).rotation_euler = (math.radians(-80), 0, 0)  # noqa: F821
# the floor lamp behind the armchair, low and warm, inside its shade
fl_ = bpy.data.objects["floor_lamp_pole"].matrix_world.translation
light("floor_lamp", "POINT", (fl_.x, fl_.y, 1.42), float(os.environ.get("LAMP", 7)), (1, .62, .34), .06)
_sh = M["shade"].node_tree.nodes["Principled BSDF"]
_sh.inputs["Transmission Weight"].default_value = 0.0
_sh.inputs["Subsurface Weight"].default_value = .0
M["shade"].node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, .66, .38, 1)
M["shade"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = float(os.environ.get("SHADE", 0.0))
# the cold light off the snow, in at the windows (big, soft, never seen)
for i_, c_ in enumerate(WIN_W):                                                             # noqa: F821
    lo = light(f"snow_w{i_}", "AREA", (X0 - .2, c_, 1.5), float(os.environ.get("SNOWLIGHT", 22)), (.6, .7, 1), 1.0)   # noqa: F821
    lo.data.shape, lo.data.size, lo.data.size_y = "RECTANGLE", .9, 1.8
    lo.rotation_euler = Vector((1, 0, -.15)).to_track_quat("-Z", "Y").to_euler()
    lo.visible_camera = lo.visible_glossy = lo.visible_transmission = False
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.visible_transmission = o.name == "sunset"
        o.visible_camera = False                                                             # never a white ball in the frame
print("STUDY beauty set")
