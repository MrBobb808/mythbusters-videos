"""Sample world for love and forgiveness: the father's house at dusk, door open, light on the path.

A sample to prove the pipeline, not a decision about which worlds to use.
"""
import math
import random

import bpy


def material(name, color, emission=0.0, roughness=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = roughness
    if emission:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emission
    return m


def mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def box(name, center, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    ob = bpy.context.object
    ob.name, ob.scale = name, size
    ob.data.materials.append(mat)
    return ob


def hill(x, y):
    """Ground height: level on the path and at the house, rolling to the sides."""
    side = max(0, abs(x) - 2.5)
    return 0.10 * side + 0.35 * math.sin(x * 0.5) * math.sin(y * 0.35) * min(1, side / 3)


def build(scene):
    rng = random.Random(7)

    # Dusk sky: warm at the horizon, deep blue above.
    world = bpy.data.worlds.new("Dusk")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    coord, sep, ramp = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs[0])
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.0, (0.95, 0.36, 0.13, 1)
    stops[1].position, stops[1].color = 0.55, (0.015, 0.03, 0.12, 1)
    mid = stops.new(0.16)
    mid.color = (0.33, 0.13, 0.24, 1)
    bg.inputs[1].default_value = 0.7

    grass = material("grass", (0.05, 0.11, 0.05))
    path = material("path", (0.42, 0.30, 0.19))
    wall = material("wall", (0.62, 0.47, 0.33))
    roof = material("roof", (0.16, 0.07, 0.05))
    glow = material("glow", (1.0, 0.55, 0.18), emission=2.5)
    trunk = material("trunk", (0.12, 0.07, 0.04))
    leaves = material("leaves", (0.04, 0.12, 0.06))

    n, x0, x1, y0, y1 = 70, -22, 22, -10, 40
    verts = [(x, y, hill(x, y)) for j in range(n) for i in range(n)
             for x, y in [(x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * j / (n - 1))]]
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    mesh("ground", verts, faces, grass)
    mesh("path", [(-1.5, -10, 0.02), (1.5, -10, 0.02), (0.75, 13, 0.02), (-0.75, 13, 0.02)], [(0, 1, 2, 3)], path)

    # The house: open doorway in the middle, two lit windows, pitched roof.
    fy = 13.0
    box("wall_left", (-2.45, fy + 2, 1.7), (3.3, 4, 3.4), wall)
    box("wall_right", (2.45, fy + 2, 1.7), (3.3, 4, 3.4), wall)
    box("lintel", (0, fy + 2, 2.95), (1.6, 4, 0.9), wall)
    box("room_light", (0, fy + 1.2, 1.25), (1.6, 0.1, 2.5), glow)
    for x in (-2.5, 2.5):
        box("window", (x, fy, 1.8), (0.9, 0.06, 1.0), glow)
        box("bar", (x, fy - 0.05, 1.8), (0.07, 0.06, 1.0), trunk)
        box("bar", (x, fy - 0.05, 1.8), (0.9, 0.06, 0.07), trunk)
    a, b, z, top = 4.6, fy - 0.5, 3.4, 5.6
    c = fy + 4.5
    mesh("roof", [(-a, b, z), (a, b, z), (a, c, z), (-a, c, z), (-a, (b + c) / 2, top), (a, (b + c) / 2, top)],
         [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (0, 3, 2, 1)], roof)

    def tree(x, y, s):
        g = hill(x, y)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.14 * s, depth=1.6 * s, location=(x, y, g + 0.8 * s))
        bpy.context.object.data.materials.append(trunk)
        for k in range(4):
            bpy.ops.mesh.primitive_ico_sphere_add(
                subdivisions=2, radius=s * rng.uniform(0.6, 0.95),
                location=(x + s * rng.uniform(-0.5, 0.5), y + s * rng.uniform(-0.5, 0.5), g + s * (1.8 + 0.35 * k)))
            bpy.context.object.data.materials.append(leaves)

    for x, y, s in [(-4.2, 6, 1.1), (4.6, 7.5, 1.3), (-6.8, 12, 1.7), (7.2, 14, 1.9), (-9, 19, 2.2), (9.5, 21, 2.4),
                    (-3.6, 21, 2.0), (4.2, 23, 2.2)]:
        tree(x, y, s)

    # Small lamps along the path.
    for y in (0, 3.5, 7, 10.5):
        for side in (-1, 1):
            x = side * (1.75 - 0.03 * y)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.11, location=(x, y, 0.45))
            bpy.context.object.data.materials.append(glow)
            box("post", (x, y, 0.2), (0.05, 0.05, 0.4), trunk)

    def light(kind, location, energy, color, **kw):
        d = bpy.data.lights.new(kind, kind)
        d.energy, d.color = energy, color
        for k, v in kw.items():
            setattr(d, k, v)
        ob = bpy.data.objects.new(kind, d)
        ob.location = location
        bpy.context.collection.objects.link(ob)
        return ob

    door = light("AREA", (0, fy - 0.2, 1.6), 260, (1, 0.6, 0.28), size=1.6)
    door.rotation_euler = (math.radians(-65), 0, 0)
    sun = light("SUN", (0, 0, 10), 0.9, (1, 0.55, 0.35), angle=0.1)
    sun.rotation_euler = (math.radians(62), 0, math.radians(-50))

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 30
    cam.data.shift_x = 0.13  # house to the left, leaving room for the speaker on the right
    cam.location = (0, -4.5, 1.9)
    cam.rotation_euler = (math.radians(92), 0, 0)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
