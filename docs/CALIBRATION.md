# Calibration: rebuild a known model from scratch and measure the gap

Owner request (2026-12-16): find a free PS2-like 3D model online, build one from scratch in Blender, approximate
it until there is almost no perceptible difference, and use that to improve the self-iteration process.

## Reference (private, not in this repository)

"Low Poly Girl - animated (free)" by Manoel da Rocha de Oliveira (ManNeko), https://manneko.itch.io/low-poly-girl-animated,
downloaded 2026-12-16 at price 0. Licence: use and modification in commercial games allowed; the model may not be
redistributed as a standalone asset; credit optional. 3,022 rendered triangles, 88-bone rig, 4096 albedo.
Files, hashes and renders: `~/neonbabes_private/calibration/manneko_low_poly_girl/`. Used only as a target.

## Rules of the exercise

- The candidate is built by my own scripts. Nothing is copied from the reference file (no mesh, UVs, weights or
  textures). The only inputs are renders, as an artist would get from a model sheet.
- Fit only on a turnaround: front, left and back full-body images, plus front and left head close-ups.
  The right side is assumed symmetric. **Held out for testing only:** both 3/4 views and the 3/4 head view.
- Fixed world-space orthographic cameras (`render_views.py`), never per-model auto-framing, so differences in
  height and proportion cannot be normalised away.
- Numbers per view (`compare.py`): silhouette IoU, CIE76 colour difference of the unlit albedo (about 2.3 is just
  noticeable), and SSIM of grey shape renders. Pass bar: IoU >= 0.98, mean dE <= 3, 95th percentile dE <= 10,
  shape SSIM >= 0.95 in every view. The numbers support judgement; the diff sheet is always looked at as well.

## Tools (`tools/calibration/`)

| Script | Does |
|---|---|
| `render_views.py` | fixed-camera unlit-colour and grey-shape renders, 6 body views + 3 head views |
| `compare.py` | metrics + diff sheet (reference, candidate, colour-error heat map, shape-error heat map) |
| `xor_view.py` | silhouette disagreement overlay (red = missing, cyan = extra) |
| `measure.py` | reads part widths/depths off the turnaround silhouettes (or skin colour) per authored part |
| `build_loft.py` | low-poly ring lofts per part (separate left/right and front/back radii, optional front opening) |
| `project_bake.py` | per-pixel orthographic projection of the turnaround onto the model, visibility by ray cast, baked to one UV texture |
| `iterate.sh` | measure -> build -> paint -> render -> compare in one run folder |

## Progress (means over views; fitted = front, back, left, head front, head left)

| Run | Tris | Fitted IoU | Fitted dE | Fitted shape | Held-out IoU | Held-out dE | Held-out shape | Change |
|---|---|---|---|---|---|---|---|---|
| v01 | 1,500 | 0.948 | 22.6 | 0.62 | 0.892 | 23.4 | 0.56 | lofts, flat colours |
| v02 | 1,532 | 0.958 | 12.5 | 0.72 | 0.907 | 16.4 | 0.68 | smooth shading, projected texture |
| v03 | 2,524 | 0.973 | 6.4 | 0.72 | 0.909 | 11.1 | 0.67 | finer rings, projection mirror bug fixed |
| v06 | 2,634 | 0.954 | 6.0 | 0.71 | 0.905 | 9.7 | 0.66 | face / open hair shell / hat as separate parts, 4096 bake |
| v08 | 2,786 | 0.953 | 5.4 | 0.70 | 0.905 | 10.8 | 0.65 | neck and chin measured; front better, 3/4 worse |
| v08 tests | | | 5.3-6.8 | | | 10.7-12.6 | | facing threshold everywhere (worse), per-texel visibility (≈ same), threshold on close-ups only (≈ same) |
| v09 | 3,054 | 0.967 | 6.4 | | 0.909 | 10.7 | | hair window sized to the face: exposed the shell's inside, which took skin colour (a second face); reverted |
| v10 | 2,870 | 0.956 | 5.4 | 0.70 | 0.906 | 10.7 | 0.65 | round neck from the front width; plateau |

No view passes the bar yet. Visual verdict on v06: body proportions and outfit colours read correctly; the face
looks pasted on (ghosted eyes, flat cheeks) and hair edges are hard. Not "no perceptible difference".

## Lessons for the self-iteration process

1. **Fixed cameras and a numeric diff caught a bug my eyes missed.** The projection was mirrored left-right from
   v02 to v03; on a near-symmetric front view it looked fine. Only the side view's numbers exposed it. Test with
   asymmetric features and views that are not mirror images.
2. **Keep views held out.** Matching the views you built from is easy (front dE 4); the unseen 3/4 angle is the real
   test (dE 10-11). A heroine built from a concept sheet will be judged from angles the sheet does not show.
3. **Structure beats tuning.** A single head-and-hair blob could not be painted correctly from any angle; modelling
   the layers the way the real object is built (face, hair shell open at the front, hat) fixed the side view
   (head side dE 22.9 to 3.6). Ask "what is in front of what" before adjusting numbers.
4. **Test each hypothesis; keep the losers in the log.** Sharper view hand-off (facing exponent 8 or 16) made colour
   worse, not better; stronger close-up priority did not help either.
5. **Measurement gaps are silent.** Rings disappeared where the hat or hair hid the face in one view, or where a
   close-up frame ended. Report ring counts per part and fill hidden extents from neighbours on purpose.
6. **Colour detail needs per-pixel sampling and texel density.** Per-vertex colour on a low-poly head gave blobs;
   per-pixel projection fixed the body, and the face needed a higher-resolution bake.
7. **Isolate before fixing.** Three plausible fixes for the ghosted eyes failed; baking from one view at a time
   showed in one run that the side close-up was the source. Do the isolation test first.
8. **Plateaus mean the method is exhausted, not the parameters.** From v06 to v10 the scores moved under 1 dE
   while the visible faults stayed. The next gains need different modelling (below), not more tuning.
9. **A trade-off shows up only across views.** v08 improved the front face and worsened the 3/4 head; one score
   would have hidden that.

## Where the remaining gap is (next steps)

- Face shape: eye sockets, nose and cheek planes are not recoverable from two silhouettes. Needed: authored facial
  topology (loops around eyes and mouth) placed from landmarks read off the front and side close-ups.
- Arms: depth placement and hands (fingers) cost 3/4-view IoU.
- Hair: real hair is layered cards with alpha; a single shell gives hard edges.
- Texture blending: side-view colours leak onto front-facing cheek facets; needs visibility against the
  *silhouette* as well as against the model.
