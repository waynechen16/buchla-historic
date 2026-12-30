"""Blender side of render_blender.py (run inside Blender 3.6: blender -b -P blender_scene.py -- cfg.json).
Builds the 258 stack from the GLB exports in one collection, adds knobs, fixes the board materials (ENIG gold, black panel mask,
blue mask on the control board and VCO cards, white silk), and renders each view with Cycles to <tmp>/<view>.png (RGBA)."""
import json
import math
import sys

import bmesh
import bpy
from mathutils import Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
MM = 0.001


# ---------- scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
asm = bpy.data.collections.new("ASM"); sc.collection.children.link(asm)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children["ASM"]


def load(name, z, dy=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{cfg['tmp']}/{name}.glb")
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(f"{name}_root", None); asm.objects.link(root)
    root.location = (0, -dy * MM, z * MM)
    for o in new:
        o["board"] = name
        for c in list(o.users_collection):
            c.objects.unlink(o)
        asm.objects.link(o)
        if o.parent is None:
            o.parent = root
    return new


load("panel", 0)
load("control", cfg["z_control"])
load("vco-oneside", cfg["z_card"])
load("vco-oneside", cfg["z_card"], cfg["dy"])


# ---------- materials ----------
def principled(name, color, metal=0.0, rough=0.5, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; b.inputs["Clearcoat"].default_value = coat
    b.inputs["Clearcoat Roughness"].default_value = 0.08
    return m


GOLD = principled("enig", (1.0, 0.66, 0.24), 1.0, 0.18)
MASK_K = principled("mask_black", (0.012, 0.012, 0.012), 0.0, 0.32, 0.5)
MASK_B = principled("mask_blue", (0.01, 0.07, 0.30), 0.0, 0.3, 0.5)
SILK = principled("silk", (0.92, 0.92, 0.9), 0.0, 0.55)
FR4 = principled("fr4", (0.36, 0.34, 0.22), 0.0, 0.6)
PLASTIC_K = principled("knob", (0.018, 0.018, 0.018), 0.0, 0.33, 0.2)
POINTER = principled("pointer", (0.95, 0.94, 0.9), 0.0, 0.4)
NUT = {"nickel": principled("nut_nickel", (0.78, 0.77, 0.74), 1.0, 0.22),
       "black": principled("nut_black", (0.02, 0.02, 0.02), 0.4, 0.3, 0.3),
       "grey": principled("nut_grey", (0.42, 0.43, 0.45), 1.0, 0.32)}


def close(c, ref, tol=0.04):
    return all(abs(a - b) < tol for a, b in zip(c, ref))


for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    board = o.get("board", "")
    for i, slot in enumerate(o.material_slots):
        m = slot.material
        if not m or not m.use_nodes or "Principled BSDF" not in m.node_tree.nodes:
            continue
        c = tuple(m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)[:3]
        new = None
        if close(c, (0.7, 0.61, 0.0)):
            new = GOLD
        elif close(c, (0.42, 0.45, 0.29)):
            new = FR4
        elif close(c, (0.96, 0.96, 0.96), 0.02) and len(o.data.polygons) > 0 and o.dimensions.z < 0.0005:
            new = SILK
        elif board == "panel" and max(c) < 0.05:
            new = MASK_K
        elif board != "panel" and o.dimensions.z < 0.0005 and max(c) < 0.6:   # flat mask faces (KiCad's stackup colour)
            new = MASK_B
        if new:
            slot.material = new

# ---------- knobs ----------
OX, OY = cfg["origin"]


def knob(name, x, y, r, ang):
    """Buchla-style black knob: fluted skirt, smooth cap with a slight dome, white pointer line on top."""
    r *= MM
    h = (15.0 if r > 9 * MM else 14.0 if r > 5 * MM else 12.5) * MM
    hs = h * 0.72
    n_fl = max(14, int(r / MM * 2.4)); seg = n_fl * 8
    bm = bmesh.new()
    ring = lambda z, rr: [bm.verts.new(((rr - 0.07 * r * (0.5 + 0.5 * math.cos(n_fl * 2 * math.pi * k / seg)) ** 4) * math.cos(2 * math.pi * k / seg),
                                        (rr - 0.07 * r * (0.5 + 0.5 * math.cos(n_fl * 2 * math.pi * k / seg)) ** 4) * math.sin(2 * math.pi * k / seg), z))
                          for k in range(seg)]
    a, b = ring(0, r), ring(hs, r)
    for k in range(seg):
        bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(list(reversed(a)))
    # shoulder from the skirt to the cap
    rc = 0.8 * r
    c0 = [bm.verts.new((rc * math.cos(2 * math.pi * k / seg), rc * math.sin(2 * math.pi * k / seg), hs + 0.6 * MM)) for k in range(seg)]
    for k in range(seg):
        bm.faces.new((b[k], b[(k + 1) % seg], c0[(k + 1) % seg], c0[k]))
    c1 = [bm.verts.new((rc * math.cos(2 * math.pi * k / seg), rc * math.sin(2 * math.pi * k / seg), h - 0.5 * MM)) for k in range(seg)]
    for k in range(seg):
        bm.faces.new((c0[k], c0[(k + 1) % seg], c1[(k + 1) % seg], c1[k]))
    top = bm.verts.new((0, 0, h))
    for k in range(seg):
        bm.faces.new((c1[k], c1[(k + 1) % seg], top))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(50)
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(PLASTIC_K); asm.objects.link(ob)
    bev = ob.modifiers.new("bevel", "BEVEL"); bev.width = 0.25 * MM; bev.segments = 2; bev.limit_method = "ANGLE"
    ob.location = ((OX + x) * MM, -(OY + y) * MM, (1.6 + 0.6) * MM)
    t = math.radians(ang); ob.rotation_euler = (0, 0, -t)
    # pointer: a thin white bar on the cap, from near the centre to the rim, pointing along +y before rotation
    bpy.ops.mesh.primitive_cube_add(size=1)
    pt = bpy.context.active_object; pt.name = name + "_ptr"
    for col in pt.users_collection:
        col.objects.unlink(pt)
    asm.objects.link(pt)
    L = rc * 0.75
    pt.scale = (max(0.45 * MM, r * 0.1), L, 0.3 * MM)
    pt.location = (0, rc * 0.2 + L / 2, h - 0.15 * MM)
    pt.data.materials.append(POINTER); pt.parent = ob
    return ob


for k in (0, 1):
    for n, x, y, r, ang in cfg["pots"]:
        knob(f"knob_{n}_{k + 1}", x, y + cfg["dy"] * k, r, ang)


# ---------- jack nuts ----------
def nut(name, x, y, kind):
    """Jack nut on the M6 thread, sitting on the panel front: nickel hex nut (8 mm across flats), black or grey knurled round nut (8 mm);
    2 mm thick with chamfered edges and a 6 mm hole (the thread shows inside)."""
    t, ri = 2.0 * MM, 3.05 * MM
    if kind == "nickel":
        seg, R = 96, 4.0 * MM                                  # R = half the width across flats
        rad = lambda a: R / math.cos(((a + math.pi / 6) % (math.pi / 3)) - math.pi / 6)
        cham = lambda a: min(rad(a), R * 1.02)
    else:
        seg, R = 320, (4.2 if kind == "grey" else 4.0) * MM
        rad = lambda a: R - 0.12 * MM * (0.5 + 0.5 * math.cos(40 * a))
        cham = lambda a: R - 0.35 * MM
    bm = bmesh.new()
    ang = [2 * math.pi * k / seg for k in range(seg)]
    ring = lambda z, f: [bm.verts.new((f(a) * math.cos(a), f(a) * math.sin(a), z)) for a in ang]
    full = lambda a: rad(a)
    outer = [ring(0, cham), ring(0.3 * MM, full), ring(t - 0.3 * MM, full), ring(t, cham)]
    inner = [ring(t, lambda a: ri + 0.25 * MM), ring(t - 0.25 * MM, lambda a: ri), ring(0, lambda a: ri)]
    rings = outer + inner + [outer[0]]
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(35)
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(NUT[kind]); asm.objects.link(ob)
    ob.location = ((OX + x) * MM, -(OY + y) * MM, 1.6 * MM)
    return ob


for k in (0, 1):
    for n, x, y, kind in cfg["jacks"]:
        nut(f"nut_{n}_{k + 1}", x, y + cfg["dy"] * k, kind)

# pivot of the instances: the middle of the stack
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in asm.all_objects if o.type == "MESH" for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
asm.instance_offset = (lo + hi) / 2
size = hi - lo
sc.collection.children.unlink(asm)
HALF_H = size.y / 2                                    # panel height / 2 (after standing it up)


def place(name, x=0.0, turn=0.0):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = asm
    e.rotation_euler = (math.radians(90), 0, math.radians(turn)); e.location = (x, 0, 0)
    sc.collection.objects.link(e); return e


# ---------- lights, ground, render settings ----------
def area(name, loc, power, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = power; d.size = size; d.color = color
    o = bpy.data.objects.new(name, d); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


area("key", (-0.32, -0.42, 0.38), 6, 0.35)
area("fill", (0.42, -0.30, 0.05), 2, 0.4, (0.95, 0.97, 1.0))
area("rim", (0.15, 0.45, 0.30), 5, 0.3)
area("top", (0.0, 0.0, 0.5), 2, 0.5)

ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=2); bm.to_mesh(ground.data); bm.free()
ground.location = (0, 0, -HALF_H - 0.0002); ground.is_shadow_catcher = True; sc.collection.objects.link(ground)

w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
bg.inputs[0].default_value = (0.8, 0.8, 0.82, 1)
# the world only shows in reflections (glossy rays): lit by it, the shadow catcher would turn grey up to the horizon
lp = nt.nodes.new("ShaderNodeLightPath"); mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.35
nt.links.new(lp.outputs["Is Glossy Ray"], mul.inputs[0]); nt.links.new(mul.outputs[0], bg.inputs[1])

sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception as ex:  # CPU fallback
    print("GPU unavailable:", ex)
sc.cycles.samples = 48 if cfg["quick"] else 384
sc.cycles.use_denoising = True
sc.cycles.use_auto_tile = True  # the full-size hero runs out of GPU memory in one tile
sc.cycles.tile_size = 512
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Filmic"; sc.view_settings.look = "High Contrast"

cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.clip_start = 0.005; cam_d.clip_end = 10


def aim(loc, target=(0, 0, 0)):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


VIEWS = {  # view: (resolution, camera location, ortho scale or lens, instances)
    "front": ((1400, 2000), (0, -1, 0), ("O", 0.15), [(0, 0)]),
    "back": ((1400, 2000), (0, 1, 0), ("O", 0.15), [(0, 0)]),
    "left": ((1000, 2000), (-1, 0, 0), ("O", 0.15), [(0, 0)]),
    "right": ((1000, 2000), (1, 0, 0), ("O", 0.15), [(0, 0)]),
    "top": ((1600, 1000), (0, -0.0001, 1), ("O", 0.10), [(0, 0)]),
    "iso": ((2000, 2000), (-0.55, -0.85, 0.42), ("P", 100), [(0, 0)]),
    "back_iso": ((2000, 2000), (0.55, 0.85, 0.42), ("P", 100), [(0, 0)]),
    "hero": ((2800, 2000), (0.02, -1.0, 0.16), ("P", 80), [(-0.066, 24), (0.07, 180 - 26)]),
}
scale = 0.5 if cfg["quick"] else 1.0
for v in cfg["views"]:
    res, loc, lens, inst = VIEWS[v]
    es = [place(f"inst_{v}_{i}", x, turn) for i, (x, turn) in enumerate(inst)]
    sc.render.resolution_x, sc.render.resolution_y = (int(res[0] * scale), int(res[1] * scale))
    if lens[0] == "O":
        cam_d.type = "ORTHO"; cam_d.ortho_scale = lens[1] * 1.08
        aim(Vector(loc).normalized() * 1.0)
    else:
        cam_d.type = "PERSP"; cam_d.lens = lens[1]
        dist = {"hero": 0.62}.get(v, 0.52)
        aim(Vector(loc).normalized() * dist, (0, 0, -0.004))
    ground.hide_render = v in ("top",) or loc[2] < 0
    sc.render.filepath = f"{cfg['tmp']}/{v}.png"
    bpy.ops.render.render(write_still=True)
    print("rendered", v)
    for e in es:
        bpy.data.objects.remove(e)

if cfg["blend"]:
    place("inst_hero_0", -0.066, 24); place("inst_hero_1", 0.07, 180 - 26)
    bpy.ops.wm.save_as_mainfile(filepath=cfg["blend"])
