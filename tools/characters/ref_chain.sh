#!/bin/zsh
# Reference/benchmark chain for an externally generated character GLB:
# turntable (as delivered) -> auto-rig (decimate to budget) -> animate -> validate -> turntable (game version).
# usage: ref_chain.sh in.glb out_dir [height_m] [tri_budget]
set -u
IN=$1 O=$2 H=${3:-1.72} T=${4:-40000}
mkdir -p $O
W=(${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender} --background --factory-startup --python-exit-code 1 --python tools/blender/run_script.py --)
$W tools/blender/turntable.py $IN $O/tt_ref 8 texture > $O/tt_ref.log 2>&1; echo "turntable ref $?"
t=$(date +%s); $W tools/blender/autorig_humanoid.py $IN $O/rigged.glb $O/rig.json $H $T > $O/rig.log 2>&1; echo "rig $? $(( $(date +%s)-t )) s"
[[ -f $O/rigged.glb ]] || { tail -3 $O/rig.log; exit 1; }
$W tools/blender/animate_humanoid.py $O/rigged.glb $O/animated.glb > $O/anim.log 2>&1; echo "animate $?"
$W tools/assets/validate_asset.py $O/animated.glb character $O/validate.json > $O/val.log 2>&1; echo "validate $?"; tail -1 $O/val.log
$W tools/blender/turntable.py $O/animated.glb $O/tt_game 8 texture > $O/tt_game.log 2>&1; echo "turntable game $?"
