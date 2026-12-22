# Lessons: product design and 3D printing

Format: `- [date] what happened -> what to do.` Newest at the bottom of each part. Ways of working only; sizes go in `numbers.md`. Older printing lessons are still in `engineering-common/references/lessons.md`.

## Start
- [2026-11-29] Designed for PLA, user prints PETG: all gaps redone -> printer and material are the first questions.
- [2026-11-26] Foam was 80 mm, the listing said 100 -> ask for measured sizes.
- [2026-11-29] A lid pocket was added and removed within the hour -> confirm features before drawing them.
- [2026-12-20] The latch went through 8 versions; six animated concepts then settled it in one message -> concepts and animation before CAD (user).

## Parts to buy
- [2026-12-20] The design was finished with cap screws that only a specialist sells; the user needs the local hardware shop -> look up shop stock before fixing lengths, head recess and nut pockets.
- [2026-12-20] Shops sell "cheese head" packs that contain pan heads (picture against name) -> size the recess for the biggest head, and give a fallback where the hole is already printed.
- [2026-12-20] Ordinary shop screws are mild steel -> redo the bending check, do not reuse the 8.8 result.

## Design
- [2026-12-20] 0.20 mm per side fitted on the test piece and jammed on the real case; the lid had bent about 2 mm -> reach, lead-in and a pull-down action that copes with a lifted lid; supply sizes.
- [2026-12-20] A lever latch had no stop: it could roll past its closed position -> give every over-centre lever a stop pad.
- [2026-12-20] Loop legs crossed the pivot screw -> drive the mechanism with the hardware in place, not bare.
- [2026-12-20] Letter pins to be glued: "same size as the holes" was read as a near-equal fit, the user meant they must go in easily -> draw a clear gap (glue fills it) and confirm the gap in mm.
- [2026-11-29] Handle screws could not be put in; later a full screwdriver did not fit between the ears -> include the tool in the check and name the tool in the instructions.

## Print
- [2026-12-07] The first big print tipped at half height; the second big part got rough at the top for the same reason -> balance check per height and built-in fins for EVERY tall part.
- [2026-12-09] Another slicer's numbers differed a lot from the user's slicer -> report only from the slicer the user prints with.
- [2026-12-20] A full plate gave "path beyond plate": support and brim stick out of the parts -> keep 6-8 mm free at the bed edge.
- [2026-12-20] 2 walls and 15 % infill were the default -> strength settings must travel with the file.

- [2026-12-22] A plate between two rails printed as loose strings: support existed only in the project file, the user printed the bare STL -> build the support into the STL and check every STL layer by layer with supports OFF, not only the sliced project (user).
- [2026-12-22] Built-in parallel ribs ran in the same direction as the slicer's bridge lines, which would still hang -> use a grid, and plot the first layer above every support gap from the sliced file.
- [2026-12-22] A slicer "floating regions" warning came from a tiny tooth -> give every island its own small break-off point; no warning is acceptable.
- [2026-12-22] More supports can need more than one spool -> check the total weight against 1 kg.

- [2026-12-22] A built-in support grid was one stiff block that touched half the plate; the user asked if it would come off -> separate narrow strips on a thin sheet, each with a pull tab, rib tops 0.5 mm, no rib parallel to the slicer's lines (peeling not yet proven in a print).
- [2026-12-22] Looking at the first plate layer missed edge lines hanging 45 mm -> measure the free length of every printed line above a support gap from the sliced file; here all under 5 mm.

## Delivery
- [2026-12-20] Assembly steps in text needed a video -> render the steps from the CAD model, check a contact sheet of every step at small size first, then render all frames.
- [2026-12-20] A step was filmed from an angle where the part hid the screw -> look at each step as the person who must copy it.

- [design] 2026-12-21 When the user asks to compare section types (tube / angle / mix), draw every variant on one page with mass, check ratio, stock lengths and cost in one table.
- [design] 2026-12-21 Assembly video without ffmpeg: build-step pose(t) in the WebGL concept page (parts drop in per step), strip renders with t0/t1, captions with PIL -> GIF + steps sheet; ask before installing ffmpeg for MP4.
- [design] 2026-12-21 A downloaded lock model (GrabCAD STEP) came in 10x too small with an open-shell key and a much longer tongue (42.8 mm reach) than the hand-drawn placeholder (30) -> measure every body of a downloaded model (range per body) before placing it, scale with a derived part (CreateUniformScaleDef), stitch open shells, and move the mating parts (keeper, cut-out, foam) to the real size.
- [design] 2026-12-21 Proof that a latch holds: lifting the locked lid 2 deg in one step put the tongue past the 3 mm keeper lip and found no clash -> step the movement smaller than the thinnest part it must hit (here 0.25 and 0.5 deg = 1.4 and 2.8 mm at the lock).
- [design] 2026-12-22 3ds Max 2027 Arnold renders from a script: 3dsmaxbatch fails the Arnold licence check (watermark even with abort_on_license_fail = false); `3dsmax.exe -silent -U MAXScript file.ms` (GUI mode) renders clean -> use GUI mode and end the script with quitMax when a flag file exists.
- [design] 2026-12-22 MAXScript: a function called BMP clashed with the read-only built-in (error "Cannot assign to read-only variable") -> never name functions after Max classes (bmp, box, plane...).
- [design] 2026-12-22 Independent reviewer found a strut tab drawn 2 mm away from every frame member ("bodies 1" in Inventor does not prove contact: a disjoint join stays one body with two lumps) -> for every welded tab, write down which face it is welded to and check the touching faces by number.
- [design] 2026-12-22 A two-length stop strap was modelled with both ends clamped (one length only) and its length measured screw-to-screw (the strap leaves the clamp at the plate edge) -> define a strap by its free length between the real exit/bearing points, set it taut a few degrees early so the stretch at the peak load still stops the lid before the gas strut runs out of stroke.
- [design] 2026-12-22 A cam-lock tongue whose foot slides under a flat keeper is always pushed back toward "unlocked" by a lift (the foot is offset in the locking direction) -> slope the keeper and foot so the contact normal passes through the rotation axis, and stop the rod moving along its axis (end play 0.5 mm both ways).
- [design] 2026-12-22 Render meshes built by a separate script drifted from the CAD (pad 380 deep against 370) -> drive the render mesh from the same numbers as the CAD and print both bounding boxes side by side before rendering.
