# FEA lessons

Add new lessons at the bottom of the right section: `- [YYYY-MM-DD] What happened -> what to do.` One line each. Fix or delete a lesson that turned out wrong. "(user)" = found or asked for by the user.

**No design values here.** Every job is a new design. Lessons describe ways of working. Loads, limits, stiffnesses, preloads, sizes and results of old jobs are not inputs for a new one.

Only FEA. Lessons for all work are in `engineering-common/references/lessons.md`.

## Intake and data
- [2026-11-23] A bolt pattern matched no standard -> say so and ask to measure.

## Research and boundary conditions
- [2026-11-25] Limit not given -> 0.9 x yield is only a default; research the standard that states it, mostly SANS 10162 (user). That 0.9 belongs with factored loads: find the load factor too.
- [2026-11-23] Pinned bolt holes copied from an old brief without research were wrong at the centre (far too low) and at the holes (far too high) -> research supports first (user).
- [2026-11-23] Bolts sit in clearance holes: load enters through washers, leaves through the gasket (user) -> washers, bolt springs, gasket.
- [2026-11-24] Pressure only to the bore was unsafe because the gasket opened -> pressure under the opened gasket, iterated.
- [2026-11-24] A line support can pull as well as push -> quick check only; peaks on it are partly artificial.
- [2026-11-24] A narrow constrained band clamps rotation -> constrain an edge for simple support.
- [2026-11-06] Pin support width changed bending a lot (line, full band, contact) -> state and bracket it.
- [2026-11-05] A flat-face stop over-restrained and a lopsided load patch pushed sideways -> symmetric patches; stop reaction about 0.
- [2026-11-23] Weld contact: bond only at weld metal, separation elsewhere; a full bond was adequate and much faster -> start bonded, contact only if it changes the decision.
- [2026-11-24] Unknown gasket -> run a low and a high value from research; explain the range is the unknown, not the programs (user).

## Hand calculations
- [2026-11-05] A curved-beam check was made on a section that carries almost no load -> follow the load path first.
- [2026-11-24] A composite beam check bracketed a stiffener's FEA stress -> estimate every stiffener by hand before running it.
- [2026-11-24] A plastic limit load answered "will it survive" -> use it.
- [2026-11-23] 3D deflection a few % above thin-plate theory is shear -> expected.
- [2026-11-24] A quoted gasket factor was miscalculated -> recalculate quoted numbers.

## Geometry and options
- [2026-11-24] I-beams drawn as sharp rectangles (user) -> published profile with root radii; check A, Ix, Iy, mass.
- [2026-11-24] Predicted that radii lower a peak; they did not -> test a claim before stating it.
- [2026-11-24] Shaped ends and many ribs were impractical (user) -> straight cuts, stock sizes, few parts, no crossings unless needed.
- [2026-11-24] The thin web at an I-beam's end was the weak point -> check web shear at the support.
- [2026-11-24] South African section sizes differ slightly from UK ones -> SAISC table and supplier list; a catalogue is not stock.

## Simulation
- [2026-11-03] A peak at a constrained edge keeps rising with refinement -> singular; use linearised or section stress and say so.
- [2026-11-24] A beam-end peak was called "only a corner" while the beam itself was overstressed -> look at the field away from the peak first.
- [2026-11-24] Nodal average, element corner and surface peak differ a lot -> say which.
- [2026-11-23] Fusing bodies lost a split face and overloaded the model -> re-split; check loaded area and force sum.
- [2026-11-24] Inventor Nastran add_force applies to EACH face -> divide; check the sum.
- [2026-11-24] An elastic-plastic run settled whether a hot spot mattered -> use it instead of arguing.

- [2026-11-25] The same CalculiX deck sometimes gave a wrong answer without any error (SPOOLES, several threads; PaStiX and the iterative solver were fine) -> one equation-solver thread, support sum against load on every run, repeat the final run.

## Programs agreeing
- [2026-11-23] Re-solving CalculiX decks in Nastran was not an independent check (user) -> model from STEP in Inventor Nastran.

## Honesty and process
- [2026-11-25] A yielding test was loaded past the plastic limit and still "passed" -> check that a test can fail and that its load makes sense.
- [2026-11-25] Only I and H sections were supplied (user) -> all families from the published table; a table row can be wrong, so compare drawn A, Ix, Iy with it before use.
- [2026-11-26] A plate peak at a stiffener end (sharp inside corner) went from 149-163 MPa on the coarse mesh to 257-295 MPa with 6 mm local elements; the 3 mm mesh (859 000 nodes) did not fit in 16 GB -> refine locally (bolted_plate_support_fea.py END_PTS / END_SIZE), and judge such a corner by an elastic-plastic run (plastic strain), not by the elastic peak; say in the report which kind of value it is.
