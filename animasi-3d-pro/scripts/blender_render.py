#!/usr/bin/env python3
"""Stylized 3D HD renderer for Animasi 3D Pro.

Run with Blender's bundled Python, not system Python:
  blender -b --python scripts/blender_render.py -- timeline.json /tmp/frames
  blender -b --python scripts/blender_render.py -- --doctor

The script writes a JPEG sequence; make.py muxes it with narration, score,
SFX, and subtitles using FFmpeg, then removes the temporary frames.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from pathlib import Path

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

ENV = {
    "day": {"sky": "#92c8ff", "ground": "#70bd55", "ground2": "#a4d878", "sun": "#fff0d2", "sun_strength": 2.4},
    "sunset": {"sky": "#f4a481", "ground": "#82aa55", "ground2": "#d4b36d", "sun": "#ffd0a0", "sun_strength": 2.0},
    "night": {"sky": "#172247", "ground": "#315a60", "ground2": "#527c7b", "sun": "#adc5ff", "sun_strength": 1.0},
    "candy": {"sky": "#ffb8df", "ground": "#91dfbc", "ground2": "#c6efb5", "sun": "#fff0f4", "sun_strength": 2.2},
    "snow": {"sky": "#9bc4ee", "ground": "#e6f1ff", "ground2": "#ffffff", "sun": "#fff8eb", "sun_strength": 2.1},
    "gorebox": {"sky": "#b6c3d1", "ground": "#a9acae", "ground2": "#8f9396", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_void": {"sky": "#c4d0dc", "ground": "#9a9ea2", "ground2": "#8a8e92", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_plains": {"sky": "#8cc4f4", "ground": "#6fbf4a", "ground2": "#5fae3f", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_desert": {"sky": "#9ccbf2", "ground": "#e0c07a", "ground2": "#d3b268", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_snow": {"sky": "#b9d2ec", "ground": "#f1f5fa", "ground2": "#dfe8f2", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_dock": {"sky": "#a8c8e4", "ground": "#3f7fa6", "ground2": "#37739a", "sun": "#f4f6f8", "sun_strength": 2.2},
    "gorebox_pillars": {"sky": "#a89cb4", "ground": "#8b8590", "ground2": "#7a747f", "sun": "#f4f6f8", "sun_strength": 2.2},
}


def srgb_channel(value: int) -> float:
    component = value / 255.0
    return component / 12.92 if component <= 0.04045 else ((component + 0.055) / 1.055) ** 2.4


def hex_color(value: str | None, fallback: str = "#ff7a59") -> tuple[float, float, float, float]:
    value = value if isinstance(value, str) and len(value) == 7 and value.startswith("#") else fallback
    try:
        return (srgb_channel(int(value[1:3], 16)), srgb_channel(int(value[3:5], 16)), srgb_channel(int(value[5:7], 16)), 1.0)
    except ValueError:
        return hex_color(fallback, "#ff7a59")


def material(name: str, color: str, roughness: float = 0.48, metallic: float = 0.0, emission: float = 0.0):
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = hex_color(color)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = hex_color(color)
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metallic
        for socket_name in ("Emission Color", "Emission"):
            socket = shader.inputs.get(socket_name)
            if socket and emission > 0:
                socket.default_value = hex_color(color)
                break
        strength = shader.inputs.get("Emission Strength")
        if strength:
            strength.default_value = emission
    return mat


def add_primitive(kind: str, name: str, location=(0, 0, 0), scale=(1, 1, 1), mat=None, parent=None, rotation=(0, 0, 0)):
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, radius=1, location=(0, 0, 0))
    elif kind == "ico":
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(0, 0, 0))
    elif kind == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1, depth=2, location=(0, 0, 0))
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=1, radius2=0, depth=2, location=(0, 0, 0))
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=32, minor_segments=10, major_radius=0.3, minor_radius=0.06, location=(0, 0, 0))
    else:
        raise ValueError(f"Jenis mesh tidak didukung: {kind}")
    obj = bpy.context.object
    obj.name = name
    if parent:
        obj.parent = parent
        obj.location = location
    else:
        obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    if mat:
        obj.data.materials.append(mat)
    if kind in {"sphere", "cylinder", "torus"}:
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    elif kind == "cube":
        bevel = obj.modifiers.new("Soft toy edges", "BEVEL")
        bevel.width = 0.055
        bevel.segments = 3
        bevel.limit_method = "ANGLE"
        normals = obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True
    return obj


def add_empty(name: str, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_type = "PLAIN_AXES"
    obj.location = location
    if parent:
        obj.parent = parent
        obj.location = location
    return obj


def descendants(root):
    result = []
    for child in root.children:
        result.append(child)
        result.extend(descendants(child))
    return result


def available_render_engines():
    property_info = bpy.types.RenderSettings.bl_rna.properties.get("engine")
    if not property_info:
        return set()
    return {item.identifier for item in property_info.enum_items}


def _char_location(at):
    values = at or [0, 0]
    return (float(values[0]), -float(values[1]), 0.0)


def _prop_location(at):
    values = at or [0, 0]
    if len(values) == 2:
        return (float(values[0]), -float(values[1]), 0.0)
    return (float(values[0]), -float(values[2]), float(values[1]))


def _attach_materials(obj, mat):
    if mat:
        obj.data.materials.append(mat)
    return obj


def create_hat(parent, hat, color):
    hat_mat = material(f"hat-{color}", color, 0.4)
    dark_mat = material("hat-trim", "#653c2c", 0.6)
    if hat == "cap":
        add_primitive("sphere", "Cap crown", (0, 0.01, 1.79), (0.46, 0.40, 0.20), hat_mat, parent)
        add_primitive("sphere", "Cap brim", (0, -0.34, 1.70), (0.48, 0.27, 0.055), hat_mat, parent)
    elif hat == "crown":
        add_primitive("cylinder", "Crown band", (0, 0, 1.78), (0.32, 0.28, 0.11), hat_mat, parent)
        for x in (-0.20, 0, 0.20):
            add_primitive("cone", "Crown point", (x, 0, 1.96), (0.11, 0.11, 0.18), hat_mat, parent)
        add_primitive("torus", "Crown jewel setting", (0, -0.27, 1.78), (0.12, 0.06, 0.12), dark_mat, parent, (math.pi / 2, 0, 0))
    elif hat == "tuft":
        for index, x in enumerate((-0.14, 0, 0.14)):
            add_primitive("sphere", "Hair tuft", (x, 0.01, 1.78 + (index == 1) * 0.08), (0.11, 0.12, 0.22), hat_mat, parent, (0, 0, (index - 1) * 0.18))
    elif hat == "antenna":
        add_primitive("cylinder", "Antenna stem", (0, 0, 1.91), (0.035, 0.035, 0.18), dark_mat, parent)
        add_primitive("sphere", "Antenna orb", (0, 0, 2.14), (0.12, 0.12, 0.12), material("antenna-glow", "#ffe36e", 0.3, emission=0.25), parent)
    elif hat == "bow":
        add_primitive("sphere", "Bow left", (-0.34, -0.33, 1.61), (0.18, 0.08, 0.13), hat_mat, parent, (0, 0, -0.4))
        add_primitive("sphere", "Bow right", (-0.12, -0.33, 1.61), (0.18, 0.08, 0.13), hat_mat, parent, (0, 0, 0.4))
        add_primitive("sphere", "Bow knot", (-0.23, -0.405, 1.61), (0.07, 0.045, 0.08), dark_mat, parent)
    elif hat == "party":
        add_primitive("cone", "Party hat", (0, 0, 1.94), (0.27, 0.27, 0.42), hat_mat, parent)
        add_primitive("sphere", "Party pom", (0, 0, 2.20), (0.09, 0.09, 0.09), material("party-pom", "#fff1b8"), parent)
    elif hat == "cat":
        for x in (-0.25, 0.25):
            add_primitive("cone", "Cat ear", (x, 0, 1.79), (0.20, 0.17, 0.33), hat_mat, parent, (0, 0, -x * 0.8))
    elif hat == "bunny":
        for x in (-0.16, 0.16):
            add_primitive("sphere", "Bunny ear", (x, 0, 1.95), (0.12, 0.11, 0.36), hat_mat, parent, (0, 0, -x * 1.8))


def create_hair(parent, style, color):
    """Layered rounded cubes give the mascot a distinct voxel-inspired haircut."""
    if style not in {"swoop", "spiky", "side", "crop"}:
        return
    hair_mat = material(f"hair-{color}", color, 0.34)
    add_primitive("cube", "Hair crown", (0, 0.005, 1.77), (0.48, 0.39, 0.16), hair_mat, parent)
    if style == "swoop":
        add_primitive("cube", "Hair fringe", (-0.08, -0.30, 1.65), (0.35, 0.14, 0.20), hair_mat, parent, (0, 0, -0.16))
        add_primitive("cube", "Hair side lock", (0.36, -0.12, 1.57), (0.13, 0.28, 0.24), hair_mat, parent, (0, 0, -0.12))
    elif style == "spiky":
        for index, x in enumerate((-0.27, 0, 0.27)):
            add_primitive("cube", "Hair spike", (x, 0, 1.94), (0.16, 0.18, 0.25), hair_mat, parent, (0, 0, (index - 1) * 0.28))
    elif style == "side":
        add_primitive("cube", "Side fringe", (0.20, -0.30, 1.65), (0.40, 0.13, 0.18), hair_mat, parent, (0, 0, 0.22))
        add_primitive("cube", "Side lock", (-0.38, -0.08, 1.55), (0.12, 0.25, 0.27), hair_mat, parent)
    elif style == "crop":
        for x in (-0.32, -0.12, 0.08, 0.28):
            add_primitive("cube", "Crop hair tile", (x, -0.19, 1.82), (0.12, 0.22, 0.18), hair_mat, parent)


def create_character(name, config):
    root = add_empty(f"Character {name}", _char_location(config.get("at", [0, 0])))
    root_scale = float(config.get("s", 1))
    root.scale = (root_scale, root_scale, root_scale)
    body_mat = material(f"character-{name}", config.get("c", "#ff7a59"), 0.42)
    belly_mat = material(f"belly-{name}", "#ffe4c5", 0.56)
    white = material("eye-white", "#fffdf7", 0.22)
    ink = material("face-ink", "#281c29", 0.34)
    pupil_mat = material("eye-pupil", "#211b2e", 0.2)
    blush_mat = material("blush", "#ff9bab", 0.7)
    nose_mat = material("nose-coral", "#e78378", 0.38)

    # Compact chibi proportions: separate torso and oversized head give the
    # character a readable silhouette instead of a single floating bean.
    body = add_primitive("cube", f"{name} voxel jacket torso", (0, 0, 0.68), (0.43, 0.36, 0.53), body_mat, root)
    add_primitive("cube", f"{name} jacket panel", (0, -0.365, 0.68), (0.25, 0.045, 0.35), belly_mat, root)
    add_primitive("cube", f"{name} voxel head", (0, -0.015, 1.32), (0.49, 0.43, 0.49), body_mat, root)
    eyes, pupils = [], []
    for side in (-1, 1):
        eye = add_primitive("cube", f"{name} eye white", (side * 0.17, -0.458, 1.405), (0.125, 0.045, 0.145), white, root)
        pupil = add_primitive("sphere", f"{name} pupil", (side * 0.17, -0.512, 1.40), (0.060, 0.035, 0.083), pupil_mat, root)
        add_primitive("sphere", f"{name} eye glint", (side * 0.17 - 0.020, -0.545, 1.435), (0.022, 0.014, 0.026), white, root)
        add_primitive("cube", f"{name} cheek patch", (side * 0.31, -0.441, 1.17), (0.075, 0.025, 0.04), blush_mat, root)
        add_primitive("cube", f"{name} angled brow", (side * 0.17, -0.457, 1.61), (0.14, 0.025, 0.025), ink, root, (0, 0, -side * 0.16))
        eyes.append(eye)
        pupils.append((pupil, side))
    add_primitive("cube", f"{name} nose", (0, -0.475, 1.205), (0.055, 0.035, 0.045), nose_mat, root)
    mouth = add_primitive("cube", f"{name} smile", (0, -0.455, 1.045), (0.13, 0.025, 0.045), ink, root)
    arm_pivots = []
    for side in (-1, 1):
        pivot = add_empty(f"{name} arm pivot", (side * 0.39, 0, 0.91), root)
        add_primitive("cube", f"{name} jacket sleeve", (0, 0, -0.19), (0.14, 0.15, 0.24), body_mat, pivot)
        add_primitive("cube", f"{name} glove hand", (0, -0.015, -0.39), (0.14, 0.13, 0.13), belly_mat, pivot)
        arm_pivots.append(pivot)
    legs = []
    shoe_mat = material("shoe-dark", "#513c4d", 0.5)
    for side in (-1, 1):
        leg = add_primitive("cube", f"{name} block trousers", (side * 0.17, 0, 0.25), (0.14, 0.16, 0.24), body_mat, root)
        add_primitive("cube", f"{name} chunky shoe", (side * 0.18, -0.08, 0.08), (0.18, 0.24, 0.10), shoe_mat, root)
        legs.append(leg)
    create_hair(root, config.get("hair", "none"), config.get("hair_c", "#38231c"))
    create_hat(root, config.get("hat", "none"), config.get("hc", "#ffd54a"))
    return {
        "root": root, "body": body, "mouth": mouth, "eyes": eyes, "pupils": pupils,
        "arms": arm_pivots, "legs": legs, "parts": descendants(root), "config": config,
        "initial": list(_char_location(config.get("at", [0, 0]))),
        "base_root_scale": root_scale,
        "base_body_scale": tuple(body.scale),
    }


def make_star_mesh(name, color, parent=None, location=(0, 0, 0), scale=(1, 1, 1)):
    points = []
    for index in range(10):
        angle = math.pi / 2 + index * math.pi / 5
        radius = 0.5 if index % 2 == 0 else 0.23
        points.append((math.cos(angle) * radius, 0, math.sin(angle) * radius))
    mesh = bpy.data.meshes.new(f"{name} mesh")
    mesh.from_pydata(points, [], [tuple(range(10))])
    mesh.materials.append(color)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = location
    obj.scale = scale
    return obj


def make_house_gable(name, root, wall_mat):
    vertices = [
        (-0.93, -0.82, 1.76), (0.93, -0.82, 1.76), (0, -0.82, 2.44),
        (-0.93, 0.82, 1.76), (0, 0.82, 2.44), (0.93, 0.82, 1.76),
    ]
    mesh = bpy.data.meshes.new(f"{name} gable mesh")
    mesh.from_pydata(vertices, [], [(0, 1, 2), (3, 4, 5)])
    mesh.materials.append(wall_mat)
    mesh.update()
    obj = bpy.data.objects.new(f"{name} gable ends", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = root
    obj.location = (0, 0, 0)
    return obj


def create_prop(name, config):
    at = config.get("at", [0, 0])
    root = add_empty(f"Prop {name}", _prop_location(at))
    kind = config.get("k", "ball")
    color = config.get("c", "#ffd23f")
    prop_mat = material(f"prop-{name}", color, 0.43)
    wood = material("warm-wood", "#a66a39", 0.6)
    white = material("cream", "#fff4db", 0.55)
    green = material("leaf-green", "#4eae58", 0.65)
    red = material("candle-red", "#ed5c61", 0.38)

    if kind == "ball":
        add_primitive("sphere", f"{name} ball", (0, 0, 0.46), (0.45, 0.45, 0.45), prop_mat, root)
        make_star_mesh(f"{name} ball badge", material("ball-badge", "#fff0bd", 0.42), root, (0, -0.47, 0.46), (0.18, 0.018, 0.18))
        for x, z in ((-0.22, 0.60), (0.22, 0.32)):
            add_primitive("sphere", f"{name} ball panel", (x, -0.34, z), (0.055, 0.028, 0.055), material("ball-panel", "#fff0bd", 0.45), root)
    elif kind == "crate":
        add_primitive("cube", f"{name} crate", (0, 0, 0.4), (0.8, 0.8, 0.8), wood, root)
        for x in (-0.29, 0.29):
            add_primitive("cube", f"{name} crate slat", (x, -0.405, 0.4), (0.08, 0.035, 0.78), material("crate-highlight", "#d59b5e"), root)
    elif kind == "tree":
        leaves = prop_mat if config.get("c") else green
        bright_leaves = material("tree-highlight", "#6cc969", 0.72)
        add_primitive("cylinder", f"{name} sturdy trunk", (0, 0, 0.66), (0.17, 0.17, 0.68), wood, root)
        add_primitive("cylinder", f"{name} left branch", (-0.22, 0, 1.18), (0.08, 0.08, 0.42), wood, root, (0, -0.55, 0))
        add_primitive("cylinder", f"{name} right branch", (0.22, 0, 1.18), (0.08, 0.08, 0.42), wood, root, (0, 0.55, 0))
        add_primitive("sphere", f"{name} canopy center", (0, 0, 1.58), (0.63, 0.61, 0.67), leaves, root)
        add_primitive("sphere", f"{name} canopy left", (-0.40, 0.02, 1.60), (0.45, 0.45, 0.48), bright_leaves, root)
        add_primitive("sphere", f"{name} canopy right", (0.40, 0.04, 1.60), (0.45, 0.45, 0.48), leaves, root)
        add_primitive("sphere", f"{name} canopy crown", (0, 0.02, 1.97), (0.43, 0.42, 0.46), bright_leaves, root)
    elif kind == "rock":
        rock_mat = prop_mat if config.get("c") else material(f"rock-{name}", "#8e9ba3", 0.9)
        add_primitive("ico", f"{name} faceted stone", (0, 0, 0.30), (0.58, 0.46, 0.37), rock_mat, root, (0.12, 0.08, 0.25))
        add_primitive("ico", f"{name} stone facet", (-0.23, -0.25, 0.37), (0.23, 0.18, 0.16), material("stone-highlight", "#b0bbc0", 0.85), root, (0.1, 0.2, 0.35))
    elif kind == "house":
        wall_mat = material(f"house-walls-{name}", config.get("c", "#f4d29c"), 0.72)
        roof_mat = material(f"house-roof-{name}", "#d75d55", 0.52)
        glass = material("window-blue", "#a5dfff", 0.2, 0.08)
        add_primitive("cube", f"{name} rounded walls", (0, 0, 0.88), (1.85, 1.62, 1.76), wall_mat, root)
        make_house_gable(name, root, wall_mat)
        add_primitive("sphere", f"{name} attic window frame", (0, -0.86, 2.13), (0.13, 0.05, 0.13), material("window-frame", "#fff0cd", 0.6), root)
        add_primitive("sphere", f"{name} attic window glass", (0, -0.91, 2.13), (0.085, 0.03, 0.085), glass, root)
        roof_angle = math.atan2(0.68, 1.10)
        add_primitive("cube", f"{name} left roof plane", (-0.55, 0, 2.10), (0.75, 1.02, 0.075), roof_mat, root, (0, -roof_angle, 0))
        add_primitive("cube", f"{name} right roof plane", (0.55, 0, 2.10), (0.75, 1.02, 0.075), roof_mat, root, (0, roof_angle, 0))
        add_primitive("cube", f"{name} roof ridge trim", (0, 0, 2.43), (0.06, 1.04, 0.07), material("roof-ridge", "#a94242"), root)
        add_primitive("cube", f"{name} front door", (0, -0.83, 0.46), (0.43, 0.08, 0.90), wood, root)
        add_primitive("sphere", f"{name} brass door knob", (0.25, -0.91, 0.48), (0.045, 0.035, 0.045), material("door-brass", "#f6c65b", 0.25, 0.5), root)
        for x in (-0.62, 0.62):
            add_primitive("cube", f"{name} window frame", (x, -0.84, 1.18), (0.32, 0.075, 0.34), material("window-frame", "#fff0cd", 0.6), root)
            add_primitive("cube", f"{name} blue window", (x, -0.90, 1.18), (0.24, 0.035, 0.25), glass, root)
            add_primitive("cube", f"{name} window crossbar", (x, -0.925, 1.18), (0.025, 0.02, 0.25), wood, root)
            add_primitive("cube", f"{name} window sill", (x, -0.91, 0.98), (0.39, 0.12, 0.06), wood, root)
        add_primitive("cube", f"{name} chimney", (0.55, 0.18, 2.28), (0.16, 0.16, 0.40), material("chimney-brick", "#bc6b58", 0.8), root)
        add_primitive("cube", f"{name} chimney cap", (0.55, 0.18, 2.50), (0.22, 0.20, 0.06), material("chimney-cap", "#a94f45", 0.8), root)
    elif kind == "cake":
        cake_mat = material(f"cake-base-{name}", config.get("c", "#e8a064"), 0.48)
        frosting = material("strawberry-frosting", "#ff91b8", 0.35)
        sprinkles = [material(f"sprinkle-{index}", shade, 0.32, emission=0.04) for index, shade in enumerate(("#ffe16a", "#64b8de", "#82cf85", "#fff6df"))]
        berry = material("cake-berry", "#e85a52", 0.34)
        leaf = material("cake-leaf", "#69b765", 0.45)
        add_primitive("cylinder", f"{name} sponge base", (0, 0, 0.27), (0.66, 0.66, 0.27), cake_mat, root)
        add_primitive("cylinder", f"{name} cream layer", (0, 0, 0.53), (0.65, 0.65, 0.075), white, root)
        add_primitive("cylinder", f"{name} pink icing top", (0, 0, 0.63), (0.62, 0.62, 0.08), frosting, root)
        for index in range(8):
            angle = index * math.tau / 8
            add_primitive("sphere", f"{name} icing drip", (math.cos(angle) * 0.56, math.sin(angle) * 0.56, 0.52), (0.07, 0.07, 0.12), frosting, root)
        for index in range(8):
            angle = index * math.tau / 8 + 0.2
            sprinkle = sprinkles[index % len(sprinkles)]
            add_primitive("sphere", f"{name} sprinkle", (math.cos(angle) * 0.34, math.sin(angle) * 0.34, 0.715), (0.045, 0.025, 0.015), sprinkle, root, (0, 0, angle))
        for index, x in enumerate((-0.22, 0.22)):
            add_primitive("sphere", f"{name} berry", (x, 0.12, 0.78), (0.075, 0.075, 0.10), berry, root)
            add_primitive("sphere", f"{name} berry leaf", (x, 0.12, 0.86), (0.06, 0.045, 0.025), leaf, root)
        add_primitive("cylinder", f"{name} candle", (0, 0, 0.88), (0.035, 0.035, 0.18), red, root)
        add_primitive("sphere", f"{name} flame", (0, 0, 1.10), (0.07, 0.07, 0.11), material("flame", "#ffca59", 0.3, emission=0.3), root)
    elif kind == "balloon":
        add_primitive("sphere", f"{name} balloon", (0, 0, 1.32), (0.43, 0.39, 0.53), prop_mat, root)
        add_primitive("sphere", f"{name} balloon highlight", (-0.12, -0.35, 1.48), (0.07, 0.035, 0.13), white, root)
        add_primitive("cone", f"{name} balloon knot", (0, 0, 0.78), (0.09, 0.09, 0.11), prop_mat, root, (math.pi, 0, 0))
        add_primitive("cylinder", f"{name} balloon string", (0, 0, 0.39), (0.012, 0.012, 0.36), white, root)
    elif kind == "star":
        make_star_mesh(f"{name} five-point star", prop_mat, root, (0, 0, 0.72), (0.75, 0.06, 0.75))
    elif kind == "coin":
        gold = material("gold", "#ffc83a", 0.24, 0.55)
        coin_face = material("coin-emboss", "#ffe896", 0.32, 0.25)
        add_primitive("cylinder", f"{name} coin", (0, 0, 0.58), (0.34, 0.07, 0.34), gold, root, (math.pi / 2, 0, 0))
        make_star_mesh(f"{name} coin emblem", coin_face, root, (0, -0.075, 0.58), (0.15, 0.018, 0.15))
    elif kind == "flower":
        add_primitive("cylinder", f"{name} stem", (0, 0, 0.42), (0.035, 0.035, 0.42), green, root)
        add_primitive("sphere", f"{name} left leaf", (-0.13, -0.01, 0.48), (0.16, 0.07, 0.08), material("flower-leaf", "#5eae58"), root, (0, 0.3, -0.45))
        add_primitive("sphere", f"{name} right leaf", (0.13, 0.02, 0.59), (0.15, 0.07, 0.08), green, root, (0, -0.25, 0.45))
        add_primitive("sphere", f"{name} flower center", (0, -0.08, 0.92), (0.14, 0.09, 0.14), material("flower-center", "#ffd23f"), root)
        petal_mat = prop_mat
        for index in range(6):
            angle = index * math.tau / 6
            add_primitive("sphere", f"{name} petal", (math.cos(angle) * 0.20, -0.07, 0.92 + math.sin(angle) * 0.20), (0.14, 0.075, 0.13), petal_mat, root)
    elif kind == "mushroom":
        add_primitive("cylinder", f"{name} mushroom stem", (0, 0, 0.30), (0.17, 0.17, 0.30), white, root)
        add_primitive("sphere", f"{name} mushroom cap", (0, 0, 0.67), (0.48, 0.44, 0.27), prop_mat, root)
        for x, y, z in ((-0.20, -0.39, 0.72), (0.18, -0.40, 0.72), (0, -0.44, 0.70), (0.28, -0.38, 0.64)):
            add_primitive("sphere", f"{name} cap spot", (x, y, z), (0.075, 0.035, 0.045), white, root)
    elif kind == "gift":
        ribbon = material("gift-ribbon", "#ffe16a", 0.38)
        bow = material("gift-bow", "#ff668c", 0.36)
        add_primitive("cube", f"{name} wrapped box", (0, 0, 0.38), (0.76, 0.70, 0.76), prop_mat, root)
        add_primitive("cube", f"{name} front ribbon", (0, -0.36, 0.38), (0.12, 0.035, 0.77), ribbon, root)
        add_primitive("cube", f"{name} side ribbon", (0, 0, 0.38), (0.12, 0.71, 0.035), ribbon, root)
        add_primitive("cube", f"{name} lid", (0, 0, 0.80), (0.84, 0.76, 0.12), ribbon, root)
        add_primitive("sphere", f"{name} bow left loop", (-0.13, -0.06, 0.97), (0.17, 0.10, 0.09), bow, root, (0, 0, -0.35))
        add_primitive("sphere", f"{name} bow right loop", (0.13, -0.06, 0.97), (0.17, 0.10, 0.09), bow, root, (0, 0, 0.35))
        add_primitive("sphere", f"{name} bow knot", (0, -0.11, 0.97), (0.07, 0.05, 0.07), ribbon, root)
    elif kind == "heart":
        heart_mat = material(f"heart-{name}", color if config.get("c") else "#ed4968", 0.32)
        add_primitive("sphere", f"{name} heart lobe", (-0.18, 0, 0.83), (0.26, 0.20, 0.26), heart_mat, root)
        add_primitive("sphere", f"{name} heart lobe", (0.18, 0, 0.83), (0.26, 0.20, 0.26), heart_mat, root)
        add_primitive("cone", f"{name} heart point", (0, 0, 0.57), (0.34, 0.22, 0.35), heart_mat, root, (math.pi, 0, 0))
    elif kind == "sign":
        add_primitive("cylinder", f"{name} sign post", (0, 0, 0.72), (0.06, 0.06, 0.72), wood, root)
        add_primitive("cube", f"{name} sign board", (0, -0.05, 1.38), (1.0, 0.12, 0.55), prop_mat, root)
        make_star_mesh(f"{name} sign emblem", material("sign-emblem", "#ffe36e", 0.3), root, (0, -0.18, 1.38), (0.24, 0.025, 0.24))
    elif kind == "cloud":
        cloud_mat = material("cloud-white", "#ffffff", 0.9)
        for index, (x, y, radius) in enumerate(((-0.5, 0, 0.55), (0, 0.2, 0.70), (0.52, 0, 0.48))):
            add_primitive("sphere", f"{name} cloud puff", (x, 0, y + 1.65), (radius, radius * 0.72, radius * 0.60), cloud_mat, root)
    root.scale = (float(config.get("s", 1)),) * 3
    return {"root": root, "parts": descendants(root), "config": config, "kind": kind, "initial": list(_prop_location(at))}


def add_ground_and_backdrop(env_name):
    colors = ENV.get(env_name, ENV["day"])
    ground_mat = material("procedural grass", colors["ground"], 0.85)
    ground_mat.use_nodes = True
    nodes = ground_mat.node_tree.nodes
    links = ground_mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    if shader:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 3.2
        noise.inputs["Detail"].default_value = 3.0
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.25
        ramp.color_ramp.elements[0].color = hex_color(colors["ground"])
        ramp.color_ramp.elements[1].position = 0.78
        ramp.color_ramp.elements[1].color = hex_color(colors["ground2"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.08))
    ground = bpy.context.object
    ground.name = "Soft 3D stage ground"
    ground.data.materials.append(ground_mat)

    hill_colors = ["#67a5c1", "#88bb80", "#d4aa83", "#75a9a0"]
    if env_name == "snow":
        hill_colors = ["#c9def1", "#e3eff8", "#b9d1e6"]
    rng = random.Random(24)
    for index in range(12):
        x = rng.uniform(-28, 28)
        y = rng.uniform(24, 40)
        z = rng.uniform(-1.7, -0.5)
        scale = (rng.uniform(8, 15), rng.uniform(5, 9), rng.uniform(2.5, 5))
        hill_mat = material(f"distant hill {index}", hill_colors[index % len(hill_colors)], 0.92)
        add_primitive("sphere", f"Distant hill {index}", (x, y, z), scale, hill_mat)
    for index in range(14):
        side = -1 if index % 2 == 0 else 1
        x = side * rng.uniform(7.5, 19)
        y = rng.uniform(5, 27)
        height = rng.uniform(2.2, 4.3)
        trunk_mat = material("background bark", "#8c603f", 0.9)
        leaf_mat = material(f"background leaves {index % 3}", ["#4eab58", "#6db85b", "#459966"][index % 3], 0.92)
        add_primitive("cylinder", f"Background tree trunk {index}", (x, y, height * 0.42), (0.18, 0.18, height * 0.48), trunk_mat)
        add_primitive("sphere", f"Background tree canopy {index}", (x, y, height * 1.16), (height * 0.55, height * 0.48, height * 0.61), leaf_mat)
    if env_name == "night":
        moon_mat = material("soft moon", "#dce8ff", 0.2, emission=0.6)
        add_primitive("sphere", "Moon", (10, 30, 19), (2.2, 2.2, 2.2), moon_mat)


def setup_lighting_and_world(env_name):
    palette = ENV.get(env_name, ENV["day"])
    world = bpy.data.worlds.new("Pastel cinematic world") if not bpy.data.worlds else bpy.data.worlds[0]
    bpy.context.scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = hex_color(palette["sky"])
        background.inputs["Strength"].default_value = 0.65 if env_name != "night" else 0.28

    sun_data = bpy.data.lights.new("Warm soft sun", type="SUN")
    sun_data.energy = palette["sun_strength"]
    sun_data.color = hex_color(palette["sun"] )[:3]
    if hasattr(sun_data, "angle"):
        sun_data.angle = math.radians(18)
    sun = bpy.data.objects.new("Warm soft sun", sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.location = (-6, -9, 12)
    sun.rotation_euler = (math.radians(24), math.radians(-24), math.radians(-28))
    if hasattr(sun_data, "use_shadow"):
        sun_data.use_shadow = True

    for name, location, energy, color, size in (
        ("Large soft key", (-5, -6, 8), 850, "#fff0dc", 6.0),
        ("Cool fill", (5, -1, 5), 520, "#c2ddff", 5.0),
        ("Rim light", (0, 5, 7), 1000, "#ffd8a9", 4.0),
    ):
        light_data = bpy.data.lights.new(name, type="AREA")
        light_data.energy = energy if env_name != "night" else energy * 0.48
        light_data.shape = "DISK"
        light_data.size = size
        light_data.color = hex_color(color)[:3]
        light = bpy.data.objects.new(name, light_data)
        bpy.context.scene.collection.objects.link(light)
        light.location = location
        light.rotation_euler = (math.radians(30), 0, math.radians(25))


def number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def smooth(value):
    """Quintic smootherstep: zero velocity and acceleration at both ends."""
    value = max(0.0, min(1.0, value))
    return value * value * value * (value * (value * 6.0 - 15.0) + 10.0)


def sample_tracks(initial, tracks, time):
    position = list(initial)
    for segment in tracks:
        if time < segment["start"]:
            break
        if time < segment["end"]:
            factor = smooth((time - segment["start"]) / max(0.001, segment["end"] - segment["start"]))
            return [a + (b - a) * factor for a, b in zip(segment["from"], segment["to"])]
        position = list(segment["to"])
    return position


def build_tracks(spec, characters, props):
    events = spec.get("events", [])
    char_tracks = {name: [] for name in characters}
    prop_tracks = {name: [] for name in props}
    for event in events:
        who = event.get("who")
        verb = event.get("v")
        args = event.get("a", [])
        t0 = number(event.get("t"))
        if who in characters and verb in {"go", "run"} and len(args) >= 2:
            rig = characters[who]
            start_position = sample_tracks(rig["initial"], char_tracks[who], t0)
            target = [number(args[0]), -number(args[1]), 0.0]
            distance = math.hypot(target[0] - start_position[0], target[1] - start_position[1])
            duration = max(0.25, number(args[2], distance / (3.6 if verb == "run" else 1.9)) if len(args) >= 3 else max(0.6, distance / (3.6 if verb == "run" else 1.9)))
            char_tracks[who].append({"start": t0, "end": t0 + duration, "from": start_position, "to": target, "verb": verb})
        elif who in props and verb == "to" and len(args) >= 3:
            rig = props[who]
            start_position = sample_tracks(rig["initial"], prop_tracks[who], t0)
            target = [number(args[0]), -number(args[2]), number(args[1])]
            duration = max(0.25, number(args[3], 1.0) if len(args) >= 4 else 1.0)
            prop_tracks[who].append({"start": t0, "end": t0 + duration, "from": start_position, "to": target, "verb": "to"})
        elif who in props and verb == "arc" and len(args) >= 3:
            rig = props[who]
            start_position = sample_tracks(rig["initial"], prop_tracks[who], t0)
            target = [number(args[0]), -number(args[1]), number(args[4], 0) if len(args) >= 5 else 0.0]
            duration = max(0.25, number(args[3], 1.0) if len(args) >= 4 else 1.0)
            prop_tracks[who].append({"start": t0, "end": t0 + duration, "from": start_position, "to": target, "verb": "arc", "height": number(args[2], 2.0)})
    return char_tracks, prop_tracks


def make_scene(spec, frames_dir):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for mesh in list(bpy.data.meshes):
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)

    scene = bpy.context.scene
    engines = available_render_engines()
    if "BLENDER_EEVEE_NEXT" in engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in engines:
        scene.render.engine = "BLENDER_EEVEE"
    else:
        scene.render.engine = "CYCLES"
    if hasattr(scene, "eevee"):
        eevee = scene.eevee
        samples = 20 if spec.get("draft") else 64
        if hasattr(eevee, "taa_render_samples"):
            eevee.taa_render_samples = samples
        if hasattr(eevee, "taa_samples"):
            eevee.taa_samples = samples
        if hasattr(eevee, "use_gtao"):
            eevee.use_gtao = True
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 16 if spec.get("draft") else 48
        scene.cycles.use_denoising = True
    scene.render.resolution_x = int(spec.get("w", 1080))
    scene.render.resolution_y = int(spec.get("h", 1920))
    scene.render.resolution_percentage = 100
    scene.render.fps = int(spec.get("fps", 30))
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 96
    scene.render.use_file_extension = True
    scene.render.film_transparent = False
    try:
        scene.view_settings.view_transform = "AgX"
    except (TypeError, ValueError):
        try:
            scene.view_settings.view_transform = "Filmic"
        except (TypeError, ValueError):
            pass
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except (TypeError, ValueError):
        pass
    try:
        scene.render.image_settings.color_mode = "RGB"
    except (TypeError, ValueError):
        pass
    scene.render.image_settings.compression = 92
    scene.render.resolution_percentage = 100
    scene.render.use_motion_blur = False
    scene.render.filepath = str(Path(frames_dir) / "frame_####")

    add_ground_and_backdrop(spec.get("env", "day"))
    setup_lighting_and_world(spec.get("env", "day"))

    characters = {name: create_character(name, config) for name, config in spec.get("cast", {}).items()}
    props = {name: create_prop(name, config) for name, config in spec.get("props", {}).items()}
    char_tracks, prop_tracks = build_tracks(spec, characters, props)

    camera_data = bpy.data.cameras.new("Cinematic camera")
    camera = bpy.data.objects.new("Cinematic camera", camera_data)
    scene.collection.objects.link(camera)
    camera_data.lens = 45
    camera_data.sensor_fit = "VERTICAL"
    camera_data.sensor_height = 24
    camera_data.dof.use_dof = True
    camera_data.dof.aperture_fstop = 5.6
    scene.camera = camera

    effects = create_effects(spec, characters, props)
    handlers = [handler for handler in bpy.app.handlers.frame_change_pre if getattr(handler, "__name__", "") != "animasi_frame_update"]
    bpy.app.handlers.frame_change_pre[:] = handlers
    bpy.app.handlers.frame_change_pre.append(
        persistent(animasi_frame_update(spec, scene, characters, props, char_tracks, prop_tracks, camera, effects))
    )
    frame_count = max(1, int(round(float(spec.get("duration", 1)) * scene.render.fps)))
    scene.frame_start = 1
    scene.frame_end = frame_count
    scene.frame_set(1)
    bpy.context.view_layer.update()
    return scene, frame_count


def get_subject_position(name, characters, props, time):
    if name in characters:
        root = characters[name]["root"]
        return Vector((root.location.x, root.location.y, root.location.z + 1.0))
    if name in props:
        root = props[name]["root"]
        return Vector((root.location.x, root.location.y, root.location.z + 0.7))
    return Vector((0, 0, 1))


def _char_state_at(name, time, config, events):
    visible = not bool(config.get("hide", False))
    expression = config.get("face", "happy")
    look = None
    fall_time = None
    for event in events:
        if event.get("who") != name or number(event.get("t")) > time:
            continue
        verb = event.get("v")
        args = event.get("a", [])
        if verb == "face" and args:
            expression = args[0]
        elif verb == "sad":
            expression = "sad"
        elif verb == "laugh":
            expression = "happy"
        elif verb in {"show", "pop"}:
            visible = True
        elif verb == "hide":
            visible = False
        elif verb in {"look", "point"}:
            if len(args) >= 2:
                look = (number(args[0]), number(args[1]))
            elif args:
                look = None if args[0] == "off" else args[0]
        elif verb == "fall":
            fall_time = number(event.get("t"))
        elif verb == "up":
            fall_time = None
    return visible, expression, look, fall_time


def _prop_state_at(name, time, config, events):
    visible = not bool(config.get("hide", False))
    scale = number(config.get("s", 1), 1)
    spin_speed = 0.0
    spin_angle = 0.0
    spin_clock = 0.0
    bob = False
    shake_time = None
    for event in events:
        if event.get("who") != name or number(event.get("t")) > time:
            continue
        verb = event.get("v")
        args = event.get("a", [])
        event_time = number(event.get("t"))
        if verb in {"show", "pop"}:
            visible = True
        elif verb == "hide":
            visible = False
        elif verb in {"spin", "stop"}:
            spin_angle += (event_time - spin_clock) * spin_speed
            spin_clock = event_time
            spin_speed = (number(args[0], 2.5) if args else 2.5) if verb == "spin" else 0.0
        elif verb == "bob":
            bob = True
        elif verb == "grow" and args:
            scale = number(args[0], scale)
        elif verb == "shake":
            shake_time = event_time
    spin_angle += (time - spin_clock) * spin_speed
    return visible, scale, spin_angle, bob, shake_time


def create_effects(spec, characters, props):
    palette = ["#ff536e", "#ffd23f", "#38caa6", "#52a7e8", "#b678e6", "#ff8bbc"]
    effects = []
    rng = random.Random(91)
    for event in spec.get("events", []):
        who = event.get("who")
        args = event.get("a", [])
        if who == "fx" and args:
            kind = args[0]
            if len(args) >= 3:
                target = (number(args[1]), -number(args[2]), 1.0)
            else:
                target = args[1] if len(args) > 1 else ""
        elif who in characters and event.get("v") == "sparkle":
            kind, target = "sparkle", who
        else:
            continue
        if kind not in {"confetti", "sparkle", "puff"}:
            continue
        count = 24 if kind == "confetti" else 8
        objects = []
        for index in range(count):
            color = material(f"fx-{kind}-{index % len(palette)}", palette[index % len(palette)], 0.32, emission=0.1 if kind == "sparkle" else 0)
            if kind == "confetti":
                obj = add_primitive("cube", f"{kind} particle", (0, 0, -100), (0.065, 0.025, 0.08), color)
                vx = rng.uniform(-2.8, 2.8)
                vy = rng.uniform(-1.0, 1.0)
                vz = rng.uniform(2.0, 5.5)
            elif kind == "sparkle":
                obj = make_star_mesh(f"{kind} particle", color, None, (0, 0, -100), (0.10, 0.03, 0.10))
                vx = rng.uniform(-1.5, 1.5)
                vy = rng.uniform(-0.7, 0.7)
                vz = rng.uniform(1.0, 3.5)
            else:
                obj = add_primitive("sphere", f"{kind} particle", (0, 0, -100), (0.15, 0.15, 0.15), material("puff-white", "#ffffff", 0.8))
                vx = rng.uniform(-1.0, 1.0)
                vy = rng.uniform(-0.6, 0.6)
                vz = rng.uniform(0.1, 1.2)
            obj.hide_render = True
            objects.append({"object": obj, "velocity": (vx, vy, vz), "index": index})
        effects.append({"event": event, "kind": kind, "target": target, "objects": objects})
    return effects


def _target_position(target, characters, props):
    if isinstance(target, (list, tuple)) and len(target) >= 3:
        return Vector((number(target[0]), number(target[1]), number(target[2])))
    if target in characters:
        root = characters[target]["root"]
        return Vector((root.location.x, root.location.y, root.location.z + 1.0))
    if target in props:
        root = props[target]["root"]
        return Vector((root.location.x, root.location.y, root.location.z + 0.8))
    return Vector((0, 0, 1))


def _camera_shot_goal(shot, time, spec, characters, props):
    tokens = str(shot.get("cam", "wide")).split()
    mode = tokens[0] if tokens else "wide"
    modifiers = {token[1:] for token in tokens[1:] if token.startswith("+")}
    targets = [token for token in tokens[1:] if not token.startswith("+")]
    visible = []
    for name, rig in characters.items():
        is_visible, _, _, _ = _char_state_at(name, time, rig["config"], spec.get("events", []))
        if is_visible:
            visible.append(Vector((rig["root"].location.x, rig["root"].location.y, rig["root"].location.z + 1.0)))
    if mode == "wide":
        if visible:
            xs = [position.x for position in visible]
            ys = [position.y for position in visible]
            focus = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 1.05))
            width = max(4.8, max(xs) - min(xs) + 3.2)
        else:
            focus, width = Vector((0, 0, 1)), 5.0
        height, lens = 4.2, 35.0
    elif mode == "top":
        focus = visible[0] if visible else Vector((0, 0, 0))
        width, height, lens = 7.0, 7.0, 35.0
    elif mode in {"two", "over"} and len(targets) >= 2:
        a = _target_position(targets[0], characters, props)
        b = _target_position(targets[1], characters, props)
        focus = (a + b) / 2
        width = max(2.2, abs(a.x - b.x) + 2.2)
        height, lens = 3.4, 45.0
    else:
        target = targets[0] if targets else (next(iter(characters), ""))
        focus = _target_position(target, characters, props)
        if mode == "close":
            focus.z += 0.18
            width, height, lens = 2.0, 2.4, 65.0
        elif mode == "low":
            width, height, lens = 3.0, 3.0, 42.0
        elif mode == "follow":
            width, height, lens = 3.7, 3.7, 42.0
        else:
            width, height, lens = 2.8, 3.1, 48.0
    sensor_height = 24.0
    vertical_half = math.atan(sensor_height / (2 * lens))
    aspect = max(0.1, float(spec.get("w", 1080)) / max(1, float(spec.get("h", 1920))))
    horizontal_half = math.atan(math.tan(vertical_half) * aspect)
    distance = max(4.0, height / (2 * math.tan(vertical_half)), width / (2 * math.tan(horizontal_half)))
    progress = max(0.0, min(1.0, (time - number(shot.get("t"))) / max(0.1, number(shot.get("len"), 1))))
    if "push" in modifiers:
        distance *= 1.0 - 0.18 * progress
    if "pull" in modifiers:
        distance *= 1.0 + 0.18 * progress
    elevation = 0.25
    if "up" in modifiers:
        elevation += 0.16 * progress
    if "down" in modifiers:
        elevation -= 0.12 * progress
    angle = (progress - 0.5) * 0.72 if "orbit" in modifiers else 0.0
    camera_position = Vector((focus.x + math.sin(angle) * distance * 0.24, focus.y - math.cos(angle) * distance, focus.z + distance * elevation))
    if mode == "top":
        camera_position = Vector((focus.x, focus.y, focus.z + distance))
    if mode == "over" and len(targets) >= 2:
        a = _target_position(targets[0], characters, props)
        camera_position.x += (a.x - focus.x) * 0.48 + 0.8
    return camera_position, focus, lens, mode


def _camera_pose(time, spec, characters, props, camera):
    shots = [event for event in spec.get("events", []) if "cam" in event]
    if not shots:
        shots = [{"t": 0, "len": spec.get("duration", 1), "cam": "wide", "cut": 1}]
    active_index = 0
    for index, shot in enumerate(shots):
        if number(shot.get("t")) <= time:
            active_index = index
        else:
            break
    active = shots[active_index]
    position, focus, lens, mode = _camera_shot_goal(active, time, spec, characters, props)
    if active_index > 0 and not active.get("cut"):
        previous = shots[active_index - 1]
        previous_position, previous_focus, _, _ = _camera_shot_goal(previous, number(active.get("t")), spec, characters, props)
        u = smooth((time - number(active.get("t"))) / 0.65)
        position = previous_position.lerp(position, u)
        focus = previous_focus.lerp(focus, u)
    camera.location = position
    direction = focus - position
    if direction.length > 0:
        camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    if any(token == "+tilt" for token in str(active.get("cam", "")).split()):
        camera.rotation_euler.rotate_axis("Z", 0.06)
    camera.data.lens = lens
    camera.data.dof.use_dof = mode in {"close", "med"}
    camera.data.dof.focus_distance = max(0.1, (focus - position).length)
    camera.data.dof.aperture_fstop = 4.8 if mode == "close" else 7.1


def animasi_frame_update(spec, scene, characters, props, char_tracks, prop_tracks, camera, effects):
    fps = int(spec.get("fps", 30))
    events = spec.get("events", [])
    speech = spec.get("speech", [])

    @persistent
    def update(_scene):
        time = max(0.0, (scene.frame_current - 1) / fps)
        for name, rig in characters.items():
            initial = rig["initial"]
            position = sample_tracks(initial, char_tracks[name], time)
            visible, expression, look, fall_time = _char_state_at(name, time, rig["config"], events)
            jump_height = 0.0
            pitch = 0.0
            spin = 0.0
            arm_wave = 0.0
            point = 0.0
            nod = 0.0
            shake_head = 0.0
            laugh = 0.0
            dance = 0.0
            walk_phase = 0.0
            for event in events:
                if event.get("who") != name or number(event.get("t")) > time:
                    continue
                verb = event.get("v")
                args = event.get("a", [])
                start = number(event.get("t"))
                elapsed = time - start
                if verb == "jump":
                    height = number(args[0], 1.1) if args else 1.1
                    duration = 2 * math.sqrt(max(0.01, 2 * height / 24))
                    if elapsed < duration:
                        jump_height = max(jump_height, 4 * height * (elapsed / duration) * (1 - elapsed / duration))
                elif verb == "hop":
                    count = max(1, int(number(args[0], 3)) if args else 3)
                    if elapsed < count * 0.5:
                        phase = elapsed % 0.5
                        jump_height = max(jump_height, 4 * 0.42 * (phase / 0.5) * (1 - phase / 0.5))
                elif verb == "shock" and elapsed < 0.7:
                    jump_height = max(jump_height, 0.32 * math.sin(math.pi * elapsed / 0.7))
                elif verb == "spin" and elapsed < 0.9:
                    spin = 2 * math.pi * smooth(elapsed / 0.9)
                elif verb == "flip" and elapsed < 0.8:
                    pitch = -2 * math.pi * smooth(elapsed / 0.8)
                elif verb == "wave" and elapsed < 1.8:
                    arm_wave = max(arm_wave, math.sin(elapsed * 13) * 0.8 + 0.5)
                elif verb == "point" and elapsed < 1.8:
                    point = max(point, 1.0 - smooth(elapsed / 1.8))
                elif verb == "nod" and elapsed < 1.0:
                    nod = math.sin(elapsed * 12) * (1.0 - elapsed)
                elif verb == "shake" and elapsed < 1.0:
                    shake_head = math.sin(elapsed * 14) * 0.28 * (1.0 - elapsed)
                elif verb == "laugh" and elapsed < 1.9:
                    laugh = max(laugh, 1.0 - smooth(elapsed / 1.9))
                elif verb == "dance" and elapsed < (number(args[0], 3) if args else 3):
                    dance = max(dance, math.sin(elapsed * 8) * 0.6 + 0.65)
                elif verb in {"go", "run"}:
                    for track in char_tracks[name]:
                        if track["start"] <= time <= track["end"]:
                            walk_phase = (time - track["start"]) * (11 if verb == "run" else 7)
                            break
            if fall_time is not None:
                pitch = 0.0
            body_bob = abs(math.sin(walk_phase)) * 0.07 if walk_phase else 0.0
            body_bob += abs(math.sin(time * 8)) * 0.10 * dance
            root = rig["root"]
            root.location = (position[0], position[1], position[2] + jump_height + body_bob)
            target_yaw = 0.0
            for track in char_tracks[name]:
                if track["start"] <= time <= track["end"]:
                    dx = track["to"][0] - track["from"][0]
                    dy = track["to"][1] - track["from"][1]
                    target_yaw = math.atan2(dx, -dy)
                    break
            root.rotation_euler = (pitch + nod, (1.35 if fall_time is not None else 0) + math.sin(time * 8) * 0.08 * dance, target_yaw + spin + shake_head)
            squash = 1.0 - 0.12 * jump_height
            rig["body"].scale = (rig["base_body_scale"][0] * (1 + (1 - squash) * 0.65), rig["base_body_scale"][1] * (1 + (1 - squash) * 0.35), rig["base_body_scale"][2] * squash)
            left_arm, right_arm = rig["arms"]
            left_arm.rotation_euler.y = -0.25 - arm_wave * 1.3 - dance + point * 0.25
            right_arm.rotation_euler.y = 0.25 + arm_wave * 1.3 + dance - point * 1.15
            for index, leg in enumerate(rig["legs"]):
                leg.rotation_euler.y = math.sin(walk_phase + index * math.pi) * 0.23 if walk_phase else 0

            expression_shapes = {
                "neutral": ((0.12, 0.04, 0.035), 1.0),
                "happy": ((0.16, 0.045, 0.09), 1.0),
                "sad": ((0.10, 0.045, 0.025), 0.78),
                "angry": ((0.15, 0.04, 0.045), 0.9),
                "shock": ((0.09, 0.06, 0.12), 1.32),
                "sleepy": ((0.10, 0.045, 0.025), 0.55),
                "love": ((0.15, 0.045, 0.075), 1.05),
                "smug": ((0.14, 0.045, 0.035), 0.85),
                "evil": ((0.16, 0.045, 0.07), 0.82),
            }
            display_expression = expression
            for event in events:
                if event.get("who") == name and event.get("v") in {"shock", "bonk"}:
                    elapsed = time - number(event.get("t"))
                    if 0 <= elapsed < 0.9:
                        display_expression = "shock"
            mouth_scale, eye_scale = expression_shapes.get(display_expression, expression_shapes["happy"])
            mouth_open = laugh * 0.7
            for line in speech:
                if line.get("who") == name and number(line.get("t")) <= time < number(line.get("t")) + len(line.get("env", [])) / fps:
                    index = min(len(line.get("env", [])) - 1, max(0, int((time - number(line.get("t"))) * fps)))
                    if line.get("env"):
                        mouth_open = max(mouth_open, number(line["env"][index]))
            rig["mouth"].scale = (mouth_scale[0], mouth_scale[1], max(mouth_scale[2], 0.035 + mouth_open * 0.12))
            for eye in rig["eyes"]:
                eye.scale = (0.135, 0.075, 0.16 * eye_scale)
            target_x = None
            if isinstance(look, (list, tuple)) and look:
                target_x = number(look[0], root.location.x)
            elif isinstance(look, str) and look in characters and look != name:
                target_x = characters[look]["root"].location.x
            elif isinstance(look, str) and look in props:
                target_x = props[look]["root"].location.x
            pupil_shift = 0.0 if target_x is None else max(-0.045, min(0.045, (target_x - root.location.x) * 0.025))
            for pupil, side in rig["pupils"]:
                pupil.location.x = side * 0.17 + pupil_shift

            pop_scale = 1.0
            for event in events:
                if event.get("who") == name and event.get("v") == "pop":
                    elapsed = time - number(event.get("t"))
                    if 0 <= elapsed < 0.55:
                        pop_scale = 0.82 + 0.30 * math.sin(math.pi * elapsed / 0.55)
            root_scale = rig["base_root_scale"] * pop_scale
            root.scale = (root_scale, root_scale, root_scale)
            for part in rig["parts"]:
                part.hide_render = not visible

        held = {}
        for name, rig in props.items():
            position = sample_tracks(rig["initial"], prop_tracks[name], time)
            visible, scale, spin_angle, bob, shake_time = _prop_state_at(name, time, rig["config"], events)
            root = rig["root"]
            height = math.sin(time * 2.2 + root.location.x) * 0.12 if bob else 0.0
            shake = math.sin((time - shake_time) * 52) * 0.05 if shake_time is not None and 0 <= time - shake_time < 0.6 else 0.0
            root.location = (position[0] + shake, position[1], position[2] + height)
            root.rotation_euler.z = spin_angle
            root.scale = (scale, scale, scale)
            for part in rig["parts"]:
                part.hide_render = not visible

            for event in events:
                if event.get("who") == name and event.get("v") == "arc":
                    args = event.get("a", [])
                    duration = max(0.25, number(args[3], 1.0) if len(args) >= 4 else 1.0)
                    elapsed = time - number(event.get("t"))
                    if 0 <= elapsed <= duration:
                        u = elapsed / duration
                        height += 4 * number(args[2], 2.0) * u * (1 - u)
                        root.location.z += 4 * number(args[2], 2.0) * u * (1 - u)

            for event in events:
                if event.get("who") in characters and event.get("v") == "hold" and event.get("a") and event["a"][0] == name and number(event.get("t")) <= time:
                    held[name] = event.get("who")
                elif event.get("who") in characters and event.get("v") == "drop" and held.get(name) == event.get("who") and number(event.get("t")) <= time:
                    held.pop(name, None)

        if held:
            bpy.context.view_layer.update()
            for prop_name, char_name in held.items():
                hand_position = characters[char_name]["root"].matrix_world @ Vector((0.48, -0.08, 0.64))
                props[prop_name]["root"].location = hand_position

        _camera_pose(time, spec, characters, props, camera)
        for effect in effects:
            start = number(effect["event"].get("t"))
            age = time - start
            if age < 0 or age > (2.4 if effect["kind"] == "confetti" else 1.2):
                for particle in effect["objects"]:
                    particle["object"].hide_render = True
                continue
            origin = _target_position(effect["target"], characters, props)
            for particle in effect["objects"]:
                obj = particle["object"]
                vx, vy, vz = particle["velocity"]
                if effect["kind"] == "puff":
                    obj.location = origin + Vector((vx * age, vy * age, vz * age))
                    size = 0.15 + age * 0.75
                    obj.scale = (size, size, size)
                else:
                    obj.location = origin + Vector((vx * age, vy * age, vz * age - 3.5 * age * age))
                    obj.rotation_euler.z = age * (4 if particle["index"] % 2 else -4)
                    fade = max(0.0, 1.0 - age / (2.4 if effect["kind"] == "confetti" else 1.2))
                    obj.scale = (0.07 * fade, 0.025 * fade, 0.08 * fade)
                obj.hide_render = False

    update.__name__ = "animasi_frame_update"
    return update


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args and args[0] == "--doctor":
        engines = available_render_engines()
        engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "CYCLES"
        print(f"Blender {bpy.app.version_string} siap; engine render: {engine}.")
        return
    if len(args) < 2:
        raise SystemExit("Pakai: blender -b --python blender_render.py -- timeline.json folder-frame")
    timeline_path, frames_dir = args[:2]
    spec = json.loads(Path(timeline_path).read_text(encoding="utf-8"))
    Path(frames_dir).mkdir(parents=True, exist_ok=True)
    scene, count = make_scene(spec, frames_dir)
    print(f"Render Blender HD: {scene.render.resolution_x}x{scene.render.resolution_y} @ {scene.render.fps} fps, {count} frame")
    bpy.ops.render.render(animation=True)
    print(f"Frame selesai: {Path(frames_dir) / 'frame_0001.jpg'} … frame_{count:04d}.jpg")


if __name__ == "__main__":
    main()
