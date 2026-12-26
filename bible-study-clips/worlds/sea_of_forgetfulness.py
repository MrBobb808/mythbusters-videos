"""A calm sea at last light, for "He will cast all our sins into the depths of the sea" (Micah 7:19)."""
import math

import bpy

X, Y = (-45, 45), (-6, 120)
NX, NY = 150, 260
# Direction, waves across one metre, height, whole cycles per loop (whole numbers keep the loop seamless).
WAVES = [(0.1, 1.0, 0.5, 0.075, 2), (0.5, 0.9, 0.9, 0.045, 3), (-0.6, 0.8, 1.4, 0.028, 4),
         (0.9, 0.5, 2.3, 0.016, 5), (-0.3, 1.0, 3.4, 0.009, 7)]
water = None


def animate(scene, phase):
    """phase runs 0 to 1 over the loop."""
    for v in water.data.vertices:
        x, y, _ = v.co
        near = 1 / (1 + max(0, y) / 40)
        v.co.z = near * sum(h * math.sin(k * (dx * x + dy * y) + 2 * math.pi * n * phase) for dx, dy, k, h, n in WAVES)
    water.data.update()


def build(scene):
    global water
    world = bpy.data.worlds.new("LastLight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    coord, sep, ramp = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.0, (1.0, 0.50, 0.20, 1)
    stops[1].position, stops[1].color = 0.6, (0.01, 0.03, 0.10, 1)
    for at, color in ((0.10, (0.62, 0.24, 0.20, 1)), (0.27, (0.14, 0.11, 0.24, 1))):
        stops.new(at).color = color
    bg.inputs[1].default_value = 0.9

    m = bpy.data.materials.new("water")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.006, 0.03, 0.05, 1)
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["IOR"].default_value = 1.33
    # Rows are packed close to the camera, where the waves are seen in detail.
    ys = [Y[0] + (Y[1] - Y[0]) * (j / (NY - 1)) ** 2 for j in range(NY)]
    verts = [((X[0] + (X[1] - X[0]) * i / (NX - 1)) * (0.25 + 0.75 * (y - Y[0]) / (Y[1] - Y[0])), y, 0)
             for y in ys for i in range(NX)]
    faces = [(j * NX + i, j * NX + i + 1, (j + 1) * NX + i + 1, (j + 1) * NX + i)
             for j in range(NY - 1) for i in range(NX - 1)]
    me = bpy.data.meshes.new("sea")
    me.from_pydata(verts, [], faces)
    me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    water = bpy.data.objects.new("sea", me)
    bpy.context.collection.objects.link(water)

    # The sun, half set.
    sm = bpy.data.materials.new("sun")
    sm.use_nodes = True
    sb = sm.node_tree.nodes["Principled BSDF"]
    sb.inputs["Base Color"].default_value = (0, 0, 0, 1)
    sb.inputs["Emission Color"].default_value = (1, 0.62, 0.28, 1)
    sb.inputs["Emission Strength"].default_value = 5
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=9, location=(-24, 125, 2))
    bpy.context.object.data.materials.append(sm)

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 30
    cam.data.shift_y = -0.12  # horizon higher, so the water shows above the speaker
    cam.location = (0, -5, 1.7)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    animate(scene, 0)
