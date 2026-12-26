"""One continuous journey for the forgiveness clip. What he says happens around him, on the word.

Times are seconds into the clip in plans/forgiveness.json; change them if its segments change.
"""
import math
import random

import bpy
import numpy as np

DURATION = 57.7

DOOR_SHUTS = 5.4        # "God does not forgive us"
PRAYERS = 10.2          # "going through our lives, praying"
PRAYERS_FAIL = 13.7     # "I haven't answered any of your prayers"
HIM, HER = 18.8, 20.2   # "you did not forgive him. You did not forgive her."
BURDEN = 26.4           # "it means to not just say verbally with your mouth"
LET_GO = 34.1           # "to let go"
SUNRISE = 36.0          # "when we ask God to forgive us"
THROW = 45.1            # "throw them into the sea of forgetfulness"
OUR_TURN = 48.8         # "However, when it's our turn"
DROP = 52.7             # "we don't throw it in"

WATER = -0.45
FIG_Y = 31.5
o = {}  # everything that moves


def ease(t, a, b):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def track(t, keys):
    """Smooth path through (time, value) keys that never overshoots them."""
    ts, vs = zip(*keys)
    if t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
    d = [(vs[i + 1] - vs[i]) / (ts[i + 1] - ts[i]) for i in range(len(ts) - 1)]
    m = [0] + [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(d, d[1:])] + [0]
    i = max(k for k in range(len(d)) if ts[k] <= t)
    h = ts[i + 1] - ts[i]
    u = (t - ts[i]) / h
    return ((2 * u**3 - 3 * u**2 + 1) * vs[i] + (u**3 - 2 * u**2 + u) * h * m[i]
            + (3 * u**2 - 2 * u**3) * vs[i + 1] + (u**3 - u**2) * h * m[i + 1])


def path_x(y):
    return 1.1 * math.sin(y * 0.11) * (1 if y < 30 else max(0, 1 - (y - 30) / 14))


def ground_z(x, y):
    side = max(0, abs(x - path_x(y)) - 2.5)
    z = (0.10 * side + 0.35 * math.sin(x * 0.5) * math.sin(y * 0.35) * min(1, side / 3)) * (1 - ease(y, 38, 50))
    return z - (0.5 * ((y - 48) / 10) ** 2 if y > 48 else 0)


def camera_at(t):
    y = track(t, [(0, -4), (7, 2.5), (13, 12), (19, 22), (22, 24), (26, 28.5), (34, 36), (41, 43), (45, 44), (48, 44),
                  (54.7, 45.5), (DURATION, 45.8)])
    return path_x(y), y, 1.7


def material(name, color, emission=0.0, roughness=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = emission
    return m


def glow(m, strength):
    m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength


def link(name, data, location=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, data)
    ob.location, ob.parent = location, parent
    bpy.context.collection.objects.link(ob)
    return ob


def mesh(name, verts, faces, *mats, smooth=False, **kw):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    return link(name, me, **kw)


def box(center, size, mat, parent=None):
    v = [(center[0] + sx * size[0] / 2, center[1] + sy * size[1] / 2, center[2] + sz * size[2] / 2)
         for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    return mesh("box", v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat,
                parent=parent)


def primitive(op, mat, smooth=True, **kw):
    getattr(bpy.ops.mesh, op)(**kw)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    ob.data.polygons.foreach_set("use_smooth", [smooth] * len(ob.data.polygons))
    return ob


def light(kind, location, energy, color, parent=None, **kw):
    d = bpy.data.lights.new(kind, kind)
    d.energy, d.color = energy, color
    for k, v in kw.items():
        setattr(d, k, v)
    return link(kind, d, location, parent)


def grid(xs, ys, z):
    n = len(xs)
    return ([(x, y, z(x, y)) for y in ys for x in xs],
            [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
             for j in range(len(ys) - 1) for i in range(n - 1)])


def join(parts):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return parts[0]


def person(colour, skin, height, location, her):
    """A simple standing figure in a robe, facing the camera's side of the world."""
    robe, hair = material("robe", colour), material("hair", (0.03, 0.02, 0.02))
    profile = [(0.0, 0.31), (0.35, 0.26), (0.8, 0.20), (1.0, 0.185), (1.25, 0.225), (1.40, 0.215), (1.47, 0.12), (1.52, 0.06)]
    if her:
        profile = [(0.0, 0.36), (0.35, 0.29), (0.8, 0.21), (1.0, 0.15), (1.25, 0.19), (1.40, 0.18), (1.47, 0.10), (1.52, 0.05)]
    n = 28
    v = [(rad * math.cos(2 * math.pi * k / n), 0.62 * rad * math.sin(2 * math.pi * k / n), z) for z, rad in profile for k in range(n)]
    f = [(j * n + k, j * n + (k + 1) % n, (j + 1) * n + (k + 1) % n, (j + 1) * n + k)
         for j in range(len(profile) - 1) for k in range(n)]
    parts = [mesh("robe", v, f, robe, smooth=True)]
    for s in (-1, 1):
        parts.append(primitive("primitive_cone_add", robe, vertices=16, radius1=0.075, radius2=0.055, depth=0.66,
                               location=(s * 0.265, -0.02, 1.08), rotation=(0, s * -0.13, 0)))
        parts.append(primitive("primitive_uv_sphere_add", robe, radius=0.075, location=(s * 0.215, 0, 1.38)))
        parts.append(primitive("primitive_uv_sphere_add", skin, radius=0.05, location=(s * 0.31, -0.02, 0.73)))
    parts.append(primitive("primitive_cylinder_add", skin, radius=0.05, depth=0.14, location=(0, 0, 1.55)))
    head = primitive("primitive_uv_sphere_add", skin, radius=0.115, location=(0, -0.01, 1.70))
    head.scale = (0.88, 0.95, 1.2)
    cap = primitive("primitive_uv_sphere_add", hair, radius=0.125, location=(0, 0.03, 1.735))
    cap.scale = (0.93, 0.95, 1.05)
    parts += [head, cap]
    if her:
        long = primitive("primitive_uv_sphere_add", hair, radius=0.13, location=(0, 0.075, 1.56))
        long.scale = (1.0, 0.6, 1.7)
        parts.append(long)
    ob = join(parts)
    ob.scale, ob.location = (height,) * 3, location
    return ob


def build(scene):
    rng = random.Random(7)
    grass, sand = material("grass", (0.05, 0.11, 0.05)), material("sand", (0.40, 0.29, 0.19))
    path, wall = material("path", (0.42, 0.30, 0.19)), material("wall", (0.62, 0.47, 0.33))
    roof, wood = material("roof", (0.16, 0.07, 0.05)), material("wood", (0.12, 0.07, 0.04))
    leaves, rock = material("leaves", (0.04, 0.12, 0.06)), material("rock", (0.13, 0.12, 0.13))
    lamp = material("lamp", (1.0, 0.55, 0.18), 2.5)
    o["home"] = material("home", (1.0, 0.55, 0.18), 2.5)

    # Sky
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    coord, sep, ramp = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Background"].inputs[0])
    stops = ramp.color_ramp.elements
    stops[0].position, stops[1].position = 0.0, 0.55
    stops.new(0.16)
    o["sky"], o["sky_strength"] = stops, nt.nodes["Background"].inputs[1]

    # Land, path and beach
    v, f = grid(np.linspace(-30, 30, 90), np.linspace(-12, 64, 110), ground_z)
    land = mesh("land", v, f, grass, sand)
    for p in land.data.polygons:
        p.material_index = int(p.center.y > 45 + 1.5 * math.sin(p.center.x * 0.8))
    ys = np.linspace(-12, 47, 90)
    v = [(path_x(y) + s * (1.0 if y < 40 else 1.0 + (y - 40) * 0.15), y, ground_z(path_x(y), y) + 0.02)
         for y in ys for s in (-1, 1)]
    mesh("path", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(ys) - 1)], path)
    for y in np.arange(0, 42, 4.0):
        for s in (-1, 1):
            if s < 0 and y < 8:
                continue  # these would sit on top of his head in the opening shot
            x = path_x(y) + s * 1.4
            box((x, y, 0.2), (0.05, 0.05, 0.4), wood)
            primitive("primitive_uv_sphere_add", lamp, segments=12, ring_count=8, radius=0.11, location=(x, y, 0.45))

    # Trees share three meshes
    crowns = []
    for _ in range(3):
        parts = []
        for k in range(4):
            parts.append(primitive("primitive_ico_sphere_add", leaves, False, subdivisions=2, radius=rng.uniform(0.6, 0.95),
                                   location=(rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 1.8 + 0.35 * k)))
        parts.append(primitive("primitive_cylinder_add", wood, vertices=8, radius=0.14, depth=1.8, location=(0, 0, 0.8)))
        crown = join(parts)
        crown.location = (0, -60, -20)
        crowns.append(crown.data)
    for y in range(3, 45, 3):
        for s in (-1, 1):
            x = path_x(y) + s * rng.uniform(4.6, 9.5)
            if s < 0 and y < 25:  # the house stands here
                x -= 9
            t = link("tree", rng.choice(crowns), (x, y + rng.uniform(-1, 1), ground_z(x, y) - 0.05))
            k = rng.uniform(1.1, 2.1)
            t.scale, t.rotation_euler = (k, k, k), (0, 0, rng.uniform(0, 6))

    # The father's house, turned to face the start of the path
    house = link("house", None, (-6.3, 17, 0))
    house.rotation_euler = (0, 0, math.radians(17))
    for args in [((-2.45, 2, 1.7), (3.3, 4, 3.4), wall), ((2.45, 2, 1.7), (3.3, 4, 3.4), wall),
                 ((0, 2, 2.95), (1.6, 4, 0.9), wall), ((0, 1.2, 1.25), (1.6, 0.1, 2.5), o["home"])]:
        box(*args, parent=house)
    for x in (-2.5, 2.5):
        box((x, 0, 1.8), (0.9, 0.06, 1.0), o["home"], house)
        box((x, -0.05, 1.8), (0.07, 0.06, 1.0), wood, house)
        box((x, -0.05, 1.8), (0.9, 0.06, 0.07), wood, house)
    a, b, z, top, c = 4.6, -0.5, 3.4, 5.6, 4.5
    mesh("roof", [(-a, b, z), (a, b, z), (a, c, z), (-a, c, z), (-a, (b + c) / 2, top), (a, (b + c) / 2, top)],
         [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)], roof, parent=house)
    o["door"] = box((0.8, 0, 1.25), (1.6, 0.08, 2.5), wood, house)
    o["door"].location = (-0.8, -0.02, 0)
    o["door_light"] = light("AREA", (0, -0.3, 1.6), 260, (1, 0.6, 0.28), house, size=1.6)
    o["door_light"].rotation_euler = (math.radians(-65), 0, 0)

    # Prayers: small lights that rise ahead of him
    o["prayers"] = []
    for i in range(12):
        m = material(f"prayer{i}", (1.0, 0.72, 0.36))
        y = 21 + rng.uniform(0, 7)
        ob = primitive("primitive_uv_sphere_add", m, segments=16, ring_count=10, radius=rng.uniform(0.09, 0.16))
        o["prayers"].append((ob, m, path_x(y) + (-1) ** i * rng.uniform(0.5, 3.0), y, PRAYERS + 0.25 * i,
                             rng.uniform(1.6, 3.9), PRAYERS_FAIL + 0.13 * rng.randrange(12)))

    # Him and her
    o["people"] = []
    skin = material("skin", (0.30, 0.17, 0.11))
    for s, when, height, colour in ((-1, HIM, 1.0, (0.20, 0.24, 0.38)), (1, HER, 0.93, (0.42, 0.17, 0.16))):
        x = path_x(FIG_Y) + s * 1.45
        body = person(colour, skin, height, (x, FIG_Y, ground_z(x, FIG_Y)), her=when == HER)
        body.rotation_euler = (0, 0, -s * 0.35)  # turned a little toward the path
        lit = light("SPOT", (x, FIG_Y - 2.2, 4.6), 0, (0.72, 0.84, 1), spot_size=0.6, spot_blend=0.8)
        lit.rotation_euler = (math.radians(32), 0, 0)
        o["people"].append((body, lit, when))

    # The burden: stones he carries. The last one is the one that is never thrown.
    o["stones"] = []
    spray = material("spray", (1, 0.86, 0.72), 0.8)
    spots = [(-1.5, 0.7), (-0.8, 1.35), (0.1, 1.75), (0.95, 1.3), (1.55, 0.65), (-1.0, 0.25), (0.75, 0.35), (-0.25, 0.75)]
    for i, (dx, dz) in enumerate(spots):
        last = i == len(spots) - 1
        ob = primitive("primitive_ico_sphere_add", rock, False, subdivisions=3, radius=0.42 if last else rng.uniform(0.24, 0.34))
        for vert in ob.data.vertices:
            p = vert.co.normalized() * 2.3
            vert.co *= 1 + 0.16 * math.sin(p.x * 2 + i) * math.sin(p.y * 2.3 + 2 * i) + 0.10 * math.sin(p.z * 3 + i)
        ring = primitive("primitive_torus_add", material(f"ring{i}", (0.9, 0.7, 0.5), 0.7), major_radius=1,
                         minor_radius=0.02, major_segments=48, minor_segments=8)
        drops = join([primitive("primitive_uv_sphere_add", spray, segments=8, ring_count=6, radius=0.05 + 0.03 * (k % 3),
                                location=(0.5 * math.cos(k * 0.9), 0.5 * math.sin(k * 0.9), 0.35 * (k % 4)))
                      for k in range(14)])
        o["stones"].append(dict(ob=ob, drops=drops, ring=ring, dx=dx, dz=dz, last=last, start=BURDEN + 0.6 * i, go=THROW + 0.16 * i,
                                to=(rng.uniform(-3.6, 3.6), rng.uniform(61, 71)), spin=rng.uniform(-1, 1)))

    # Sea, denser near the shore
    water = material("water", (0.006, 0.03, 0.05), roughness=0.12)
    ys = 50 + 170 * np.linspace(0, 1, 220) ** 2
    v, f = grid(np.linspace(-1, 1, 130), ys, lambda x, y: WATER)
    v = [(x * (14 + (y - 50) * 0.6), y, z) for x, y, z in v]
    o["sea"] = mesh("sea", v, f, water, smooth=True)
    o["sea_xy"] = np.array(v)

    sun_mat = material("sun", (1, 0.62, 0.28), 5)
    o["sun"] = primitive("primitive_uv_sphere_add", sun_mat, segments=48, ring_count=24, radius=11)
    o["sunlight"] = light("SUN", (0, 0, 20), 0.9, (1, 0.55, 0.35), angle=0.1)
    o["sunlight"].rotation_euler = (math.radians(62), 0, math.radians(-50))
    o["dawn"] = light("SUN", (0, 0, 20), 0, (1, 0.62, 0.35), angle=0.05)
    o["dawn"].rotation_euler = (math.radians(-78), 0, math.radians(12))
    o["dawn"].visible_glossy = False  # the sun itself gives the reflection
    o["fill"] = light("AREA", (0, 0, 0), 0, (0.75, 0.82, 1), size=3)

    cam = link("cam", bpy.data.cameras.new("cam"))
    cam.data.lens, cam.data.shift_y, cam.data.clip_end = 30, -0.14, 500
    scene.camera = cam


SKY = {  # horizon, low sky, high sky, strength
    "dusk": ((0.95, 0.36, 0.13), (0.33, 0.13, 0.24), (0.015, 0.03, 0.12), 0.7),
    "dark": ((0.16, 0.11, 0.22), (0.06, 0.06, 0.15), (0.010, 0.022, 0.085), 1.25),
    "dawn": ((1.0, 0.52, 0.20), (0.62, 0.30, 0.28), (0.05, 0.09, 0.24), 0.95),
}


def at(scene, t):
    """Put everything where it belongs t seconds into the clip."""
    cx, cy, cz = camera_at(t)
    cam = scene.camera
    cam.location = (cx, cy, cz)
    yaw = track(t, [(0, 14), (6.5, 22), (12, 2), (17, 4), (22, 4), (27, 0), (DURATION, 0)])
    cam.rotation_euler = (math.radians(90), 0, math.radians(yaw))

    night, dawn = ease(t, DOOR_SHUTS, 12), ease(t, SUNRISE, 47)
    for i, stop in enumerate(sorted(o["sky"], key=lambda e: e.position)):
        d, k, m = (np.array(SKY[n][i]) for n in ("dusk", "dark", "dawn"))
        stop.color = (*((d * (1 - night) + k * night) * (1 - dawn) + m * dawn), 1)
    d, k, m = (SKY[n][3] for n in ("dusk", "dark", "dawn"))
    o["sky_strength"].default_value = (d * (1 - night) + k * night) * (1 - dawn) + m * dawn
    o["sunlight"].data.energy = 0.9 - 0.35 * night
    o["dawn"].data.energy = 2.2 * dawn
    o["sun"].location = (-16, 215, -13 + 18 * ease(t, SUNRISE, 50))
    o["sun"].hide_render = t < SUNRISE

    # A soft light from beside him, so the stones have shape against the night
    o["fill"].location = (cx - 3.5, cy + 2, 4.5)
    o["fill"].rotation_euler = (math.radians(55), 0, math.radians(-35))
    o["fill"].data.energy = 260 * ease(t, 25, 28) * (1 - 0.6 * dawn)

    shut = ease(t, DOOR_SHUTS, DOOR_SHUTS + 0.9)
    o["door"].rotation_euler = (0, 0, math.radians(-105 * (1 - shut)))
    lit = 1 - ease(t, DOOR_SHUTS + 0.6, DOOR_SHUTS + 1.3)
    glow(o["home"], 2.5 * lit)
    o["door_light"].data.energy = 260 * (1 - shut)

    for ob, m, x, y, start, height, fail in o["prayers"]:
        up = ease(t, start, start + 3.5)
        ob.hide_render = t < start or t > fail + 1.6
        ob.location = (x + 0.1 * math.sin(t * 1.3 + y), y, 0.2 + height * up)
        glow(m, 5 * min(1, (t - start) * 2) * (1 - ease(t, fail, fail + 0.7)))

    for body, spot, when in o["people"]:
        body.hide_render = t > 30
        spot.data.energy = 900 * ease(t, when, when + 0.5) * (1 - ease(t, 23.4, 25))

    for s in o["stones"]:
        ob, ring = s["ob"], s["ring"]
        ring.hide_render = s["drops"].hide_render = True
        ob.hide_render = t < s["start"]
        rise = ease(t, s["start"], s["start"] + 1.4)
        loose = ease(t, LET_GO, LET_GO + 2.5)  # they drift apart when he says "let go"

        def carried(u):
            x, y, z = camera_at(u)
            spread = 1 + 0.18 * ease(u, LET_GO, LET_GO + 2.5)
            return np.array([x + s["dx"] * spread, y + 7, z + s["dz"] * spread + 0.06 * math.sin(u * 1.7 + 3 * s["dx"])])

        ob.rotation_euler = (t * 0.25 * (1 + loose), s["spin"] * t * 0.4, s["spin"])
        if s["last"]:
            hang = carried(t)
            front = np.array([0.0, camera_at(t)[1] + 8, 2.25])
            u = ease(t, OUR_TURN, OUR_TURN + 2)
            p = hang * (1 - u) + front * u
            if t > DROP:  # it falls on the shore instead
                floor = ground_z(0, p[1]) + 0.3
                p[2] = max(floor, p[2] - 4.9 * (t - DROP) ** 2)
                stop = DROP + math.sqrt((2.25 - floor) / 4.9)
                p[1] = camera_at(min(t, stop))[1] + 8
                turn = min(t, stop)
                ob.rotation_euler = (turn * 0.5, s["spin"] * turn * 0.4, s["spin"])
            ob.location = p
        elif t < s["go"]:
            p = carried(t)
            p[2] = p[2] * rise + -0.5 * (1 - rise)
            ob.location = p
        else:
            a = carried(s["go"])
            b = np.array([*s["to"], WATER])
            u = (t - s["go"]) / 1.25
            if u < 1:
                p = a + (b - a) * u
                p[2] += 4 * 2.4 * u * (1 - u)
                ob.location = p
                ob.rotation_euler = (t * 4, s["spin"] * t * 3, 0)
            else:
                ob.hide_render = True
                age = (u - 1) * 1.25
                if age < 0.9:
                    s["drops"].hide_render = False
                    s["drops"].location = (*s["to"], WATER - 0.35 + 4.6 * age - 5.1 * age * age)
                    s["drops"].scale = (0.6 + age, 0.6 + age, 1)
                if age < 2.4:
                    ring.hide_render = False
                    r = 0.25 + 1.3 * age ** 0.7
                    ring.location = (*s["to"], WATER + 0.06)
                    ring.scale = (r, r, 1.5 * max(0.05, 1 - age / 2.4))
                    glow(ring.data.materials[0], 0.9 * (1 - age / 2.4))

    sea = o["sea"]
    sea.hide_render = t < 20
    if not sea.hide_render:
        v = o["sea_xy"].copy()
        calm = 1 - 0.6 * ease(t, 47.5, 51)  # "to remember no more"
        for dx, dy, k, h, w in ((0.1, 1, 0.5, 0.07, 0.9), (0.5, 0.9, 0.9, 0.045, 1.3), (-0.6, 0.8, 1.4, 0.028, 1.7),
                                (0.9, 0.5, 2.3, 0.015, 2.3)):
            v[:, 2] += calm * h * np.sin(k * (dx * v[:, 0] + dy * v[:, 1]) + w * t)
        sea.data.vertices.foreach_set("co", v.ravel())
        sea.data.update()
