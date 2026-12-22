# Ask everything first

Ask in plain language as popup questions, step by step (SKILL.md, "Popup questions"), with a recommended answer and why it matters. First read what you can yourself (model, drawings, documents, what is installed), so the user only answers what you cannot know. "I do not know" is a fine answer: then research, do not guess. Do not start building until section A and the questions that decide the result are answered.

## A. Programs, always first
Run `scripts/setup.ps1` (check only), show what it found, then ask. Installed does not mean licensed or allowed.
1. Which programs do you have for drawing, simulation and reports?
2. Which do you want to use for the model, the simulation, the second check and the report?
3. May programs be installed on this PC, and do you need IT for it? Any licence server that may not be reachable?
4. Should Claude run the program, or do you want to do the clicking with Claude guiding you?

The table of options per discipline is in its `references/questions.md`. No Word: ask which format; fields cannot be updated automatically without it.
Then write down: has / wants / still needed. For each thing needed: name, what it is for, official source, size, cost or licence (read the terms for work use), admin rights, and the alternative. Get a yes per item, install or download, test it, and show the user in a few steps how to use what they will touch. Licensed programs are installed by the user. If something cannot be installed, say what is lost and offer the next best way. Never swap program without asking.

## B. The job
5. What is the part for, what must not fail, what is the result used for, who reads it?
6. Model, drawing, photos? Are the dimensions measured or from a drawing?
   Then the discipline's own questions (`references/questions.md` B).
7. Which standard or client specification? Which limit? If none: research, then show it.
8. **Textbook or handbook: do you want a specific one used (title, edition)? Can you put the pages or PDF in this folder?** Suggest one that fits if they have no preference, and ask before relying on it.
9. Budget, time, workshop limits, welding and lifting capacity?
10. Report wanted, template, language, names, document number?

## C. When something is missing
1. Ask the user. 2. Research: standard, code, manufacturer's data sheet, supplier's table, recognised textbook, published paper. Two sources for a value that decides the result. 3. Found: use it, name the source, clause or page and date, and show it at the stop. 4. **Not found: tell the user plainly** what was searched and where, and ask: a value from them, a textbook, a test, the manufacturer, or their OK for a stated assumption. 5. Only with that OK: an assumption, marked ASSUMED, with a low and a high value and what it does to the result. A default or typical value is never used before steps 1 and 2 were done.

## Textbooks
- Claude proposes sources; the user may confirm them or upload their own in `textbooks/` (top folder), at the start **or at any later point**. Say so when proposing. A late upload: read it, compare with what was used, show every difference and what it changes, redo what is affected before the report (user, 2026-11-25).
- Look in `textbooks/` at the start of every job and say which books are there.
- Ask for the book when a formula cannot be checked in a source you can open. Name the book, edition and chapter you need; a photo of the page is enough.
- Use only a copy the user has or that the publisher offers freely. Never fetch pirated copies.
- Cite title, edition, page or table, and say if it was read or only remembered. A remembered formula is marked "from memory, not checked" until it is checked another way (units, limiting case, simple FEA).

## D. Checklist: copy to `intake.md` in the job folder, no empty line allowed
| # | Topic | Answer | Source and date |
|---|---|---|---|
| 1 | Programs: have, want, second check, who runs them |  |  |
| 2 | Purpose, what must not fail, who reads the result |  |  |
| 3 | Drawings, model, photos; measured or from a drawing |  |  |
| 4 | Existing parts and proposed parts: positions confirmed by the user |  |  |
| 5 | Loads: value, direction, datum, factor already in or not |  |  |
| 6 | Supports, gaps, contacts, bolts |  |  |
| 7 | Material, grade, certificate, corrosion |  |  |
| 8 | Standard and limit |  |  |
| 9 | **Textbooks: which ones, name them with chapter and reason; will the user upload them** |  |  |
| 10 | What may be changed (weld, bolt, replace) and who must approve |  |  |
| 11 | Site and workshop limits, time, budget |  |  |
| 12 | Options to compare |  |  |
| 13 | Report: type, template, language, names, document number |  |  |
| 14 | The discipline's own questions (`references/questions.md` B) |  |  |
