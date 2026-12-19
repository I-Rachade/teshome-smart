"""
Rendu réaliste (Blender Cycles) du TES-HOME Hub rail DIN 4 modules à partir des STL de rendu_din_geometrie.py.

Usage :
  pip install --target /tmp/bpylib bpy
  python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din
  python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din_net --sans-passifs
  BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din hardware/hutschiene-4m [vues] [--brouillon]
  BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din_net /tmp/apercu carteA carteB
Vues : facade, dessous, dessus, ouvert, eclate (par défaut), et carteA, carteB (vues de dessus sans perspective,
avec un fichier .json qui donne l'échelle, pour apercu_cartes.py).
"""
import glob
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hutschiene4m as H  # noqa: E402

sys.path.insert(0, os.environ.get("BPY_LIB", "/tmp/bpylib"))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from PIL import Image  # noqa: E402

S = 0.001  # mm → m
CX = H.BOX["W"] / 2 * S  # milieu du boîtier en X
ECLATE_B, ECLATE_CAPOT = 30.0, 98.0

MATS = {
    "abs": dict(c=(0.74, 0.75, 0.74), r=0.40, grain=True, bevel=0.0005),
    "abs_noir": dict(c=(0.025, 0.025, 0.03), r=0.45),
    "etiquette": dict(c=(0.03, 0.035, 0.045), r=0.42, bevel=0),
    "impression_blanche": dict(c=(0.88, 0.88, 0.88), r=0.5, bevel=0),
    "impression_noire": dict(c=(0.04, 0.04, 0.04), r=0.5, bevel=0),
    "bouton": dict(c=(0.30, 0.32, 0.34), r=0.38),
    "conduit_lumiere": dict(c=(0.25, 1.0, 0.4), r=0.15, emit=(0.08, 1.0, 0.25), es=6.0, bevel=0),
    "acier": dict(c=(0.70, 0.71, 0.70), m=1, r=0.30),
    "etain": dict(c=(0.80, 0.80, 0.78), m=1, r=0.27),
    "inox": dict(c=(0.76, 0.76, 0.77), m=1, r=0.20),
    "blindage": dict(c=(0.80, 0.80, 0.78), m=1, r=0.33),
    "alu": dict(c=(0.86, 0.86, 0.87), m=1, r=0.22),
    "pile": dict(c=(0.82, 0.82, 0.82), m=1, r=0.18),
    "or": dict(c=(1.0, 0.76, 0.33), m=1, r=0.25, bevel=0),
    "pcb_vert": dict(c=(0.008, 0.13, 0.055), r=0.22, coat=0.7),
    "pcb_noir": dict(c=(0.015, 0.02, 0.025), r=0.3, coat=0.4),
    "ci_noir": dict(c=(0.022, 0.022, 0.025), r=0.5),
    "plastique_noir": dict(c=(0.018, 0.018, 0.018), r=0.4),
    "marquage": dict(c=(0.42, 0.42, 0.42), r=0.6, bevel=0),
    "gravure": dict(c=(0.22, 0.22, 0.22), m=0.5, r=0.6, bevel=0),
    "ferrite": dict(c=(0.06, 0.06, 0.07), r=0.65),
    "mlcc": dict(c=(0.50, 0.36, 0.23), r=0.45, bevel=0.0001),
    "resistance": dict(c=(0.025, 0.025, 0.025), r=0.45, bevel=0.0001),
    "bornier_vert": dict(c=(0.05, 0.36, 0.09), r=0.36),
    "bornier_gris": dict(c=(0.36, 0.38, 0.40), r=0.40),
    "varistance": dict(c=(0.05, 0.22, 0.62), r=0.35),
    "resistance_fusible": dict(c=(0.55, 0.60, 0.58), r=0.45),
    "impression_rouge": dict(c=(0.78, 0.05, 0.04), r=0.5, bevel=0),
    "connecteur_beige": dict(c=(0.78, 0.72, 0.58), r=0.5),
    "nappe": dict(c=(0.86, 0.86, 0.84), r=0.4, bevel=0),
    "nappe_bleu": dict(c=(0.04, 0.18, 0.55), r=0.4, bevel=0),
    "serigraphie": dict(c=(0.9, 0.9, 0.88), r=0.6, bevel=0),
    "led_verte": dict(c=(0.15, 0.7, 0.25), r=0.2),
    "led_jaune": dict(c=(0.85, 0.65, 0.08), r=0.2),
    "led_boitier": dict(c=(0.9, 0.9, 0.88), r=0.4),
    "nylon": dict(c=(0.82, 0.80, 0.74), r=0.5),
    "mur": dict(c=(0.115, 0.125, 0.14), r=0.75, bevel=0),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    p = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*p["c"], 1)
    b.inputs["Metallic"].default_value = p.get("m", 0)
    b.inputs["Roughness"].default_value = p["r"]
    if "coat" in p:
        b.inputs["Coat Weight"].default_value = p["coat"]
        b.inputs["Coat Roughness"].default_value = 0.08
    if "emit" in p:
        b.inputs["Emission Color"].default_value = (*p["emit"], 1)
        b.inputs["Emission Strength"].default_value = p["es"]
    normal = None
    rad = p.get("bevel", 0.00022)
    if rad:
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 4
        bev.inputs["Radius"].default_value = rad
        normal = bev.outputs["Normal"]
    if p.get("grain"):
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 5200
        noise.inputs["Detail"].default_value = 2
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        bump.inputs["Distance"].default_value = 0.00003
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        if normal:
            nt.links.new(normal, bump.inputs["Normal"])
        normal = bump.outputs["Normal"]
    if normal:
        nt.links.new(normal, b.inputs["Normal"])
    return m


def load_groups(src, wanted):
    groups = {}
    for path in sorted(glob.glob(os.path.join(src, "*.stl"))):
        g, mat = os.path.basename(path)[:-4].split("__")
        if g not in wanted:
            continue
        bpy.ops.wm.stl_import(filepath=path, global_scale=S)
        ob = bpy.context.selected_objects[0]
        ob.name = f"{g}__{mat}"
        me = ob.data
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(32))
        me.materials.append(material(mat))
        if g not in groups:
            e = bpy.data.objects.new(g, None)
            bpy.context.scene.collection.objects.link(e)
            groups[g] = e
        ob.parent = groups[g]
    return groups


def area(name, loc, target, size, power, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = "RECTANGLE"
    d.size, d.size_y = size
    d.energy = power
    d.color = color
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(loc, target, lens):
    c = bpy.data.cameras.new("cam")
    c.lens = lens
    c.clip_start, c.clip_end = 0.01, 20
    ob = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob


def plane(name, loc, rot, size, mat=None, catcher=False):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    if mat:
        ob.data.materials.append(material(mat))
    ob.is_shadow_catcher = catcher
    return ob


def world(strength, rot=0.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    exr = glob.glob(os.path.join(os.path.dirname(bpy.__file__), "*", "datafiles", "studiolights", "world", "studio.exr"))
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    if exr:
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(exr[0])
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, rot)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])


def setup(res, samples, transparent):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.threads_mode = "FIXED"
    sc.render.threads = os.cpu_count() or 4
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    return sc


def finish(sc, out, name, transparent, exposure=0.0):
    sc.view_settings.exposure = exposure
    path = os.path.join(out, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = Image.open(path).convert("RGBA")
    if transparent:
        w, h = im.size
        bgd = Image.new("RGBA", (w, h))
        top, bot = (246, 247, 248), (222, 225, 229)
        px = bgd.load()
        for y in range(h):
            t = y / (h - 1)
            col = tuple(round(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
            for x in range(w):
                px[x, y] = col
        im = Image.alpha_composite(bgd, im)
    im.convert("RGB").save(path, optimize=True)
    print("rendu :", path)


def scene_mur(src, out, name, cam_off, lens, q, exposure=0.0):
    """Appareil monté sur son rail contre une platine sombre."""
    sc = setup(q["res_l"], q["samples"], False)
    gs = load_groups(src, {"base", "cover", "carteA", "carteB", "nappe0", "rail"})
    for e in gs.values():
        e.rotation_euler = (math.radians(90), 0, 0)     # (X, Y, Z) CAO → (X, −Z, Y)
    plane("mur", (CX, 0.0027, 0.045), (math.radians(90), 0, 0), 4.0, "mur")
    c = Vector((CX, -0.027, 0.043))
    camera(c + Vector(cam_off), c, lens)
    world(0.22, rot=math.radians(40))
    area("cle", c + Vector((-0.35, -0.55, 0.45)), c, (0.45, 0.45), 4.5)
    area("appoint", c + Vector((0.45, -0.40, 0.05)), c, (0.5, 0.5), 1.0, (0.92, 0.96, 1.0))
    area("dessous", c + Vector((0.0, -0.35, -0.40)), c, (0.5, 0.3), 0.9)
    area("rasant", c + Vector((0.25, -0.03, 0.40)), c, (0.3, 0.1), 1.6)
    finish(sc, out, name, False, exposure)


def scene_table(src, out, name, groups, shifts, cam_off, target, lens, q, exposure=0.0, portrait=False):
    """Appareil posé à plat (dos vers le bas) sur un fond clair."""
    sc = setup(q["res_p"] if portrait else q["res_l"], q["samples"], True)
    gs = load_groups(src, set(groups))
    for g, dz in shifts.items():
        gs[g].location = (0, 0, dz * S)
    plane("sol", (CX, 0.045, -0.00005), (0, 0, 0), 6.0, None, catcher=True)
    c = Vector(target)
    camera(c + Vector(cam_off), c, lens)
    world(0.28, rot=math.radians(200))
    area("cle", c + Vector((0.40, -0.45, 0.60)), c, (0.5, 0.5), 6.0)
    area("appoint", c + Vector((-0.50, -0.30, 0.25)), c, (0.6, 0.6), 1.6, (0.92, 0.96, 1.0))
    area("contre", c + Vector((-0.15, 0.50, 0.35)), c, (0.4, 0.2), 2.4)
    finish(sc, out, name, True, exposure)


def scene_carte(src, out, name, group, cadre, z_top, ppm):
    """Vue de dessus sans perspective d'une carte seule, fond transparent. cadre = (x0, y0, x1, y1) en mm."""
    x0, y0, x1, y1 = cadre
    w, h = x1 - x0, y1 - y0
    sc = setup((round(w * ppm), round(h * ppm)), 64, True)
    load_groups(src, {group})
    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = max(w, h) * S
    cam.clip_start, cam.clip_end = 0.01, 5
    ob = bpy.data.objects.new("cam", cam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = ((x0 + x1) / 2 * S, (y0 + y1) / 2 * S, z_top * S + 0.5)
    bpy.context.scene.camera = ob
    c = Vector(((x0 + x1) / 2 * S, (y0 + y1) / 2 * S, z_top * S))
    world(0.55, rot=math.radians(200))
    area("cle", c + Vector((-0.25, 0.30, 0.60)), c, (0.6, 0.6), 5.0)
    area("appoint", c + Vector((0.30, -0.25, 0.50)), c, (0.6, 0.6), 2.0)
    path = os.path.join(out, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    with open(os.path.join(out, name + ".json"), "w") as f:
        json.dump({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "ppm": ppm}, f)
    print("rendu :", path)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, out, views = args[0], args[1], args[2:] or ["facade", "dessous", "dessus", "ouvert", "eclate"]
    draft = "--brouillon" in sys.argv
    q = dict(res_l=(800, 600), res_p=(600, 800), samples=24) if draft else \
        dict(res_l=(1600, 1200), res_p=(1200, 1600), samples=96)
    os.makedirs(out, exist_ok=True)
    pre = "brouillon-" if draft else "realiste-"
    if "facade" in views:
        scene_mur(src, out, pre + "facade", (-0.17, -0.37, 0.08), 75, q)
    if "dessous" in views:
        scene_mur(src, out, pre + "dessous", (0.17, -0.30, -0.19), 70, q)
    if "dessus" in views:
        scene_mur(src, out, pre + "dessus", (-0.17, -0.30, 0.20), 70, q)
    if "ouvert" in views:
        scene_table(src, out, pre + "ouvert", ["base", "carteA", "carteB", "nappe0"], {},
                    (0.17, -0.26, 0.21), (CX, 0.040, 0.024), 75, q)
    if "eclate" in views:
        scene_table(src, out, pre + "eclate", ["base", "carteA", "carteB", "nappe1", "cover"],
                    {"carteB": ECLATE_B, "cover": ECLATE_CAPOT},
                    (0.36, -0.47, 0.33), (CX, 0.040, 0.076), 85, q, portrait=True)
    ppm = 8 if draft else 22
    if "carteA" in views:
        m = H.MAIN
        scene_carte(src, out, "carteA", "carteA", (m["x"] - 3, m["y"] - 9, m["x"] + m["w"] + 3, m["y"] + m["h"] + 3),
                    m["z"] + 14, ppm)
    if "carteB" in views:
        fx, fy = H.front_origin()
        f = H.FRONT
        scene_carte(src, out, "carteB", "carteB", (fx - 3, fy - 3, fx + f["w"] + 3, fy + f["h"] + 3),
                    f["z"] + 14, ppm)


if __name__ == "__main__":
    main()
