# Lessons for all work

Add new lessons at the bottom of the right section: `- [YYYY-MM-DD] What happened -> what to do.` One line each. Fix or delete a lesson that turned out wrong. "(user)" = found or asked for by the user.

**No design values here.** Every job is a new design. Lessons describe ways of working. Loads, limits, stiffnesses, preloads, sizes and results of old jobs are not inputs for a new one.

Only what holds for FEA and CFD alike. A lesson about one of them goes in that skill. Never the same lesson twice.

## Intake and data
- [2026-11-05] CAD, report and typed dimensions differed -> probe the CAD first, list every difference, do not assume which one is wrong.
- [2026-11-05] Comparing with the user's numbers without their calculation gave false "errors" (different sections) -> ask for the calculation and sketches first (user).
- [2026-11-23] A given pressure was already the test pressure -> ask working, design or test; add no factor unasked (user).
- [2026-11-24] A typed dimension differed from the model by half an inch -> stop and ask before running.
- [2026-11-25] Values of old jobs were at risk of being reused -> wait for the user's input, or base the value on a named standard and state it as such; old values are only a feel for size (user).

## Research and boundary conditions
- [2026-11-23] "Conservative" at one place was unsafe at another -> say where a model is high and where low.

- [2026-11-26] A 3D-printed case was modelled before researching latches, hinges, handle ergonomics, print orientation, local bolts and the logo source; it needed a full second version (user) -> research every part first (rule in SKILL.md), show sources, then model.
- [2026-11-26] A freehand logo copy was rejected (user) -> use the owner's official vector file (e.g. the logo SVG on the maker's own website) and check the copy against it with a checksum.

- [2026-11-29] A printed-part assembly was delivered with every part grounded and the latch only checked by hand; the user asked whether it really works (user) -> give moving parts real joints, drive them through their travel and run interference at each step before saying it works.
- [2026-11-29] Material changed (PLA -> PETG) after design (user) -> confirm the material at the start; clearances, snap strain and shrink depend on it.

- [2026-11-29] Handle bolts clashed with the latch housing and could not be put in; the clash check had only tested moving parts (user) -> check all parts incl. hardware against everything, and simulate each fastener's insertion path and tool access.
- [2026-11-29] Temporary files were not checked at the later pauses, and the skill was not re-read for each new step (user) -> at every pause and every "done": run temp_check, report, ask before deleting.

- [2026-11-29] Creality Print 7.3 (Windows) has no headless command line: --slice opens the GUI and writes nothing; --export-3mf/--info are refused -> slice with OrcaSlicer's documented CLI and Creality Print's own (flattened) profiles, via the `slicer` MCP.
- [2026-11-29] PowerShell 5.1 Set-Content -Encoding utf8 writes a BOM; a JSON config with a BOM may not load -> write config files with UTF8Encoding($false) and validate with a JSON parser.

- [2026-11-29] An open box printed on its side turned the opposite wall into a ceiling: the slicer added 52-57 % support (35 h, 1.1 kg); found only by slicing -> slice every part before claiming "no supports"; an open box prints opening-up, tilted 45 deg if it is too big to stand flat.
- [2026-11-29] Round fillets on edges that touch the bed make a small overhang at the first layers -> use 45 deg chamfers (or nothing) on bed-contact edges, round fillets elsewhere.

- [2026-11-29] A part sized to 296.5 of a 300 mm bed passed my own bounds check but Creality Print warned "G-code path beyond plate" (wipes/supports/first layer reach further than the solid) -> keep at least about 10 mm margin on the bed, and confirm in the user's own slicer.

- [2026-11-29] A stopped script left Inventor busy; the next build could not save its new part, and a later Save opened a Save As window in the user's own project folder - nothing was saved, but the user saw it (user) -> stop a script only between COM calls, close all documents and clear dialogs before the next build, and make a failed save stop the script.
- [2026-11-30] A tilted part touched the bed along a line; the slicer put supports beside it and they ran off the plate -> give a tilted part a flat 45 deg chamfer foot (a few mm wide) to stand on, and test the bed margin in the user's own slicer.
- [2026-11-30] Saving an assembly by COM waited on Inventor's "save dependents" window -> after Save, check for open dialogs (list_dialogs) instead of waiting for the timeout.

## Hand calculations
- [2026-11-24] A formula was cited to the wrong book -> confirm source, section, edition; test the formula in a limiting case.

## Geometry and options
- [2026-11-24] Goal, budget and time came late -> ask at the start.

## Simulation
- [2026-11-24] A mesh check was true at one place only -> report mesh change at each place a result is read.
- [2026-11-24] Near the limit two meshes gave results on both sides -> give the range.
- [2026-11-24] Very fine meshes cost hours (user) -> coarse screening, fine only for the chosen design.

## Programs agreeing
- [2026-11-05] Two programs can agree and both be wrong -> agreement proves the solution, not the model.
- [2026-11-24] "Matches" compared deflection only -> compare stress too, or say deflection.
- [2026-11-24] Not every case was run in Nastran -> keep a coverage table (user asked).

- [2026-11-25] Three meshes coming closer to theory is not convergence when the steps do not get smaller -> report the steps, and find which refinement causes them.

## Honesty and process
- [2026-11-23] Said there was no Nastran API; there was -> search properly; "I did not find" instead of "there is none".
- [2026-11-24] Claimed every page was checked; installed packages silently -> report exactly.
- [2026-11-24] Called installer folders leftovers; installed software needed them -> check before advising deletion.
- [2026-11-06] Inventor crashed and closed the user's files -> save copies first; ask the user to close their files.
- [2026-11-23] Reports without sketches, loads and screenshots were sent back (user) -> always include them.
- [2026-11-24] Usage or context ran out mid-job -> handover early, warn at about 70 %.
- [2026-11-24] On "pause": stop solvers, save, confirm.
- [2026-11-25] A test in a copied folder passed only because it found the solver in the original folder -> test portability from inside the copy and read which paths it used.
- [2026-11-25] Something is missing on a PC -> do not skip the step silently: setup.ps1, tell name, source, size, get a yes (user).
- [2026-11-25] Programs were chosen without asking (user) -> first question of every job: what do you have, what do you want to use; then help with what is missing.
- [2026-11-25] Default values were taken too easily (user) -> ask, research (standard, data sheet, textbook the user wants), and tell the user when nothing is found.
- [2026-11-25] The program check missed Ansys (not in the Windows uninstall list) -> also check folders and variables, and always ask the user.
- [2026-11-25] Told the user an installer would probably not ask for admin rights; it did, and a nested installer (MS-MPI) hung -> say it can, start nested installers separately, check the install log and processes before advising to start over.
- [2026-11-26] A new, finer result made 'nothing over the limit' wrong in six places of a finished report -> after adding a result, search the whole report for every claim it touches (short answer, tables, decision, conclusion, still to do).
- [2026-11-26] A field-update script had the old report's path built in and would have changed version 1 -> new version = new file name; check every helper script's paths before running it.
