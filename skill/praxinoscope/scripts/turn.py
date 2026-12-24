"""Render a glTF model as sprites with Blender: N views round it, one camera and light rig for all of them, a
transparent background, and the frames of an action. Knows nothing of Praxinoscope's files; prax.py's turn runs it:

    blender -b --factory-startup -P turn.py -- JOB.json OUTDIR

JOB: {"model": path, "views": 8, "angle": 30, "ortho": true, "size": 512, "action": "Walk" or null, "fps": 12,
"light": "soft" | "studio" | "flat", "exposure": 0}. light: studio is a strong key from the upper left and a dim
ambient; soft is a bright even ambient with a gentle key; flat shows each surface's base colour as it is, unlit.
exposure is in stops, for textures darker than the picture they came from. The view transform is Standard.
Writes OUTDIR/v<view>_f<frame>.png and OUTDIR/result.json: {"frames", "ms", "actions", "engine", "ground"}; ground is
where the floor under the model's middle is in the picture (0-1 from the top left), the same in every view.
View 0 looks at the model's front (glTF +Z); view i has the camera moved i*360/N anticlockwise seen from above, so
the model faces the viewer, then the viewer's left (view N/4), then away. The camera and the lights turn together:
every view is lit the same way on screen. The frame is fitted to a cylinder round everything the model reaches in
every frame of every action it has, so all views, frames and actions of one model share one scale and one ground point.
An action may move objects (an armature, a transform) or a mesh's shape keys (glTF morph targets); both play.
Without an action, the pose is the one the file opens in.
"""
import json, math, sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

job_path, out = sys.argv[sys.argv.index("--") + 1:][:2]
job = json.load(open(job_path))
bpy.ops.wm.read_factory_settings(use_empty=True)  # a clean empty scene, whatever the startup file has
try:
    bpy.ops.import_scene.gltf(filepath=job["model"])
except RuntimeError as e:
    sys.exit(f"turn: Blender could not import {job['model']}: {e}")
sc = bpy.context.scene
for o in [o for o in sc.objects if o.type in ("CAMERA", "LIGHT")]:  # the file's own
    bpy.data.objects.remove(o)
# what an action can drive: objects (transforms, armatures) and a mesh's shape keys (morph targets in glTF)
keys = {o.data.shape_keys.as_pointer(): (o.data.shape_keys, o.name) for o in sc.objects
        if o.type == "MESH" and o.data.shape_keys and o.data.shape_keys.animation_data}
owners = [(o, o.name) for o in sc.objects if o.animation_data] + list(keys.values())  # shape keys go by their mesh's name
animated = [o for o, _ in owners]
actions = sorted(a.name for a in bpy.data.actions)
opening = [o.animation_data.action for o in animated]  # the pose the file opens in, for a still
opening_slot = [getattr(getattr(o.animation_data, "action_slot", None), "identifier", None) for o in animated]


def fits(owner, act):
    """Whether the action can drive this owner: Blender 4.4+ by its slots, before that by its id_root."""
    if hasattr(act, "slots"):
        return any(s.target_id_type in (owner.id_type, "UNSPECIFIED") for s in act.slots)
    return act.id_root == owner.id_type


def pose_of(o):
    """What an action can have moved on this owner: the object's and its bones' transforms, or the shape key values."""
    if o.id_type == "KEY":
        return [k.value for k in o.key_blocks]
    return [o.matrix_basis.copy()] + [b.matrix_basis.copy() for b in (o.pose.bones if o.pose else [])]


def set_pose(o, p):
    if o.id_type == "KEY":
        for k, v in zip(o.key_blocks, p):
            k.value = v
    else:
        o.matrix_basis = p[0]
        for b, m in zip(o.pose.bones if o.pose else [], p[1:]):
            b.matrix_basis = m


still = None  # each owner's pose in the still, set below


def use(act):
    """Play only this action (None: the one the file opens with) on every owner it fits; the others keep the still's
    pose (with no action they would keep whatever the last frame looked at left them in)."""
    for i, (o, first) in enumerate(zip(animated, opening)):
        if still:  # also with an action: it may move only some of what the last one moved
            set_pose(o, still[i])
        ad = o.animation_data
        for t in ad.nla_tracks:
            t.mute = True
        want = act or first
        ad.action = want if want and fits(o, want) else None
        slots = getattr(ad, "action_suitable_slots", None) if ad.action else None
        if slots:  # Blender 4.4+: one action holds a slot per thing it drives: only this one's own plays here, as the
            # file opened with it or the importer put it in its NLA strips, else by name (OB<object>, KE<the mesh
            # object>; a Key's own name is "Key.001"), else a slot made for no one in particular
            mine = [st.action_slot.identifier for t in ad.nla_tracks for st in t.strips
                    if st.action == ad.action and getattr(st, "action_slot", None)]
            mine += [opening_slot[i]] if ad.action == first else []
            slot = next((s for s in slots if s.identifier in mine), None) or \
                next((s for s in slots if s.identifier[2:] == owners[i][1]), None) or \
                next((s for s in slots if s.target_id_type == "UNSPECIFIED"), None)
            if slot:
                ad.action_slot = slot
            else:  # another mesh's action (a slot of the same kind, but not for this one): it rests
                ad.action = None


def span(act):
    """The frame times to render at job fps (a loop: its last frame is its first again), and the ms of each."""
    if not act:
        return [sc.frame_start], 0
    s, e = act.frame_range
    if e <= s:  # one key frame: a pose
        return [s], round(1000 / job["fps"])
    n = max(1, round((e - s) / sc.render.fps * job["fps"]))
    return [s + k * (e - s) / n for k in range(n)], round((e - s) / n / sc.render.fps * 1000)


def at(f):
    sc.frame_set(int(f), subframe=f - int(f))


act = None
if job.get("action"):
    named = [a for a in bpy.data.actions if a.name.lower() == job["action"].lower()][:1] or \
        [a for a in bpy.data.actions if a.name.lower().startswith(job["action"].lower())]
    if len(named) > 1:
        sys.exit(f"turn: {job['action']!r} could be {', '.join(sorted(a.name for a in named))}: give the whole name")
    act = named[0] if named else None
    if not act:
        sys.exit(f"turn: no action {job['action']!r} in the model; it has: {', '.join(actions) or 'none'}")

use(None)
at(sc.frame_start)
still = [pose_of(o) for o in animated]

# fitted to every action, not just this one: stills, Walk and Run of one model come out at one scale and ground
meshes, corners = [o for o in sc.objects if o.type == "MESH"], []
if not meshes:
    sys.exit(f"turn: no mesh in {job['model']}; its objects: {', '.join(o.name for o in sc.objects) or 'none'}")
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
# sun W/m2 of the key (the viewer's upper left) and the fill (opposite), and the world's even ambient light
key, fill, ambient = {"studio": (3.0, 0.8, 0.35), "soft": (0.8, 0.3, 1.0), "flat": (0, 0, 0)}[job.get("light", "soft")]
for name, energy, rot in (("key", key, (50, 0, -35)), ("fill", fill, (60, 0, 140))):
    sun = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
    sun.data.energy = energy
    sun.rotation_euler = Euler([math.radians(v) for v in rot])
    sun.parent = rig
    sc.collection.objects.link(sun)


def ambient_world(level):
    """A world whose nodes light the scene evenly (world.color does not, since 5.0); not seen."""
    world = bpy.data.worlds.new("ambient")
    if world.node_tree is None:  # before 5.0 a new world has no nodes until use_nodes is set (deprecated since 5.0)
        world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (level, level, level, 1)
    return world


sc.world = ambient_world(ambient)


def unlit(mat):
    """The surface becomes an emission of whatever feeds Principled's Base Color (and its alpha): with Standard and
    exposure 0 the picture's pixels are the texture's."""
    nt = mat.node_tree
    bsdf, out = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None), nt.get_output_node("ALL")
    if not (bsdf and out):
        return  # not a glTF PBR material (already unlit, or something else): left as it is
    em, base = nt.nodes.new("ShaderNodeEmission"), bsdf.inputs["Base Color"]
    if base.links:
        nt.links.new(base.links[0].from_socket, em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = base.default_value
    alpha, surface = bsdf.inputs["Alpha"], em.outputs[0]
    if alpha.links or alpha.default_value < 1:
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        nt.links.new(surface, mix.inputs[2])
        if alpha.links:
            nt.links.new(alpha.links[0].from_socket, mix.inputs[0])
        else:
            mix.inputs[0].default_value = alpha.default_value
        surface = mix.outputs[0]
    nt.links.new(surface, out.inputs["Surface"])


if job.get("light") == "flat":
    for mat in {s.material for o in meshes for s in o.material_slots if s.material and s.material.node_tree}:
        unlit(mat)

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
sc.view_settings.view_transform = "Standard"  # the material's colours as they are; AgX greys and darkens them
sc.view_settings.exposure = job.get("exposure", 0)

for v in range(job["views"]):
    rig.rotation_euler = (0, 0, 2 * math.pi * v / job["views"])
    for k, f in enumerate(times):
        at(f)
        sc.render.filepath = f"{out}/v{v}_f{k}.png"
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError as e:
            sys.exit(f"turn: rendering view {v} frame {k} ({sc.render.engine}) failed: {e}")
bpy.context.view_layer.update()
g = world_to_camera_view(sc, cam, Vector((cx, cy, z0)))  # on the axis the rig turns round: every view
json.dump({"frames": n, "ms": ms, "actions": actions, "engine": sc.render.engine, "ground": [round(g.x, 4), round(1 - g.y, 4)]}, open(f"{out}/result.json", "w"))
