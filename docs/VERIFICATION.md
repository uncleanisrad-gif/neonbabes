# Verification — 15 December 2026

Host: Windows, Python 3.12.10, official Blender 4.5.0 and Godot 4.6 stable.
Portable verification executables were kept outside the delivery project.

| Check | Result |
|---|---|
| Godot initial editor import | Passed |
| Existing gameplay interaction tests | 7 passed before revision |
| Revised gameplay interaction tests | 8 passed, including dirty-state respawn regression |
| Jump/reach assertions | 8 passed |
| Asset runner/topology Python suite | 13 passed |
| Embedded experimental toolkit Python suite | 8 passed previously; see its STATUS.md |
| Direct headless heroine GLB load | Passed skin/skeleton and idle/run/jump/fall/spin checks |
| Full current asset request batch | 3 technical passes, 1 rejected placeholder; exit 1 as intended |

Jump results (world units): held jump 2.07; double jump 3.59; high double 5.03;
running double reach 8.13; long double 13.21; bonus route without special 11.26;
glide reach 13.72; dash reach 16.59. These are regression measurements, not a
controller-feel evaluation.

The initial full revised batch generated vending_machine in 4.047 s and
facade_module in 2.156 s, copied/checked road_barrier in 1.422 s, and rejected
heroine_base in 2.031 s. These are Windows procedural/cached-asset timings,
not Mac neural-generation measurements. Raw reports and logs are under reports/.
A later rerun records the clarified near-zero-area wording and embeds the rejection
details in the aggregate report; timings vary with process startup.

The heroine has 45,246 triangles, 132 imported bones, and 1,458 faces below the
validator's mesh-local area threshold of 1e-9. The batch's failed status is an
honest production gate, not a claim that the playable prototype cannot run.
The road barrier has open boundaries and passes with a warning.

Godot gameplay test shutdown reports an ObjectDB instance-leak warning; assertions
pass, but test teardown should be investigated if it persists in future engine work.

Not verified: Mac installation, Metal/MLX/MPS inference, model-cache completeness,
offline network isolation, Mac subprocess cleanup, peak unified memory, M5 Max
performance, graphical quality, controller feel, fresh app exports, notarization,
GitHub CI/publication, or a guarantee of usable new art in under ten minutes.
No screenshots/OCR or UI automation were used for this revision.
