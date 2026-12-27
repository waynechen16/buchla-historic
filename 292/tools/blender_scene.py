"""Blender scene for tools/render_blender.py (runs inside Blender: blender -b -P blender_scene.py -- cfg.json).
Imports the three GLBs, builds the stack, replaces the board-layer colours by studio materials (panel: black mask, ENIG
gold, white silk; control board and cards: blue mask, white silk, solder pads), adds placeholder knobs, stands the module
upright on a shadow-catcher floor and renders each view with Cycles over a white background."""
import bpy, json, math, sys
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
SC = 10.0                                                  # metres x 10: keeps the 15 um layer gaps clear of ray offsets
mm = lambda v: v / 1000.0                                  # noqa: E731
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
MOD = bpy.data.collections.new("Module"); scene.collection.children.link(MOD)
ASM = bpy.data.objects.new("ASM", None); MOD.objects.link(ASM)


def mat(name, col, rough=0.4, metal=0.0, spec=0.5, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal; p.inputs["Specular"].default_value = spec
    p.inputs["Clearcoat"].default_value = coat; p.inputs["Clearcoat Roughness"].default_value = 0.15
    return m


M = dict(enig=mat("ENIG", (0.95, 0.72, 0.38), 0.22, 1.0), copper=mat("Copper", (0.93, 0.55, 0.38), 0.3, 1.0),
         solder=mat("Solder", (0.82, 0.83, 0.85), 0.22, 1.0), silk=mat("Silk", (0.92, 0.92, 0.9), 0.65),
         mask_black=mat("MaskBlack", (0.008, 0.008, 0.009), 0.32, 0.0, 0.5, 0.35),
         mask_blue=mat("MaskBlue", (0.004, 0.10, 0.42), 0.28, 0.0, 0.5, 0.35),
         fr4=mat("FR4", (0.45, 0.42, 0.25), 0.7), knob=mat("Knob", (0.018, 0.018, 0.02), 0.38, 0.0, 0.5),
         pointer=mat("Pointer", (0.9, 0.9, 0.88), 0.5))


def base(m):
    p = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
    return p, (tuple(p.inputs["Base Color"].default_value[:3]) if p else None)


def load(kind):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{cfg['dir']}/{kind}.glb")
    new = [o for o in bpy.data.objects if o not in before]
    top = bpy.data.objects.new(kind.upper(), None); MOD.objects.link(top); top.parent = ASM
    for o in new:
        for c in list(o.users_collection): c.objects.unlink(o)
        MOD.objects.link(o)
        if o.parent is None: o.parent = top
    stat = {}
    for o in new:
        if o.type != "MESH": continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        layer = min(max(w.x for w in ws) - min(w.x for w in ws), max(w.y for w in ws) - min(w.y for w in ws)) > 0.03
        for s in o.material_slots:
            p, col = base(s.material)
            if col is None: continue
            if layer:                                          # board body, copper, pads, mask, silkscreen
                if abs(col[0] - .70) < .02 and abs(col[1] - .61) < .02: k = "enig" if kind == "panel" else "copper"
                elif abs(col[0] - .5) < .01 and abs(col[2] - .5) < .01: k = "solder"
                elif col[0] > .9: k = "silk"
                elif abs(col[0] - .42) < .02 and abs(col[1] - .45) < .02: k = "fr4"
                elif s.material.blend_method == "BLEND": k = "mask_black" if kind == "panel" else "mask_blue"
                else: k = None
                if k: s.material = M[k]; stat[k] = stat.get(k, 0) + 1
                continue
            sat = max(col) - min(col)                          # parts: glossier plastics, metal where it is grey
            p.inputs["Roughness"].default_value = 0.42
            if sat < 0.08 and max(col) > 0.3:
                p.inputs["Metallic"].default_value = 1.0; p.inputs["Roughness"].default_value = 0.28
    print(f"292: {kind}: {len(new)} objects, layers {stat}")
    return top


ctl = load("control")
pnl = load("panel"); pnl.location.z = mm(cfg["t"] + cfg["gap_panel"])
crd = load("card"); crd.location = (mm(cfg["corg"][0][0]), -mm(cfg["corg"][0][1]), -mm(cfg["gap_card"] + cfg["t"]))
card_objs = [o for o in MOD.objects if o.parent == crd]
for ox, oy in cfg["corg"][1:]:                                 # the other three cards: linked copies
    e = bpy.data.objects.new("CARD", None); MOD.objects.link(e); e.parent = ASM
    e.location = (mm(ox), -mm(oy), crd.location.z)
    stack = [(o, e) for o in card_objs]
    while stack:
        o, par = stack.pop(); d = o.copy(); MOD.objects.link(d); d.parent = par
        stack += [(c, d) for c in o.children]

# placeholder knobs on the four pots (no knob chosen yet)
ztop = mm(2 * cfg["t"] + cfg["gap_panel"])
for i, (x, y) in enumerate(cfg["pots"]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=mm(5.6), depth=mm(11.0), location=(mm(x), -mm(y), ztop + mm(2.2 + 5.5)))
    k = bpy.context.object; k.data.materials.append(M["knob"]); k.name = f"KNOB{i}"
    bev = k.modifiers.new("b", "BEVEL"); bev.width = mm(0.7); bev.segments = 4; bev.limit_method = "ANGLE"
    bpy.ops.object.shade_smooth(); k.data.use_auto_smooth = True; k.data.auto_smooth_angle = math.radians(40)
    a = math.radians([-120, -40, 35, 110][i])                   # pointers at different settings
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    ptr = bpy.context.object; ptr.data.materials.append(M["pointer"]); ptr.scale = (mm(0.8), mm(4.2), mm(0.3))
    ptr.location = (mm(x) - math.sin(a) * mm(2.6), -mm(y) + math.cos(a) * mm(2.6), ztop + mm(2.2 + 11.0 + 0.1)); ptr.rotation_euler.z = a
    for o in (k, ptr):
        for c in list(o.users_collection): c.objects.unlink(o)
        MOD.objects.link(o); o.parent = ASM; o.matrix_parent_inverse = Matrix()

# upright (front towards -Y, panel top up), scaled, bottom on the floor, centred
ASM.scale = (SC, SC, SC); ASM.rotation_euler.x = math.radians(90)
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in MOD.objects if o.type == "MESH" for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
ASM.location -= Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)); bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in MOD.objects if o.type == "MESH" for c in o.bound_box]
corners = [Vector((x, y, z)) for x in (min(p.x for p in pts), max(p.x for p in pts)) for y in (min(p.y for p in pts), max(p.y for p in pts))
           for z in (min(p.z for p in pts), max(p.z for p in pts))]
print("292: module size %.1f x %.1f x %.1f mm" % tuple((corners[-1][i] - corners[0][i]) / SC * 1000 for i in range(3)))
bpy.context.view_layer.layer_collection.children["Module"].exclude = True

# studio: shadow catcher floor, area lights, soft world, white background in the compositor
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0)); floor = bpy.context.object; floor.is_shadow_catcher = True
def area(name, loc, size, power, col=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = power; l.color = col
    o = bpy.data.objects.new(name, l); scene.collection.objects.link(o); o.location = loc
    c = o.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
tgt = bpy.data.objects.new("TGT", None); scene.collection.objects.link(tgt); tgt.location = (0, 0, 0.6)
area("key", (-2.6, -3.2, 3.6), 3.0, 700)
area("fill", (3.4, -2.2, 1.6), 3.5, 220, (0.95, 0.97, 1.0))
area("rim", (1.2, 3.8, 3.2), 2.5, 450)
area("rim2", (-3.0, 2.8, 1.8), 2.0, 200)
w = bpy.data.worlds.new("W"); scene.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.12
scene.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices: d.use = True
    scene.cycles.device = "GPU"
except Exception as ex: print("292: GPU not used:", ex)
scene.cycles.samples = cfg["samples"]; scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "Medium High Contrast"
scene.use_nodes = True; nt = scene.node_tree; nt.nodes.clear()
rl = nt.nodes.new("CompositorNodeRLayers"); ao = nt.nodes.new("CompositorNodeAlphaOver"); comp = nt.nodes.new("CompositorNodeComposite")
ao.inputs[1].default_value = (1, 1, 1, 1); nt.links.new(rl.outputs["Image"], ao.inputs[2]); nt.links.new(ao.outputs[0], comp.inputs["Image"])
scene.render.image_settings.file_format = "PNG"; scene.render.image_settings.color_mode = "RGB"

cam = bpy.data.objects.new("CAM", bpy.data.cameras.new("CAM")); scene.collection.objects.link(cam); scene.camera = cam


def instance(name, loc, rz):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = MOD
    scene.collection.objects.link(e); e.location = loc; e.rotation_euler.z = math.radians(rz); return e


def aim(direction, look, ortho, pts, margin=1.08, size=None):
    if size: scene.render.resolution_x, scene.render.resolution_y = size
    d = Vector(direction).normalized(); cam.data.type = "ORTHO" if ortho else "PERSP"; cam.data.lens = 70
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    lo_, hi_ = 0.5, 80.0                                       # distance (or ortho scale) that just fits every corner
    for _ in range(40):
        mid = (lo_ + hi_) / 2
        if ortho: cam.data.ortho_scale = mid; cam.location = look + d * 20
        else: cam.location = look + d * mid
        bpy.context.view_layer.update()
        ok = all(0.5 - .5 / margin <= v.x <= 0.5 + .5 / margin and 0.5 - .5 / margin <= v.y <= 0.5 + .5 / margin and v.z > 0
                 for v in (world_to_camera_view(scene, cam, p) for p in pts))
        lo_, hi_ = (lo_, mid) if ok else (mid, hi_)
    if ortho: cam.data.ortho_scale = hi_
    else: cam.location = look + d * hi_


def shoot(name, w_, h_):
    scene.render.resolution_x, scene.render.resolution_y = w_, h_
    scene.render.filepath = f"{cfg['out']}/292_blender_{name}.png"; bpy.ops.render.render(write_still=True)
    print("wrote", scene.render.filepath)


R = cfg["res"]; mid = Vector((0, 0, (corners[0].z + corners[-1].z) / 2))
VIEWS = {"front": ((0, -1, 0.0), True), "back": ((0, 1, 0.0), True), "left": ((-1, 0, 0), True), "right": ((1, 0, 0), True),
         "top": ((0.0001, -0.0001, 1), True), "front34": ((-0.75, -1, 0.42), False), "back34": ((0.8, 1, 0.42), False)}
want = cfg["views"] or list(VIEWS) + ["hero"]
one = instance("ONE", (0, 0, 0), 0)
for name, (d, ortho) in VIEWS.items():
    if name not in want: continue
    size = (int(R * 0.7), R) if name in ("left", "right") else (R, int(R * 0.6)) if name == "top" else (R, R)
    aim(d, mid, ortho, corners, size=size)
    if name in ("left", "right"): shoot(name, int(R * 0.7), R)        # side views: tall and narrow
    elif name == "top": shoot(name, R, int(R * 0.6))
    else: shoot(name, R, R)
if "hero" in want:                                               # front 3/4 and back 3/4 side by side, as a product shot
    one.hide_render = True
    gap = 0.62
    a = instance("A", (-gap, 0, 0), -24); b = instance("B", (gap, 0.25, 0), 180 + 26)
    hp = [m @ c for m in (a.matrix_world, b.matrix_world) for c in corners]
    bpy.context.view_layer.update(); hp = [a.matrix_world @ c for c in corners] + [b.matrix_world @ c for c in corners]
    aim((0, -1, 0.16), Vector((0, 0.1, mid.z)), False, hp, 1.06, (int(R * 1.25), R)); shoot("hero", int(R * 1.25), R)
