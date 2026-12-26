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
- **Every requirement is said only once (user, 2026-12-21).** The moment the user states a requirement, decision or example, write it down in their exact words with the time, and save any example photo into the job folder next to it. Describe a photo by looking at it again, never from memory; when a note and the photo disagree, the photo wins; if a detail cannot be seen, research how the real thing is made (it is never a reason to guess or to ask again). Before showing any result, tick it against that list and put it side by side with the photos. Never ask again about something already said.
- Plain English, short, answer first. Explain terms as if to a non-specialist; the engineering stays correct. Use they/them.
- Ask unclear things early, as popup questions, step by step (section "Popup questions"). Then work without stopping. On "pause": stop solvers, save, write the handover.
- Think in practical terms: can it be made, what does it cost, how long, can it be bought locally, will it work.
- Never defend a number. If they question something, check it first.
- Say exactly what was done in which program and what was not. "Confirmed" only for what that program really solved.
- Usage credits matter: scripts before screen control, read few pictures, cheaper models for easy work. Say when a fresh chat is better and leave a handover.

## The stages
In order. Each ends with a gate; do not go on with an open gate unless the user accepts it. The discipline skill says what each stage means there.

| Stage | What | Gate |
|---|---|---|
| 0 Programs | Ask what they have and want, work out what is still needed, help to download, install, use (`references/intake-questions.md` A + the discipline's list) | has / wants / still needed agreed; programs tested |
| 1 Intake | Ask everything first by popup, including a specific textbook; `intake.md` complete. Read dimensions from the model, report every difference, convert to mm, N, MPa (CFD: SI) | table "received / researched (source) / not found / assumed with the user's OK" |
| 2 Research | How the real thing works and is loaded, standards, data sheets, textbook, limits. Tell the user which sources are needed; **they confirm and upload**. URL and date per fact; mark what was not read | every condition and limit has a reason and source someone could check |
| 3 Hand calculation | Simplest textbook model that brackets the answer: formula, numbers, result. **STOP:** show assumptions, conditions, limits, calculations; ask for a report or not and the program questions | expected results written down; the user's go-ahead. Then run the rest without stopping |
| 4 Simple simulation | The case the hand calculation can verify | agrees within about 5 %, or explained; balance checked |
| 5 Realistic simulation | Real conditions; low and high value where an input is unknown; mesh study where results are read | balance, mesh change, unknowns bracketed |
| 6 Independent check | A second program or method agreed at stage 0, as an independent model | table: which option in which program for which case |
| 7 Options and decision | Plain, the client's idea, simpler and cheaper ideas; stock sizes, few parts; compare in one table | recommendation, second choice, why not the others |
| 8 Self-check | below | |
| 9 Report | Only if wanted: `references/report.md` | |
| 10 Close out | below | |

### Popup questions, step by step (user, 2026-12-22)
**HARD RULE: every message that asks the user something asks it as a popup. Never a question in ordinary text, not even a short one or a go-ahead.**
**HARD RULE: the intake list is never skipped or shortened silently.** At the start of every job copy the checklist of `references/intake-questions.md` (section D) to `intake.md` in the job folder and fill in every line: answered / found in file (source) / researched (source) / asked, not answered. No hand calculation or simulation before no line is empty. The reviewer checks `intake.md` first.
Every open point is asked with the popup question tool (`AskUserQuestion`), never only as a list at the end of a message.
- At every gate (stages 0, 1, 2, 3, 7 and 9) and whenever a value, scope or method is unclear. First read what the files can answer.
- One topic per popup, the most deciding one first. Use each answer before asking the next; put questions together only when they do not depend on each other.
- Each option says what it means for the result. Recommended option first. Include "I do not know" where that is a real answer, and say what is done then (research, or low and high values).
- Say in the question what was found and why it matters: the user may see only the popup.
- Go on until nothing that decides the result is open, then repeat the answers in one short table and save them in the job folder.
- No popup tool, or the user is away: ask one question at a time in the chat. Never fill in the answer yourself.

### Several agents for research and review (user, 2026-12-22)
The user asked for this as a standing rule, so no separate permission is needed to start these agents.
- Stage 1 and 2 of a job with documents, drawings, photos or standards: split the reading and research over several agents working at the same time, one subject each (for example drawings, photos, supplier documents, contract documents, web research on supports and limits). A small question with one or two sources: one agent or none; say so.
- Each agent gets: background, exact files, what to find, "quote file and page, mark CLEAR / HARD TO READ / NOT FOUND, never guess, seen apart from inferred", read-only on the user's files, no client or personal names in web searches, and a report file.
- An agent's report is not proof. The main session opens the source of every number that decides the result, and settles contradictions between agents at the source.
- Copy the agents' reports to the job folder (`research/`); temporary folders are cleared.

### Standing reviewer (user, 2026-12-22)
The agent `vanzyl-engineering:engineering-reviewer` checks the work as it goes on, independent of whoever did it.
- **HARD RULE: the agent is there throughout the entire job, from the first question to close out, to make sure everything is followed and in order (user, 2026-12-22).** Start it at the start of the job, before the first intake popup, and have it check the question list. Then call it at every gate, after every change of plan or new user answer that affects the work, and before anything is shown, sent or closed out. It works when it is called, so calling it is the main session's duty: put "reviewer check" as a step in the task list after every stage. No stage is done without its line in `review_log.md`.
- **Every request of three steps or more, not only calculations (user, 2026-12-26):** a list, a report change, a plugin change too. Start it with the first step, in parallel with the work. The plugin repeats this rule with every message and holds the first attempt to finish without a reviewer (three steps, or 15 actions without a step list), or with a serious finding of this chat still open or none recorded. That is a safety net: it cannot see everything, so do not wait for it. A user who does not want the hold puts `reviewer hold: off` in `.engineering/user-preferences.md`.
- **It checks two things: that this plugin was followed (process audit) and that the work is right (technical check).** The first full process audit is right after intake, before any calculation; then one at every gate. Not starting it is itself a broken rule.
- Call it at the end of every stage, 0 to 10, before the result is shown to the user. Give it the job folder, the stage, the source files and the claims to check, not the answer you hope for.
- Keep the same reviewer for the whole job (continue it with `SendMessage`), so it remembers its open findings. Start a fresh one for the final report.
- It only reports. The main session fixes, or explains with evidence why not, and has the fix checked again.
- A gate stays open while a CRITICAL or MAJOR finding is open. Keep `review_log.md` in the job folder: stage, finding, severity, what was done.
- Tell the user in one or two lines what the reviewer found, also when it found mistakes. If the agent type is not available, start a general agent with the text of `agents/engineering-reviewer.md`.

### Live progress panel on the right (user, 2026-12-22 and 2026-12-26)
The user always wants to see, without asking for it, in new and in existing sessions: what is being done now, how far it is, which agents and calculations are busy, what the reviewer noticed and corrected, and a history of earlier work. It must look nice.
- The plugin's panel "Job progress" opens by itself in every folder with `.engineering`, and in any chat that uses this plugin. `/progress` opens it again. It reads the chat itself every few seconds; steps, agents and history need no command. **The step list (`update_plan` in the desktop app, the task list in the terminal) is what it shows. Give every request a step list and keep it true at every step**; plain names, one step in progress.
- Views: Now (steps, agents, calculations), Reviewer, Job (the eleven stages), History (earlier requests of this folder with their steps).
- What the chat does not show is recorded with `<this skill>/scripts/progress/progress.py` in the same step as the event itself. The eleven stages of a job do need it, from the work folder: `<job folder> init "<title>"`, then `stage` when a stage starts or ends. For a small request use `.engineering/now` as the folder; it has no stages. `find` for every reviewer finding and again when it is corrected; `worker` with `--count` for solver files, or for an agent with `--total` and `--file` (same name as the agent's description; the agent writes "3/8 what it is doing" to `<job folder>/progress/<name>.txt`); `say`, `ask`. All commands are at the top of the script.
- **Stage rules (2026-12-26).** `stage N busy` prints the few rules that matter most in that stage (`references/stage-rules.md`), and the plugin repeats them with every message while the stage is busy. This file wins; change both together. `stage N done` is refused while a CRITICAL or MAJOR finding is open (or `find ID --state accepted --fix "<the user's words>"`), and stage 1 while `intake.md` has an empty line.
- **Simulation gate.** The plugin refuses to start a solver until stages 0 to 3 are done, `intake.md` is complete and a stage from 4 on is busy. What is still open is then asked with popup questions, programs first, one topic at a time (user, 2026-12-26). It looks into scripts too, but can miss one: the rule holds anyway. A script with a solver of its own gets the line `# solver` near the top, so that it is recognised. Self-tests and benchmarks are free. Each chat is linked to its own job by `init` or `show`; a new chat that goes on with a job runs `<job folder> show` first. Only when the user says to simulate anyway: `<job folder> allow "<their words>"`, which ends with that stage. Never write such words yourself. Off: `simulation gate: off` in `.engineering/user-preferences.md`, by the user's choice.
- When the plugin was updated during a chat, it says so: load this skill again.
- Progress is counted, never guessed. Findings in plain words; "corrected" only after the change was made, "closed" only after the reviewer checked it again.
- A session that was already open gets a new version of the panel only after the app or the session is restarted: say so after every update. If the app shows no panel, say so and use `serve` (a local web page).
- Keep it calm: worker names of a few words, `say` one or two short sentences.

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
Do this first, then the standing reviewer.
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
6. If information is missing, make a separate short list to share (user, 2026-12-26): `references/report.md`, "Information still needed".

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
| `references/stage-rules.md` | printed by the script at every stage; read it when changing the rules |
| `references/setup.md` | something is missing or not working on this PC |
| `references/report.md` | writing or changing a report |
| `references/housekeeping.md` | disk space, temporary files, saving models |
| `scripts/lib/` | report builder (`docx_house.py`, `docx_math.py`, `report_example.py`), `scripts/update_fields.ps1` |
| `share/CLAUDE.md` | starting a new work folder: copy it to the folder's top as `CLAUDE.md` |
| sharing | colleagues install the plugin from the marketplace (see the repository README); nothing to zip |
