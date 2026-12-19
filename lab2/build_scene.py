import bpy
import math
import os
from pathlib import Path
from mathutils import Vector

OUT = Path(__file__).resolve().parent
SHOTS = OUT / "screenshots"
SHOTS.mkdir(exist_ok=True)
TEMP = Path(os.environ["TEMP"]) / "labsblender-stages"
TEMP.mkdir(exist_ok=True)
scene = bpy.context.scene
bpy.context.preferences.filepaths.save_version = 0


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (*color, 1)
    return mat


def active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def sphere(name, pos, radius, mat, detail=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=radius, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    if detail > 1:
        for face in obj.data.polygons:
            face.use_smooth = True
    return obj


def box(name, pos, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("Rounded edges", "BEVEL")
    bevel.width, bevel.segments = .018, 3
    obj.modifiers.new("Corner normals", "WEIGHTED_NORMAL")
    return obj


def empty(name, pos):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.location = pos
    obj.empty_display_size = .25
    return obj


def key(obj, property_name, frame, value):
    setattr(obj, property_name, value)
    obj.keyframe_insert(data_path=property_name, frame=frame)


def layout(obj, frame, panels, overlays=True):
    scene.frame_set(frame)
    if obj:
        active(obj)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.region_3d.view_perspective = "CAMERA"
                space.region_3d.view_camera_zoom = 16
                space.shading.color_type = "MATERIAL"
                space.overlay.show_overlays = overlays
            elif area.type == "PROPERTIES" and panels:
                try:
                    area.spaces.active.context = panels
                except TypeError:
                    pass


def stage(number, obj, frame, panels=None, overlays=True):
    layout(obj, frame, panels, overlays)
    bpy.ops.wm.save_as_mainfile(filepath=str(TEMP / f"step{number}.blend"))


scene.frame_start, scene.frame_end = 1, 120
scene.render.fps = 24
scene.render.resolution_x, scene.render.resolution_y = 768, 480
scene.render.resolution_percentage = 100
scene.render.engine = "BLENDER_WORKBENCH"
shade = scene.display.shading
shade.light, shade.studiolight_rotate_z = "STUDIO", .4
shade.color_type = "MATERIAL"
shade.show_shadows = True
shade.show_cavity, shade.cavity_type = True, "BOTH"
shade.show_object_outline = False
shade.background_type, shade.background_color = "WORLD", (.07, .08, .11)
scene.world.color = (.07, .08, .11)
scene.display.render_aa = "8"
scene.view_settings.view_transform = "Standard"
for obj in scene.objects:
    if obj.type != "MESH":
        continue
    for mat in obj.data.materials:
        if mat and mat.use_nodes:
            node = next((node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
            if node:
                mat.diffuse_color = node.inputs["Base Color"].default_value

camera = scene.camera
camera.location = (5.6, -6.4, 4.1)
camera.rotation_euler = (Vector((-.38, .35, 1.02)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 47
gold = material("Honey gold", (.95, .53, .12))
teal = material("Deep teal", (.035, .39, .44))
pearl = material("Light gold", (1.0, .8, .36))
stage(1, bpy.data.objects["Bed"], 1)

# Object keys rotate the left picture panel upward around a wall-mounted hinge.
hinge = empty("Picture panel | keyframes", (-.96, 1.89, 1.52))
panel = box("Teal panel", (0, 0, 0), (.67, .06, .46), teal)
panel.parent, panel.location = hinge, (.335, 0, .23)
ornament = box("Panel inset", (0, 0, 0), (.35, .015, .27), gold)
ornament.parent, ornament.location = hinge, (.335, -.035, .23)
for frame, degrees in [(1, 0), (12, 0), (39, -112), (81, -112), (114, 0), (120, 0)]:
    key(hinge, "rotation_euler", frame, (0, 0, math.radians(degrees)))
stage(2, hinge, 31)

# A glowing-looking bead follows a closed Bézier orbit at a uniform parameter rate.
bpy.ops.curve.primitive_bezier_circle_add(radius=1, location=(-.49, .85, 1.14))
orbit = bpy.context.object
orbit.name = "Bezier orbit"
orbit.scale = (1.03, .76, 1)
orbit.rotation_euler.x = math.radians(13)
orbit.data.path_duration = 120
bead = sphere("Orbital firefly", (0, 0, 0), .082, pearl, 3)
follow = bead.constraints.new("FOLLOW_PATH")
follow.name, follow.target = "Follow the orbit", orbit
follow.use_fixed_location, follow.use_curve_follow = True, True
follow.forward_axis, follow.up_axis = "FORWARD_X", "UP_Z"
for frame, factor in [(1, 0), (120, 1)]:
    follow.offset_factor = factor
    follow.keyframe_insert(data_path="offset_factor", frame=frame)
for curve in bead.animation_data.action.layers[0].strips[0].channelbag(
        bead.animation_data.action_slot).fcurves:
    for point in curve.keyframe_points:
        point.interpolation = "LINEAR"
stage(3, bead, 49, "CONSTRAINT")

# Track To keeps the moving camera pointed at a separately animated target.
aim = empty("Camera focus | animated target", (-.38, .35, 1.02))
track = camera.constraints.new("TRACK_TO")
track.name, track.target = "Track moving focus", aim
track.track_axis, track.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
for frame, cam_pos, target in [
    (1, (5.6, -6.4, 4.1), (-.38, .35, 1.02)),
    (37, (4.65, -6.5, 3.75), (-.52, .47, 1.12)),
    (79, (3.15, -6.4, 3.25), (-.33, .28, .96)),
    (120, (4.65, -6.75, 4.05), (-.39, .38, 1.05)),
]:
    key(camera, "location", frame, cam_pos)
    key(aim, "location", frame, target)
stage(4, camera, 65, "CONSTRAINT")

# The ball is held kinematically, then released over an inclined rigid surface.
ramp = box("Inclined ramp | Passive", (.93, -.73, .255), (1.53, .44, .09), teal)
ramp.rotation_euler.y = math.radians(13)
for platform in (ramp, bpy.data.objects["Floor"], bpy.data.objects["Rug"]):
    active(platform)
    bpy.ops.rigidbody.object_add()
    body = platform.rigid_body
    body.type = "PASSIVE"
    body.collision_shape = "MESH" if platform.name == "Rug" else "BOX"
    body.restitution, body.friction = .76, .23

ball = sphere("Brass ball | Active", (.42, -.73, 1.18), .115, gold, 3)
bpy.ops.rigidbody.object_add()
body = ball.rigid_body
body.collision_shape = "SPHERE"
body.mass, body.restitution, body.friction = .18, .77, .25
for frame, held in [(1, True), (43, True), (44, False)]:
    body.kinematic = held
    body.keyframe_insert(data_path="kinematic", frame=frame)
world = scene.rigidbody_world
world.substeps_per_frame, world.solver_iterations = 12, 24
world.point_cache.frame_end = 120
scene.frame_set(1)
with bpy.context.temp_override(scene=scene, point_cache=world.point_cache):
    bpy.ops.ptcache.bake(bake=True)
for frame in (43, 53, 65, 78):
    scene.frame_set(frame)
    print("RIGID", frame, tuple(ball.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation))
stage(5, ball, 58, "PHYSICS")

# Particle system emits tiny instanced sparks beside the bedside lamp.
spark = sphere("Spark instance", (0, 0, -20), .023, pearl, 1)
emitter = sphere("Lamp sparks | particle emitter", (.58, 1.61, .94), .07, gold, 2)
active(emitter)
bpy.ops.object.particle_system_add()
particles = emitter.particle_systems[-1].settings
particles.name = "Lamp sparks"
particles.count, particles.frame_start, particles.frame_end = 110, 39, 82
particles.lifetime, particles.lifetime_random = 32, .35
particles.emit_from = "FACE"
particles.normal_factor, particles.factor_random = .5, .28
particles.effector_weights.gravity = .055
particles.object_align_factor = (0, 0, .4)
particles.render_type, particles.instance_object = "OBJECT", spark
particles.particle_size, particles.size_random = .95, .6
emitter.show_instancer_for_render = False
emitter.show_instancer_for_viewport = False
scene.frame_set(1)
for frame in range(2, 73):
    scene.frame_set(frame)
print("SPARKS", sum(p.alive_state == "ALIVE" for p in emitter.particle_systems[-1].particles))
stage(6, emitter, 72, "PARTICLES")

for name, frame in [("Start", 1), ("Panel opens", 20), ("Ball released", 44),
                    ("Ramp impact", 55), ("Sparks", 67), ("Finish", 120)]:
    scene.timeline_markers.new(name, frame=frame)

layout(None, 1, "RENDER", False)
scene.render.image_settings.media_type = "VIDEO"
scene.render.ffmpeg.format, scene.render.ffmpeg.codec = "MPEG4", "H264"
scene.render.ffmpeg.constant_rate_factor = "HIGH"
scene.render.use_file_extension = False
scene.render.filepath = "//bedroom_animation.mp4"
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "bedroom_animation.blend"))
if os.getenv("LAB2_RENDER") == "1":
    bpy.ops.render.render(animation=True)
