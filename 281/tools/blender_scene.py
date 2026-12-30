"""Blender side of render_blender.py (run inside Blender 3.6: blender -b -P blender_scene.py -- cfg.json).
Builds the 281 stack from the GLB exports in one collection, adds knobs, jack and toggle nuts and light pipes, fixes the board
materials (ENIG gold, black panel mask, white silk; the control and main boards keep KiCad's green, their mask colour is not chosen
yet), and renders each view with Cycles to <tmp>/<view>.png (RGBA). Copied from 258/tools/blender_scene.py."""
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
load("main", cfg["z_main"])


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
MASK_G = principled("mask_green", (0.012, 0.13, 0.05), 0.0, 0.3, 0.5)
SILK = principled("silk", (0.92, 0.92, 0.9), 0.0, 0.55)
FR4 = principled("fr4", (0.36, 0.34, 0.22), 0.0, 0.6)
SKIRT_B = principled("knob_blue", (0.03, 0.13, 0.42), 0.0, 0.3, 0.3)
ALU = principled("knob_alu", (0.80, 0.80, 0.79), 1.0, 0.28)
POINTER = principled("pointer", (0.95, 0.94, 0.9), 0.0, 0.4)
POINTER_R = principled("pointer_red", (0.35, 0.03, 0.02), 0.0, 0.4)
NICKEL = principled("nut_nickel", (0.78, 0.77, 0.74), 1.0, 0.22)


def pipe_mat(name, lit):
    """clear acrylic rod; a lit one glows in the LED colour"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(lit or (0.9, 0.92, 0.95)), 1)
    b.inputs["Roughness"].default_value = 0.15; b.inputs["Transmission"].default_value = 0.0 if lit else 0.85
    b.inputs["IOR"].default_value = 1.49
    if lit:
        b.inputs["Emission"].default_value = (*lit, 1); b.inputs["Emission Strength"].default_value = 6.0
    return m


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
        elif board != "panel" and o.dimensions.z < 0.0005 and close(c, (0.08, 0.2, 0.14)):   # mask faces in KiCad's default green
            new = MASK_G
        if new:
            slot.material = new

# ---------- knobs, nuts, light pipes ----------
OX, OY = cfg["origin"]
ZF = 1.6 * MM                                           # panel front


def lathe(name, prof, seg, mat, bumps=None):
    """solid of revolution from a profile [(r, z), ...] (mm, bottom to top, closed by the axis); bumps(a) adds to r on flagged rows"""
    bm = bmesh.new()
    rows = []
    for r, z, *flag in prof:
        rows.append([bm.verts.new(((r + (bumps(2 * math.pi * k / seg) if flag and bumps else 0)) * MM * math.cos(2 * math.pi * k / seg),
                                   (r + (bumps(2 * math.pi * k / seg) if flag and bumps else 0)) * MM * math.sin(2 * math.pi * k / seg), z * MM))
                     for k in range(seg)])
    for a, b in zip(rows, rows[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bot, top = bm.verts.new((0, 0, prof[0][1] * MM)), bm.verts.new((0, 0, prof[-1][1] * MM))
    for k in range(seg):
        bm.faces.new((rows[0][(k + 1) % seg], rows[0][k], bot)); bm.faces.new((rows[-1][k], rows[-1][(k + 1) % seg], top))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(40)
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(mat); asm.objects.link(ob)
    return ob


def box(name, sx, sy, sz, loc, mat, parent):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object; o.name = name
    for col in o.users_collection:
        col.objects.unlink(o)
    asm.objects.link(o); o.scale = (sx, sy, sz); o.location = loc; o.data.materials.append(mat); o.parent = parent
    return o


def knob(name, x, y, r, rc, ang):
    """Buchla-style knob (as the mock-up): flat blue skirt, ribbed blue collar, aluminium cap; white pointer on the big skirt,
    dark red line on the small knobs' cap. Sits 0.6 mm above the panel; the RV09 shaft ends 8.4 mm above the panel front."""
    big = r > 5.5
    hs, hc, h = 2.6, (5.2 if big else 4.6), (12.5 if big else 11.0)
    rcol = rc + 0.9
    sk = lathe(name, [(r - 0.4, 0), (r, 0.4), (r, hs - 0.4), (r - 0.4, hs), (rcol, hs), (rcol, hc - 0.3, 1), (rcol - 0.3, hc)], 288, SKIRT_B,
               lambda a: -0.18 * (0.5 + 0.5 * math.cos(36 * a)) ** 3)
    cap = lathe(name + "_cap", [(rc, hc - 0.01), (rc, h - 0.4), (rc - 0.4, h)], 96, ALU); cap.parent = sk
    sk.location = ((OX + x) * MM, -(OY + y) * MM, ZF + 0.6 * MM); sk.rotation_euler = (0, 0, -math.radians(ang))
    if big:   # white wedge on the skirt top, from the collar to the rim
        L = r - rcol - 0.3
        box(name + "_ptr", 1.1 * MM, L * MM, 0.15 * MM, (0, (rcol + 0.15 + L / 2) * MM, hs * MM), POINTER, sk)
    else:
        box(name + "_ptr", 0.5 * MM, (rc - 1.4) * MM, 0.1 * MM, (0, (1.0 + (rc - 1.4) / 2) * MM, h * MM), POINTER_R, sk)
    return sk


for n, x, y, r, rc, ang in cfg["knobs"]:
    knob(f"knob_{n}", x, y, r, rc, ang)


def nut(name, x, y, af, ri, t):
    """hex nut on the panel front: af across flats, ri hole radius, t thick, chamfered (mm)"""
    R = af / 2
    seg = 96
    rad = lambda a: R / math.cos(((a + math.pi / 6) % (math.pi / 3)) - math.pi / 6)
    cham = lambda a: min(rad(a), R * 1.02)
    bm = bmesh.new()
    ang = [2 * math.pi * k / seg for k in range(seg)]
    ring = lambda z, f: [bm.verts.new((f(a) * MM * math.cos(a), f(a) * MM * math.sin(a), z * MM)) for a in ang]
    outer = [ring(0, cham), ring(0.3, rad), ring(t - 0.3, rad), ring(t, cham)]
    inner = [ring(t, lambda a: ri + 0.25), ring(t - 0.25, lambda a: ri), ring(0, lambda a: ri)]
    rings = outer + inner + [outer[0]]
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(35)
    ob = bpy.data.objects.new(name, me); ob.data.materials.append(NICKEL); asm.objects.link(ob)
    ob.location = ((OX + x) * MM, -(OY + y) * MM, ZF)
    return ob


for n, x, y in cfg["jacks"]:
    nut(f"nut_{n}", x, y, 8.0, 3.05, 2.0)                # PJ398SM: M6 thread
for n, x, y in cfg["toggles"]:
    nut(f"nut_{n}", x, y, 7.0, 2.55, 1.8)                # Dailywell 2MS1 bushing

# light pipes: 2 mm rods from the 0805 LED top (1.1 mm high on the control board) to 0.8 mm past the panel front, domed head
z_led = (cfg["z_control"] + 1.6 + 1.1)
for n, x, y, lit in cfg["pipes"]:
    p = lathe(f"pipe_{n}", [(0.95, z_led), (0.95, 2.2), (0.8, 2.35), (0.45, 2.42)], 48, pipe_mat(f"pipe_{n}", lit and tuple(lit)))
    p.location = ((OX + x) * MM, -(OY + y) * MM, 0)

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
sc.cycles.use_auto_tile = True; sc.cycles.tile_size = 512      # the full-size hero runs out of GPU memory in one tile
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
