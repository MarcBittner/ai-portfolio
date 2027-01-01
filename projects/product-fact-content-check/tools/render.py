"""Renders the sample pictures and writes the answer key.

    pip install -r tools/requirements-render.txt
    python tools/render.py --out src/factcheck/data/pictures [--only pic01,pic02] [--scale 0.4]

Every surface is procedural. The view transform is Standard so that colors stay measurable.
"""

import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy  # noqa: I001  (bpy provides bmesh and mathutils)
import bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xmp import write_label  # noqa: E402

INCH = 0.0254
WIDTH, DEPTH, HEIGHT = 84 * INCH, 36 * INCH, 33 * INCH
WALL_ALBEDO = 0.80
OAT, TAN = "#cdbfa6", "#b08a62"

# name: view, light, fabric, legs, cushions, extra
SCENES = {
    # the set that fixes the limits
    "pic01": ("front", "day", OAT, "walnut", 3, {}),
    "pic02": ("evening", "lamp", OAT, "walnut", 3, {}),
    "pic03": ("front", "day", TAN, "walnut", 3, {"seed": 5}),
    "pic04": ("evening", "lamp", TAN, "walnut", 3, {"seed": 6}),
    "pic05": ("front", "lamp", OAT, "walnut", 3, {"seed": 7}),
    "pic06": ("legs", "day", OAT, "walnut", 3, {"seed": 2}),
    "pic07": ("legs", "day", OAT, "black", 3, {"seed": 3}),
    "pic08": ("front", "day", OAT, "walnut", 3, {"stretch": 1.11, "seed": 4}),
    "pic09": ("detail", "day", TAN, "walnut", 3, {"seed": 9}),
    "pic10": ("front", "day", OAT, "walnut", 3, {"three_legs": True, "seed": 10}),
    "pic11": ("evening", "two", OAT, "walnut", 3, {"seed": 11}),
    "pic12": ("front", "day", OAT, "walnut", 3, {"tight": True, "seed": 12}),
    # the set the numbers on the page come from; pic13 to pic18 are the contact sheet
    "pic13": ("front", "day", OAT, "walnut", 3, {"tight": True, "seed": 21}),
    "pic14": ("evening", "lamp", OAT, "walnut", 3, {"seed": 22}),
    "pic15": ("front", "day", TAN, "walnut", 3, {"seed": 23}),
    "pic16": ("front", "day", OAT, "black", 3, {"seed": 24}),
    "pic17": ("detail", "day", OAT, "walnut", 3, {"seed": 25}),
    "pic18": ("evening", "lamp", OAT, "walnut", 2, {"seed": 26}),
    "pic19": ("legs", "shade", OAT, "walnut", 3, {"seed": 27}),
    "pic20": ("front", "day", OAT, "walnut", 3, {"stretch": 1.12, "seed": 28}),
    "pic21": ("evening", "lamp", OAT, "walnut", 3, {"seed": 29, "nolabel": True}),
    "pic22": ("front", "day", OAT, "walnut", 3, {"seed": 30}),
    "pic23": ("front", "lamp", OAT, "walnut", 3, {"three_legs": True, "seed": 31}),
    "pic24": ("close", "day", OAT, "walnut", 3, {"seed": 32}),
}


def lin(hex_color):
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(f(int(hex_color[i : i + 2], 16) / 255) for i in (1, 3, 5))


def material(name, color, rough=0.8, metal=0.0, noise=0.0, noise_scale=20.0, bump=0.0, bump_scale=300.0,
             stretch=(1, 1, 1), emit=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    rgba = (*color, 1)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    if sheen:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Tint"].default_value = rgba
    if emit:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    if not (noise or bump):
        return m
    coords = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = stretch
    nt.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    if noise:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Detail"].default_value = 6
        nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[1].position = 0.65
        ramp.color_ramp.elements[0].color = (*[c * (1 - noise) for c in color], 1)
        ramp.color_ramp.elements[1].color = (*[min(1, c * (1 + noise)) for c in color], 1)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if bump:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = bump_scale
        nt.links.new(coords.outputs["Object"], tex.inputs["Vector"])
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.004
        nt.links.new(tex.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def mesh_object(name, bm, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return link(bpy.data.objects.new(name, me))


def soft_box(name, size, center, radius, mat, puff=(0, 0, 0), sag=0.0, rot=(0, 0, 0), n=28):
    """A rounded box whose faces bulge like a filled cushion. puff is the bulge per axis."""
    half = [s / 2 for s in size]
    radius = min(radius, *[h * 0.98 for h in half])
    inner = [h - radius for h in half]
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=n, use_grid_fill=True)
    for v in bm.verts:
        u = [c for c in v.co]
        p = Vector([u[i] * half[i] for i in range(3)])
        q = Vector([max(-inner[i], min(inner[i], p[i])) for i in range(3)])
        d = p - q
        if d.length > 1e-9:
            d.normalize()
        out = q + d * radius
        for axis in range(3):
            if abs(u[axis]) > 0.999 and puff[axis]:
                a, b = [i for i in range(3) if i != axis]
                out[axis] += math.copysign(puff[axis] * (1 - u[a] ** 2) ** 0.7 * (1 - u[b] ** 2) ** 0.7, u[axis])
        if u[2] > 0.999 and sag:
            out.z -= sag * math.exp(-((u[0] / 0.5) ** 2 + (u[1] / 0.5) ** 2))
        v.co = out
    o = mesh_object(name, bm, mat)
    o.location = center
    o.rotation_euler = rot
    return o


def tube(name, points, radius, mat, closed=True):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    sp = cu.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (*p, 1)
    sp.use_cyclic_u = closed
    cu.materials.append(mat)
    return link(bpy.data.objects.new(name, cu))


def rounded_rect(w, h, r, steps=8):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180),
                       (w / 2 - r, -h / 2 + r, 270)):
        for s in range(steps + 1):
            a = math.radians(a0 + 90 * s / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def cushion(name, size, center, radius, mat, seam, puff, sag=0.0, tilt=0.0, face="front"):
    """A cushion with piping around its visible faces."""
    box = soft_box(name, size, center, radius, mat, puff=puff, sag=sag, rot=(tilt, 0, 0))
    w, d, h = size
    k = radius * 0.30
    loops = []
    if face == "front":  # back cushion: piping around the front face
        loops.append([(x, -d / 2 + k, z) for x, z in rounded_rect(w - 2 * k, h - 2 * k, radius * 0.8)])
    else:  # seat cushion: piping around the top and the bottom edge
        for z in (h / 2 - k, -h / 2 + k):
            loops.append([(x, y, z) for x, y in rounded_rect(w - 2 * k, d - 2 * k, radius * 0.8)])
    for i, loop in enumerate(loops):
        t = tube(f"{name}-seam{i}", loop, 0.0045, seam)
        t.parent = box
    return box


def cone(name, r_top, r_bottom, height, center, mat, segments=32, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r_bottom, radius2=r_top, depth=height)
    o = mesh_object(name, bm, mat, smooth=False)
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    o.location = center
    o.rotation_euler = rot
    return o


def sofa(fabric_hex, legs, cushions, stretch, three_legs, rng):
    color = lin(fabric_hex)
    fabric = material("fabric", color, rough=0.95, noise=0.07, noise_scale=260, bump=0.55, bump_scale=420,
                      sheen=0.15)
    seam = material("seam", tuple(c * 0.86 for c in color), rough=0.9)
    if legs == "black":
        leg_mat = material("leg", (0.012, 0.012, 0.013), rough=0.38, metal=0.6)
    else:
        leg_mat = material("leg", lin("#6b4428"), rough=0.34, noise=0.35, noise_scale=9, stretch=(9, 9, 0.7))
    parts = {}
    w = WIDTH * stretch
    arm = 0.19
    inner = w - 2 * arm
    parts["base"] = [soft_box("base", (w - 0.04, DEPTH - 0.07, 0.17), (0, 0.015, 0.235), 0.035, fabric,
                              puff=(0, 0.004, 0))]
    parts["arms"] = []
    for side in (-1, 1):
        x = side * (w / 2 - arm / 2)
        parts["arms"].append(cushion(f"arm{side}", (arm, DEPTH - 0.02, 0.49), (x, 0, 0.397), 0.075, fabric, seam,
                                     (0.006, 0.01, 0.012), face="seat"))
    parts["back"] = [soft_box("backframe", (inner + 0.03, 0.17, 0.50), (0, DEPTH / 2 - 0.09, 0.43), 0.05, fabric)]
    each = inner / cushions
    seats, backs = [], []
    for i in range(cushions):
        x = -inner / 2 + each * (i + 0.5)
        seats.append(cushion(f"seat{i}", (each - 0.006, DEPTH - 0.24, 0.155), (x, -0.105, 0.397), 0.05, fabric, seam,
                             (0, 0.018, 0.024), sag=0.008 + rng.random() * 0.006, face="seat"))
        backs.append(cushion(f"backc{i}", (each - 0.012, 0.17, 0.37), (x, 0.17 + rng.random() * 0.006, 0.637), 0.075,
                             fabric, seam, (0.006, 0.04, 0.018), tilt=math.radians(-9)))
    parts["seats"], parts["backs"] = seats, backs
    parts["legs"] = []
    spots = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    if three_legs:
        del spots[1]  # a front leg, so that the fault can be seen from the front
    for i, (sx, sy) in enumerate(spots):
        # the back legs stand further in, so that a straight front view shows all four
        x = sx * (w / 2 - (0.09 if sy < 0 else 0.34))
        y = sy * (DEPTH / 2 - 0.09)
        splay = math.radians(6)
        parts["legs"].append(cone(f"leg{i}", 0.031, 0.015, 0.165, (x, y, 0.08), leg_mat,
                                  rot=(sy * splay, -sx * splay, 0)))
        cone(f"ferrule{i}", 0.036, 0.034, 0.014, (x - sx * 0.006, y - sy * 0.006, 0.158), leg_mat)
    return parts


def room(rng, view):
    wall = material("wall", (WALL_ALBEDO,) * 3, rough=0.92)
    trim = material("trim", (0.78, 0.78, 0.78), rough=0.5)
    soft_box("wall", (14, 0.2, 6), (0, DEPTH / 2 + 0.16 + 0.1, 3), 0.01, wall, n=2)
    soft_box("skirting", (14, 0.025, 0.11), (0, DEPTH / 2 + 0.15, 0.055), 0.008, trim, n=2)
    woods = [material(f"plank{i}", lin(h), rough=0.42, noise=0.22, noise_scale=7, stretch=(0.5, 9, 1))
             for i, h in enumerate(("#a57c52", "#997048", "#ac855b", "#93693f", "#b08a60"))]
    plank = 0.17
    for row in range(-30, 4):
        x = -5 + rng.random()
        while x < 5:
            length = 0.9 + rng.random() * 1.1
            soft_box("p", (length - 0.004, plank - 0.004, 0.02), (x + length / 2, row * plank, -0.022), 0.003,
                     rng.choice(woods), n=1)
            x += length
    soft_box("under", (14, 14, 0.01), (0, 0, -0.05), 0.002, material("gap", lin("#4a3524")), n=1)
    rug_color = lin(rng.choice(["#8d9a96", "#a39387", "#7f8b99", "#c3bbae"]))
    rug = material("rug", rug_color, rough=1, noise=0.3, noise_scale=55, bump=0.9, bump_scale=120)
    soft_box("rug", (2.9, 1.7, 0.016), (rng.uniform(-0.1, 0.1), -0.25, -0.006), 0.007, rug, n=12)
    edge = material("rugedge", tuple(min(1, c * 1.5) for c in rug_color), rough=1, bump=0.9, bump_scale=120)
    for inset in (0.10, 0.14):
        tube("rugline", [(x, y - 0.25, 0.003) for x, y in rounded_rect(2.9 - 2 * inset, 1.7 - 2 * inset, 0.02, 2)],
             0.006, edge)
    # side table with books and a vase
    oak = material("table", lin("#6f5138"), rough=0.35, noise=0.25, noise_scale=10, stretch=(1, 8, 1))
    brass = material("brass", lin("#a8894e"), rough=0.3, metal=1.0)
    tx, ty = WIDTH / 2 + 0.27, 0.12
    cone("top", 0.22, 0.22, 0.03, (tx, ty, 0.50), oak, 64)
    for k in range(3):
        a = math.radians(90 + 120 * k)
        cone("tleg", 0.012, 0.012, 0.50, (tx + 0.12 * math.cos(a), ty + 0.12 * math.sin(a), 0.245), brass)
    for k, hx in enumerate(("#2f4a5c", "#d8d0c0", "#a4503a")):
        soft_box("book", (0.22 - k * 0.02, 0.15, 0.028), (tx - 0.03, ty - 0.02, 0.531 + k * 0.029), 0.004,
                 material(f"book{k}", lin(hx), rough=0.6), rot=(0, 0, 0.12 * k - 0.1), n=2)
    pottery = material("pottery", lin("#e6e0d6"), rough=0.25)
    soft_box("vase", (0.09, 0.09, 0.17), (tx + 0.1, ty + 0.06, 0.60), 0.044, pottery, n=10)
    # plant
    pot = material("pot", lin("#b5683f"), rough=0.75, noise=0.1, noise_scale=30)
    px, py = -(WIDTH / 2 + 0.31), 0.22
    cone("pot", 0.17, 0.12, 0.34, (px, py, 0.17), pot, 48)
    cone("soil", 0.155, 0.155, 0.01, (px, py, 0.342), material("soil", lin("#3a2a1e"), rough=1))
    greens = [material(f"leaf{i}", lin(h), rough=0.45) for i, h in enumerate(("#3f6b35", "#527c3c", "#2f5a30"))]
    stem = material("stem", lin("#4d5a2e"), rough=0.7)
    for _ in range(46):
        a, reach, top = rng.uniform(0, 2 * math.pi), rng.uniform(0.02, 0.23), rng.uniform(0.5, 1.25)
        tip = (px + reach * math.cos(a), py + reach * math.sin(a) * 0.6, top)
        mid = (px + reach * 0.3 * math.cos(a), py + reach * 0.2 * math.sin(a), 0.34 + (top - 0.34) * 0.6)
        tube("stem", [(px, py, 0.34), mid, tip], 0.003, stem, closed=False)
        soft_box("leaf", (0.15, 0.085, 0.006), tip, 0.042, rng.choice(greens),
                 rot=(rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), a), n=8)
    # pictures on the wall
    frame = material("frame", lin("#3b2c20"), rough=0.4)
    paper = material("paper", lin("#ded7c8"), rough=0.9)
    wy = DEPTH / 2 + 0.145
    for x, z, w, h, hx in ((-0.36, 1.36, 0.46, 0.56, "#6f8578"), (0.22, 1.36, 0.46, 0.56, "#b9775a")):
        soft_box("frame", (w, 0.03, h), (x, wy, z), 0.005, frame, n=2)
        soft_box("mat", (w - 0.05, 0.01, h - 0.05), (x, wy - 0.016, z), 0.002, paper, n=2)
        art = material("art" + hx, lin(hx), rough=0.9, noise=0.35, noise_scale=6)
        soft_box("art", (w - 0.2, 0.006, h - 0.22), (x, wy - 0.022, z - 0.01), 0.002, art, n=2)
    # floor lamp
    lx, ly = WIDTH / 2 + 0.62, 0.30
    cone("lampfoot", 0.14, 0.15, 0.03, (lx, ly, 0.015), brass, 48)
    cone("lamppole", 0.012, 0.012, 1.35, (lx, ly, 0.70), brass)
    return (lx, ly)


def area(name, location, target, energy, color, size):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.color, light.size = energy, color, size
    o = link(bpy.data.objects.new(name, light))
    o.location = location
    o.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return o


def lights(kind, lamp_at):
    world = bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    shade = material("shade", lin("#efe6d2"), rough=0.9, emit=0.0)
    bsdf = shade.node_tree.nodes["Principled BSDF"]
    cone("lampshade", 0.15, 0.22, 0.28, (*lamp_at, 1.47), shade, 48)
    warm, neutral = (1.0, 0.66, 0.36), (1.0, 1.0, 1.0)
    target = (0, 0, 0.4)
    if kind == "day":
        bg.inputs["Color"].default_value = (1, 1, 1, 1)
        bg.inputs["Strength"].default_value = 0.42
        area("window", (-2.6, -2.2, 2.3), target, 105, neutral, 1.6)
        area("fill", (2.8, -2.6, 1.5), target, 30, neutral, 2.5)
    elif kind == "shade":
        bg.inputs["Color"].default_value = (1, 1, 1, 1)
        bg.inputs["Strength"].default_value = 0.35
        area("window", (-1.5, -0.9, 2.7), (0, 0.2, 0.5), 75, neutral, 0.8)
    elif kind == "lamp":
        bg.inputs["Color"].default_value = (*warm, 1)
        bg.inputs["Strength"].default_value = 0.30
        area("key", (-2.2, -2.4, 2.1), target, 70, warm, 1.4)
        area("fill", (2.6, -2.6, 1.2), target, 18, warm, 2.0)
    else:  # two lamps of different color
        bg.inputs["Color"].default_value = (0.6, 0.6, 0.6, 1)
        bg.inputs["Strength"].default_value = 0.08
        area("left", (-2.3, -0.9, 1.7), (-0.9, 0.6, 0.8), 70, (1.0, 0.52, 0.2), 0.6)
        area("right", (2.3, -0.9, 1.7), (0.9, 0.6, 0.8), 80, (0.5, 0.7, 1.0), 0.6)
    if kind in ("lamp", "two"):
        bsdf.inputs["Emission Color"].default_value = (*lin("#ffd9a0"), 1)
        bsdf.inputs["Emission Strength"].default_value = 0.9
        bulb = bpy.data.lights.new("bulb", "POINT")
        bulb.energy, bulb.color, bulb.shadow_soft_size = 14, warm, 0.06
        o = link(bpy.data.objects.new("bulb", bulb))
        o.location = (*lamp_at, 1.45)


def camera(view, extra, stretch):
    cam = bpy.data.cameras.new("cam")
    o = link(bpy.data.objects.new("cam", cam))
    shift = 0.0
    if view == "front":
        dist, lens, at, height = (5.35 if extra.get("tight") else 6.4), 70, (0, 0, 0.62), 0.74
        if extra.get("tight"):
            at = (0, 0, 0.46)
        loc = (shift, -dist, height)
    elif view == "evening":
        lens, at = 62, (0.08, 0, 0.62)
        a = math.radians(-19)
        loc = (6.0 * math.sin(a), -6.0 * math.cos(a), 0.80)
    elif view == "legs":
        lens, at = 82, (-WIDTH / 2 + 0.12, -0.25, 0.27)
        a = math.radians(-34)
        loc = (at[0] + 2.35 * math.sin(a), at[1] - 2.35 * math.cos(a), 0.52)
    elif view == "detail":
        lens, at = 70, (0.52, 0.05, 0.69)
        a = math.radians(16)
        loc = (at[0] + 2.2 * math.sin(a), at[1] - 2.2 * math.cos(a), 1.25)
    else:  # close: the fabric fills the frame, no wall
        lens, at = 85, (0.0, -0.08, 0.50)
        loc = (0.35, -1.25, 1.75)
    cam.lens = lens
    o.location = loc
    o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o
    return o


def screen_box(objs, cam):
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for obj in objs:
        ev = obj.evaluated_get(deps)
        for v in ev.data.vertices:
            p = world_to_camera_view(scene, cam, ev.matrix_world @ v.co)
            xs.append(p.x)
            ys.append(1 - p.y)
    clip = lambda a: round(min(1, max(0, a)), 4)  # noqa: E731
    return [clip(min(xs)), clip(min(ys)), clip(max(xs)), clip(max(ys))]


def render(name, out, scale, samples):
    view, light, fabric, legs, cushions, extra = SCENES[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(extra.get("seed", 1))
    scene = bpy.context.scene
    stretch = extra.get("stretch", 1.0)
    parts = sofa(fabric, legs, cushions, stretch, extra.get("three_legs", False), rng)
    lamp_at = room(rng, view)
    lights(light, lamp_at)
    cam = camera(view, extra, stretch)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.render.resolution_percentage = int(scale * 100)
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 86
    path = out / f"{name}.jpg"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    shrink(path)
    if not extra.get("nolabel"):
        path.write_bytes(write_label(path.read_bytes(), "algorithmicMedia"))
    bpy.context.view_layer.update()
    return {
        "view": view, "light": light, "fabric": fabric, "legs": legs, "cushions": cushions, **extra,
        "boxes": {
            "sofa": screen_box(parts["base"] + parts["arms"] + parts["backs"] + parts["seats"] + parts["legs"], cam),
            "legs": [screen_box([o], cam) for o in parts["legs"]],
            "seats": [screen_box([o], cam) for o in parts["seats"]],
        },
    }


def shrink(path, limit=148_000):
    """The page wants every picture under 150 KB; the fine weave needs a second pass on close views."""
    from PIL import Image

    quality = 84
    while path.stat().st_size > limit:
        with Image.open(path) as im:
            im.load()
        im.save(path, quality=quality, optimize=True)
        quality -= 4


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--samples", type=int, default=36)
    ap.add_argument("--key", type=Path, default=HERE / "answer_key.json")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    key = json.loads(args.key.read_text()) if args.key.exists() else {}
    for name in args.only.split(",") if args.only else SCENES:
        key[name] = render(name, args.out.resolve(), args.scale, args.samples)
        args.key.write_text(json.dumps(key, indent=1, sort_keys=True) + "\n")
        print("rendered", name, flush=True)


if __name__ == "__main__":
    main()
