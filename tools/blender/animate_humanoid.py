"""Add basic procedural animations (idle, run, jump, fall, spin) to any humanoid
GLB, matching bones by name (VRoid J_Bip_*, Rigify-style, Mixamo).
python animate_humanoid.py <in.glb> <out.glb> [arm_down_deg=52]
arm_down_deg: how far the arms hang below horizontal in the base pose (90 = straight down). Lower values
keep the hands clear of wide hips/skirts; tools/blender/motion_check.py measures arm-body penetration.

Rotations are authored around world axes (character faces -Y, Z up) and
converted to each bone's rest space, so they work whatever the bone roll is.
"""
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, out = Path(args[0]), Path(args[1])
ARM_DOWN_DEG = float(args[2]) if len(args) > 2 else 52.0  # 72 clipped 32% of arm verts into the body (walk), 52 ~ shoulder floor
FPS = 30

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = FPS
bpy.ops.import_scene.gltf(filepath=str(src))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for pb in arm.pose.bones:
    pb.custom_shape = None
for o in list(bpy.data.objects):  # importer bone display shapes
    if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers) and o.parent is None and len(o.data.vertices) < 100:
        bpy.data.objects.remove(o)

ROLES = {
    "hips": ["hips", "pelvis"], "spine": ["spine"], "chest": ["chest", "spine1", "upperchest"],
    "head": ["head"], "upperarm": ["upperarm", "upper_arm", "arm"], "forearm": ["lowerarm", "forearm"],
    "thigh": ["upperleg", "upleg", "thigh"], "shin": ["lowerleg", "shin", "calf", "leg"],
}


def side_of(name):
    n = name.lower()
    if re.search(r"(^|[._\s])(l|left)($|[._\s])", n) or "_l_" in n or n.startswith("left") or "bip_l" in n:
        return "L"
    if re.search(r"(^|[._\s])(r|right)($|[._\s])", n) or "_r_" in n or n.startswith("right") or "bip_r" in n:
        return "R"
    return "C"


def find(role, side="C"):
    best = None
    for b in arm.pose.bones:
        flat = b.name.lower().replace("j_bip_", "").replace("mixamorig:", "")
        flat = re.sub(r"[._\s]", "", flat)
        flat = re.sub(r"(left|right)", "", flat)
        flat = re.sub(r"\d+$", "", flat)  # "head 1" -> "head"
        if side_of(b.name) != side and side != "C":
            continue
        for key in ROLES[role]:
            k = key.replace("_", "")
            core = re.sub(r"^[lrc]", "", flat) if flat[:1] in "lrc" and flat[1:].startswith(k) else flat
            core = re.sub(r"[lr]$", "", core)
            if core == k and (best is None or len(b.name) < len(best.name)):
                best = b
    return best


B = {"hips": find("hips"), "spine": find("spine"), "chest": find("chest"), "head": find("head")}
for s in "LR":
    for r in ("upperarm", "forearm", "thigh", "shin"):
        B[r + s] = find(r, s)
missing = [k for k, v in B.items() if v is None and k != "chest"]
print("bones:", {k: (v.name if v else None) for k, v in B.items()})
if missing:
    print("missing bones:", missing)
    sys.exit(1)

W = arm.matrix_world.to_3x3()
X, Y, Z = (W.inverted() @ Vector(a) for a in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def set_rot(pb, R, frame):
    M = pb.bone.matrix_local.to_3x3()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (M.inverted() @ R @ M).to_quaternion()
    pb.keyframe_insert("rotation_quaternion", frame=frame)


def set_loc(pb, up, frame):
    M = pb.bone.matrix_local.to_3x3()
    pb.location = M.inverted() @ (Z * up)
    pb.keyframe_insert("location", frame=frame)


# Arms down to the sides (about the forward axis). The rest pose may be a T-pose
# (arms level) or an A-pose (arms already lowered), so measure the rest droop.
def _droop(pb):
    d = arm.matrix_world.to_3x3() @ (pb.bone.tail_local - pb.bone.head_local)
    return math.degrees(math.atan2(-d.z, abs(d.x))) if abs(d.x) > 1e-6 else 90.0


ARMS_DOWN = {"L": rot(Y, ARM_DOWN_DEG - _droop(B["upperarmL"])), "R": rot(Y, -(ARM_DOWN_DEG - _droop(B["upperarmR"])))}
print("rest arm droop (deg):", round(_droop(B["upperarmL"]), 1), round(_droop(B["upperarmR"]), 1))


# Legs: image-to-3D characters stand legs-apart (A-pose), which read as a wide, odd stance in idle/walk
# (owner, 2026-12-16). Rotate each thigh in so the foot sits STANCE_KEEP of its rest splay from under the hip.
STANCE_KEEP = 0.3
def _splay(side):
    th, sh = B["thigh" + side], B["shin" + side]
    W3 = arm.matrix_world.to_3x3()
    d = W3 @ (sh.bone.tail_local - th.bone.head_local)
    return math.degrees(math.atan2(abs(d.x), max(-d.z, 1e-6)))
LEGS_IN = {"L": rot(Y, _splay("L") * (1 - STANCE_KEEP)), "R": rot(Y, -_splay("R") * (1 - STANCE_KEEP))}
print("rest leg splay (deg):", round(_splay("L"), 1), round(_splay("R"), 1))


def pose(frame, legs=(0, 0), knees=(0, 0), arms=(0, 0), elbows=(0, 0), lean=0, bob=0, twist=0, head=0):
    for pb in arm.pose.bones:  # reset everything we don't drive
        pb.rotation_mode = "QUATERNION"
    set_loc(B["hips"], bob, frame)
    set_rot(B["hips"], rot(Z, twist), frame)
    set_rot(B["spine"], rot(X, lean), frame)
    set_rot(B["head"], rot(X, head), frame)
    for i, s in enumerate("LR"):
        set_rot(B["thigh" + s], rot(X, legs[i]) @ LEGS_IN[s], frame)
        set_rot(B["shin" + s], rot(X, knees[i]), frame)
        set_rot(B["upperarm" + s], rot(X, arms[i]) @ ARMS_DOWN[s], frame)
        set_rot(B["forearm" + s], rot(X, elbows[i]), frame)


# Ground contact: after posing a frame, move the hips so the lowest foot point is where it is at rest.
# The walk/run/idle swung a toe up to 12 cm through the floor (motion test, 2026-12-16).
GROUNDED = {"idle", "walk", "run", "spin"}
FEET = [pb for pb in arm.pose.bones if re.search(r"foot|toe|ankle", pb.name, re.I)]


def _foot_min():
    bpy.context.view_layer.update()
    W = arm.matrix_world
    return min(min((W @ pb.head).z, (W @ pb.tail).z) for pb in FEET)


def _ground(frame):
    if not FEET:
        return
    hips = B["hips"]
    bpy.context.scene.frame_set(frame)
    drop = _foot_min() - REST_FOOT_Z
    if abs(drop) > 1e-4:
        up = (arm.matrix_world.to_3x3() @ (hips.bone.matrix_local.to_3x3() @ hips.location)).z
        set_loc(hips, up - drop, frame)


S = lambda t, ph=0.0: math.sin(2 * math.pi * (t + ph))
# Secondary motion: learned rigs (SkinTokens) add hair/skirt chains (named hair.NN / extra.* by name_skeleton.py).
# Each link swings a little behind its parent (phase lag down the chain), so the tips whip. (amp deg, drag deg, sideways deg)
HAIR = [pb for pb in arm.pose.bones if re.match(r"(hair|extra)\.", pb.name)]
HAIR_MOTION = {"idle": (1.5, 0, 0), "walk": (4, 3, 2), "run": (7, 12, 3), "jump": (2, -10, 0), "fall": (3, -18, 0), "spin": (3, 4, 14)}
_depth = {}
for pb in HAIR:
    d, q = 0, pb
    while q.parent is not None and q.parent in HAIR:
        d, q = d + 1, q.parent
    _depth[pb.name] = d


def _hair(name, frame, t):
    amp, drag, side = HAIR_MOTION.get(name, (0, 0, 0))
    for pb in HAIR:
        k = _depth[pb.name]
        lag = 0.07 * (k + 1)
        set_rot(pb, rot(X, (amp * S(t, -lag) + drag / max(1, len(HAIR) // 3)) * (0.5 + 0.15 * k)) @
                rot(Y, side * S(t, 0.25 - lag) * 0.3), frame)


def action(name, frames, fn):
    act = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = act
    for f in range(frames + 1):
        fn(f, f / frames)
        if HAIR:
            _hair(name, f, f / frames)
        if name in GROUNDED:
            _ground(f)
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, act)
    arm.animation_data.action = None


REST_FOOT_Z = _foot_min() if FEET else 0.0
print("feet bones:", [pb.name for pb in FEET], "rest foot z:", round(REST_FOOT_Z, 3))
action("idle", 60, lambda f, t: pose(f, arms=(4 * S(t), 4 * S(t)), elbows=(-8, -8), lean=1.5 * S(t), bob=0.008 * S(t), head=-1.5 * S(t)))
action("run", 18, lambda f, t: pose(f, legs=(-38 * S(t), 38 * S(t)), knees=(35 + 35 * S(t, 0.25), 35 - 35 * S(t, 0.25)),
                                     arms=(35 * S(t), -35 * S(t)), elbows=(-70, -70), lean=-12, bob=0.035 * abs(S(t)) - 0.02))
# Walk (look test, 2026-12-15): a relaxed 1.2 s stride with a little hip sway. Not used by gameplay yet.
action("walk", 36, lambda f, t: pose(f, legs=(-22 * S(t), 22 * S(t)), knees=(12 + 14 * S(t, 0.25), 12 - 14 * S(t, 0.25)),
                                      arms=(16 * S(t), -16 * S(t)), elbows=(-14, -14), lean=-2, twist=5 * S(t),
                                      bob=0.012 * abs(S(t)) - 0.006, head=1.0 * S(t, 0.5)))
action("jump", 6, lambda f, t: pose(f, legs=(-30, -10), knees=(60, 40), arms=(-60, -60), elbows=(-40, -40), lean=-6))
action("fall", 6, lambda f, t: pose(f, legs=(-15, 10), knees=(30, 20), arms=(-100, -100), elbows=(-20, -20), lean=4))
action("spin", 14, lambda f, t: pose(f, legs=(-10, 10), knees=(20, 20), arms=(-20, -20), elbows=(-10, -10), twist=360 * t))
bpy.context.scene.frame_end = 60
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_animation_mode="NLA_TRACKS")
print("exported", out)
