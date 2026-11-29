"""Blake's field glasses for the page, from the rendered study (build_study.py): the same geometry (study_glasses_geo.py),
where the study put them (models/study_render.glb's `field_glasses` node: level on the desk, aimed out of the west
window at the church), with the render's procedural materials (study_mats.py) baked to 1024 textures per zone.
Also the hover pieces (cat, clock_pendulum) as before.

Run:  blender -b -P models/src/build_study_glasses2.py   (after: ONLY=none GLB=1 blender -b -P models/src/build_study.py)
Writes models/study_glasses.glb, models/study_hover.glb, models/preview/study2/beauty/glasses_web_{quarter,close}.png
Pack: npx -y gltfpack@0.24.0 -i models/study_glasses.glb -o models/web/study_glasses.glb -cc -kn -km -vpf
"""
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
OUT = ROOT / "preview" / "study2" / "beauty"
TEX = SRC_DIR / "study_glasses2_tex"
TEX.mkdir(exist_ok=True)
RES = int(os.environ.get("RES", 1024))
sys.path.insert(0, str(SRC_DIR))
import study_glasses_geo as G                                       # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d_ in prefs.devices:
        d_.use = d_.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception:
    pass
exec(compile((SRC_DIR / "study_mats.py").read_text(encoding="utf8"), "study_mats", "exec"))

# ------------------------------------------------------------------ where the study put them, and the hover pieces
bpy.ops.import_scene.gltf(filepath=str(ROOT / "study_render.glb"))
bpy.context.view_layer.update()
FG_MW = bpy.data.objects["field_glasses"].matrix_world.copy()
HOVER_ROOTS = ["cat", "clock_pendulum"]
hover_keep = set()
for n in HOVER_ROOTS:
    o = bpy.data.objects[n]
    hover_keep |= {o, *o.children_recursive}
for o in list(bpy.data.objects):
    if o not in hover_keep:
        bpy.data.objects.remove(o, do_unlink=True)
for n in HOVER_ROOTS:
    o = bpy.data.objects[n]
    mw = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mw
cat_mat = mat("cat_fur", (.025, .022, .02), .8)                     # noqa: F821
pend_mat = mat("pendulum_brass", (.62, .45, .2), .35, 1.0)          # noqa: F821
for o in hover_keep:
    if o.type in ("MESH", "CURVE"):
        o.data.materials.clear()
        o.data.materials.append(cat_mat if o.name.startswith("cat") else pend_mat)
hover_objs = list(hover_keep)

# ------------------------------------------------------------------ the glasses, zone by zone
ZM = {z: bpy.data.materials.new(z) for z in ("brass", "leather", "enamel", "ebonite", "glass", "lens", "strap")}
root = bpy.data.objects.new("field_glasses", None)
sc.collection.objects.link(root)
root.matrix_world = FG_MW
made = []


def link(ob, tag):
    sc.collection.objects.link(ob)
    ob["tag"] = tag
    made.append(ob)
    return ob


G.build_glasses(link, ZM, root)
ec = bpy.data.objects.new("eyepiece_center", None)
sc.collection.objects.link(ec)
ec.parent = root
ec.location = (-G.IPD / 2, 0, G.EYE_Z)
bpy.context.view_layer.update()
parts = [o for o in made if o.type in ("MESH", "CURVE")]
for o in parts:                                                      # curves to meshes, modifiers applied
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    if o.type == "CURVE":
        bpy.ops.object.convert(target="MESH")
    for m in list(o.modifiers):
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)
for o in [o for o in bpy.data.objects if o.get("tag") == "glasses" and o.type == "MESH"]:
    o["zone"] = o.data.materials[0].name if o.data.materials else "brass"

SRCMAT = {"brass": m_brass("bake_brass"), "leather": m_leather("bake_leather"), "enamel": m_enamel("bake_enamel"),   # noqa: F821
          "ebonite": m_ebonite("bake_ebonite")}                                                                   # noqa: F821
METAL = {"brass": 1.0, "leather": 0.0, "enamel": .25, "ebonite": 0.0}


def join(zone):
    obs = [o for o in bpy.data.objects if o.get("zone") == zone and o.name not in ("eyepiece_glass",)]
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = f"glasses_{zone}"
    return ob


sc.cycles.samples = 16
BAKED = {}
for zone, src in SRCMAT.items():
    ob = join(zone)
    ob.data.materials.clear()
    ob.data.materials.append(src)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    nt = src.node_tree
    imgs = {}
    for kind in ("color", "rough", "normal"):
        im = bpy.data.images.new(f"glasses_{zone}_{kind}", RES, RES, is_data=kind != "color")
        imgs[kind] = im
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = im
        nt.nodes.active = tn
        if kind == "color":
            sb = nt.nodes["Principled BSDF"]
            met_link = sb.inputs["Metallic"].links[0].from_socket if sb.inputs["Metallic"].links else None
            if met_link:
                nt.links.remove(sb.inputs["Metallic"].links[0])
            met = sb.inputs["Metallic"].default_value
            sb.inputs["Metallic"].default_value = 0                    # a metal has no diffuse: bake its colour as a dielectric
            sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = False
            sc.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE", margin=6)
            sb.inputs["Metallic"].default_value = met
            if met_link:
                nt.links.new(met_link, sb.inputs["Metallic"])
        elif kind == "rough":
            bpy.ops.object.bake(type="ROUGHNESS", margin=6)
        else:
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=6)
        im.filepath_raw = str(TEX / f"glasses_{zone}_{kind}.png")
        im.file_format = "PNG"
        im.save()
        nt.nodes.remove(tn)
    mt = bpy.data.materials.new(f"glasses_{zone}")
    mt.use_nodes = True
    n2 = mt.node_tree
    b = n2.nodes["Principled BSDF"]
    t1 = n2.nodes.new("ShaderNodeTexImage")
    t1.image = imgs["color"]
    n2.links.new(t1.outputs["Color"], b.inputs["Base Color"])
    t2 = n2.nodes.new("ShaderNodeTexImage")
    t2.image = imgs["rough"]
    t2.image.colorspace_settings.name = "Non-Color"
    n2.links.new(t2.outputs["Color"], b.inputs["Roughness"])
    t3 = n2.nodes.new("ShaderNodeTexImage")
    t3.image = imgs["normal"]
    t3.image.colorspace_settings.name = "Non-Color"
    nm = n2.nodes.new("ShaderNodeNormalMap")
    n2.links.new(t3.outputs["Color"], nm.inputs["Color"])
    n2.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Metallic"].default_value = METAL[zone]
    ob.data.materials.clear()
    ob.data.materials.append(mt)
    BAKED[zone] = ob

GLASS = mat("glasses_glass", (.02, .03, .035), .03)                 # noqa: F821
_bsdf(GLASS).inputs["Coat Weight"].default_value = 1.0              # noqa: F821
lenses = [o for o in bpy.data.objects if o.get("zone") in ("glass", "lens") and o.name != "eyepiece_glass"]
bpy.ops.object.select_all(action="DESELECT")
for o in lenses:
    o.select_set(True)
bpy.context.view_layer.objects.active = lenses[0]
bpy.ops.object.join()
bpy.context.object.name = "glasses_lenses"
bpy.context.object.data.materials.clear()
bpy.context.object.data.materials.append(GLASS)
eg = bpy.data.objects["eyepiece_glass"]                              # its disc UVs from study_glasses_geo: the page lays the church in it
EYE_GLASS = GLASS.copy()
EYE_GLASS.name = "eyepiece_glass"
eg.data.materials.clear()
eg.data.materials.append(EYE_GLASS)
strap = [o for o in bpy.data.objects if o.get("zone") == "strap"]
for o in strap:
    o.data.materials.clear()
    o.data.materials.append(BAKED["leather"].data.materials[0])

# ------------------------------------------------------------------ previews, then export
sc.cycles.samples = 96
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.render.resolution_x, sc.render.resolution_y = 1200, 800
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (.5, .45, .4, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = .6
for o in hover_objs:
    o.hide_render = True
EYE = ec.matrix_world.translation.copy()
ax = (FG_MW.to_3x3() @ Vector((0, 0, 1))).normalized()
across = (FG_MW.to_3x3() @ Vector((1, 0, 0))).normalized()
mid = FG_MW @ Vector((0, 0, .09))


def shot(name, loc, tgt, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens, cd.clip_start = lens, .005
    cam = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.filepath = str(OUT / f"glasses_web_{name}.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


sd = bpy.data.lights.new("sun", "SUN")
sd.energy, sd.angle = 4, math.radians(2)
sun = bpy.data.objects.new("sun", sd)
sun.rotation_euler = Vector((.92, .335, -.27)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
shot("quarter", mid + ax * .3 + across * .25 + Vector((0, 0, .2)), mid, 50)
shot("close", EYE + ax * .1, EYE, 35)
bpy.data.objects.remove(sun, do_unlink=True)


def export(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_render = False
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_image_format="JPEG", export_jpeg_quality=85)


gl_objs = [root, ec, *BAKED.values(), bpy.data.objects["glasses_lenses"], eg, *strap]
export(ROOT / "study_glasses.glb", gl_objs)
export(ROOT / "study_hover.glb", hover_objs)
tri = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in gl_objs if o.type == "MESH")
print("=== GLASSES2 ===", {"triangles": tri, "eyepiece_center": [round(v, 4) for v in EYE], "axis": [round(v, 4) for v in ax]})
