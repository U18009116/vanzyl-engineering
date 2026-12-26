# Report

Ask at the stop after the hand calculations whether a report is wanted. Word only unless asked. Template: the user's own house template if the work folder has `.engineering/report_template.docx`, else the plain `assets/report_template.docx` (logo placeholders, no names or signatures). A custom template needs the same `@@` markers. Filled by `scripts/lib/docx_house.py`; start from `scripts/lib/report_example.py`. Copy `${CLAUDE_PLUGIN_ROOT}/skills/engineering-common/scripts/lib` into the job folder as `lib/` and add that to `sys.path`, so the job keeps working after plugin updates. Names, document number and signatures stay blank unless given.

Before rebuilding, check whether the user edited the Word file (modified time, not open). If so, carry their edits over first.

## Order (shows the thinking)
1. Introduction: background, information received (as received / used, in mm), question, **short answer**, report structure.
2. Assumptions, boundary conditions, load cases, with sketches; load calculations; how results are judged.
3. How the simulation (FEA, CFD or both) was set up: programs, geometry, mesh, loads or flow conditions, with screenshots; how the models were checked.
4. Step 1: simplest case. 5. Step 2: the client's idea. 6. Step 3: better or cheaper idea. Each: picture, result, plain-English meaning.
7. Recommendation: comparison table, drawing, cutting list, welds, South African availability, second choice.
8. Other options tried.
9. Summary of results (table of all options with program per number), decision table (why, why not), conclusion.
10. What still has to be done (before making, before testing, not done in the FEA).
11. References. Appendix: calculations.

## Rules
- Clear, concise, plain English, readable by a colleague. mm, N, MPa.
- Every calculation is a numbered Word equation (formula, then numbers, then result), one per line, referred to as "Equation n". Printed numbers are recalculated automatically in the script.
- Sketch of every load and support; screenshot of mesh and loads; stress pictures without mesh and with outlines; close-up of every hot spot.
- Say what each number is and where (check 1 or 2, program, stiff or soft, local or general). Explain every range.
- The stress examples in this file are for FEA; for CFD the same rules hold for pressure, velocity, losses, forces and mass balance.
- References numbered, checked one by one. Mark what was not read in full. No invented clause numbers.
- Summary table and conclusion with why and why not.
- Corrections to earlier reports are listed openly; old reports are marked replaced.

## Clean, not messy (user, 2026-12-26: a 28-page report was "very messy", the good work did not show)
- The first two pages carry the job: question, answer, one picture, one comparison table, what must be decided. A reader who stops there knows the result.
- Main text about 10 to 12 pages; tables of inputs, every mesh, solver settings and checks go to appendices.
- One idea per section: one picture, two or three sentences, one small table. Never the same number in three places.
- No blank page, no page less than half full before a new chapter, no table that runs over a page when it can fit on one. Section breaks of the template that make blank pages are taken out.
- Show the user the first pages and the outline before the whole report is built.

## Information still needed (a separate document to share)
Three or four pages: why it is needed in one paragraph, the most urgent items, a numbered sketch of where to measure, tables (No., what, why, blank answer) for site measurements, things to photograph, documents to ask for with exact drawing and sheet numbers, and decisions; a fill-in sheet per item. A safety line. No names or prices. Collect it from ALL job files, not only from the report's own list (the reviewer found several items missing there).

## Checks before sending
Update fields, export a PDF, look at every page: headings not alone at the bottom, tables not split, no nearly empty pages where avoidable, logos on the cover, header text, no template text left (search for the old project's name), no "Error! Reference", cross-references right, captions match pictures, figures readable at print size. Then list what was not checked.
Give the user a link and the folder path. Remind them if a copy elsewhere (Downloads) is old.
