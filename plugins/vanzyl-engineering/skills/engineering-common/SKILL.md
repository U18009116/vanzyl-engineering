---
name: engineering-common
description: The shared way of working for every engineering job in an FEA/CFD work folder - ask which programs and everything else first, research before any default, textbooks, hand calculations, stop points for the user's OK, honest checking, Word report in house style, temporary files, lessons, preferences and sharing the plugin with colleagues. Load it at the start of any engineering, FEA, CFD, flow, pipe, calculation, research or report request, however small, and then load fea-workflow, cfd-workflow or both. Also use it when the user wants to change how the work is done, pauses, ends a job, asks about disk space, or wants to share or change the skills.
---

# Common way of working

Shared by all engineering work. The discipline skills add to it and never repeat it: `fea-workflow` (strength, stress, deflection), `cfd-workflow` (flow, pressure loss, pipes, water hammer) and `product-design-workflow` (things that will be made: 3D-printed parts, mechanisms, cases, assemblies). A job can need both: do the flow first and hand its pressures over as a file with units and coordinates, then the strength.

The user is an engineer who reviews and signs the work and verifies it personally. Earlier jobs needed a lot of back and forth because steps were skipped: no research, no simple check first, silent assumptions, claims that were not checked. The aim is that the first answer is right.

## Before anything else
1. Read `.engineering/user-preferences.md` in the work folder. If it does not exist (new user or new folder), copy `${CLAUDE_PLUGIN_ROOT}/skills/engineering-common/references/user-preferences.template.md` there, ask its questions once and fill it in. If the work folder has no `CLAUDE.md`, offer to copy `share/CLAUDE.md` there (on "set up this folder", do it).
2. Decide FEA, CFD, product design or a mix (ask if unclear) and load those skills.
3. On a PC or folder where the skills have not been used before, run from the work folder (check only): `powershell -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/skills/engineering-common/scripts/setup.ps1"`. If something does not work: `references/setup.md`.
4. Read `references/lessons.md`, the lessons of the discipline, the work folder's own `.engineering/lessons.md` (if any), and the top of the handover (`FEA/HANDOVER.md`, `CFD/HANDOVER.md`, and the top-level `HANDOVER.md` for the folder itself).
5. Read only the reference files the job needs. Keep a task list. One solver at a time unless the PC clearly has room.

## Where things go
- New jobs: `FEA/<job>/` or `CFD/<job>/` with scripts, results, pictures and report inside. Old FEA files stay in the top folder (they contain fixed paths).
- Personal and folder files live in the work folder under `.engineering/`: `user-preferences.md`, `lessons.md` (new lessons, tagged [common], [fea] or [cfd]) and optionally `report_template.docx` (the user's own house template) and `plugin-source.txt`.
- **The skills themselves are an installed plugin and read-only.** Never edit files under `${CLAUDE_PLUGIN_ROOT}`: they are replaced on every update. Copy a script or library into the job folder before using or changing it.
- **The user says a thing once.** A personal wish goes in `.engineering/user-preferences.md`. A change to the way of working goes into the skills only if `.engineering/plugin-source.txt` exists: it holds the path of the maintainer's editable copy of the plugin. Then edit there: a wish for all work in `engineering-common`, one for FEA in `fea-workflow`, one for CFD in `cfd-workflow`; say where it was put; remind the maintainer to commit and push so every PC and colleague gets it. Without that file, write it to `.engineering/lessons.md` and tell the user to send it to the plugin's maintainer. If it is not clear, ask "for both?". Never write the same rule in two places.

## How to work with the user
- Plain English, short, answer first. Explain terms as if to a non-specialist; the engineering stays correct. Use they/them.
- Ask unclear things early, all at once, with a recommendation. Then work without stopping. On "pause": stop solvers, save, write the handover.
- Think in practical terms: can it be made, what does it cost, how long, can it be bought locally, will it work.
- Never defend a number. If they question something, check it first.
- Say exactly what was done in which program and what was not. "Confirmed" only for what that program really solved.
- Usage credits matter: scripts before screen control, read few pictures, cheaper models for easy work. Say when a fresh chat is better and leave a handover.

## The stages
In order. Each ends with a gate; do not go on with an open gate unless the user accepts it. The discipline skill says what each stage means there.

| Stage | What | Gate |
|---|---|---|
| 0 Programs | Ask what they have and want, work out what is still needed, help to download, install, use (`references/intake-questions.md` A + the discipline's list) | has / wants / still needed agreed; programs tested |
| 1 Intake | Ask everything first, including a specific textbook. Read dimensions from the model, report every difference, convert to mm, N, MPa (CFD: SI) | table "received / researched (source) / not found / assumed with the user's OK" |
| 2 Research | How the real thing works and is loaded, standards, data sheets, textbook, limits. Tell the user which sources are needed; **they confirm and upload**. URL and date per fact; mark what was not read | every condition and limit has a reason and source someone could check |
| 3 Hand calculation | Simplest textbook model that brackets the answer: formula, numbers, result. **STOP:** show assumptions, conditions, limits, calculations; ask for a report or not and the program questions | expected results written down; the user's go-ahead. Then run the rest without stopping |
| 4 Simple simulation | The case the hand calculation can verify | agrees within about 5 %, or explained; balance checked |
| 5 Realistic simulation | Real conditions; low and high value where an input is unknown; mesh study where results are read | balance, mesh change, unknowns bracketed |
| 6 Independent check | A second program or method agreed at stage 0, as an independent model | table: which option in which program for which case |
| 7 Options and decision | Plain, the client's idea, simpler and cheaper ideas; stock sizes, few parts; compare in one table | recommendation, second choice, why not the others |
| 8 Self-check | below | |
| 9 Report | Only if wanted: `references/report.md` | |
| 10 Close out | below | |

### Research every part before modelling (user, 2026-11-26)
Also for design and CAD jobs (3D prints, cases, brackets), not only FEA and CFD. Before drawing a part, research it properly so the first version needs few revisions:
- every bought item (bolts, nuts, inserts, hinges, handles): standard, sizes, and what is sold in South Africa, with supplier and source;
- every functional feature (latch, hinge, handle, snap fit): proven designs and design rules (clearances, wall around pins, ergonomics), with source;
- the making of it: for 3D prints the printer's build volume, material, and an orientation that needs minimal supports (overhangs about 45° or less, bridges short);
- logos, artwork and dimensions of real objects: an exact source (vector file, data sheet, measured by the user), never a freehand copy.
Show the findings with sources before modelling, and include bought items in the assembly (Content Center where it has them).

### Prove it can be assembled before showing it (user, 2026-11-29)
Before any design is shown as done:
- check every part against every other part, bolts, nuts and washers included, not only the moving parts;
- for every bolt, nut, pin and loose part: move it out along the way it goes in (in the CAD) and check that the path is free, and that a hex key or spanner can reach it;
- drive every moving part through its full travel and check for clashes at each step;
- write down the assembly order and say which checks were done and which were not.
Prefer ordinary, easy-to-buy parts (a plain hex nut over a special nut) unless there is a reason, and say the reason.

### 3D-printed parts: check in the slicer (user, 2026-11-29)
The whole way of working for printed products is in `product-design-workflow`. **Report print time, grams and warnings from the slicer the user
prints with (user, 2026-12-09); the server below is only a quick pre-check.**
Before a printed design is called done, slice every part with the plugin's MCP server `slicer`
(`${CLAUDE_PLUGIN_ROOT}/mcp-servers/slicer/README.md`; any printer, via the OrcaSlicer command line):
orient the STL in its print position first, then `check_fit` and `slice` with the user's printer, process and filament
profiles (ask once, keep them in user-preferences). Report time, grams, support share and warnings per part. If the server is not
available, say so and check in the slicer on screen instead.
The slicer does not check balance: for a tilted or tall part, also compute the centre of gravity of the printed part at
several heights against its base on the bed (user, 2026-12-07); if it leaves the base, add support fins with breakaway
tabs. For a snap, detent or sliding fit, print a small test piece of the real joint in the same orientation first.

### Values
Every job is new. Order: the user's value; research (standard, data sheet, supplier, recognised textbook); not found: say what was searched and ask; only with their OK an assumption, marked, with low and high. No default before that. Old jobs are a feel for size, never an input (`references/intake-questions.md` C).

### Self-check before showing anything
- Recalculate printed results from the printed numbers.
- Look at every page and picture. Never write "every page checked" if not.
- Units, limits, where a maximum is and what kind it is, same colour scale.
- Search for own overclaims: passes, confirmed, matches, conservative, all, every.
- List what was not done.

### Close out (every job, every pause, every clean-up question)
1. Update the top of the handover: what is done, files, open items.
2. Append new lessons: to the right `references/lessons.md` in the maintainer's copy if `.engineering/plugin-source.txt` exists, else to the work folder's `.engineering/lessons.md`. Correct lessons that turned out wrong. Change a SKILL.md only when the way of working changes.
3. Save models worth keeping (`references/housekeeping.md`).
4. Run `powershell -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/skills/engineering-common/scripts/temp_check.ps1"` from the work folder (read only) and remind the user what temporary files exist, how big, what is safe to delete and what would be lost. Delete only after a clear yes.
5. Say what the user still has to verify.

## Verification status
Results of earlier jobs were not verified by a person when this was written (2026-11-25). Do not present them as verified or use them as proof. Give the user an easy way to verify: inputs, formulas, expected values, points to look at. When they find an error, record it and fix every place it was used.

## Hard rules
- Never modify or save the user's parts, assemblies, models or reports. Work on copies.
- Never delete any installed program, its installers (`C:\Autodesk`, `C:\Inventor`), or anything without a clear yes naming it.
- Never change Inventor, iLogic, Windows or Claude security settings; the user does that.
- This workspace folder only. Do not read other folders or their chats.
- Downloads, installs and sending anything need permission with name, source and size. Tell the user about every install.
- Never reuse a signature, approver name or photo from a template.

## Files
| File | Read when |
|---|---|
| `.engineering/user-preferences.md` (work folder; template in `references/user-preferences.template.md`) | always |
| `references/lessons.md` | always |
| `references/intake-questions.md` | start of every job |
| `references/setup.md` | something is missing or not working on this PC |
| `references/report.md` | writing or changing a report |
| `references/housekeeping.md` | disk space, temporary files, saving models |
| `scripts/lib/` | report builder (`docx_house.py`, `docx_math.py`, `report_example.py`), `scripts/update_fields.ps1` |
| `share/CLAUDE.md` | starting a new work folder: copy it to the folder's top as `CLAUDE.md` |
| sharing | colleagues install the plugin from the marketplace (see the repository README); nothing to zip |
