# Independent review: Neon Heroines AI asset pipeline

Reviewed 16 December 2026, public `main` at [`2c734433a10484346df34ecd6de393d11ddb3bd0`](https://github.com/uncleanisrad-gif/neonbabes/tree/2c734433a10484346df34ecd6de393d11ddb3bd0). Evidence: the review brief, project rules, overnight log, relevant source and all 13 supplied review images. I did not execute Blender, Godot, inference or the proposed patches. Timings and runtime outcomes below are reported evidence, not measurements I independently reproduced. This is one review document; the diffs are proposals, not repository changes.

**The pipeline currently produces experiments, not production-ready 3D assets. Your criticism is justified.** The strongest work is concept selection and getting difficult software to run on the Mac. The weakest work is the transition from an attractive image to an editable, consistently textured, deformable character. More downloads, more concepts and more successful exports will not resolve that transition by themselves.

Several failures are self-inflicted: destructive mesh processing, front-projected colour pretending to be complete texturing, uncalibrated rig rankings, dropped material channels and success flags that mean different things in different scripts. Others are genuine limitations of reconstructing an animation-ready character from one drawing. Fix the former before spending more time evaluating the latter.

**CRITICAL — `tools/characters/make_heroine.py::plan`, `tools/blender/autorig_humanoid.py`: the pipeline has no authored character structure to preserve.**

The production assumption is essentially “generate a dressed statue, simplify it, infer a skeleton, attach weights, animate.” That can produce an animated object. It does not reliably produce a good playable heroine.

The rigger joins meshes, discards shape keys and existing modifiers, estimates anatomy from horizontal slices, and substitutes proportions when the legs disappear into clothing. Its shoulder fallback cannot distinguish anatomy from sleeves; the largest proxy island cannot reliably represent layered clothing, detached hair and accessories. Positive weights on every vertex prove neither anatomical correctness nor usable deformation.

The approved clay image, **10**, is genuinely the most promising supplied character geometry: recognizable silhouette, substantial form and readable clothing. It still has rough hair channels and unresolved face/hand detail. Approval of that clay shape is not approval of proportions, materials or animation. The biker/ninja frames, **04–05**, show a working deformation experiment, but soft merged forms and broad colour masses—not evidence of a finished character. The street shots are too distant to establish elbow or hand quality.

**Recommendation:** build one reusable, original character asset with explicit body, eyes/face, hair, garment and rigid accessory parts; stable topology around shoulders/hips/knees; a canonical skeleton; and deliberately assigned material regions. Use generated geometry as reference or a source for selected parts. Do not require the generator to reinvent anatomy, topology, clothing structure and the rig on every run.

**Owner decision updated 16 December 2026:** third-party templates are now explicitly authorized to substantially shorten trial and error. This supersedes the earlier rejection recorded in `docs/CHARACTER_PIPELINE.md`. Use a suitable licensed anime topology/rig template as the preferred starting point and adapt it to the approved character designs. Do not ask again whether templates are permitted. Existing cost constraints still apply; this authorization does not itself authorize purchases. The intended acceleration is a goal, not a measured or guaranteed exponential speedup. I still cannot promise unattended PS2-quality output on the current evidence.

No small diff can supply that missing asset structure. It is the highest-priority production decision.

**CRITICAL — `tools/characters/rig_tournament.py::main/finish/score`: “best” currently means least bad, and stale files can be accepted.**

At lines 107–109 the script chooses the lowest numerical score and writes `best_game.glb`. There is no absolute quality threshold, no `validate_asset.py` call and no Godot check on the final output. A grotesque candidate still wins if the other candidates are worse. The existing 200-arm-vertex check catches one failure mode, but is dependent on tessellation and does not prove both arms work.

There is also a concrete correctness bug: the output directory is reusable, and the SkinTokens stage checks whether `st_raw.glb` exists without checking that subprocess's return code. A failed rerun can reuse an old rig. The final texture-downscale call's success is ignored too.

Minimum containment patch:

```diff
--- a/tools/characters/rig_tournament.py
+++ b/tools/characters/rig_tournament.py
@@ -49,5 +49,5 @@
     a = p.parse_args()
     src, out = Path(a.src).resolve(), Path(a.out).resolve()
-    out.mkdir(parents=True, exist_ok=True)
+    out.mkdir(parents=True, exist_ok=False)  # one immutable experiment directory
     res, t0 = {"input": str(src), "candidates": {}}, time.time()
 
@@ -88,5 +88,5 @@
                            capture_output=True, text=True, env=env)
         (out / "st.log").write_text(r.stdout[-20000:] + r.stderr[-20000:])
-        st_ok = (out / "st_raw.glb").exists() and bl("tools/blender/name_skeleton.py", out / "st_raw.glb",
+        st_ok = r.returncode == 0 and (out / "st_raw.glb").exists() and bl("tools/blender/name_skeleton.py", out / "st_raw.glb",
                                                     out / "st_rig.glb", out / "st_names.json")
     if st_ok:
@@ -107,5 +107,7 @@
     win = min(ok, key=lambda k: ok[k]["score"])
     res["winner"] = win
-    bl("tools/blender/downscale_textures.py", out / f"{win}_anim.glb", out / "best_game.glb", 2048)
+    if not bl("tools/blender/downscale_textures.py", out / f"{win}_anim.glb", out / "best_candidate.glb", 2048):
+        raise RuntimeError("Winning candidate export failed")
+    res["acceptance"] = "unreviewed"
     res["seconds"] = round(time.time() - t0, 1)
     (out / "tournament.json").write_text(json.dumps(res, indent=1))
```

Update callers to the new candidate filename. This patch prevents misleading export/stale-result success; it does **not** make the winner acceptable. Before production promotion, require final Blender and engine checks, calibrated deformation checks and approval tied to the exact asset hash. The one-time benchmark/hero approval should establish reusable standards, not force the owner to operate tools for every asset.

**IMPORTANT — `tools/blender/motion_check.py`, `tools/characters/rig_tournament.py::score`: the quality metric is too easy to improve without improving motion.**

The “arm-in-body percentage” is not a reliable collision percentage:

- `motion_check.py:27` measures only the largest mesh, so separate hands, hair, garments or body parts can be omitted.
- Arm membership is inferred from the weights being evaluated. Incorrect weights can move vertices out of the measured class. A fixed 200-vertex minimum does not solve that circularity.
- The nearest-surface normal test searches only within `0.08` mesh-local units. A point deeply inside a torso can be missed; open clothing shells and inconsistent normals can produce false positives. The units are not guaranteed to be world metres.
- Vertex counts weight densely tessellated regions more heavily. They are not comparable measures of visible surface area across different meshes.
- An edge stretched beyond 2× is a strain diagnostic, not proof that mesh connectivity tore. Existing cracks can also escape an edge-stretch metric entirely.

The log itself exposes the problem: a collapsed-weight candidate scored a false zero; later a visually “clean” character reportedly scored 3.8% “torn.” The undocumented claim that 0.5% reads as clean should be removed until calibrated. Repeating SkinTokens three times would presently optimize an unreliable objective.

Use fixed anatomical regions independent of candidate weights, all relevant skinned meshes, world-space coordinates, area-weighted samples and a defined pose suite. Test on a known-good rig plus deliberately broken fixtures: weights collapsed to hips, one missing arm influence, a hand deep inside the torso, disconnected clothing and a badly stretched skirt. Report penetration, strain, foot sliding and joint coverage separately. Do not invent a replacement acceptance threshold from these images.

Small immediate honesty patch:

```diff
--- a/tools/blender/motion_check.py
+++ b/tools/blender/motion_check.py
@@ -34,4 +34,8 @@
 arm_idx = [i for i, a in enumerate(is_arm) if a]
 report = {"asset": str(src), "arm_vertices": len(arm_idx), "actions": {}}
+report["metric_status"] = "uncalibrated_diagnostic"
+report["scope"] = "largest_mesh_only; weight-derived arm mask; mesh-local distances"
+if not arm_idx:
+    raise RuntimeError("No arm samples: collision quality is unknown, not zero")
 EDGES = [tuple(e.vertices) for e in mesh.data.edges]
 REST = [(mesh.data.vertices[a].co - mesh.data.vertices[b].co).length for a, b in EDGES]
```

**CRITICAL — `tools/blender/reweight.py` and `tools/blender/prep_static.py`: cleanup can erase the structure you need.**

`reweight.py:25–27` keeps the mesh with the most vertices and deletes **every other mesh**, not just bone-display helpers. That can remove eyes, hair, clothes or accessories from a legitimate multipart character. This directly conflicts with the proposed layered StdGEN route. The proxy's largest-island rule is also a heuristic, not an “outer shell” detector: a large garment can win over the body.

Until multipart reweighting exists, fail explicitly instead of deleting valid parts:

```diff
--- a/tools/blender/reweight.py
+++ b/tools/blender/reweight.py
@@ -23,7 +23,9 @@
 bpy.ops.import_scene.gltf(filepath=str(src))
 rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
-body = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
-for o in [o for o in bpy.data.objects if o.type == "MESH" and o is not body]:
-    bpy.data.objects.remove(o, do_unlink=True)
+skinned = [o for o in bpy.data.objects if o.type == "MESH"
+           and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
+if len(skinned) != 1:
+    raise RuntimeError("Multipart reweighting is not implemented; preserve all source parts")
+body = skinned[0]
 names = [b.name for b in rig.data.bones]
 orig = {}
```

Separately, `prep_static.py:58` progressively increases welding distance to force a triangle count. By iteration 7 it reaches **0.8% of the largest dimension**: 2.4 cm on a 3 m object. That can merge deliberately separated panels, clothing layers and thin mechanical details. A polygon budget is not authorization to destroy them. The claim “keeps UVs, so no rebake” also overstates safety: retaining UV coordinates does not guarantee unchanged texture appearance after substantial geometry changes.

Replace that entire `if i >= 3:` block with a stop, not an escalating destructive fallback:

```diff
--- a/tools/blender/prep_static.py
+++ b/tools/blender/prep_static.py
@@ -57,12 +57,5 @@
         break
     if i >= 3:
-        # Still stuck: many tiny separate shells/cracks block collapse. Weld at a growing distance
-        # (0.05%, 0.1%, 0.2% ... of the object size) so they can merge, then collapse again.
-        d = diag * 0.0005 * 2 ** (i - 3)
-        bpy.ops.object.mode_set(mode="EDIT")
-        bpy.ops.mesh.select_all(action="SELECT")
-        bpy.ops.mesh.remove_doubles(threshold=d)
-        bpy.ops.object.mode_set(mode="OBJECT")
-        welds.append(round(d, 5))
+        raise RuntimeError("Budget reduction stalled; use part-aware simplification or a separate bake candidate")
     m = obj.modifiers.new("dec", "DECIMATE")
     m.ratio = opt["--tris"] * 0.98 / n
```

Preserve the high-resolution source and compare intermediate silhouettes. Voxel remeshing plus baking is a useful static-asset experiment, but it is not deformation-aware retopology and will not restore detail already lost from the low mesh's silhouette.

**IMPORTANT — `tools/blender/flat_texture.py` and `tools/assets/asset_suite.py`: front projection is being asked to solve material understanding.**

`flat_texture.py` fits image bounds to mesh bounds, samples colours per face, propagates labels through adjacency, defaults unseen components to region 0, and repeatedly merges small regions. It cannot know that two similarly coloured areas are different materials, that a dark patch is painted shadow, or that the back of a machine differs from its front. Small intentional details can disappear in the 0.4%-of-faces island cleanup. “Top 13% of height” is not a face segmentation algorithm.

The evidence is unusually clear. In **08**, the cone's white band has jagged triangle-shaped boundaries; the phone booth and ticket gate have large erroneous patches. In **09**, the AC grille becomes a tangled recessed form, the bin loses its graphic, and hard edges become irregular. These are not merely insufficient polygon counts. More triangles or a stronger toon shader cannot repair incorrect material regions and invented geometry.

Disable automatic back mirroring; keep it only for explicitly approved symmetric assets:

```diff
--- a/tools/assets/asset_suite.py
+++ b/tools/assets/asset_suite.py
@@ -138,5 +138,5 @@
         args = [shape, rgba, d / "asset.glb", d / "flat.json", "--tris", tris, "--colors", a.get("colors", 6)]
         args += ["--face-texture"] if a["category"] == "character" else []
-        args += ["--mirror-back"] if a.get("mirror_back", a["category"] != "character") else []
+        args += ["--mirror-back"] if a.get("mirror_back", False) else []
         args += ["--height", a["height"]] if "height" in a else ["--longest", a.get("longest", 1.0)]
         _, r["seconds"]["texture"] = blender(ROOT / "tools/blender/flat_texture.py", *args, log=d / "flat.log")
```

That only removes a bad default. Replace the production approach with named material regions, a proper UV layout and view-aware projection/baking with coverage reported for front, sides and back. Unseen areas must be marked unknown, not silently coloured as if solved. Keep deliberate eyes, mouth and graphic details in textures; “flat colour” should not mean erasing all authored detail.

For cones, crates, signs, bins and modular architecture, use parametric Blender construction and designed textures/decals. The **6,000-triangle cone taking 265.2 seconds in image 08** is the clearest example of wasted effort. Scripted construction is appropriate for these props and does not imply blocky final heroines.

**IMPORTANT — `tools/characters/turnaround.py`, `stdgen_online.py`, `trellis2_shape.py`: the approved bridge is promising, but it is not yet consistent multi-view reconstruction.**

Image **03** improves pose and separates the arms, while retaining recognizable hair and outfit cues. It also changes apparent face/body proportions and keeps strong painted highlights and folds. It is a useful candidate reference, not demonstrated de-lit albedo or a verified 3D result. The brief's explanation that ink/shading causes the failures is plausible, but not isolated experimentally: masks, viewpoint, geometry simplification, projection and materials also changed between runs.

`turnaround.py` sends the original concept separately for front, side and back. A repeated seed does not establish cross-view geometry or costume consistency. No camera calibration, landmark consistency check or agreed unseen design is recorded. `trellis2_shape.py` loops over images to generate separate models; it does not fuse them. `make_heroine.py` still runs single-image Hunyuan followed by the rejected paint route. There is no integrated “approved views → one reconstruction” adapter in these entry points.

Test one selected concept, not nine views across three characters before seeing whether one set agrees. Keep pose, camera height/scale, head size, garment seams, slit side and accessories consistent. An asymmetric dress is particularly unforgiving. Pass the set to a backend's actual supported multi-view interface; do not call a single-image loop multi-view.

StdGEN is relevant because its documented method explicitly targets decomposed character parts and multi-view generation. That is a reason to test it, not evidence that the whole stack runs well on this Mac. Preserve its parts if it works. [StdGEN project](https://stdgen.github.io/).

There is a separate resume bug: `turnaround.py` skips existing PNGs by filename even when the source, seed or settings changed; its new results list can then omit the reused evidence. `trellis2_shape.py` can accept an existing `shape.glb` when a rerun exits zero without rewriting it. For this small experiment, fresh directories are safer than an incomplete cache:

```diff
--- a/tools/characters/turnaround.py
+++ b/tools/characters/turnaround.py
@@ -41,4 +41,5 @@
     a = ap.parse_args()
     out = Path(a.out).resolve()
+    out.mkdir(parents=True, exist_ok=False)
     results = []
     env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
--- a/tools/characters/trellis2_shape.py
+++ b/tools/characters/trellis2_shape.py
@@ -47,5 +47,5 @@
         stem = img.parent.name if img.stem in ("apose", "front", "concept") else img.stem
         d = Path(a.out).resolve() / stem
-        d.mkdir(parents=True, exist_ok=True)
+        d.mkdir(parents=True, exist_ok=False)
         rgba = d / "rgba.png"
         res = {"input": str(img), "pipeline": a.pipeline, "seed": a.seed, "texture": a.texture}
```

Later resume support should key outputs by input hash, exact model/configuration and successful completion—not file presence.

**IMPORTANT — `scripts/toon_materials.gd::apply`, `shaders/toon*.gdshader`: engine conversion discards work from the material pipeline.**

The converter copies base colour and albedo texture, then replaces the imported material. It drops normal maps, source emission, transparency/cutout settings and source culling behaviour. The shader never reads the normal map baked by `bake_static.py --normal`. It emits its own rim light, not the source material's luminous regions. This is a direct code defect, regardless of which generator produced the asset.

The logged neon-sign failure has **two** layers: flat texturing does not create emission, and the engine adapter would discard source emission even if it existed. Fixing only one will not solve the chain. Roughness/metalness may be intentionally stylized away; normal, alpha and semantic emission handling require explicit decisions per material.

Conservative interim patch: preserve feature-bearing imported materials until a tested toon adapter supports them:

```diff
--- a/scripts/toon_materials.gd
+++ b/scripts/toon_materials.gd
@@ -16,4 +16,7 @@
 		for i in mi.mesh.get_surface_count():
 			var src := mi.mesh.surface_get_material(i) as BaseMaterial3D
+			if src and (src.normal_enabled or src.emission_enabled or src.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED):
+				mi.set_surface_override_material(i, src)
+				continue  # temporary fidelity path until the toon adapter supports these channels
 			var name := src.resource_name if src else ""
 			var mat := ShaderMaterial.new()
```

This deliberately produces mixed shading as a diagnostic; it is not the finished art solution. The actual adapter should map supported channels, choose cutout versus opaque rendering explicitly, preserve intended two-sided surfaces, and use separate face/body/hair shading policies. Godot exposes `NORMAL_MAP`, `NORMAL_MAP_DEPTH`, `EMISSION` and alpha-related outputs for these purposes. [Godot 4.6 shader reference](https://docs.godotengine.org/en/4.6/tutorials/shaders/shader_reference/spatial_shader.html).

**IMPORTANT — `tools/blender/animate_humanoid.py::_ground/action`, `scripts/look_test.gd::_walk_target`: the walk is a diagnostic oscillator, not a finished gait.**

The procedural walk swings joint angles with sine waves. `_ground` then shifts the hips so the lowest foot-bone endpoint reaches its rest height. That is not sole contact: bone endpoints are not the shoe surface, horizontal foot planting is untested, and the pelvis follows whichever foot happens to be lowest. Applying this to `run` also suppresses intentional flight phases. The look-test root moves at a hard-coded 1.1 m/s independently of stride length.

The arm-angle reduction from 72° to 52° may reduce intersections by holding the arms farther from the body. It does not establish correct shoulders, weights or natural motion. Likewise, generic sine-wave “hair” motion does not prove secondary motion is correct, particularly when `name_skeleton.py` labels otherwise unrecognized descendants as hair.

Keep these clips for checking a rig. For the production walk, establish a canonical skeleton and a contact-aware cycle: heel strike, stance, toe-off, swing, pelvis motion and arm counter-swing. Validate posed sole positions and root displacement, including foot sliding. One known-good clip retargeted correctly is a better next experiment than adding HY-Motion to a still-unstable skeleton/skin pipeline. A motion generator cannot fix the mesh's joint placement or clothing weights.

A proper gait/retargeting change is not a one-line diff. Do not disguise another amplitude tweak as that fix.

**IMPORTANT — `tools/assets/asset_suite.py::main/run`, `tools/characters/make_heroine.py::make`: the new orchestration bypasses the earlier production safeguards.**

In `asset_suite.py`, cutout failure is ignored, reconstruction receives `concept.png` rather than the cutout, several Blender return codes are ignored, and `r["ok"] = True` is assigned even after validation errors. The process ends successfully even when jobs fail. An unrigged character may be a useful shape candidate, but that needs a different status from an accepted character.

Small status/cutout corrections:

```diff
--- a/tools/assets/asset_suite.py
+++ b/tools/assets/asset_suite.py
@@ -115,6 +115,10 @@
         rc, r["seconds"]["cutout"] = run([HY / ".venv/bin/python", ROOT / "tools/characters/rembg_cut.py", concept, rgba],
                                          d / "cutout.log", cwd=HY, env=hy_env)
+        if rc or not rgba.is_file():
+            r["error"] = "cutout failed"
+            results.append(r)
+            continue
         # 3. shape
-        argv = [HY / ".venv/bin/python", "main.py", "--seed", a.get("seed", 101), "shape", "--image", concept,
+        argv = [HY / ".venv/bin/python", "main.py", "--seed", a.get("seed", 101), "shape", "--image", rgba,
                 "--shape-preset", shp.get("preset", "mini-turbo"), "--shape-steps", shp.get("steps", 30),
                 "--shape-octree-resolution", shp.get("octree", 256), "--output", d / "shape.glb"]
@@ -158,5 +162,7 @@
         r["seconds"]["total"] = round(time.monotonic() - t_all, 1)
         r["sha256"] = hashlib.sha256((d / "asset.glb").read_bytes()).hexdigest()
-        r["ok"] = True
+        r["ok"] = r.get("valid", False)
+        r["status"] = "technical_pass" if r["ok"] else "technical_failure"
+        r["art_quality"] = "not_evaluated"
         results.append(r)
         (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
@@ -165,7 +171,8 @@
     subprocess.run([AI / ".venvs/images/bin/python", "-I", ROOT / "tools/assets/suite_sheet.py", out], check=False)
     print("report:", out)
+    return int(any(not r["ok"] for r in results))
 
 
 if __name__ == "__main__":
-    main()
+    sys.exit(main())
 
```

Check the pinned Hunyuan adapter's RGBA handling when applying this patch; do not assume every backend preserves supplied alpha. Also persist failure records after every job, handle subprocess exceptions per job and check each stage's exit code. The excerpt above is containment, not a complete runner rewrite.

Timing/serialization remain inconsistent:

- Suites allow 7,200 seconds **per subprocess**, despite the prop rule specifying one total 600-second budget.
- GPU lock acquisition can wait indefinitely. TRELLIS inference has no timeout; the persistent concept worker has no watchdog and ignores its exit code. Queue wait, active work and stall time are not consistently distinguished.
- `make_heroine.py` does not acquire the shared GPU lock. `bake_static.py` can run Metal Cycles without it. Those can overlap the supposedly serial ML workload.
- `make_heroine.py:104` implements one total two-hour deadline, not the documented “no total cap, two-hour stall guard.” Active progress can therefore be killed at two hours.

Reuse one shared process-group runner and lock protocol. Keep props on the agreed total budget; give uncapped heroine jobs a real progress watchdog plus an explicit emergency limit. Record queue wait separately. Do not hold a shared-memory GPU model resident through an unrelated CPU export stage if it can be safely unloaded first.

One correction to avoid a false accusation: `make_heroine.py`'s `pass_with_mesh_findings` branch is effectively unreachable for ordinary validator failures, because `run_stage` raises on nonzero exit first. It is **not** demonstrated to be promoting validator-rejected meshes. Its reachable `--promote` path still has no hash-bound visual approval check, and the contradictory branch should be removed or implemented as an explicit preview-only mode.

**IMPORTANT — `tools/assets/concept_battery.py`, `tools/assets/zimage_worker.py`, `reports/OVERNIGHT_2026-12-16.md`: the experiments now need a stopping rule, not more breadth.**

The concept battery was requested by the owner. Running it was authorized. The persistent worker is useful engineering: amortizing model loading makes sense. The resolution and prompt simplification experiments also produced actionable evidence.

But the production bottleneck is now elsewhere. The log records 72/400 concepts, an initially even broader battery, multiple rigging/model ports and approximately 265 GB of weights while no complete heroine has met the owner's standard. Leave the remaining battery and new model exploration paused while testing the 3D transition. Do not delete the work; stop letting it occupy the critical path.

The 11/26 versus 2/24 pick rates justify prioritizing the owner's preferred Turbo+LoRA recipe. They do **not** establish a general model-quality ranking: subjects, styles, settings and exposure changed, and the mix was adapted after picks. Use those numbers as preference evidence, not a controlled A/B result.

Reproducibility is incomplete. The battery overwrites `plan.json` on restart, and per-image records omit resolved weight/LoRA hashes and much of the effective configuration. `sources.lock.json` explicitly says it is a research snapshot and covers only the earlier toolset. Some Mac patches are committed, which is good; the reported TRELLIS patch and complete effective environment are not captured by that old lock file.

Freeze one input image and one experiment manifest: source commit, input hash, effective argv/configuration, weight and LoRA revisions/hashes, local patch hashes, backend seeds/settings, tool versions, stage outputs and timing. Same seed is not a guarantee of bit-identical GPU output, but missing settings prevent even diagnosing a difference. Resume only a matching experiment.

**MINOR — `CLAUDE.md`, `docs/CHARACTER_PIPELINE.md`, `docs/ASSET_PIPELINE.md`, `docs/NEXT_QUESTIONS.md`: the handoff contradicts the actual project state.**

The later dated decisions in `CLAUDE.md` permit free online services and the current review workflow. The earlier bans are explicitly superseded; I do not count the documented free-service experiments as rule violations. However, the same handoff still says character work waits for unanswered questions, that the AI stages have not run, and that the current route is template-based. Another assistant could follow those stale passages and undo the current direction.

Keep historical material in history files and maintain one current decision/status summary. In particular, explicitly mark the old `make_heroine.py` command as an experimental single-image paint path, rather than the newly proposed OVA bridge. The character tests mostly verify configuration and command construction, not rig fidelity. Preserve them, but do not cite them as evidence of art quality. My earlier technical validators likewise never established that quality; they should not be used as a substitute now.

**IMPORTANT — `reports/OVERNIGHT_2026-12-16.md`, `docs/reviews/astra_2026-12-16/*.jpg`: the scores are useful sentiment, not a defensible quality scale.**

The overnight rubric says 100 means PS2 minimum; the review brief says 50 means PS2 and 100 means PS4. Those numbers cannot be compared without a versioned scale. “Only owner-approved results earn credit” also conflicts with incrementing scores for unreviewed technical progress. I would retain the owner's judgments and replace the percentages with stage acceptance states.

| Stage | My evidence-based assessment |
|---|---|
| Concepts | Accepted direction, with real preference evidence in the picks. Sheets 01–02 support continuing selected designs. Not yet complete production reference packages. |
| Turnarounds | Unproven. Image 03 shows a useful single canonicalization; no consistent front/side/back set is supplied. |
| Shape/proportions | One approved clay shape; broader production acceptance is not established. Local hard-surface sheets are visibly poor. |
| Texture/materials | Not accepted. Image 11 has major facial/hair/clothing artifacts; 08–09 show unreliable colour transfer. |
| Rig/motion | Experimental. 04–05 show movement, but still frames cannot establish temporal smoothness, planted feet or all-pose clipping. The owner explicitly rejected the heroine walk. |
| In-game | Integration demonstrated. 06–07 show the scene can display assets, not that those assets meet the art target. |

The street's composition and lighting are useful mood work. They also conceal defects. Images 12–13 place the heroine too far away, under too much fog/bloom/rain, to compare weights fairly. Retain the actual game view, but add neutral-lit close views, a fixed side-by-side framing, a clay/wireframe view and full cycles. Compare the same asset version, pose, lighting and camera; filenames alone do not establish that provenance.

**IDEA — `docs/CHARACTER_PIPELINE.md`: separate the viable alternatives instead of treating every generator as the next solution.**

| Route | Recommendation for this project |
|---|---|
| Original reusable body/topology/rig, generated references and selected parts | Fallback where a suitable licensed template cannot meet the design. Avoid rebuilding solved anatomy and rigging merely to claim originality. |
| Licensed anime topology/rig or VRM base | **Now authorized and preferred for the first production pilot.** Adapt a proven foundation to the approved designs while preserving its useful topology, rig and material structure. VRM is an interchange/rig/material workflow, not an automatic original-design generator. The Blender add-on has documented scripting APIs. [Official API](https://vrm-addon-for-blender.info/en-us/scripting-api/). |
| Cleaner reference → one alternative reconstruction backend | Worth a bounded experiment. Keep processing identical and compare raw geometry before rigging/texturing. Do not infer quality from installing the backend. |
| Shader-first work | Useful on a clean control asset and for the material-loss bug. Cannot fix silhouette, topology or skinning. |
| 2.5D sprites | Useful for portraits, billboards, distant NPCs or backgrounds. A player-character switch changes the game's visual/animation requirements and needs a deliberate design decision; it is not a drop-in fix for these 3D heroines. |

My preferred route is a stable character structure with a bounded neural experiment beside it. Repeatedly generating a new dressed mesh and hoping an automatic rigger repairs it is the least convincing production strategy in the supplied evidence.

Source anchors for the findings: [rig tournament](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/characters/rig_tournament.py#L36), [motion diagnostics](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/blender/motion_check.py#L27), [reweight deletion](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/blender/reweight.py#L25), [progressive welding](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/blender/prep_static.py#L58), [projection](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/blender/flat_texture.py#L84), [material conversion](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/scripts/toon_materials.gd#L17), [suite status](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/tools/assets/asset_suite.py#L160), [evidence images and brief](https://github.com/uncleanisrad-gif/neonbabes/tree/2c734433a10484346df34ecd6de393d11ddb3bd0/docs/reviews/astra_2026-12-16), [overnight log](https://github.com/uncleanisrad-gif/neonbabes/blob/2c734433a10484346df34ecd6de393d11ddb3bd0/reports/OVERNIGHT_2026-12-16.md).

## Research addendum and updated production direction — 16 December 2026

This addendum incorporates the subsequent research into Hirokazu Yokohara, PlayStation-era presentation techniques and additional asset tools. External capabilities below come from linked documentation and creator accounts; they have not been benchmarked on the owner's Mac. The repository review above remains pinned to its stated commit. The proposed scripts and folder layout below have not been implemented.

**IMPORTANT — `CLAUDE.md`, `docs/CHARACTER_PIPELINE.md`, `docs/NEXT_QUESTIONS.md`: third-party templates are now authorized.**

The owner explicitly requested authorization to use third-party templates to dramatically shorten trial and error. Treat the previous no-template decision as superseded. This covers suitable character bases, topology, rigs and reusable asset templates; adapt them to the approved heroine designs. Do not require the owner to reconfirm this decision for each asset. Select sources whose terms permit the intended use and record the source, version, license and attribution with the asset. Existing free-tool/free-service constraints remain in force; paid purchases are not newly authorized.

Suggested insertion near the top of `CLAUDE.md`, with corresponding updates to the other current-decision documents:

```diff
--- a/CLAUDE.md
+++ b/CLAUDE.md
@@
+## Current owner decision — 2026-12-16: templates authorized
+Third-party character/asset templates, base meshes, topology and rigs are
+authorized to shorten trial and error. This supersedes the earlier rejection
+of customized third-party bases. Prefer a proven foundation where it speeds
+production; adapt it to the approved character designs. Do not ask again for
+template permission. Preserve source/license/attribution records and existing
+cost constraints. Validate deformation and Godot rendering before promotion.
```

This is an insertion proposal, not an applied repository patch. The research does not establish an exponential speedup; measure time to an accepted asset, including setup, adaptation and repairs.

**IDEA — `docs/CHARACTER_PIPELINE.md`, proposed `scripts/build_asset.py`: adopt Yokohara's direct-Blender iteration model.**

In his October 2026 video description, Hirokazu Yokohara says he created a Blender scene using Astra and Opus without directly operating Blender, while supplying instructions and feedback. This supports agent-controlled scene creation; it does not prove unattended production of rigged game characters. This assessment uses his published description, not a reconstructed or independently tested version of his workflow. [Original video](https://www.youtube.com/watch?v=kCuoHpv-uZY).

His professional character work also reflects substantial artistic labour. An interview describes a virtual-human music-video project involving three principal CG artists working for approximately a month and ten days. His finished work should not be treated as evidence that a general-purpose model can reproduce the result in one generation. [Creator interview](https://www.msi.com/case-study/hirokazu-yokohara-virtual-human-ai-cg-artist).

Project application: let Claude construct and revise geometry, materials, cameras and lighting through Python. Convert broad criticism into bounded repairs: replace noisy hair strands with controlled curves, adjust a jaw silhouette, repair one garment's weights. Preserve successful parts instead of regenerating the whole character.

```text
Approved reference + licensed template + asset specification
  -> small Blender script change
  -> structural checks + rendered review views
  -> Claude identifies a specific defect
  -> repair the affected part or revert
  -> export and validate in Godot
```

Use script-generated renders as visual evidence. This requires neither screenshots/OCR nor mouse-driven UI automation. Keep the editable `.blend`, named parts, modifiers, curves, material regions and rig controls as the source of truth. A GLB export is a delivery artifact, not the sole editable source.

**IDEA — `scripts/look_test.gd`, environment scenes and art-direction documentation: borrow PlayStation-era allocation of attention.**

These games used carefully authored assets under constraints. Their lesson is not that effects automatically rescue poor assets.

| Reference | Evidence-backed technique | Proposed application |
|---|---|---|
| PS1 — Crash Bandicoot | Andy Gavin describes conservative, repeatedly revised camera control and the importance of convincing collision to readable action. [Developer account](https://all-things-andy-gavin.com/tag/playstation/) | Compose corridors for the gameplay camera. Allocate detail to visible silhouettes and surfaces; keep landing zones readable. |
| PS2 — ICO | Ueda describes composing directly in 3D, adjusting colour/shape relationships and subtracting unfinished elements. Character behaviour mattered to the experience. [Translated developer interview](https://shmuplations.com/ico/) | Build fewer deliberate spaces; prioritize movement, scale and environmental relationships over prop count. |
| PS3 — Journey | The sand presentation describes footprints, trails and the appearance of sparkling grains beyond what the hardware could individually represent. [Developer presentation](https://www.advances.realtimerendering.com/s2012/index.html) | Give simple city geometry strong responses: puddle disturbances, rain on awnings, steam and moving light/reflection accents. |
| PS3/PS4 — Guilty Gear Xrd | Developer-controlled normals, shadow thresholds, character light vectors and outlines support its drawn appearance. Its characters deliberately omit conventional normal maps. [Technical presentation](https://media.gdcvault.com/gdc2015/presentations/Motomura_Junya_GuiltyGearXrd.pdf) | Coordinate heroine geometry and shading. A generic toon shader cannot fix noisy surfaces. |

Compose foreground cables, awnings and railings to frame play without obscuring it. Use clean playable geometry, modular mid-distance buildings and painted skyline layers where camera movement permits. Add occasional trains, malfunctioning signs, steam bursts and distant lights. Tie rain, ventilation, traffic and interior ambience to locations. A closed noodle shop with a rattling shutter and one broken sign can communicate more than many unrelated generated objects.

For heroines, prioritize silhouette, face and movement over texture resolution. Fog, bloom and CRT effects come after neutral-light acceptance. Keep the actual gameplay view as a second acceptance view, not a substitute for close inspection.

**IMPORTANT — `scripts/toon_materials.gd`, `shaders/toon*.gdshader`: distinguish deliberate anime shading from accidental material loss.**

The Guilty Gear source supports a refinement to the earlier material finding: normal maps are not inherently necessary for anime faces. Preserve useful prop maps and make deliberate per-material decisions for characters. Prefer controlled face normals, selected lit/shadow colours, stable material regions and intentional outline widths. Avoid feeding detailed generated surface noise directly into hard toon thresholds. [Guilty Gear developer presentation](https://media.gdcvault.com/gdc2015/presentations/Motomura_Junya_GuiltyGearXrd.pdf).

**IDEA — proposed asset tooling configuration: use a small, purpose-specific tool stack.**

| Tool | Recommended role | Limit or required test |
|---|---|---|
| Blender Python through Claude Code | Primary scripted build, edit, render, validation and export interface. | Script execution still needs visual feedback and acceptance checks. |
| MCP for Blender | Optional interface to inspect and edit a persistent Blender session. | Community integration executing Python; not an official Blender product. |
| MFLUX | Retain local Apple Silicon concept/image workflows. | Pin the successful model/LoRA recipe instead of restarting a broad model search. |
| StableGen + ComfyUI | Focused multi-view texturing and masked-repair experiment on existing geometry. | Verify the selected workflow on Metal and its scriptability before adopting. |
| StdGEN | Bounded research into semantically separated anime reconstruction. | Upstream uses CUDA dependencies and calls its checkpoints research-only. |
| Instant Meshes | Remeshing candidate for static or relatively rigid parts. | Automatic remeshing does not guarantee deformation-ready facial/joint topology. |
| VRM Add-on for Blender | Scripted VRM import/export, humanoid metadata and material handling. | Does not make VRoid Studio itself a headless generator. |
| Godot humanoid retargeting | Reuse validated clips across compatible skeletons. | Matching bone names alone does not resolve differing rest transforms. |

Sources: [Blender CLI](https://docs.blender.org/manual/en/dev/advanced/command_line/arguments.html), [MCP for Blender](https://github.com/ahujasid/mcp-for-blender), [MFLUX](https://github.com/mflux-community/mflux), [StableGen](https://github.com/sakalond/StableGen), [StdGEN](https://github.com/hyz317/StdGEN), [Instant Meshes](https://github.com/wjakob/instant-meshes), [VRM scripting](https://vrm-addon-for-blender.info/en-us/scripting-api/), [Godot retargeting](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/retargeting_3d_skeletons.html).

Example invocation for a proposed script, not an existing verified command:

```bash
"/Applications/Blender.app/Contents/MacOS/Blender" \
  --background \
  --python-exit-code 1 \
  --python scripts/build_asset.py \
  -- --spec assets/specs/aiko.json
```

For optional MCP use, keep the listener local and disable external-service integrations when running locally. Set `DISABLE_TELEMETRY=true` to disable its telemetry entirely. Keep repeatable production operations in versioned scripts even when invoked through MCP. [MCP documentation](https://github.com/ahujasid/mcp-for-blender#telemetry-control).

StableGen generates depth-guided views and projects/blends them onto an existing mesh; masked edits can repair selected regions. Trial it on one jacket or prop, checking seams, consistency and painted lighting. Its README advertises Apple Silicon support, but says its integrated ComfyUI setup has been tested on Windows so far. Neither that platform listing nor its unattended batch feature proves every included model runs headlessly on Metal. Select only the required backend; check its separate terms before use. [StableGen requirements and workflow](https://github.com/sakalond/StableGen).

UniRig's upstream requirements explicitly specify CUDA. It is not a straightforward native-Mac replacement for the present rigging system. More unified memory does not supply missing CUDA kernels. [UniRig requirements](https://github.com/VAST-AI-Research/UniRig#system-requirements).

Free hosted demos may help compare outputs, but should not become production dependencies until API access, quotas, output terms and reproducibility are verified. VRoid is now permitted as a template route, but no supported headless VRoid Studio creation API was established in this research. Prefer a legally usable exported base that Blender can subsequently manipulate by script; distinguish any one-time GUI setup from the unattended production path.

**IDEA — `docs/ASSET_PIPELINE.md`, `docs/CHARACTER_PIPELINE.md`: use different methods for different asset classes.**

- **Hard-surface props:** parametric Blender builders for cones, bins, AC units, signs and barriers. Keep dimensions, bevels, material regions and attachment points explicit. Use image generation for selected graphics rather than reconstructing basic geometry.
- **Heroine bodies:** adapt a proven licensed template, preserving useful anatomy, topology and rigging. Establish one canonical project foundation before expanding the cast.
- **Hair/clothing:** preserve separate named parts. Use curves or controlled strips for major hair locks; fit garments with deliberate clearance. Preserve template weights where valid and repair only affected regions.
- **Materials:** stable skin/hair/eyes/fabric/trim regions, designed lit/shadow colours and selective generated detail. Keep the source material channels through export.
- **Animation:** use a small validated library with deliberate poses, planted feet and weight shifts. Confirm rest-pose compatibility and actual engine playback.
- **Backgrounds/effects:** use the stronger 2D pipeline for distant scenery, ads, portraits and effect sheets. Keep nearby interactive objects and traversal surfaces genuinely 3D.

Suggested handoff structure, to be mapped onto existing repository conventions rather than creating duplicate systems:

```text
assets/specs/                 # dimensions, parts, palette, rig and acceptance contract
assets/sources/templates/    # source/version/license/attribution manifests
assets/sources/characters/   # editable .blend sources and referenced textures
scripts/build_asset.py       # reproducible entry point; proposed, not implemented
reports/asset_runs/<run-id>/  # effective settings, logs, hashes, timings, renders
```

Every unattended run should record inputs, effective configuration, versions, elapsed time, rendered evidence and acceptance status. Save and revert bounded changes. Keep failures as failures rather than promoting the least-bad candidate. Measure total time to acceptance, not inference time alone. The ten-minute target is appropriate to test first on simpler props; the research does not prove that arbitrary polished heroines can reliably meet it.

## Next 3 steps

1. **Make one experiment trustworthy before generating more assets.** Pause breadth work, choose one starred design—H-017 is a simpler deformation test than H-018's floor-length dress—and freeze its reference and acceptance criteria. Apply the stale-output/failure-reporting safeguards, preserve source parts and material channels, and calibrate diagnostics on a known-good control plus broken fixtures. **Done:** deliberate failures cannot produce a successful final-candidate report; the original meshes survive untouched; input/settings/output hashes are recorded; and the control's normals, emission/cutouts where applicable, skin and clips survive the Blender→Godot path. Save neutral close views plus the matching game view.

2. **Prove direct Blender authorship and the template-based heroine route.** First rebuild a cone, AC unit and neon sign from scripts and test the ten-minute target on the Mac. Then adapt a suitable licensed anime template to the selected heroine, preserving its useful topology and rig. Templates are already authorized; do not pause to ask again. Start with a head-and-shoulders milestone before fitting the complete outfit. Keep at most one alternative reconstruction/texturing experiment beside this work. **Done:** the props rebuild cleanly and import into Godot with measured timings; the heroine's face and hair remain recognizable from front, three-quarter and profile under several light directions; the completed body has coherent silhouette, separated functional limbs, intentional materials and no obvious holes, shards or projection smears in neutral 360° views. Preserve source/license records and hash-identify the reviewed asset. A nicer front render alone does not pass.

3. **Finish one heroine in one short playable corridor, then test repeatability.** Use the canonical skeleton and a known-good contact-aware walk/run, then exercise jump, landing, fall, spin, crouch/slide/body-slam poses and the selected heroine's special-move poses. Test actual mesh soles, clipping, clothing strain, face shading and material fidelity. Apply the researched composition, sound and selective environmental effects to the corridor. **Done:** the owner approves one complete heroine in close-up and in the game; no sustained visible hand-through-body, gross joint collapse, shredding or foot skating remains in the agreed clips; the corridor conveys the intended OVA atmosphere without concealing asset defects; technical checks pass; and a clean rebuild plus one controlled appearance variant meets the same criteria with recorded time and memory use. Only then resume the other heroines and larger asset batches.
