"""Blender side of render_blender.py (run inside Blender 3.6: blender -b -P blender_scene.py -- cfg.json), after 258/tools/blender_scene.py.
z = 0 is the panel back; the panel front is at cfg.panel_t. Renders each view with Cycles to <tmp>/<view>.png (RGBA)."""
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

cfg = json.load(open(sys.argv[sys.argv.index("--") + 1]))
MM = 0.001
OX, OY = cfg["origin"]
ZF, ZM, BT = cfg["panel_t"], cfg["z_main"], cfg["board_t"]

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
asm = bpy.data.collections.new("ASM"); sc.collection.children.link(asm)
bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children["ASM"]


def load(name, z):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{cfg['tmp']}/{name}.glb")
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(f"{name}_root", None); asm.objects.link(root); root.location = (0, 0, z * MM)
    for o in new:
        o["board"] = name
        for c in list(o.users_collection):
            c.objects.unlink(o)
        asm.objects.link(o)
        if o.parent is None:
            o.parent = root


load("panel", 0)
load("main", ZM)
bpy.context.view_layer.update()


# ---------- materials ----------
def principled(name, color, metal=0.0, rough=0.5, coat=0.0, emit=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; b.inputs["Clearcoat"].default_value = coat
    b.inputs["Clearcoat Roughness"].default_value = 0.08
    if emit:
        b.inputs["Emission"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = emit
    return m


GOLD = principled("enig", (1.0, 0.66, 0.24), 1.0, 0.18)
TIN = principled("hasl", (0.78, 0.78, 0.76), 1.0, 0.25)
MASK_K = principled("mask_black", (0.010, 0.010, 0.010), 0.0, 0.42, 0.08)
MASK_K.node_tree.nodes["Principled BSDF"].inputs["Specular"].default_value = 0.2      # keeps the gold art readable at an angle
MASK_M = principled("mask_main", {"green": (0.004, 0.10, 0.03), "black": (0.012, 0.012, 0.012), "blue": (0.01, 0.07, 0.30)}[cfg["mask"]], 0.0, 0.3, 0.5)
SILK = principled("silk", (0.92, 0.92, 0.9), 0.0, 0.55)
FR4 = principled("fr4", (0.36, 0.34, 0.22), 0.0, 0.6)
NICKEL = principled("nut_nickel", (0.78, 0.77, 0.74), 1.0, 0.22)
CAP_BLUE = principled("cap_blue", (0.012, 0.06, 0.30), 0.0, 0.35, 0.3)
CAP_NAVY = principled("cap_navy", (0.008, 0.03, 0.16), 0.0, 0.35, 0.3)
CAP_YELLOW = principled("cap_yellow", (0.85, 0.52, 0.02), 0.0, 0.35, 0.3)
STEEL = principled("lever", (0.62, 0.63, 0.65), 1.0, 0.3)
POINTER = principled("pointer", (0.95, 0.94, 0.9), 0.0, 0.4)
GUIDE = principled("guide", (1.0, 0.95, 0.85), 0.0, 0.3, 0.0, 1.6)
HOUSING = principled("housing", (0.018, 0.018, 0.018), 0.0, 0.4)
PIN = principled("pin", (1.0, 0.70, 0.30), 1.0, 0.25)


def close(c, ref, tol=0.04):
    return all(abs(a - b) < tol for a, b in zip(c, ref))


for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    board, own = o.get("board", ""), o.parent.name.startswith("Node")          # own: board body, copper, mask, silk (not a part)
    for slot in o.material_slots:
        m = slot.material
        if not own or not m or not m.use_nodes or "Principled BSDF" not in m.node_tree.nodes:
            continue
        c = tuple(m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value)[:3]
        flat = o.dimensions.z < 0.0005
        if close(c, (0.7, 0.61, 0.0)):
            slot.material = GOLD if board == "panel" else TIN
        elif close(c, (0.42, 0.45, 0.29)):
            slot.material = FR4
        elif min(c) > 0.9 and flat:
            slot.material = SILK
        elif flat and max(c) < 0.45:
            slot.material = MASK_K if board == "panel" else MASK_M


# ---------- helpers: everything below is placed in panel mm (x right, y down), z above the panel back ----------
def link(name, me, mat):
    ob = bpy.data.objects.new(name, me); ob.data.materials.clear(); ob.data.materials.append(mat); asm.objects.link(ob); return ob


def at(x, y, z):
    return Vector(((OX + x) * MM, -(OY + y) * MM, z * MM))


def smooth(me, deg):
    for p in me.polygons:
        p.use_smooth = True
    me.use_auto_smooth = True; me.auto_smooth_angle = math.radians(deg)


def box(name, size, loc, mat, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=Vector(size) * MM, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = link(name, me, mat); ob.location = loc
    if bevel:
        b = ob.modifiers.new("bevel", "BEVEL"); b.width = bevel * MM; b.segments = 4; smooth(me, 40)
    return ob


def nut(name, x, y, flats, hole, t):
    """hex nut on the panel front, chamfered, with an open hole for the thread"""
    seg, R, ri = 96, flats / 2, hole / 2
    rad = lambda a: R / math.cos(((a + math.pi / 6) % (math.pi / 3)) - math.pi / 6)
    cham = lambda a: min(rad(a), R * 1.02)
    bm = bmesh.new(); ang = [2 * math.pi * k / seg for k in range(seg)]
    ring = lambda z, f: [bm.verts.new((f(a) * math.cos(a) * MM, f(a) * math.sin(a) * MM, z * MM)) for a in ang]
    rings = [ring(0, cham), ring(0.3, rad), ring(t - 0.3, rad), ring(t, cham), ring(t, lambda a: ri + .25), ring(t - .25, lambda a: ri), ring(0, lambda a: ri)]
    rings.append(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); smooth(me, 35)
    link(name, me, NICKEL).location = at(x, y, ZF)


for i, (x, y) in enumerate(cfg["jacks"]):
    nut(f"jacknut{i}", x, y, 8.0, 6.1, 2.0)
for i, (x, y) in enumerate(cfg["togs"]["program"] + cfg["togs"]["monitor"]):
    nut(f"tognut{i}", x, y, 6.93, 4.9, 1.4)                                     # 10-48, 8.0 mm across corners


def part(ref):
    """mesh objects of a board part, and their vertices in assembly mm"""
    obs = [o for o in bpy.data.objects if o.type == "MESH" and o.parent and o.parent.name == ref]
    return obs, [o.matrix_world @ v.co / MM for o in obs for v in o.data.vertices]


def cut_above(obs, z):
    """remove everything of a part above assembly height z (mm) and close the cut"""
    for o in obs:
        inv = o.matrix_world.inverted()
        bm = bmesh.new(); bm.from_mesh(o.data)
        g = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=inv @ Vector((0, 0, z * MM)),
                                   plane_no=(inv.to_3x3() @ Vector((0, 0, 1))).normalized(), clear_outer=True)
        e = [x for x in g["geom_cut"] if isinstance(x, bmesh.types.BMEdge)]
        if e:
            bmesh.ops.triangle_fill(bm, edges=e, use_beauty=True)
        bm.to_mesh(o.data); bm.free()


# ---------- toggle levers and caps: the STEP lever stands upright, so it is cut at the bushing and rebuilt tilted ----------
def tcap(name, tip, axis, mat):
    """rounded cap, 5.5 mm long, 3.4 -> 4.2 mm across, over the lever end"""
    seg, prof = 40, [(0, 1.55), (0.15, 1.7), (4.0, 2.05), (4.9, 1.95), (5.4, 1.5), (5.65, 0.8)]
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * k / seg) * MM, r * math.sin(2 * math.pi * k / seg) * MM, z * MM)) for k in range(seg)] for z, r in prof]
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(rings[-1]); bm.faces.new(list(reversed(rings[0])))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); smooth(me, 60)
    ob = link(name, me, mat); ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = axis.to_track_quat("Z", "Y")
    ob.location = (tip - axis * 5.0) * MM                                       # 0.65 mm of plastic above the lever tip


TILT = math.radians(12)                                                         # picture only: lever up = on, down = off
for i in range(6):
    for pre, row, mat in (("SWP", "program", CAP_NAVY), ("SWM", "monitor", CAP_YELLOW)):
        obs, vs = part(f"{pre}{i + 1}")
        top = max(v.z for v in vs); piv = at(*cfg["togs"][row][i], ZF + 0.8) / MM
        cut_above(obs, ZF + 2.23)                                               # bushing top, SPEC 7.7
        up = cfg["on"][row][i]
        ax = Vector((0, math.sin(TILT) * (1 if up else -1), math.cos(TILT))); tip = piv + ax * (top - piv.z)
        bm = bmesh.new(); L = top - piv.z
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=1.0 * MM, radius2=1.25 * MM, depth=L * MM)
        me = bpy.data.meshes.new("lever"); bm.to_mesh(me); bm.free(); smooth(me, 40)
        lv = link(f"lever_{pre}{i + 1}", me, STEEL); lv.rotation_mode = "QUATERNION"; lv.rotation_quaternion = ax.to_track_quat("Z", "Y")
        lv.location = (piv + ax * L / 2) * MM
        tcap(f"tcap_{pre}{i + 1}", tip, ax, mat)
        if i == 0:
            print(f"check {pre}1 lever top {top - ZF:.2f} mm above the panel front (SPEC 11.6)")

# ---------- faders: rebuild each lever at its level, fit the caps ----------
Z_BODY = ZM + BT + 6.5                                                          # fader body top
Z_DELTA = ZM + BT + 11.5                                                        # DELTA lever top
for i in range(6):
    obs, vs = part(f"RV{21 + i}")
    lever_z = Z_DELTA if cfg["lever"] == "delta" else ZM + BT + 21.5
    y_to = -(OY + cfg["y_fad"]) + cfg["levels"][i]
    cut_above(obs, Z_BODY - 0.02)                                               # the STEP lever stands at one end of its travel
    for lw, lt in ((5.0, 1.2), (2.0, 1.7)):                                     # lever section: side plates and centre rib (2026-12-25 note)
        z0 = Z_BODY - 1.0
        box(f"flever{i}", (lt, lw, lever_z - z0), Vector((OX + cfg["ch"][i], y_to, (z0 + lever_z) / 2)) * MM, STEEL)
    x = OX + cfg["ch"][i]
    if cfg["lever"] == "delta":
        bpy.ops.import_mesh.stl(filepath=cfg["cap"]); cap = bpy.context.active_object
        cap.data.transform(Matrix.Rotation(math.pi, 4, "X"))                    # the STL is top down
        co = [v.co for v in cap.data.vertices]
        lo = [min(c[k] for c in co) for k in range(3)]; hi = [max(c[k] for c in co) for k in range(3)]
        cap.data.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
        if hi[0] - lo[0] > hi[1] - lo[1]:
            cap.data.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))            # long side along the travel
        cap.data.transform(Matrix.Scale(MM, 4)); smooth(cap.data, 30)
        cap.data.materials.clear(); cap.data.materials.append(CAP_BLUE)
        z0 = Z_DELTA - 3.0                                                      # legs' end: the lever fills the 3.0 mm deep hole
        cap.location = Vector((x, y_to, z0)) * MM
        z_top, w, z_under = z0 + 9.8, 5.0, z0 + 3.8
        size = [round(hi[k] - lo[k], 2) for k in range(3)]
    else:
        z_top, w, z_under = ZM + BT + 21.5 + 1.0, 4.0, ZF + 3.0
        size = [w, 8.0, z_top - z_under]
        box(f"fcap{i}", size, Vector((x, y_to, (z_top + z_under) / 2)) * MM, CAP_BLUE, 0.8)
    box(f"fline{i}", (w - 1.2, 0.5, 0.06), Vector((x, y_to, z_top)) * MM, POINTER)
    if i == 0:
        print(f"check fader cap {size}, underside {z_under - ZF:.2f} mm above the panel front, top {z_top - ZF:.2f}")

# ---------- slot light guides (clear acrylic behind the panel, lit from both ends) ----------
gw, gh, gs, gt = cfg["guide"]; sh = cfg["slot"][1]
for i, x in enumerate(cfg["ch"]):
    n = 16; bm = bmesh.new()
    rs = [(gw, gh, 1.0), (gs, sh, gs / 2)]
    loops = []
    for (w, h, r) in rs:
        pts = [(sx * (w / 2 - r) + r * math.cos(a0 + math.pi / 2 * k / n), sy * (h / 2 - r) + r * math.sin(a0 + math.pi / 2 * k / n))
               for sx, sy, a0 in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi)) for k in range(n + 1)]
        loops.append([[bm.verts.new((px * MM, py * MM, z * MM)) for px, py in pts] for z in (-gt, -0.02)])
    (ob_, ot), (ib, it) = loops; N = len(ob_)
    for k in range(N):
        j = (k + 1) % N
        bm.faces.new((ot[k], ot[j], it[j], it[k])); bm.faces.new((ob_[j], ob_[k], ib[k], ib[j]))
        bm.faces.new((ob_[k], ob_[j], ot[j], ot[k])); bm.faces.new((ib[j], ib[k], it[k], it[j]))
    me = bpy.data.meshes.new(f"guide{i}"); bm.to_mesh(me); bm.free()
    link(f"guide{i}", me, GUIDE).location = at(x, cfg["y_fad"], 0)

# ---------- J15 goes in from the back (SPEC 6): housing on the board back, pins up into the panel socket ----------
for o in part("J15")[0]:
    bpy.data.objects.remove(o)
box("J15_housing", (5.08, 5.08, 2.5), at(1.9 + 1.27, 89.5 + 1.27, ZM - 1.25), HOUSING)
for dx in (0, 2.54):
    for dy in (0, 2.54):
        box("J15_pin", (0.64, 0.64, 10.5), at(1.9 + dx, 89.5 + dy, ZM - 3.0 + 5.25), PIN)       # tails cut to 0.5 mm, 7.5 mm above the housing

# ---------- pivot ----------
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(c) for o in asm.all_objects if o.type == "MESH" for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
asm.instance_offset = (lo + hi) / 2
size = hi - lo
print("check assembly size mm", [round(v / MM, 1) for v in size])
jt = max(v.z for v in part("J1")[1]); print(f"check jack thread {jt - ZF:.2f} mm above the panel front")
sc.collection.children.unlink(asm)
HALF_H = size.y / 2


def place(name, x=0.0, turn=0.0):
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = asm
    e.rotation_euler = (math.radians(90), 0, math.radians(turn)); e.location = (x, 0, 0)
    sc.collection.objects.link(e); return e


# ---------- lights, ground, render settings (as 258) ----------
def area(name, loc, power, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = power; d.size = size; d.color = color
    o = bpy.data.objects.new(name, d); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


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
lp = nt.nodes.new("ShaderNodeLightPath"); mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.35
nt.links.new(lp.outputs["Is Glossy Ray"], mul.inputs[0]); nt.links.new(mul.outputs[0], bg.inputs[1])    # reflections only

sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
    for d in pr.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception as ex:  # CPU fallback
    print("GPU unavailable:", ex)
sc.cycles.samples = 32 if cfg["quick"] else 128
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Filmic"; sc.view_settings.look = "High Contrast"

cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.clip_start = 0.005; cam_d.clip_end = 10


def aim(loc, target=(0, 0, 0)):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


HERO = [(-0.049, 30), (0.050, 180 - 32)]
VIEWS = {  # view: (resolution, camera direction, ortho scale or lens, distance, instances)
    "front": ((1400, 2000), (0, -1, 0), ("O", 0.15), 1.0, [(0, 0)]),
    "back": ((1400, 2000), (0, 1, 0), ("O", 0.15), 1.0, [(0, 0)]),
    "left": ((1000, 2000), (-1, 0, 0), ("O", 0.15), 1.0, [(0, 0)]),
    "right": ((1000, 2000), (1, 0, 0), ("O", 0.15), 1.0, [(0, 0)]),
    "top": ((1600, 1000), (0, -0.0001, 1), ("O", 0.10), 1.0, [(0, 0)]),
    "iso": ((2000, 2000), (-0.55, -0.85, 0.42), ("P", 100), 0.52, [(0, 0)]),
    "back_iso": ((2000, 2000), (0.55, 0.85, 0.42), ("P", 100), 0.52, [(0, 0)]),
    "hero": ((2800, 2000), (0.0, -1.0, 0.03), ("P", 68), 0.44, HERO),
}
scale = 0.5 if cfg["quick"] else 1.0
for v in cfg["views"]:
    res, loc, lens, dist, inst = VIEWS[v]
    es = [place(f"inst_{v}_{i}", x, turn) for i, (x, turn) in enumerate(inst)]
    sc.render.resolution_x, sc.render.resolution_y = (int(res[0] * scale), int(res[1] * scale))
    if lens[0] == "O":
        cam_d.type = "ORTHO"; cam_d.ortho_scale = lens[1] * 1.08; aim(Vector(loc).normalized() * dist)
    else:
        cam_d.type = "PERSP"; cam_d.lens = lens[1]; aim(Vector(loc).normalized() * dist)
    ground.hide_render = v in ("top", "hero")                                  # hero: plain white, no floor shadow
    sc.render.filepath = f"{cfg['tmp']}/{v}.png"
    bpy.ops.render.render(write_still=True)
    for e in es:
        bpy.data.objects.remove(e)

if cfg["blend"]:
    for i, (x, turn) in enumerate(HERO):
        place(f"inst_hero_{i}", x, turn)
    bpy.ops.wm.save_as_mainfile(filepath=cfg["blend"])
