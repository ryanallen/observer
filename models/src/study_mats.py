"""Materials for the rendered study (build_study.py) and its field glasses: procedural Cycles materials, 16's textures
in models/preview/room2/beauty/tex/ where they fit, every surface worn (lab_beauty's _wear: chips, grime in the
crevices, dust on top). Exec'd into the build script's globals (needs ROOT, os, sc).

The study's meshes have no UVs, so every image is box-projected from object coordinates (metres).
"""
import math

import bpy

_lb = (SRC_DIR / "lab_beauty.py").read_text(encoding="utf8")            # noqa: F821
_lb = _lb[:_lb.index("# ------------------------------------------------------------------ setup")]
exec(compile(_lb, "lab_beauty_helpers", "exec"), globals())


def _uv(nt, scale=1.0, offset=(0.0, 0.0)):                                 # noqa: F811  box mapping from object coords
    tc = _n(nt, "ShaderNodeTexCoord")                                       # noqa: F821
    mp = _n(nt, "ShaderNodeMapping")                                        # noqa: F821
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    mp.inputs["Location"].default_value = (*offset, offset[0] * .7)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp.outputs["Vector"]


def _img(nt, name, vec=None, colorspace="sRGB", alpha=False):              # noqa: F811
    p_ = BTEX / name                                                        # noqa: F821
    if not p_.exists():
        return None
    im = bpy.data.images.load(str(p_), check_existing=True)
    im.colorspace_settings.name = colorspace
    t = _n(nt, "ShaderNodeTexImage", interpolation="Cubic", projection="BOX", projection_blend=.25)   # noqa: F821
    t.image = im
    if vec is not None:
        nt.links.new(vec, t.inputs["Vector"])
    return t if alpha else t.outputs["Color"]


def mat(name, col=(.5, .5, .5), rough=.6, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*col, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


def _bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def tint(m, rgb, fac=1.0, blend="MULTIPLY"):
    """Put a colour operation between whatever feeds Base Color and the BSDF."""
    nt = m.node_tree
    c = _value_or(nt, _src(nt, "Base Color"), tuple(_bsdf(m).inputs["Base Color"].default_value))   # noqa: F821
    nt.links.new(_mix(nt, c, (*rgb, 1), fac, blend), _bsdf(m).inputs["Base Color"])                 # noqa: F821


# ------------------------------------------------------------------ the field glasses
def m_brass(name="brass", col=(.62, .43, .2)):
    """Old brass: polished where hands rub (the edges), tarnished brown-green in the crevices, smudged."""
    m = mat(name, col, .3, 1.0)
    nt = m.node_tree
    bs = _bsdf(m)
    ed = _edge(nt, .0012, .995, .93)                                        # noqa: F821
    cav = _cavity(nt, .006)                                                 # noqa: F821
    tarn = _range(nt, _noise(nt, 700, detail=8, rough=.65), .4, .75)        # noqa: F821  fine tarnish, not blotches
    c = _mix(nt, (*col, 1), (.36, .26, .14, 1), _math(nt, "MULTIPLY", tarn, .35))          # noqa: F821
    c = _mix(nt, c, (.16, .13, .08, 1), _math(nt, "MULTIPLY", cav, .9))                  # noqa: F821
    c = _mix(nt, c, (.86, .66, .36, 1), _math(nt, "MULTIPLY", ed, .8))                  # noqa: F821
    smudge = _range(nt, _noise(nt, 140, detail=3), .45, .7)                # noqa: F821
    scratch = _range(nt, _noise(nt, 90, detail=12, rough=.75, stretch=(1.0, 1.0, 30.0)), .7, .76)   # noqa: F821
    rg = _math(nt, "ADD", .22, _math(nt, "ADD", _math(nt, "MULTIPLY", smudge, .22), _math(nt, "MULTIPLY", tarn, .18)))  # noqa: F821
    rg = _mixf(nt, rg, .12, ed)                                            # noqa: F821
    rg = _math(nt, "ADD", rg, _math(nt, "MULTIPLY", scratch, .15), clamp=True)          # noqa: F821
    rg = _mixf(nt, rg, .85, cav)                                           # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(rg, bs.inputs["Roughness"])
    _bump(nt, _math(nt, "ADD", _math(nt, "MULTIPLY", scratch, -.4), _math(nt, "MULTIPLY", tarn, .2)), .15, .0002)   # noqa: F821
    return m


def m_leather(name="leather", col=(.022, .019, .017), pebble=1100.0, worn=(.13, .085, .05)):
    """Black pebbled leather, rubbed brown and shiny on the edges and the high points."""
    m = mat(name, col, .55)
    nt = m.node_tree
    bs = _bsdf(m)
    vor = _n(nt, "ShaderNodeTexVoronoi", feature="SMOOTH_F1", inputs={"Scale": pebble, "Smoothness": .6, "Randomness": .9})   # noqa: F821
    nt.links.new(_n(nt, "ShaderNodeTexCoord").outputs["Object"], vor.inputs["Vector"])      # noqa: F821
    peb = vor.outputs["Distance"]
    ed = _edge(nt, .0015, .995, .9)                                         # noqa: F821
    rub = _math(nt, "MULTIPLY", ed, _range(nt, _noise(nt, 220, detail=5), .3, .65), clamp=True)   # noqa: F821
    hi = _range(nt, peb, .25, .0)                                           # noqa: F821  the tops of the pebbles
    c = _mix(nt, (*col, 1), (*worn, 1), _math(nt, "ADD", _math(nt, "MULTIPLY", rub, .9), _math(nt, "MULTIPLY", hi, .12), clamp=True))  # noqa: F821
    c = _mix(nt, c, (.2, .18, .16, 1), _math(nt, "MULTIPLY", _cavity(nt, .004), .5))     # noqa: F821  dust in the seams
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(_mixf(nt, _mixf(nt, .62, .42, hi), .3, rub), bs.inputs["Roughness"])   # noqa: F821
    bs.inputs["Coat Weight"].default_value = .15
    bs.inputs["Coat Roughness"].default_value = .4
    _bump(nt, _math(nt, "MULTIPLY", peb, -1.0), .6, .0004)                 # noqa: F821
    return m


def m_enamel(name="fg_enamel", under=(.62, .43, .2)):
    """Black japanning over brass, worn through to the brass on the edges."""
    m = mat(name, (.012, .012, .013), .22)
    nt = m.node_tree
    bs = _bsdf(m)
    ed = _edge(nt, .001, .995, .9)                                          # noqa: F821
    chips = _math(nt, "MULTIPLY", ed, _range(nt, _noise(nt, 500, detail=6, rough=.7), .3, .45), clamp=True)   # noqa: F821
    flakes = _range(nt, _noise(nt, 260, detail=8, rough=.65), .66, .69)    # noqa: F821
    chips = _math(nt, "MAXIMUM", chips, flakes)                            # noqa: F821
    micro = _range(nt, _noise(nt, 120, detail=10, rough=.75, stretch=(30.0, 1.0, 1.0)), .7, .76)   # noqa: F821
    nt.links.new(_mix(nt, (.012, .012, .013, 1), (*under, 1), chips), bs.inputs["Base Color"])   # noqa: F821
    nt.links.new(_mixf(nt, 0.0, 1.0, chips), bs.inputs["Metallic"])        # noqa: F821
    nt.links.new(_mixf(nt, _math(nt, "ADD", .2, _math(nt, "MULTIPLY", micro, .25)), .3, chips), bs.inputs["Roughness"])   # noqa: F821
    _bump(nt, _math(nt, "MULTIPLY", chips, -1.0), .3, .0002)              # noqa: F821
    return m


def m_ebonite(name="ebonite"):
    m = mat(name, (.018, .016, .015), .38)
    nt = m.node_tree
    bs = _bsdf(m)
    ed = _edge(nt, .001, .995, .9)                                          # noqa: F821
    c = _mix(nt, (.018, .016, .015, 1), (.09, .07, .05, 1), _math(nt, "MULTIPLY", ed, .6))   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(_mixf(nt, _math(nt, "ADD", .3, _math(nt, "MULTIPLY", _noise(nt, 200, detail=4), .2)), .25, ed), bs.inputs["Roughness"])  # noqa: F821
    _bump(nt, _noise(nt, 900, detail=3), .1, .0002)                         # noqa: F821
    return m


def m_lens(name="lens", film=380.0):
    """Coated optical glass: clear, a violet-amber bloom in its reflections, a little dust."""
    m = mat(name, (1, 1, 1), 0.0)
    bs = _bsdf(m)
    bs.inputs["Transmission Weight"].default_value = 1.0
    bs.inputs["IOR"].default_value = 1.52
    bs.inputs["Thin Film Thickness"].default_value = film
    bs.inputs["Thin Film IOR"].default_value = 1.38
    nt = m.node_tree
    dust = _range(nt, _noise(nt, 1800, detail=2), .72, .8)                 # noqa: F821
    nt.links.new(_math(nt, "MULTIPLY", dust, .35), bs.inputs["Roughness"])  # noqa: F821
    return m


# ------------------------------------------------------------------ the room
def m_wood(name, col=(.13, .055, .03), rough=.4, grain_axis="X", scale=1.0, kind="oak"):
    """Varnished hardwood: grain bands and pores along the long axis, darkened and worn by lab_beauty's _wear."""
    m = mat(name, col, rough)
    nt = m.node_tree
    bs = _bsdf(m)
    tc = _n(nt, "ShaderNodeTexCoord")                                       # noqa: F821
    mp = _n(nt, "ShaderNodeMapping")                                        # noqa: F821
    st = {"X": (1.0, 18.0, 18.0), "Y": (18.0, 1.0, 18.0), "Z": (18.0, 18.0, 1.0)}[grain_axis]
    mp.inputs["Scale"].default_value = tuple(v * scale for v in st)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction={"X": "Y", "Y": "X", "Z": "X"}[grain_axis],   # noqa: F821
              inputs={"Scale": 6.0, "Distortion": 9.0, "Detail": 4.0, "Detail Scale": 1.5})
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    fine = _noise(nt, 1.0, mp.outputs["Vector"], detail=8, rough=.6)       # noqa: F821
    g = _math(nt, "ADD", _math(nt, "MULTIPLY", wave.outputs["Fac"], .6), _math(nt, "MULTIPLY", fine, .4))   # noqa: F821
    c = _mix(nt, (*[v * .55 for v in col], 1), (*[min(1, v * 1.5) for v in col], 1), g)                     # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(_mixf(nt, rough, rough + .15, g), bs.inputs["Roughness"])  # noqa: F821
    bs.inputs["Coat Weight"].default_value = .35
    bs.inputs["Coat Roughness"].default_value = .25
    _bump(nt, g, .08, .0006)                                               # noqa: F821
    _wear(m, kind)                                                         # noqa: F821
    return m


def m_paint(name, col, rough=.55, kind="trim"):
    m = mat(name, col, rough)
    nt = m.node_tree
    nt.links.new(_mix(nt, (*col, 1), (*[v * .7 for v in col], 1), _range(nt, _noise(nt, 6, detail=6), .3, .7)),   # noqa: F821
                 _bsdf(m).inputs["Base Color"])
    _wear(m, kind)                                                         # noqa: F821
    return m


def m_walls(name="study_walls", green=(.11, .14, .105)):
    """Old sage-green distemper over 16's plaster: the plaster's texture faint in it, a soft mottle, darker toward the
    floor and in the corners, faint water marks down from the cornice, rubbed paler at shoulder height."""
    m = mat(name, green, .85)
    nt = m.node_tree
    bs = _bsdf(m)
    pa = _img(nt, "plaster_color.png", _uv(nt, .62))                         # noqa: F821
    base = (*green, 1)
    if pa is not None:
        pl = _bw(nt, pa)                                                     # noqa: F821
        c = _mix(nt, base, (*[v * 1.35 for v in green], 1), _range(nt, pl, .25, .75))   # noqa: F821
    else:
        c = _value_or(nt, None, base)                                        # noqa: F821
    mott = _range(nt, _noise(nt, 1.4, detail=6, rough=.6), .3, .7)            # noqa: F821
    c = _mix(nt, c, (.8, .78, .72, 1), _math(nt, "MULTIPLY", mott, .35), "MULTIPLY")   # noqa: F821
    sep = _pos_z(nt)                                                         # noqa: F821
    low = _math(nt, "MULTIPLY", _range(nt, sep.outputs["Z"], .6, .05), _range(nt, _noise(nt, 4, detail=6), .3, .7, .5, 1.0))   # noqa: F821
    c = _mix(nt, c, (.55, .5, .42, 1), _math(nt, "MULTIPLY", low, .7), "MULTIPLY")     # noqa: F821
    streak = _noise(nt, 1.0, detail=5, stretch=(9.0, 9.0, .5))               # noqa: F821
    stain = _math(nt, "MULTIPLY", _range(nt, streak, .6, .74), _range(nt, sep.outputs["Z"], 2.0, 2.85), clamp=True)   # noqa: F821
    c = _mix(nt, c, (.7, .62, .5, 1), _math(nt, "MULTIPLY", stain, .6), "MULTIPLY")   # noqa: F821
    cav = _cavity(nt, .2)                                                    # noqa: F821
    c = _mix(nt, c, (.45, .42, .38, 1), _math(nt, "MULTIPLY", cav, .6), "MULTIPLY")   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    ph = _img(nt, "plaster_height.png", _uv(nt, .62), "Non-Color")           # noqa: F821
    if ph is not None:
        _bump(nt, _bw(nt, ph), .25, .002)                                    # noqa: F821
    _bump(nt, _noise(nt, 60, detail=6), .08, .001)                           # noqa: F821
    return m


def m_floor(name="study_floor"):
    """Old dark-stained oak boards (16's floorboards), each board its own offset and tint, scuffed and dusty."""
    m = mat(name, (.2, .12, .07), .5)
    nt = m.node_tree
    bs = _bsdf(m)
    oi = _n(nt, "ShaderNodeObjectInfo")                                     # noqa: F821
    tc = _n(nt, "ShaderNodeTexCoord")                                       # noqa: F821
    off = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY")              # noqa: F821
    nt.links.new(oi.outputs["Random"], off.inputs[0])
    off.inputs[1].default_value = (37.0, 0.0, 0.0)
    add = _n(nt, "ShaderNodeVectorMath", operation="ADD")                   # noqa: F821
    nt.links.new(tc.outputs["Object"], add.inputs[0])
    nt.links.new(off.outputs[0], add.inputs[1])
    mp = _n(nt, "ShaderNodeMapping")                                        # noqa: F821
    mp.inputs["Scale"].default_value = (.32, 2.2, 1.0)                     # one board of the texture across a 140 mm board
    nt.links.new(add.outputs[0], mp.inputs["Vector"])
    col = _img(nt, "floorboard_strip_color.png", mp.outputs["Vector"])      # noqa: F821
    hgt = _img(nt, "floorboard_strip_height.png", mp.outputs["Vector"], "Non-Color")   # noqa: F821
    if col is None:
        col = _value_or(nt, None, (.2, .12, .07, 1))                        # noqa: F821
    tintc = _n(nt, "ShaderNodeValToRGB")                                    # noqa: F821
    tintc.color_ramp.elements[0].color = (.5, .38, .3, 1)
    tintc.color_ramp.elements[1].color = (.85, .7, .55, 1)
    nt.links.new(oi.outputs["Random"], tintc.inputs["Fac"])
    c = _mix(nt, col, tintc.outputs["Color"], 1.0, "MULTIPLY")              # noqa: F821
    c = _mix(nt, c, (.85, .64, .5, 1), 1.0, "MULTIPLY")                      # noqa: F821  dark stain
    sep = _pos_z(nt)                                                        # noqa: F821
    scuff = _range(nt, _noise(nt, 3, detail=10, rough=.7, stretch=(30.0, 1.0, 1.0)), .62, .75)   # noqa: F821
    path = _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", sep.outputs["Y"], _math(nt, "MULTIPLY", sep.outputs["X"], .2))), 1.3, .2)  # noqa: F821
    worn = _math(nt, "MULTIPLY", path, _range(nt, _noise(nt, 2.5, detail=5), .3, .7, .3, 1.0), clamp=True)  # noqa: F821
    c = _mix(nt, c, (.3, .24, .18, 1), _math(nt, "MULTIPLY", worn, .35))    # noqa: F821
    c = _mix(nt, c, (.42, .36, .3, 1), _math(nt, "MULTIPLY", scuff, .3))    # noqa: F821
    blot = _range(nt, _noise(nt, 1.6, detail=6, dist=.5), .6, .72)          # noqa: F821
    c = _mix(nt, c, (.5, .44, .36, 1), _math(nt, "MULTIPLY", blot, .6), "MULTIPLY")   # noqa: F821
    edge_x = _range(nt, _math(nt, "SUBTRACT", 2.75, _math(nt, "ABSOLUTE", sep.outputs["X"])), .5, 0)   # noqa: F821
    edge_y = _range(nt, _math(nt, "SUBTRACT", 2.25, _math(nt, "ABSOLUTE", sep.outputs["Y"])), .5, 0)   # noqa: F821
    c = _mix(nt, c, (.3, .27, .23, 1), _math(nt, "MULTIPLY", _math(nt, "MAXIMUM", edge_x, edge_y), .85), "MULTIPLY")   # noqa: F821
    c, rg = _dust(nt, c, _mixf(nt, .32, .7, _math(nt, "MAXIMUM", worn, scuff)), .12, 7)   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(rg, bs.inputs["Roughness"])
    if hgt is not None:
        _bump(nt, _bw(nt, hgt), .15, .001)                                  # noqa: F821
    _bump(nt, _math(nt, "MULTIPLY", scuff, -1.0), .15, .0006)              # noqa: F821
    return m


def m_rug(name, field=(.2, .03, .02), navy=(.02, .028, .07), ivory=(.42, .33, .2), gold=(.3, .16, .04)):
    """A worn Persian rug in its own generated coords (3.6 x 2.8 m): ivory guard stripes, a navy border of rosettes on a
    vine, a red field of small repeats, a navy medallion and corner spandrels; worn to the warp where it is walked, dusty."""
    m = mat(name, field, .95)
    nt = m.node_tree
    bs = _bsdf(m)
    tc = _n(nt, "ShaderNodeTexCoord")                                       # noqa: F821
    sep = _n(nt, "ShaderNodeSeparateXYZ")                                   # noqa: F821
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    X, Y = sep.outputs["X"], sep.outputs["Y"]
    ax_ = _math(nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", X, .5)), 3.6)     # noqa: F821  metres from the centre
    ay_ = _math(nt, "MULTIPLY", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", Y, .5)), 2.8)     # noqa: F821
    ex = _math(nt, "MINIMUM", _math(nt, "SUBTRACT", 1.8, ax_), _math(nt, "SUBTRACT", 1.4, ay_))   # noqa: F821  metres in from the edge
    W = lambda a, b: _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", ex, a), _math(nt, "LESS_THAN", ex, b))   # noqa: E731,F821
    guard = _math(nt, "MAXIMUM", W(.03, .05), W(.27, .29))                  # noqa: F821
    border = W(.05, .27)
    # the border's rosettes: along the band, every 220 mm
    along = _math(nt, "ADD", _math(nt, "MULTIPLY", _math(nt, "GREATER_THAN", ax_, _math(nt, "ADD", ay_, .4)), ay_),   # noqa: F821
                  _math(nt, "MULTIPLY", _math(nt, "LESS_THAN", ax_, _math(nt, "ADD", ay_, .4)), ax_))   # noqa: F821
    ph = _math(nt, "SUBTRACT", _math(nt, "FRACT", _math(nt, "DIVIDE", along, .22)), .5)       # noqa: F821
    rr = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "POWER", _math(nt, "MULTIPLY", ph, .22), 2.0),   # noqa: F821
                                 _math(nt, "POWER", _math(nt, "SUBTRACT", ex, .16), 2.0)))   # noqa: F821
    ros = _math(nt, "MAXIMUM", _range(nt, rr, .07, .055), _math(nt, "MULTIPLY", _range(nt, rr, .03, .02), 1.0))   # noqa: F821
    ring_ = _math(nt, "MULTIPLY", _range(nt, rr, .045, .04), _range(nt, rr, .025, .03))       # noqa: F821
    vine = _range(nt, _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "SUBTRACT", ex, .16),   # noqa: F821
                                                   _math(nt, "MULTIPLY", _math(nt, "SINE", _math(nt, "MULTIPLY", along, 28.56)), .07))), .012, .006)   # noqa: F821
    bcol = _mix(nt, (*navy, 1), (*ivory, 1), _math(nt, "MAXIMUM", vine, ring_))               # noqa: F821
    bcol = _mix(nt, bcol, (*field, 1), _math(nt, "MULTIPLY", ros, _math(nt, "SUBTRACT", 1.0, ring_)))   # noqa: F821
    # the field: a lattice of small diamonds and dots
    lx = _math(nt, "SINE", _math(nt, "MULTIPLY", ax_, 41.9))                # noqa: F821  150 mm repeat
    ly = _math(nt, "SINE", _math(nt, "MULTIPLY", ay_, 41.9))                # noqa: F821
    lat = _math(nt, "MULTIPLY", lx, ly)                                     # noqa: F821
    dia = _range(nt, _math(nt, "ADD", _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "FRACT", _math(nt, "DIVIDE", ax_, .15)), .5)),   # noqa: F821
                               _math(nt, "ABSOLUTE", _math(nt, "SUBTRACT", _math(nt, "FRACT", _math(nt, "DIVIDE", ay_, .15)), .5))), .32, .26)   # noqa: F821
    fcol = _mix(nt, (*field, 1), (*gold, 1), _math(nt, "MULTIPLY", _range(nt, lat, .7, .9), .55))   # noqa: F821
    fcol = _mix(nt, fcol, (*navy, 1), _math(nt, "MULTIPLY", dia, .45))     # noqa: F821
    # the medallion: a lozenge, with a ring and a centre; spandrels in the corners
    loz = _math(nt, "ADD", _math(nt, "DIVIDE", ax_, .75), _math(nt, "DIVIDE", ay_, .55))      # noqa: F821
    med = _range(nt, loz, 1.0, .97)
    medring = _math(nt, "MULTIPLY", _range(nt, loz, .7, .67), _range(nt, loz, .56, .59))      # noqa: F821
    medc = _range(nt, loz, .3, .27)
    sp_ = _range(nt, _math(nt, "ADD", _math(nt, "DIVIDE", _math(nt, "SUBTRACT", 1.51, ax_), .5), _math(nt, "DIVIDE", _math(nt, "SUBTRACT", 1.11, ay_), .4)), 1.0, .97)   # noqa: F821
    mcol = _mix(nt, (*navy, 1), (*ivory, 1), _math(nt, "MAXIMUM", medring, _math(nt, "MULTIPLY", _range(nt, lat, .6, .9), .6)))   # noqa: F821
    mcol = _mix(nt, mcol, (*field, 1), medc)                                # noqa: F821
    fcol = _mix(nt, fcol, mcol, _math(nt, "MAXIMUM", med, sp_))            # noqa: F821
    c = _mix(nt, fcol, bcol, border)                                        # noqa: F821
    c = _mix(nt, c, (*ivory, 1), guard)                                     # noqa: F821
    # age: faded, worn to the warp in the walked middle and along the path to the desk, dusty
    cx_ = _math(nt, "SUBTRACT", X, .5)                                      # noqa: F821
    cy_ = _math(nt, "SUBTRACT", Y, .5)                                      # noqa: F821
    worn = _math(nt, "MULTIPLY", _range(nt, _math(nt, "ADD", _math(nt, "ABSOLUTE", cx_), _math(nt, "ABSOLUTE", cy_)), .5, .05),   # noqa: F821
                 _range(nt, _noise(nt, 5, detail=6), .35, .7), clamp=True)  # noqa: F821
    c = _mix(nt, c, (.36, .3, .24, 1), _math(nt, "MULTIPLY", worn, .5))     # noqa: F821
    c = _mix(nt, c, (.5, .44, .38, 1), .06)                                 # noqa: F821  faded
    pile = _noise(nt, 900, detail=2)                                        # noqa: F821
    c = _mix(nt, c, (.62, .58, .54, 1), _math(nt, "MULTIPLY", pile, .45), "MULTIPLY")   # noqa: F821
    c, rg = _dust(nt, c, .95, .3, 4)                                        # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(rg, bs.inputs["Roughness"])
    bs.inputs["Sheen Weight"].default_value = .5
    bs.inputs["Sheen Roughness"].default_value = .5
    _bump(nt, pile, .3, .001)                                               # noqa: F821
    return m


def m_canvas(name, seed=0.0, palette=((.04, .05, .06), (.18, .2, .2), (.42, .38, .3), (.5, .16, .07))):
    """Blake's oils: a dark, weird landscape in big brush masses (or 16's painting, when it lands), a varnish sheen,
    the canvas weave showing through."""
    m = mat(name, palette[0], .45)
    nt = m.node_tree
    bs = _bsdf(m)
    tc = _n(nt, "ShaderNodeTexCoord")                                       # noqa: F821
    img_name = f"canvas_{int(seed)}.png"
    im = _img(nt, img_name, None)                                           # noqa: F821
    sep = _n(nt, "ShaderNodeSeparateXYZ")                                   # noqa: F821
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    if im is not None:
        im.node.projection = "FLAT"
        cmb = _n(nt, "ShaderNodeCombineXYZ")                                # noqa: F821  the canvas face: generated x across, z up
        nt.links.new(sep.outputs["X"], cmb.inputs[0])
        nt.links.new(sep.outputs["Z"], cmb.inputs[1])
        nt.links.new(cmb.outputs[0], im.node.inputs["Vector"])
        c = im
    else:
        mp = _n(nt, "ShaderNodeMapping")                                    # noqa: F821
        mp.inputs["Location"].default_value = (seed * 7.1, seed * 3.3, seed * 1.7)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        warp = _noise(nt, 3.0, mp.outputs["Vector"], detail=3, dist=1.5)    # noqa: F821
        h = _range(nt, sep.outputs["Z"], .15, .85)                          # noqa: F821
        skyband = _range(nt, _math(nt, "ADD", h, _math(nt, "MULTIPLY", warp, .25)), .55, .7)   # noqa: F821
        ramp = _n(nt, "ShaderNodeValToRGB")                                 # noqa: F821
        els = ramp.color_ramp.elements
        els[0].color, els[1].color = (*palette[0], 1), (*palette[2], 1)
        e2 = els.new(.55)
        e2.color = (*palette[1], 1)
        e3 = els.new(.8)
        e3.color = (*palette[3], 1)
        nt.links.new(_math(nt, "ADD", _math(nt, "MULTIPLY", skyband, .7), _math(nt, "MULTIPLY", warp, .35)), ramp.inputs["Fac"])   # noqa: F821
        c = ramp.outputs["Color"]
        strokes = _noise(nt, 40, mp.outputs["Vector"], detail=4, stretch=(1.0, 6.0, 1.0))   # noqa: F821
        c = _mix(nt, c, (.6, .6, .6, 1), _math(nt, "MULTIPLY", strokes, .4), "MULTIPLY")   # noqa: F821
        shape = _range(nt, _noise(nt, 1.3, mp.outputs["Vector"], detail=1, dist=.6), .62, .64)   # noqa: F821  a black form in it
        c = _mix(nt, c, (.01, .01, .012, 1), _math(nt, "MULTIPLY", shape, _range(nt, h, .7, .3)))   # noqa: F821
    weave = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", inputs={"Scale": 900.0})   # noqa: F821
    nt.links.new(tc.outputs["Object"], weave.inputs["Vector"])
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(_math(nt, "ADD", .3, _math(nt, "MULTIPLY", _noise(nt, 30, detail=4), .3)), bs.inputs["Roughness"])   # noqa: F821
    _bump(nt, _math(nt, "ADD", weave.outputs["Fac"], _noise(nt, 60, detail=6)), .2, .0005)   # noqa: F821
    return m


def m_fur(name="cat_fur", col=(.012, .011, .011)):
    m = mat(name, col, .55)
    nt = m.node_tree
    bs = _bsdf(m)
    bs.inputs["Sheen Weight"].default_value = 1.0
    bs.inputs["Sheen Roughness"].default_value = .35
    bs.inputs["Sheen Tint"].default_value = (.55, .5, .45, 1)
    strand = _noise(nt, 600, detail=2, stretch=(1.0, 1.0, 12.0))           # noqa: F821
    nt.links.new(_mix(nt, (*col, 1), (.05, .04, .035, 1), _math(nt, "MULTIPLY", strand, .6)), bs.inputs["Base Color"])   # noqa: F821
    _bump(nt, strand, .5, .0015)                                            # noqa: F821
    return m


def m_snow(name="snow", rough=.6):
    m = mat(name, (.78, .8, .86), rough)
    nt = m.node_tree
    bs = _bsdf(m)
    bs.inputs["Subsurface Weight"].default_value = .25
    bs.inputs["Subsurface Radius"].default_value = (.4, .5, .7)
    sparkle = _range(nt, _noise(nt, 200, detail=1), .75, .8)                # noqa: F821
    nt.links.new(_mixf(nt, rough, .1, sparkle), bs.inputs["Roughness"])     # noqa: F821
    drift = _noise(nt, .35, detail=4, rough=.5, stretch=(1.0, 2.5, 1.0))   # noqa: F821  wind-laid drifts
    crust = _noise(nt, 6, detail=8, rough=.6)                              # noqa: F821
    _bump(nt, _math(nt, "ADD", _math(nt, "MULTIPLY", drift, 1.0), _math(nt, "MULTIPLY", crust, .08)), .8, .25)   # noqa: F821
    return m


def snow_cap(m, amount=1.0, thresh=(.45, .8)):
    """Snow settled on whatever faces up."""
    nt = m.node_tree
    bs = _bsdf(m)
    geo = _n(nt, "ShaderNodeNewGeometry")                                   # noqa: F821
    sp = _n(nt, "ShaderNodeSeparateXYZ")                                    # noqa: F821
    nt.links.new(geo.outputs["Normal"], sp.inputs[0])
    up = _range(nt, _math(nt, "ADD", sp.outputs["Z"], _math(nt, "MULTIPLY", _noise(nt, 3, detail=6), .25)), *thresh)   # noqa: F821
    f = _math(nt, "MULTIPLY", up, amount, clamp=True)                       # noqa: F821
    c = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    r = _value_or(nt, _src(nt, "Roughness"), bs.inputs["Roughness"].default_value, "value")   # noqa: F821
    nt.links.new(_mix(nt, c, (.75, .78, .85, 1), f), bs.inputs["Base Color"])   # noqa: F821
    nt.links.new(_mixf(nt, r, .55, f), bs.inputs["Roughness"])              # noqa: F821
    return m


def m_emit(name, col, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = _bsdf(m)
    bs.inputs["Base Color"].default_value = (*col, 1)
    bs.inputs["Emission Color"].default_value = (*col, 1)
    bs.inputs["Emission Strength"].default_value = strength
    return m
