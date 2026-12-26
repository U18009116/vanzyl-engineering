# Temporary files and disk space

The user wants a reminder every time. At the end of every job, at every pause, and when disk space comes up: run `scripts/temp_check.ps1` (read only) and show a short table.

## Where they come from
Solver runs in Claude's temporary folder: `%LOCALAPPDATA%\Temp\claude\s\<number>\scratchpad\` (before December 2026: `...\claude\<project>\<session>\scratchpad\`).

| Type | What | Keep? |
|---|---|---|
| `.out` | Nastran text printouts, about 1 GB each | no |
| `.fno` | Nastran results; often two or three copies | one per final model |
| `.nas` | Nastran decks; up to three copies | one per final model |
| `.frd`, `.inp` | CalculiX results and decks | no, unless the case is hard to rerun; numbers and pictures are in `results_*` |
| `.ipt` | Copies made by Claude's runs, not the user's parts | the solved final models |
| others | scripts, pictures, small files | leave |

## Keep list before deleting
1. Solved final Inventor Nastran models (`.ipt` + its `InCAD` folder, without `print_all` and `eqcheck`): move to the place in user-preferences, compare file hashes, point `setup.json` there. Not backed up by OneDrive: tell the user.
2. Result numbers (`summary_*.json`, `nodes_*.npz`, `results.json`) and pictures are already in the project.
3. Check that no other chat of this folder is running.

## Deleting
- Show: what, size, what is kept, what is lost for good. Ask. Delete only after a clear yes.
- Only solver types, only in this project's session folders, never reparse points, then verify the kept models and report free space before and after.

## Never
Any installed Inventor and its installers (`C:\Autodesk` is the repair source of installed 2019 software; `C:\Inventor`), the user's parts and reports, other folders, pagefile, anything not named.
Do not keep test scripts in the project root after a job; list them for the user first.

## PowerShell traps
Windows PowerShell 5.1: no `&&`, variables are case-insensitive, quotes in inline JSON get stripped (use files), run `py` with `$env:PYTHONIOENCODING='utf-8'`. Long runs go in the background.
