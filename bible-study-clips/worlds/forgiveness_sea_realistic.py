"""The sea of forgetfulness, realistic: a photographed sky, photoscanned stones and sand, simulated ocean.

Covers the end of the forgiveness clip. Times are seconds into the clip in plans/forgiveness.json.
First: python scripts/get_assets.py hdri:belfast_sunset_puresky:8k model:boulder_01:2k model:namaqualand_boulder_02:2k
       model:namaqualand_boulder_03:2k model:namaqualand_boulder_05:2k model:rock_07:2k texture:coast_sand_01:2k
"""
import math
import random
from pathlib import Path

import addon_utils
import bpy
import numpy as np

DURATION = 57.7
LET_GO, THROW, OUR_TURN, DROP = 34.1, 45.1, 48.8, 52.7
ASSETS = Path(__file__).resolve().parent.parent / "work" / "assets"
SUN_U = 0.6047  # where the sun is in the sky photograph, 0 to 1 across
FLIGHT = 1.35   # seconds a stone is in the air
o = {}


def ease(t, a, b):
    u = min(1, max(0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def link(name, data, location=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    ob.location = location
    bpy.context.collection.objects.link(ob)
    return ob


def shader(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def scan(name):
    """A photoscanned object, centred, one metre across."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / name / f"{name}.gltf"))
    ob = next(x for x in set(bpy.data.objects) - before if x.type == "MESH")
    me = ob.data
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    v -= (v.max(0) + v.min(0)) / 2
    v /= (v.max(0) - v.min(0)).max()
    me.vertices.foreach_set("co", v.ravel())
    me.update()
    bpy.data.objects.remove(ob)
    return me


def sand_z(x, y):
    return 0.42 - 0.052 * y + 0.05 * np.sin(x * 0.35 + 0.6) + 0.03 * np.sin(x * 0.9 + y * 0.4)


def build(scene):
    rng = random.Random(11)
    addon_utils.enable("io_scene_gltf2")

    # Sky and all the light come from one real photograph of a sunset.
    w = bpy.data.worlds.new("sky")
    scene.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links
    env, mapping, coord = (n.new(k) for k in ("ShaderNodeTexEnvironment", "ShaderNodeMapping", "ShaderNodeTexCoord"))
    env.image = bpy.data.images.load(str(ASSETS / "belfast_sunset_puresky" / "belfast_sunset_puresky.hdr"))
    l.new(coord.outputs["Generated"], mapping.inputs[0])
    l.new(mapping.outputs[0], env.inputs[0])
    l.new(env.outputs[0], n["Background"].inputs[0])
    mapping.inputs["Rotation"].default_value[2] = (0.5 - SUN_U) * 2 * math.pi - math.radians(97)  # sun ahead, a little left
    n["Background"].inputs[1].default_value = 1.0

    # Water
    m, n, l, b = shader("water")
    b.inputs["Base Color"].default_value = (0.012, 0.030, 0.036, 1)
    b.inputs["Roughness"].default_value = 0.045
    b.inputs["IOR"].default_value = 1.333
    pos, bump = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeBump")
    ripple = n.new("ShaderNodeTexNoise")
    ripple.noise_dimensions = "4D"
    ripple.inputs["Scale"].default_value = 3.2
    ripple.inputs["Detail"].default_value = 5
    l.new(pos.outputs["Position"], ripple.inputs["Vector"])
    l.new(ripple.outputs[0], bump.inputs["Height"])
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.05
    l.new(bump.outputs[0], b.inputs["Normal"])
    foam, ramp = n.new("ShaderNodeAttribute"), n.new("ShaderNodeValToRGB")
    foam.attribute_name = "foam"
    lace = n.new("ShaderNodeTexNoise")
    lace.inputs["Scale"].default_value = 7
    lace.inputs["Detail"].default_value = 8
    times, mix, white = n.new("ShaderNodeMath"), n.new("ShaderNodeMixShader"), n.new("ShaderNodeBsdfDiffuse")
    times.operation = "MULTIPLY"
    l.new(pos.outputs["Position"], lace.inputs["Vector"])
    l.new(foam.outputs["Fac"], times.inputs[0])
    l.new(lace.outputs[0], times.inputs[1])
    l.new(times.outputs[0], ramp.inputs[0])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.12, 0.5
    white.inputs[0].default_value = (0.75, 0.78, 0.8, 1)
    l.new(ramp.outputs[0], mix.inputs[0])
    l.new(b.outputs[0], mix.inputs[1])
    l.new(white.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], n["Material Output"].inputs[0])
    o["ripple"] = ripple
    me = bpy.data.meshes.new("sea")
    me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0)], [], [(0, 1, 2)])
    me.materials.append(m)
    sea = link("sea", me)
    mod = sea.modifiers.new("ocean", "OCEAN")
    mod.geometry_mode = "GENERATE"
    mod.spatial_size, mod.size = 38, 1
    mod.resolution = mod.viewport_resolution = 14
    mod.repeat_x, mod.repeat_y = 5, 6
    mod.wave_scale, mod.wave_scale_min, mod.choppiness, mod.wind_velocity = 0.6, 0.02, 1.15, 7
    mod.wave_alignment, mod.wave_direction = 0.45, math.radians(-90)
    mod.use_foam, mod.foam_coverage, mod.foam_layer_name = True, 0.12, "foam"
    mod.random_seed = 4
    o["ocean"] = mod
    ev = sea.evaluated_get(bpy.context.evaluated_depsgraph_get())
    box = np.array(ev.bound_box)
    sea.location = (-(box[:, 0].min() + box[:, 0].max()) / 2, 5 - box[:, 1].min(), 0)
    far = bpy.data.meshes.new("far")  # open water out to the horizon
    y0 = 5 + box[:, 1].max() - box[:, 1].min() - 8
    far.from_pydata([(-4000, y0, -0.12), (4000, y0, -0.12), (4000, 6000, -0.12), (-4000, 6000, -0.12)], [], [(0, 1, 2, 3)])
    far.materials.append(m)
    link("far", far)

    # Sand, dark and shining where the water has just been
    xs, ys = np.meshgrid(np.linspace(-16, 16, 240), np.linspace(-5, 20, 200))
    v = np.stack([xs, ys, sand_z(xs, ys)], -1).reshape(-1, 3)
    f = [(j * 240 + i, j * 240 + i + 1, (j + 1) * 240 + i + 1, (j + 1) * 240 + i) for j in range(199) for i in range(239)]
    m, n, l, b = shader("sand")
    pos, scale = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 3.0
    l.new(pos.outputs["Position"], scale.inputs[0])
    tex = {}
    for k in ("color", "normal", "rough"):
        tex[k] = n.new("ShaderNodeTexImage")
        tex[k].image = bpy.data.images.load(str(ASSETS / "coast_sand_01" / f"{k}.jpg"), check_existing=False)
        if k != "color":
            tex[k].image.colorspace_settings.name = "Non-Color"
        l.new(scale.outputs[0], tex[k].inputs[0])
    split, wet = n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeMapRange")
    l.new(pos.outputs["Position"], split.inputs[0])
    l.new(split.outputs["Z"], wet.inputs[0])
    for i, value in enumerate((0.10, 0.27, 1.0, 0.0), 1):
        wet.inputs[i].default_value = value
    dark = n.new("ShaderNodeMix")
    dark.data_type, dark.blend_type = "RGBA", "MULTIPLY"
    l.new(wet.outputs[0], dark.inputs["Factor"])
    l.new(tex["color"].outputs[0], dark.inputs[6])
    dark.inputs[7].default_value = (0.36, 0.33, 0.31, 1)
    l.new(dark.outputs[2], b.inputs["Base Color"])
    shine = n.new("ShaderNodeMix")
    l.new(wet.outputs[0], shine.inputs[0])
    l.new(tex["rough"].outputs[0], shine.inputs[2])
    shine.inputs[3].default_value = 0.10
    l.new(shine.outputs[0], b.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap")
    l.new(tex["normal"].outputs[0], nm.inputs["Color"])
    fade = n.new("ShaderNodeMapRange")  # wet sand is smoother
    l.new(wet.outputs[0], fade.inputs[0])
    fade.inputs[3].default_value, fade.inputs[4].default_value = 1.0, 0.25
    l.new(fade.outputs[0], nm.inputs["Strength"])
    l.new(nm.outputs[0], b.inputs["Normal"])
    me = bpy.data.meshes.new("sand")
    me.from_pydata(v.tolist(), [], f)
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    me.uv_layers.new()
    me.materials.append(m)
    link("sand", me)

    scans = [scan(k) for k in ("boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_03", "namaqualand_boulder_05",
                               "rock_07")]
    # Rocks standing along the shore
    for i, x, y, size in ((1, -4.9, 14.5, 3.4), (2, -7.2, 21, 5.0), (0, -3.3, 11.5, 1.2), (0, 5.2, 15.5, 3.2), (2, 8.0, 23, 5.2),
                          (4, 3.3, 11.2, 0.8), (4, -2.4, 10.4, 0.5), (0, 3.9, 12.8, 1.4)):
        r = link("shore", scans[i], (x, y, float(sand_z(np.float64(x), np.float64(y))) + 0.10 * size))
        r.scale, r.rotation_euler = (size,) * 3, (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), rng.uniform(0, 6))

    # The stones he carries; the last is the one never thrown.
    sm, n, l, b = shader("spray")
    b.inputs["Base Color"].default_value = (0.86, 0.90, 0.92, 1)
    b.inputs["Roughness"].default_value = 0.15
    b.inputs["Emission Color"].default_value = (1, 0.90, 0.84, 1)  # stands in for light scattering through the drops
    b.inputs["Emission Strength"].default_value = 2.6
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
    drop = bpy.context.object
    dv = np.array([p.co[:] for p in drop.data.vertices])
    df = np.array([p.vertices[:] for p in drop.data.polygons])
    bpy.data.objects.remove(drop)
    o["stones"], o["blur"] = [], []
    spots = [(-1.5, 0.75), (-0.85, 1.5), (0.1, 1.95), (0.98, 1.45), (1.55, 0.7), (-1.0, 0.2), (0.85, 0.3), (-0.2, 0.85)]
    for i, (dx, dz) in enumerate(spots):
        last = i == len(spots) - 1
        ob = link("stone", scans[(0, 3, 2, 1, 0, 2, 3, 0)[i]])
        ob.scale = (0.95 if last else rng.uniform(0.52, 0.72),) * 3
        g = np.random.default_rng(i)
        k = 3200
        speed, spread, turn = 1.0 + 6.2 * g.random(k) ** 1.6, g.uniform(0.05, 0.42, k), g.uniform(0, 2 * math.pi, k)
        vel = np.stack([speed * spread * np.cos(turn), speed * spread * np.sin(turn), speed], 1)
        size = 0.006 + 0.026 * g.random(k) ** 4
        me = bpy.data.meshes.new("spray")
        me.from_pydata(np.zeros((k * len(dv), 3)).tolist(), [],
                       (df[None] + len(dv) * np.arange(k)[:, None, None]).reshape(-1, 3).tolist())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(sm)
        o["stones"].append(dict(ob=ob, spray=link("spray", me), vel=vel, size=size, born=g.uniform(0, 0.25, k), shape=dv,
                                dx=dx, dz=dz, last=last, turn=[rng.uniform(0, 6) for _ in range(3)],
                                spin=rng.uniform(-1, 1), go=THROW + 0.17 * i,
                                to=np.array([rng.uniform(-3.2, 3.6), rng.uniform(17, 25), 0.0])))
        o["blur"].append(ob)

    # A large soft light behind the camera, like a film crew's reflector, so the stones are not black
    d = bpy.data.lights.new("bounce", "AREA")
    d.energy, d.size, d.color = 900, 6, (1, 0.86, 0.76)
    bounce = link("bounce", d, (-4, -6, 6))
    bounce.rotation_euler = (math.radians(62), 0, math.radians(-15))
    bounce.visible_glossy = False

    cam = link("cam", bpy.data.cameras.new("cam"))
    cam.data.lens, cam.data.shift_y, cam.data.clip_end = 30, -0.14, 9000
    scene.camera = cam
    o["blur"].append(cam)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -1.55


def camera_at(t):
    y = -4.5 + 4.5 * ease(t, 34, 45.5) + 0.8 * ease(t, 48, DURATION)
    # The slight sway of someone standing there, so it never looks like a computer's camera
    return np.array([0.05 * math.sin(t * 0.9) + 0.03 * math.sin(t * 1.7 + 1), y, 1.95 + 0.02 * math.sin(t * 1.3)])


def at(scene, t):
    scene.camera.location = camera_at(t)
    scene.camera.rotation_euler = (math.radians(90 + 0.15 * math.sin(t * 0.8)), 0, math.radians(0.3 * math.sin(t * 0.55)))
    o["ocean"].time = 20 + t * 0.9
    o["ripple"].inputs["W"].default_value = t * 0.35

    for s in o["stones"]:
        ob, spray = s["ob"], s["spray"]
        spray.hide_render = True
        ob.hide_render = False

        def carried(u):
            spread = 1 + 0.15 * ease(u, LET_GO, LET_GO + 2.5)
            return camera_at(u) + np.array([s["dx"] * spread, 7, s["dz"] * spread - 0.1 + 0.05 * math.sin(u * 1.5 + 3 * s["dx"])])

        ax, ay, az = s["turn"]
        ob.rotation_euler = (ax + 0.18 * t, ay + 0.12 * s["spin"] * t, az)
        if s["last"]:
            u = ease(t, OUR_TURN, OUR_TURN + 2)
            hold = camera_at(min(t, DROP)) + np.array([0.5, 7.4, 0.35])
            p = carried(min(t, DROP)) * (1 - u) + hold * u
            if t > DROP:
                floor = float(sand_z(np.float64(p[0]), np.float64(p[1]))) + 0.27
                fall = min(t - DROP, math.sqrt(max(0, p[2] - floor) / 4.9))
                p[2] -= 4.9 * fall ** 2
                stop = DROP + fall
                ob.rotation_euler = (ax + 0.18 * stop, ay + 0.12 * s["spin"] * stop, az)
            ob.location = p
        elif t < s["go"]:
            ob.location = carried(t)
        else:
            a, u = carried(s["go"]), (t - s["go"]) / FLIGHT
            if u < 1.15:  # carries on under the water for a moment
                p = a + (s["to"] - a) * u
                p[2] += 4 * 2.2 * u * (1 - u)
                ob.location = p
                ob.rotation_euler = (ax + 0.18 * s["go"] + 5 * (t - s["go"]), ay + 3 * s["spin"] * (t - s["go"]), az)
            else:
                ob.hide_render = True
            age = t - s["go"] - FLIGHT
            if 0 < age < 1.6:
                spray.hide_render = False
                a = np.maximum(0, age - s["born"])[:, None]
                p = s["to"] + s["vel"] * a + np.array([0, 0, -4.9]) * a ** 2
                size = np.where(p[:, 2] < -0.1, 0, s["size"])[:, None, None]
                v = s["vel"] + np.array([0, 0, -9.8]) * a
                pull = v / 60  # each drop streaks along its path, as in a half-frame exposure
                along = (s["shape"] @ np.array([0, 0, 1.0]))[None, :, None] * pull[:, None] / 2
                along = np.where(size > 0, along, 0)
                spray.data.vertices.foreach_set("co", (p[:, None] + s["shape"] * size + along).ravel())
                spray.data.update()
