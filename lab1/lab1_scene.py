"""ЛР1. Моделирование трехмерных объектов. Вариант 1 - интерьер спальной комнаты.
Запуск: blender -b -P lab1_scene.py
Сцена строится по шагам, после каждого шага сохраняется рендер (screens/stepN.png)."""
import bpy, bmesh, math, os
from mathutils import Vector

OUT = "/mnt/user-data/outputs/lab1"
SHOTS = os.path.join(OUT, "screens")
os.makedirs(SHOTS, exist_ok=True)

# ---------- палитра (линейные значения): тёмный, белый, персиковый, розовый ----------
DARK   = (0.021, 0.019, 0.026)
WHITE  = (0.80, 0.78, 0.78)
PEACH  = (0.955, 0.515, 0.352)
PINK   = (0.871, 0.262, 0.402)
LIGHTPINK = (0.90, 0.60, 0.66)

# ---------- вспомогательные функции ----------
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def make_mat(name, rgb, rough=0.55, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if emit > 0:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m

def set_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)

def clay(obj, grey=0.6):
    set_mat(obj, make_mat("Clay_" + obj.name, (grey, grey, grey), 0.8))

def select_only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]

def add_cube(name, size, loc):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return o

def boolean_difference(obj, cutter):
    m = obj.modifiers.new("Boolean", 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.object = cutter
    select_only([obj])
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

def modifier(obj, kind, **kw):
    m = obj.modifiers.new(kind.title(), kind)
    for k, v in kw.items():
        setattr(m, k, v)
    select_only([obj])
    bpy.ops.object.modifier_apply(modifier=m.name)

def smooth(obj, angle=None):
    for p in obj.data.polygons:
        p.use_smooth = True
    if angle is not None:
        try:
            obj.data.use_auto_smooth = True
            obj.data.auto_smooth_angle = angle
        except Exception:
            pass

def new_obj_from_bm(name, bm, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return o

def extrude_face(name, pts, vec, loc=(0, 0, 0)):
    """Выдавливание (Extrude): плоский контур -> объёмное тело."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(vs)
    ret = bmesh.ops.extrude_face_region(bm, geom=[f])
    vv = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=vec, verts=vv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj_from_bm(name, bm, loc)

def lathe(name, profile, loc, steps=32):
    """Вращение контура (Spin) вокруг оси Z."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=math.radians(360), steps=steps)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj_from_bm(name, bm, loc)

def join(name, objs):
    select_only(objs)
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    return o

# ---------- сцена, камера, свет ----------
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 40
    sc.cycles.use_denoising = False
    sc.render.resolution_x = 960
    sc.render.resolution_y = 570
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.75, 0.62, 0.66, 1)
    bg.inputs[1].default_value = 0.8

def setup_camera():
    bpy.ops.object.camera_add(location=(4.9, -4.6, 2.5))
    cam = bpy.context.active_object
    cam.name = "Camera"
    cam.data.lens = 26
    target = Vector((-0.45, 0.9, 0.85))
    d = target - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam

def setup_lights():
    bpy.ops.object.light_add(type='SUN', location=(0, 8, 6))
    s = bpy.context.active_object
    s.name = "Sun_window"
    s.data.energy = 4.0
    s.data.color = (1.0, 0.85, 0.78)
    s.rotation_euler = (math.radians(55), 0, math.radians(200))
    bpy.ops.object.light_add(type='AREA', location=(3.5, -3.0, 3.2))
    a = bpy.context.active_object
    a.name = "Fill_area"
    a.data.energy = 250
    a.data.size = 3
    a.rotation_euler = (math.radians(60), 0, math.radians(40))

def render(n):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(SHOTS, f"step{n}.png")
    bpy.ops.render.render(write_still=True)
    print("rendered", n)

# ---------- ШАГИ ----------
def step1_room():
    floor = add_cube("Floor", (5.2, 4.2, 0.1), (0, 0, -0.05))
    back = add_cube("Wall_back", (5.3, 0.2, 2.8), (-0.05, 2.1, 1.4))
    cutter = add_cube("Window_cutter", (1.0, 0.6, 1.0), (1.6, 2.1, 1.5))
    boolean_difference(back, cutter)                      # окно: Boolean / Difference
    left = add_cube("Wall_left", (0.2, 4.3, 2.8), (-2.6, 0.05, 1.4))
    walls = join("Walls", [back, left])
    clay(floor, 0.25); clay(walls, 0.75)

def step2_bed_frame():
    frame = add_cube("Bed_frame", (1.7, 2.1, 0.2), (-0.6, 0.95, 0.35))
    legs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            legs.append(add_cube("Leg", (0.1, 0.1, 0.25),
                                 (-0.6 + sx * 0.78, 0.95 + sy * 0.98, 0.125)))
    # изголовье: плоский контур в плоскости XZ, выдавливаем вдоль Y (Extrude)
    pts = [(-0.85, 0, 0.25), (0.85, 0, 0.25), (0.85, 0, 1.25), (-0.85, 0, 1.25)]
    head = extrude_face("Headboard", pts, (0, 0.08, 0), loc=(-0.6, 1.92, 0))
    bed = join("Bed", [frame, head] + legs)
    clay(bed, 0.4)

def step3_bedding():
    m = add_cube("Mattress", (1.6, 2.0, 0.22), (-0.6, 0.95, 0.56))
    modifier(m, 'BEVEL', width=0.04, segments=3)
    smooth(m, math.radians(40)); clay(m, 0.8)
    b = add_cube("Blanket", (1.66, 1.25, 0.07), (-0.6, 0.545, 0.705))
    modifier(b, 'BEVEL', width=0.03, segments=3)
    smooth(b, math.radians(40)); clay(b, 0.6)
    for i, x in enumerate((-1.05, -0.15)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12,
                                             location=(x, 1.65, 0.78))
        p = bpy.context.active_object
        p.name = f"Pillow_{i+1}"
        p.scale = (0.38, 0.25, 0.09)
        p.rotation_euler = (math.radians(14), 0, math.radians(4 - 8 * i))
        smooth(p); clay(p, 0.85)

def step4_nightstand():
    ns = add_cube("Nightstand", (0.5, 0.45, 0.5), (0.55, 1.7, 0.25))
    niche = add_cube("Niche_cutter", (0.38, 0.3, 0.14), (0.55, 1.5, 0.13))
    boolean_difference(ns, niche)                         # открытая полка: Boolean
    clay(ns, 0.45)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=0.025,
                                         location=(0.55, 1.465, 0.37))
    k = bpy.context.active_object; k.name = "Knob"
    smooth(k); clay(k, 0.9)

def step5_lamp():
    base = lathe("Lamp_base", [(0, 0), (0.09, 0), (0.09, 0.02), (0.05, 0.06), (0.03, 0.12),
                              (0.03, 0.22), (0.045, 0.24), (0, 0.24)], (0.55, 1.75, 0.5))
    smooth(base); clay(base, 0.45)
    shade = lathe("Lamp_shade", [(0.10, 0.0), (0.18, 0.2)], (0.55, 1.75, 0.72))
    modifier(shade, 'SOLIDIFY', thickness=0.008)
    smooth(shade); clay(shade, 0.9)

def step6_decor():
    vase = lathe("Vase", [(0, 0), (0.09, 0), (0.14, 0.10), (0.15, 0.22), (0.10, 0.34),
                         (0.06, 0.40), (0.075, 0.46)], (-2.1, -0.7, 0))
    modifier(vase, 'SOLIDIFY', thickness=0.012)
    smooth(vase); clay(vase, 0.7)
    n = 40
    pts = [(0.9 * math.cos(2 * math.pi * i / n), 0.9 * math.sin(2 * math.pi * i / n), 0)
           for i in range(n)]
    rug = extrude_face("Rug", pts, (0, 0, 0.02), loc=(-0.5, -0.6, 0.0))   # ковёр: Extrude
    clay(rug, 0.9)
    fr = add_cube("Picture_frame", (0.9, 0.05, 0.65), (-0.6, 1.975, 1.75))
    hole = add_cube("Frame_cutter", (0.74, 0.2, 0.49), (-0.6, 1.975, 1.75))
    boolean_difference(fr, hole)                           # рамка: Boolean
    clay(fr, 0.5)
    pic = add_cube("Picture", (0.78, 0.02, 0.53), (-0.6, 1.99, 1.75))
    clay(pic, 0.8)

def step7_materials():
    ob = bpy.data.objects
    set_mat(ob["Floor"], make_mat("M_floor_dark", DARK, 0.35))
    set_mat(ob["Walls"], make_mat("M_wall_peach", PEACH, 0.9))
    set_mat(ob["Bed"], make_mat("M_bed_dark", DARK, 0.45))
    set_mat(ob["Mattress"], make_mat("M_mattress_white", WHITE, 0.9))
    set_mat(ob["Blanket"], make_mat("M_blanket_pink", PINK, 0.95))
    set_mat(ob["Pillow_1"], make_mat("M_pillow_white", WHITE, 0.9))
    set_mat(ob["Pillow_2"], make_mat("M_pillow_peach", PEACH, 0.9))
    set_mat(ob["Nightstand"], make_mat("M_nightstand_dark", DARK, 0.4))
    set_mat(ob["Knob"], make_mat("M_knob_pink", PINK, 0.3))
    set_mat(ob["Lamp_base"], make_mat("M_lamp_base_dark", DARK, 0.3))
    set_mat(ob["Lamp_shade"], make_mat("M_lamp_shade_glow", (1.0, 0.75, 0.62), 0.9, emit=3.0))
    set_mat(ob["Vase"], make_mat("M_vase_pink", LIGHTPINK, 0.2))
    set_mat(ob["Rug"], make_mat("M_rug_white", WHITE, 1.0))
    set_mat(ob["Picture_frame"], make_mat("M_frame_white", WHITE, 0.6))
    set_mat(ob["Picture"], make_mat("M_picture_pink", PINK, 0.8))
    bpy.ops.object.light_add(type='POINT', location=(0.55, 1.75, 0.85))
    p = bpy.context.active_object; p.name = "Lamp_light"
    p.data.energy = 25; p.data.color = (1.0, 0.8, 0.65); p.data.shadow_soft_size = 0.05

clear_scene()
setup_render(); setup_camera(); setup_lights()
steps = [step1_room, step2_bed_frame, step3_bedding, step4_nightstand,
         step5_lamp, step6_decor, step7_materials]
for i, fn in enumerate(steps, 1):
    fn()
    if i == 7:
        bpy.context.scene.cycles.samples = 96
    if str(i) in os.environ.get('RENDER', '1234567'):
        render(i)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "bedroom.blend"))
