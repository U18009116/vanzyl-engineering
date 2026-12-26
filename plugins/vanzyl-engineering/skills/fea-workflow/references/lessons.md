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

- [fea] 2026-12-18 Inventor COM: never run Get-Member on Inventor COM objects (hung, then Inventor crashed when the shell was stopped). Read method signatures from Autodesk.Inventor.Interop.dll by reflection (Bin folder) instead. Sheet metal: FaceFeatures.CreateFaceFeatureDefinition(profile), FlangeFeatures.CreateFlangeDefinition(edges, angle, distance), SheetMetalComponentDefinition.Thickness.Expression.
- [fea] 2026-12-18 Inventor "Style Conflict" dialog blocks COM when adding a Sheet Metal template part or creating Content Center members: set app.SilentOperation = true around Documents.Add and ContentFamily.CreateMember. GetTemplateFile can return empty: use the template path (Public Documents\Autodesk\Inventor 2027\Templates\en-US\Metric).
- [fea] 2026-12-18 Content Center parts outside the user's CC library: ContentFamily.CreateMember(row, [ref]err(=50410511), [ref]msg, 2, $true, <path in job folder>) saves a custom member in the job folder. Pick rows by TableRows.Item(index); scanning all rows over COM is very slow.
- [fea] 2026-12-18 Interactive assemblies the user asked for: every occurrence constrained (none grounded), the moving part on an axis mate + angle constraint with limits, rivets/screws by insert constraints to hole edges. Model threads at the major diameter so screws do not show as clashes.
- [fea] 2026-12-18 Inventor COM from PowerShell: CreateGeometryProxy needs the [ref] pre-filled with an object (r = [ref]$entity; occ.CreateGeometryProxy($entity, $r); $r.Value) - a [ref]$null gives a null-reference error. Functions returning an EdgeCollection must use `return ,$ec` (PowerShell unrolls it). PowerShell variable names are case-insensitive ($d = document overwrote $D = depth).
- [fea] 2026-12-18 Inventor plane constraints by API: AddFlushConstraint(part, parent, +d) puts the part at -d along the parent normal, AddMateConstraint(..., +d) at +d (tested). Inventor solves as soon as a constraint is added, so compute ALL offsets from the intended placement matrix before adding any (reading positions between constraints gave zeros). Check every occurrence against its intended position at the end.
- [fea] 2026-12-18 Angle constraint with limits does not move the part when its value changes unless ConstraintLimits.RestingPositionEnabled = true. Check the opening sense (entity order) by driving to 30 deg with limits OFF.
- [fea] 2026-12-18 Content Center blind rivets (DIN 7337) are modelled SET at their minimum grip: a 4.8x8 member shows the closing head at 3.0 mm and clashes in a 3.5 mm joint. Create the member with CustomInput NameValueMap KLG=<actual grip>.
- [fea] 2026-12-18 Run the swing check with interference at several angles before calling a mechanism done: the strut layout from hand geometry (length window, rising length) still crossed the box rim at full opening; add body-to-sheet clearance to the layout search.
- [fea] 2026-12-19 CalculiX shells: a sheet riveted on a flat leg needs contact or vertical ties (uz *EQUATION sheet node to leg node); with rivets only, the sheet sinks through the leg and shows a false over-stressed band.
- [fea] 2026-12-19 CalculiX: B31 takes no CIRC section in a linear model (use RECT of equal area), and the beam normal must not be parallel to the beam (one elset per direction). S8R with normal +z: positive pressure acts along +z; check the sign of the reaction.
- [fea] 2026-12-19 An elastic-plastic run with beam knots and equations did not converge (first increment cut back): say that the peak question stays open, do not call it settled.
- [fea] 2026-12-19 Inventor flat pattern by API: copy the part, Unfold(), FlatPattern.DataIO "FLAT PATTERN DXF?..."; filter IV_* layers and write a clean DXF (outline, holes, bends) for the shop. Step pictures: hide/show occurrences, Camera.SaveAsBitmap, restore, save nothing.
- [fea] 2026-12-19 Inventor Nastran still showed "Security Alert" after the user said the iLogic inspection was off: test with enter_nastran first and ask them to check that the box was confirmed with OK.
- [fea] 2026-12-19 When the iLogic alert blocks the Inventor Nastran API, a simple check can still run in the Nastran solver itself: write a small deck (CQUAD4, N mm MPa) and call Inventor Nastran 2027\Nastran\Nastran.exe. No alert is touched. Say in the report that the Inventor window was not used.

- [fea] 2026-12-21 Beam frame in Nastran from a hand-written deck (CBAR + PBARL BOX): parts that only rest on each other (lid on base) joined by axial CROD links leave them free to slide -> E5000 singularity. Tie them where the real part does (hinges: RBE2 123). Parse the .OUT line by line keyed on "SUBCASE n" at the page end; displacement/SPC rows are "id 0 T1 T2 T3" (no "G"). Check reactions = loads per case.
- [fea] 2026-12-21 Bracket a foot load on bars under plywood: all on one bar (upper bound) and the hand-check share; report both. Frame end fixity gave 83 MPa vs 108 simply supported (hand) - expected direction.
- [fea] 2026-12-22 Content Center family names are not the standard number alone: the nyloc nut is "DIN EN ISO 10511", the countersunk screw "ISO 7046-1 Z" with designation "M4 x 12 - 4.8 - Z" -> list the family names from the tree first (TreeViewTopNode -> Fasteners) and match on DisplayName.
- [fea] 2026-12-22 The background UIAutomation watcher for the "Style Conflict" dialog stopped pressing after about an hour; a fresh one-shot run pressed it at once -> before each Content Center run, check list_dialogs and press OK with a fresh one-shot script.
- [fea] 2026-12-22 PowerShell variable names are case-blind: $c (cosine) and $C (a point array) in one script were the same variable ("op_Multiply" error in the lock check) -> never use two names that differ only in case.
- [fea] 2026-12-22 A gate was described as held only by wedges; the parts list and photos also showed full-height side guides -> before setting supports, go through parts list and photos for everything that can touch the part, and model a guide as push-only after its gap, with a low and a high gap when it is unknown.
- [fea] 2026-12-22 Two sizes of the same product seemed to have their seals on opposite sides of the blade -> check load direction against the seal for every size separately.
- [fea] 2026-12-22 A plate thickness was missing on the drawing -> derive it from the drawing's mass minus the known parts, mark it derived, and ask for a measurement.
- [fea] 2026-12-22 An added stop marked by hand on a drawing may clash with a stiffener -> check every proposed part for space before analysing it. Brackets in slots along the load hold by bolt friction only: check slip separately.
- [fea] 2026-12-22 Wedges, seals and guides only push: never fix them in a leak question, a fixed support hides the lifting that is being looked for.
- [fea] 2026-12-22 A hand calculation held a stiffener at both ends although only thin plate connects it to the real supports; the deflection came out about 3 times too low and was shown before the reviewer caught it -> follow the load from the stiffener END to the actual support and calculate that link too; if the supports do not touch the stiffener, say the beam result is a lower bound.
- [fea] 2026-12-22 The user asked whether the dimensions were right before the FEA; the check found a plate modelled 180 mm too long and a seal line taken from the nominal opening (load 8 % too low) -> before the first run, check every model dimension against the drawing in a table: printed / derived / scaled / not on any drawing.
- [fea] 2026-12-22 The nominal opening is not the seal line: water acts up to where the seal touches -> take the loaded area from the seal line.
- [fea] 2026-12-22 Many contact layouts on one linear structure: solve unit pushes at all possible contact nodes once, then solve push-only contact outside the solver for every layout. Check it against direct runs first. Timed on 6 cases: SPOOLES 24 s, PaStiX 33 s; PARDISO is not linked in this CalculiX build.
- [fea] 2026-12-22 The hand calculation checked only the lowest stiffener; the reviewer found the top one, which carries the wedge bracket force, past yield -> check every stiffener that carries a support force, not only the one with the highest pressure.
- [fea] 2026-12-22 "Below the full plastic moment" was read as undamaged -> give both limits: first yield (here 0.56 of the plastic moment) means permanent bend, 1.0 means the strength is used up.
- [fea] 2026-12-22 A seal line had no mesh line at the bottom, so the seal was missing there without any error -> count the nodes of every contact and seal edge before the long runs.
- [fea] 2026-12-22 CalculiX: at a node that is held and also has a spring and *CLOAD, the printed RF left out the spring and load part. Add it back before using RF as the support force or to decide whether a contact opens; else the balance is off and the contact loop cycles. A balance check per case found it.
- [fea] 2026-12-22 CalculiX SPRING1: write all spring *ELEMENT cards first, then all *SPRING cards. Alternating them gave "*SPRING card without data".
- [fea] 2026-12-22 A gate layout was sized only for the closed position; the reviewer found that the bottom blocks let go when it starts to lift and the lowest stiffener is then overloaded 2 to 3 times -> for anything that moves, run the first moment of movement as its own load case.
- [fea] 2026-12-22 Compare layouts on the same assumptions: one chart showed "guides fail" only for some layouts -> show every unknown state for every layout.
- [fea] 2026-12-22 A layout that depends on an unmeasured part is "preferred, once that part is proven", never "recommended"; name the fallback.
- [fea] 2026-12-22 Bolts in a clip or guide angle: the load on the lip also pulls the bolts (prying) -> shear plus tension, not shear only.
- [fea] 2026-12-22 Inventor Nastran API: face and edge lists fail with E_INVALIDARG until material, idealization and mesh exist; a STEP file must hold only the solid (no loose faces), else it opens as an assembly.
- [fea] 2026-12-22 A narrow held edge clamps a solid plate and made it 12 % too stiff -> hold one node per support (edit the deck) when the real part can rotate there.
- [fea] 2026-12-22 Only the stiffeners were checked; the thin plate between the stiffener END and the support was the weakest place -> plot the plate stress of every layout before calling it strong enough, and follow the load over every gap between a stiffener and its support.
- [fea] 2026-12-22 The stress at a stiffener tip rose from 632 to 911 MPa when the mesh was halved -> quote the plate stress a fixed distance away (here 25 mm) on both meshes, and say that the tip itself yields.
