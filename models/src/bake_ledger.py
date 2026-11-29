"""The record book in cipher as its own textured model for the page (the ledger taken off the shelf and held up to the
eye): churchin_props.make_book's measured ledger (400 x 270 x 75 mm, rounded spine, five raised bands, brass corners and
clasp, the page block showing at the fore-edge), with churchin_mats' oxblood leather, brass and paper baked to textures
(smart UV unwrap, one 1024 atlas of base colour and one of roughness), exported as models/web/churchin/ledger.glb.

Run:  blender -b -P models/src/bake_ledger.py
"""
import os
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
src = (SRC / "build_churchin.py").read_text(encoding="utf8")
src = src[:src.index("# ------------------------------------------------------------------ the shell")]
G_ = {"__file__": str(SRC / "build_churchin.py"), "__name__": "__bake__"}
exec(compile(src, "build_churchin_helpers", "exec"), G_)
exec(compile((SRC / "churchin_props.py").read_text(encoding="utf8"), "churchin_props", "exec"), G_)
sc = bpy.context.scene
root = G_["make_book"]("cipher_book", .40, .27, .075, grp="cipher", corners=True, clasp=True, bands=5)
bpy.context.view_layer.update()
exec(compile((SRC / "churchin_mats.py").read_text(encoding="utf8"), "churchin_mats", "exec"), G_)
# the worn tooling on the boards: a blind-tooled double fillet frame and a lozenge, pressed into the leather
cm = bpy.data.materials["ci_cipher"]
nt = cm.node_tree
bs = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
def band(v, a, w):
    m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "SUBTRACT"; nt.links.new(v, m1.inputs[0]); m1.inputs[1].default_value = a
    m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "ABSOLUTE"; nt.links.new(m1.outputs[0], m2.inputs[0])
    m3 = nt.nodes.new("ShaderNodeMath"); m3.operation = "LESS_THAN"; nt.links.new(m2.outputs[0], m3.inputs[0]); m3.inputs[1].default_value = w
    return m3.outputs[0]
lines = None
for v, a in ((sep.outputs["X"], .08), (sep.outputs["X"], .92), (sep.outputs["Z"], .06), (sep.outputs["Z"], .94), (sep.outputs["X"], .12), (sep.outputs["X"], .88), (sep.outputs["Z"], .1), (sep.outputs["Z"], .9)):
    b = band(v, a, .006)
    if lines is None:
        lines = b
    else:
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"; nt.links.new(lines, mx.inputs[0]); nt.links.new(b, mx.inputs[1]); lines = mx.outputs[0]
mixc = nt.nodes.new("ShaderNodeMix"); mixc.data_type = "RGBA"
prev = bs.inputs["Base Color"].links[0].from_socket if bs.inputs["Base Color"].links else None
nt.links.new(lines, mixc.inputs[0])
if prev:
    nt.links.new(prev, mixc.inputs[6])
mixc.inputs[7].default_value = (.035, .01, .008, 1)
nt.links.new(mixc.outputs[2], bs.inputs["Base Color"])

# join the parts into one mesh (curves to meshes), unwrap, bake colour and roughness, then export with those textures
objs = [o for o in root.children_recursive if o.type == "MESH"]
for o in objs:
    for m in list(o.modifiers):
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except Exception:
            pass
        o.select_set(False)
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    if o.data.users > 1:
        o.data = o.data.copy()
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.name = "cipher_book_mesh"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.01)
bpy.ops.object.mode_set(mode="OBJECT")
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for dev in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev; prefs.get_devices()
        for d_ in prefs.devices: d_.use = d_.type == dev
        sc.cycles.device = "GPU"; break
    except Exception:
        continue
sc.cycles.samples = 16
imgs = {}
for kind in ("DIFFUSE", "ROUGHNESS"):
    im = bpy.data.images.new(f"ledger_{kind.lower()}", 1024, 1024)
    if kind == "ROUGHNESS":
        im.colorspace_settings.name = "Non-Color"
    imgs[kind] = im
    for m in ob.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; m.node_tree.nodes.active = n
    sc.cycles.bake_type = kind
    sc.render.bake.use_pass_direct = False
    sc.render.bake.use_pass_indirect = False
    sc.render.bake.use_pass_color = True
    sc.render.bake.margin = 4
    bpy.ops.object.bake(type=kind)
    im.filepath_raw = str(ROOT / "preview" / "churchin" / f"ledger_{kind.lower()}.png"); im.file_format = "PNG"; im.save()
# one plain PBR material wearing the bakes
mat = bpy.data.materials.new("ledger")
mat.use_nodes = True
b = mat.node_tree.nodes["Principled BSDF"]
t1 = mat.node_tree.nodes.new("ShaderNodeTexImage"); t1.image = imgs["DIFFUSE"]
t2 = mat.node_tree.nodes.new("ShaderNodeTexImage"); t2.image = imgs["ROUGHNESS"]
mat.node_tree.links.new(t1.outputs[0], b.inputs["Base Color"])
mat.node_tree.links.new(t2.outputs[0], b.inputs["Roughness"])
ob.data.materials.clear()
ob.data.materials.append(mat)
for o in list(bpy.data.objects):
    if o is not ob:
        bpy.data.objects.remove(o, do_unlink=True)
out = ROOT / "web" / "churchin" / "ledger.glb"
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_image_format="JPEG", export_jpeg_quality=82)
print("LEDGER", len(ob.data.vertices), out.stat().st_size)
