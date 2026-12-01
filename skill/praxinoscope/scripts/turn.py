"""Render a glTF model as sprites with Blender: N views round it, one camera and light rig for all of them, a
transparent background, and the frames of an action. Knows nothing of Praxinoscope's files; prax.py's turn runs it:

    blender -b --factory-startup -P turn.py -- JOB.json OUTDIR

JOB: {"model": path, "views": 8, "angle": 30, "ortho": true, "size": 512, "action": "Walk" or null, "fps": 12}.
Writes OUTDIR/v<view>_f<frame>.png and OUTDIR/result.json: {"frames", "ms", "actions", "engine", "ground"}; ground is
where the floor under the model's middle is in the picture (0-1 from the top left), the same in every view.
View 0 looks at the model's front (glTF +Z); view i has the camera moved i*360/N anticlockwise seen from above, so
the model faces the viewer, then the viewer's left (view N/4), then away. The camera and the lights turn together:
every view is lit the same way on screen. The frame is fitted to a cylinder round everything the model reaches in
every frame of every action it has, so all views, frames and actions of one model share one scale and one ground point.
Without an action, the pose is the one the file opens in.
"""
import json, math, sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

job_path, out = sys.argv[sys.argv.index("--") + 1:][:2]
job = json.load(open(job_path))
for o in list(bpy.data.objects):  # the startup scene's cube, camera and light
    bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=job["model"])
sc = bpy.context.scene
for o in [o for o in sc.objects if o.type in ("CAMERA", "LIGHT")]:  # the file's own
    bpy.data.objects.remove(o)
animated = [o for o in sc.objects if o.animation_data]
actions = sorted(a.name for a in bpy.data.actions)
opening = {o.name: o.animation_data.action for o in animated}  # the pose the file opens in, for a still


def use(act):
    """Play only this action (None: the one the file opens with)."""
    for o in animated:
        ad = o.animation_data
        for t in ad.nla_tracks:
            t.mute = True
        ad.action = act or opening[o.name]
        if ad.action and getattr(ad, "action_suitable_slots", None):  # Blender 4.4+: a slot per object it drives
            ad.action_slot = ad.action_suitable_slots[0]


def span(act):
    """The frame times to render at job fps (a loop: its last frame is its first again), and the ms of each."""
    if not act:
        return [sc.frame_start], 0
    s, e = act.frame_range
    n = max(1, round((e - s) / sc.render.fps * job["fps"]))
    return [s + k * (e - s) / n for k in range(n)], round((e - s) / n / sc.render.fps * 1000)


def at(f):
    sc.frame_set(int(f), subframe=f - int(f))


act = None
if job.get("action"):
    act = next((a for a in bpy.data.actions if a.name.lower() == job["action"].lower()), None) or \
        next((a for a in bpy.data.actions if a.name.lower().startswith(job["action"].lower())), None)
    if not act:
        sys.exit(f"turn: no action {job['action']!r} in the model; it has: {', '.join(actions) or 'none'}")

# fitted to every action, not just this one: stills, Walk and Run of one model come out at one scale and ground
meshes, corners = [o for o in sc.objects if o.type == "MESH"], []
for each in [None] + list(bpy.data.actions):
    use(each)
    for f in span(each)[0]:
        at(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in meshes:
            e = o.evaluated_get(dg)
            corners += [e.matrix_world @ Vector(c) for c in e.bound_box]
use(act)
times, ms = span(act)
n = len(times)
cx, cy = (min(c.x for c in corners) + max(c.x for c in corners)) / 2, (min(c.y for c in corners) + max(c.y for c in corners)) / 2
z0, z1 = min(c.z for c in corners), max(c.z for c in corners)
r = max(math.hypot(c.x - cx, c.y - cy) for c in corners)
a = math.radians(job["angle"])

rig = bpy.data.objects.new("rig", None)
sc.collection.objects.link(rig)
rig.location = (cx, cy, (z0 + z1) / 2)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
cam.parent, sc.camera = rig, cam
R = math.hypot(r, (z1 - z0) / 2)
if job["ortho"]:
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.04 * max(2 * r, (z1 - z0) * math.cos(a) + 2 * r * math.sin(a))
    dist = 3 * R
else:
    dist = 1.04 * R / math.sin(cam.data.angle / 2)
cam.data.clip_start, cam.data.clip_end = dist / 1000, dist * 10
cam.location = (0, -dist * math.cos(a), dist * math.sin(a))
cam.rotation_euler = (-cam.location).to_track_quat("-Z", "Y").to_euler()
for name, energy, rot in (("key", 3.0, (50, 0, -35)), ("fill", 0.8, (60, 0, 140))):  # key from the viewer's upper left
    sun = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
    sun.data.energy = energy
    sun.rotation_euler = Euler([math.radians(v) for v in rot])
    sun.parent = rig
    sc.collection.objects.link(sun)
world = bpy.data.worlds.new("ambient")
world.color = (0.35, 0.35, 0.35)  # ambient light; not seen, the background is transparent
sc.world = world

for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
    try:
        sc.render.engine = engine
        break
    except TypeError:
        continue
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = job["size"]
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"  # the material's colours as they are, not filmic

for v in range(job["views"]):
    rig.rotation_euler = (0, 0, 2 * math.pi * v / job["views"])
    for k, f in enumerate(times):
        at(f)
        sc.render.filepath = f"{out}/v{v}_f{k}.png"
        bpy.ops.render.render(write_still=True)
bpy.context.view_layer.update()
g = world_to_camera_view(sc, cam, Vector((cx, cy, z0)))  # on the axis the rig turns round: every view
json.dump({"frames": n, "ms": ms, "actions": actions, "engine": sc.render.engine, "ground": [round(g.x, 4), round(1 - g.y, 4)]}, open(f"{out}/result.json", "w"))
