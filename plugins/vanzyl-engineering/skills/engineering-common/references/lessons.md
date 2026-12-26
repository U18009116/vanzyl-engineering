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

- [2026-12-07] A 45 deg tilted box printed on a 4 mm foot failed half way ("chattering"): its centre of gravity moved up to 80 mm outside the foot, and the slicer (supports at 40 deg) added nothing under the 45 deg floor, so no check showed it (user) -> for every tilted or tall part, compute the centre of gravity of the printed part at several heights against the base on the bed; if it leaves the base, add designed support fins/props with breakaway tabs. The slicer does not check this.
- [2026-12-07] A printed slide latch was loose and its detent never clicked: the 0.5 mm bump was smaller than the slider's own 0.4 mm play in the dovetail, which the spring itself pushes open (user) -> size a snap/detent against the worst-case play and print tolerance in the same direction (bump at least 1 mm more than play + 0.3 mm), use a long, flexible spring arm, and print a small test piece of the real joint (same orientation) before the big part.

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

- [common] 2026-12-07 Parts that fill the bed (Pika case, 296.5 of 300 mm): tree supports lean outward and reached 0.2 mm from the bed edge. Check the extents of the exported G-code per feature type, Do NOT switch to Normal(auto)/Snug to keep them inside: on tall tilted prints it made 1 mm columns up to 230 mm tall (user caught it). Paths inside 0..300 are allowed; keep tree supports. Creality Print's 'G-code path goes beyond plate boundaries' warning on the K2 Pro also comes from its own start purge line (Y -1); check with a small part in the middle before you blame the model.

- [common] 2026-12-07 Sliding detents and latches: check ROTATION, not only straight play. A slider held by one guide can rock about it, and a bump far from the guide then lifts out by angle x lever arm (Pika v7: 0.3 mm gap over a 33 mm lever lifted the bump about 1 mm). Use two guides far apart, and put the spring in a designed finger. The user saw this from the print; the motion check (pure translation) did not.
- [common] 2026-12-07 Printed snap catches: put the finger in compression with the load offset toward the catch side, so it bends deeper into the catch (self-locking). Print fingers so they bend along the extrusion lines (lying flat), never across layers.
- [common] 2026-12-07 Built-in print supports (fins) must be easy to remove: touch the part only with tapered tips (about 0.6 x 0.8 mm), not full-width tabs welded into the part. PETG welds strongly to itself. Check in the G-code that the slicer keeps the tips (supports may sit on their own layer heights).
- [common] 2026-12-07 Measure support THICKNESS from the G-code (include G2/G3 arcs), not only the support share. Tall slender supports (more than about 20 x their width) fall over. On the Pika bottom: Normal/Snug gave 0.4-1 mm columns up to 230 mm tall; Tree(auto) default gave 5-11 mm trunks.

- [common] 2026-12-09 3D print, tilted 45 deg part: raising the tree-support angle above the face angle (40 -> 50 deg on a box tilted 45 deg) puts supports under EVERY 45 deg face, inside and out: bottom went 17 h / 757 g / 3.5 % support -> 2 d 15 h / 1734 g / 67 % plus a 'lost branch' error. Keep the threshold below the tilt angle; for rough tops of tall tilted prints check layer cooling (min layer time) and stability first, not more support.

- [common] 2026-12-18 Design jobs: ask the user's TOTAL BUDGET at intake and price every part against it with a local supplier before modelling (seat box: the first idea was far over the budget, found late). Moving parts (hinges, struts, latches) must be off-the-shelf products with a data sheet or a dimensioned listing, never drawn "lookalikes" (user rejected a drawn piano hinge).
- [common] 2026-12-18 The user counts RS Components SA and Essentra SA as importers: look first at local merchants (Premium Aluminium, ASAP Steel, Takealot sellers in stock in JHB/CPT), and use RS only for its data sheets. RS/Essentra pages block automated fetch (403); the built-in browser reads RS, and RS data sheets are PDFs at docs.rs-online.com.
- [common] 2026-12-18 Ask questions ONE AT A TIME when the user asks for that, with real examples (links, prices) in the options; "show me examples" means the options were too abstract.
- [common] 2026-12-18 Lid swing clearance: include the lid THICKNESS (the top rear corner leads past 90 deg). Seat box: 250 mm clearance gives 120 deg, not the 130 deg first claimed from the lid depth alone.
- [common] 2026-12-18 Gas struts must not be the end stop past 90 deg (lid weight pulls them in tension at full stroke). Check strut length vs angle: geometry with the length peaking before the open angle makes the strut stop the lid early. Add a separate stop (cable) and keep the strut short of full stroke.
- [common] 2026-12-18 A front-hinged lid with only ~10 mm free at the back and ends needs a latch worked from the top (cam lock through the lid); check this before choosing the hinge side.
- [common] 2026-12-18 Gas strut layouts: besides stroke and "length rises all the way", check the strut body clears every sheet edge at every angle (rod/cylinder radius + 2 mm). It cost 5 deg of opening on the seat box; say so to the user.
- [common] 2026-12-18 Bought items and stock sections: compare at least 4-5 local South African shops (hardware chains such as Builders, Leroy Merlin, Mica, Chamberlains, Cashbuild, Buco, plus metal merchants), each price with link and date, before choosing a design or calling an option too dear. One shop is not research (user said it several times).
- [common] 2026-12-19 Folded sheet parts: before calling it makeable check (1) hole edge to the inside of the bend >= 2t + r (2.5t + r above 25 mm), else cut after folding; (2) punch + holder height for the last bends of a four-sided tray > wall height / cos 45; (3) tread pattern in a joint adds to the rivet grip and to the gap; (4) the alloy and temper the LOCAL shop really stocks (1.5 mm treadplate in Gauteng: 1050-H14 or 5754-H16), because it changes both the limit and the bend radius; ask for a test strip.
- [common] 2026-12-19 Make the cutting list (stock length incl. saw cuts, nesting on the sheet) BEFORE the budget: all 38x2 angles fitted in one 6 m length and the two trays in 60 % of the sheet, which took about R560 to R1400 off the cost.
- [common] 2026-12-19 Check that every modelled section exists: a "73x38x2 angle" was drawn as if it could be bought; it must be folded from offcut.
- [common] 2026-12-19 "Very short report" (user): cover + about 10 pages; drop control sheet, index and lists, start few chapters on a new page. The full house front matter gave 22 pages.
- (2026-12-20) 3D-printed latches on large parts: a small test piece fitted at 0.20 mm per side, the real 300 mm case jammed and the lid had bowed about 2 mm. Use 0.35 mm or more per side, reach at least 4-5 mm, lead-in ramps that catch 3-4 mm of lift, 3 mm free at entry windows, and supply 2-3 heights of the cheap part. Check with the lid deliberately lifted, not only in the perfect position.
- [common] 2026-12-20 Show pictures of the complete assembly with every new design without being asked, and judge the looks first: spring slots through a visible face were rejected as ugly. Turning the print direction can hide them, but then check the spring across the layers (strain under about 1 %).
- [common] 2026-12-20 When a mechanism fails, do not refine the same idea: first show at least 5 fundamentally different concepts as simple animated 3D models and let the user choose (user).
- [common] 2026-12-20 Look at a picture after every automatic rounding script: it removed a hook lip completely and all clash checks still passed (less material never clashes). Add a size check on the key feature.
- [common] 2026-12-20 Tilted 3D prints: compute the centre of gravity against the bed contact at every height. A 45 degree lid on a 4 mm foot leaned 104 mm outside it and got rough at the top. Build fins into the file, and give every feature that starts in mid-air its own post.
- [common] 2026-12-20 Strength calculations assume solid plastic: check walls and infill in the slicer project (default was 2 walls, 15 %) and send the .3mf, because an STL carries no settings.
- [common] 2026-12-20 PowerShell traps: [Math]::Min(5, $x) rounds to whole numbers (write 5.0); $O and $o are the same variable. Both gave false check results or errors.
- [common] 2026-12-21 The user's answer (real leather, shown with example photos) stayed on a "still to ask" list in the notes, the question was asked again (user) -> the moment the user answers or shows an example, write the decision into the notes and strike it from every open-question list in the same step; before asking anything, search the conversation and notes for an earlier answer, examples included.
- [common] 2026-12-22 Open questions were put as a list at the end of a long message; the user expected step-by-step popups (user) -> popup questions are now the rule in SKILL.md.
- [common] 2026-12-22 A project folder had been unzipped only partly: the zip still held a folder with the product manual -> compare the zip's file list with the folder before saying what is there or missing.
- [common] 2026-12-22 The load was expected "from the drawings", but no drawing gave the water level -> say so plainly, search letters, quotes and hand sketches for a physical limit, name it as a limit and not as a measured value, and ask for the real one.
- [common] 2026-12-22 A rating in a letter came from one supplier e-mail without datum or calculation -> trace every rating to its first source and say what it does not state.
- [common] 2026-12-22 Reading old projects: scanned PDFs have no text (render to pictures, zoom crops), Outlook .msg files open with olefile, phone photos (HEIC) with pillow-heif. Install into a temporary folder with pip --no-deps --only-binary :all: when pip says the dependency graph is too complex.
- [common] 2026-12-22 A sketch script saved to a path relative to another folder and failed, so the old picture was still there -> save next to the script (__file__) and look at the new picture before showing it.
- [common] 2026-12-22 The intake list was read but not worked through: textbook, standard, allowed changes and site limits were never asked, the textbook only mentioned in passing (user) -> intake.md checklist, no empty line, is now a gate.
- [common] 2026-12-22 The stage result was shown before the independent review was done, and a wrong number had to be withdrawn -> review first, then show.
- [common] 2026-12-22 Hand marks on drawings: zoom every page, list every mark, also unlabelled ones, and confirm by popup what exists and what is proposed; show it as a table (existing / proposed), not in a sentence (user).
- [common] 2026-12-22 The reviewer was started once, for the numbers only; nobody checked that the plugin itself was followed, so skipped intake questions went unnoticed until the user saw it (user) -> process audit after intake and at every gate.
- [common] 2026-12-22 The user could not see what the agents, solvers and reviewer were doing (user) -> live progress page on the right for every job, see SKILL.md.
- [common] 2026-12-22 A command time limit stopped a solver after 13 of 93 cases and it looked like a solver fault -> time one case first, then run long sets in the background without a limit, and compare the number of finished cases with the number asked.
- [common] 2026-12-22 The first progress panel showed everything at once, a frame round each item and the same fact twice; the user called it messy -> one view at a time behind buttons, one bar style, details behind "Show", frame only for what the user must do.
- [common] 2026-12-22 A panel was announced as open while another tab hid it -> check the app's layout before saying the user can see something, and close test tabs first.
- [common] 2026-12-26 The reviewer rule was in the skill, but it was read as "for calculations only" and skipped for a document and plugin job (user) -> it holds for every request of three steps or more, and the plugin now checks it itself. A rule that matters is built into the plugin, not only written down.
- [common] 2026-12-26 The progress panel moved only when an update command was typed, so it showed the old job (user) -> it now reads the chat itself. Never build a status display that depends on somebody remembering to update it.
- [common] 2026-12-26 The report's own list of missing information left out anchors, survey levels and drawing numbers -> have the reviewer collect the list independently from the job files first, then write.
- [common] 2026-12-26 Edit scripts with several replacements stopped half way while the rebuild still ran, twice -> check that each text occurs exactly once, write the file only at the end, and stop before the rebuild (`set -e` or `&&`).
- [common] 2026-12-26 A search of the whole disk for one program ran into the time limit -> ask `where` or look in the usual folders.
- [common] 2026-12-26 An animation from real results (PyVista pictures, ffmpeg) rendered in four parallel parts took 45 s; ffmpeg 9 needs `-fps_mode passthrough` in place of `-vsync`.
- [common] 2026-12-22 A very long heredoc in the shell tool hung and the file was never written -> write long scripts with the file tool.
- [common] 2026-12-26 A block on starting solvers looked at the command text only; replayed on the saved chats it caught 1 real start and missed 37, because jobs start the solver inside a script, and it even refused the command that records the user's permission -> test a guard on real past commands, wanted and unwanted, before calling it a block, and always test its way out.
- [common] 2026-12-26 A repair of one example broke another that imports it -> search who imports or calls a file before changing it, and run those too.
