#!/bin/zsh
# One calibration iteration: measure -> build -> render with the reference framing -> compare.
# usage: tools/calibration/iterate.sh REF_DIR DESIGN.json RUN_DIR
set -e
REF=$1; DESIGN=$2; RUN=$3
B=(${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender} --background --factory-startup --python-exit-code 1 --python)
PY=${0:A:h}/../local_ai/.venvs/images/bin/python
T=${0:A:h}
mkdir -p $RUN; cp $DESIGN $RUN/design.json
$PY -I $T/measure.py $DESIGN $REF/views $RUN/rings.json
"${B[@]}" $T/build_loft.py -- $RUN/rings.json $RUN/build | grep -E "BUILT|Error"
MODEL=$RUN/build/model.glb
if [[ -z "$NO_PAINT" ]]; then
  "${B[@]}" $T/project_bake.py -- $RUN/build/model.blend $REF/views $RUN/paint ${=BAKE_ARGS} | grep -E "BAKED|Error"
  MODEL=$RUN/paint/model.glb
fi
"${B[@]}" $T/render_views.py -- $MODEL $RUN/views $REF/views/config.json | grep -E "RENDERED|Error"
$PY -I $T/compare.py $REF/views $RUN/views $RUN/compare --label ${RUN:t}
