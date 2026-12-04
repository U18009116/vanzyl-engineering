# Tools and how they misbehave

Use the programs the user chose at stage 0 (`questions.md` A). For a program not listed here, research its official documentation first and log what was learned in `lessons.md`.

Windows. Python is `py`. Check the decimal symbol (often a comma in South Africa). One solver at a time. Solver work files go in the session scratchpad, not OneDrive.

## Which tool
| Need | Use |
|---|---|
| Geometry facts | Inventor modelling API through COM, read only |
| STEP copy | Inventor SaveCopyAs to STEP, or build in gmsh |
| Mesh + solve, cheap and repeatable | gmsh + CalculiX scripts |
| Independent check with screenshots | Inventor Nastran via MCP `inventor-nastran` |
| Inventor built-in Stress Analysis | offer it when there is no Nastran or the user wants it; remind them it is slow (screen control by Claude, or the user clicks with guidance) |
| Pictures | PyVista (method: `examples/inn_render.py`, `examples/ccx_render.py`) |

## CalculiX + gmsh
- `tools\calculix\...\ccx_static.exe` (found by `fea_lib.find_ccx`). Second-order tets (C3D10), at least 3-4 through thickness where bending matters.
- PaStiX is very slow with springs: use SPOOLES. SPOOLES crashes (exit 3221225477) above about 1.2 million equations: coarsen (larger size, fewer elements on curves) or `ITERATIVE CHOLESKY` (slow on thin webs).
- **SPOOLES with more than one thread gave wrong answers in about 1 of 15 runs** (2026-11-25, same deck, no error message: 10 of 180 with springs, support sum up to 6 % off; 2 of 60 without springs, deflection up to 8 % off). One equation thread: 0 of 240 wrong. PaStiX (default) 12 threads: 0 of 60 without and 0 of 20 with springs. Iterative Cholesky 12 threads: 0 of 60. Use one thread for the equation solver (`fea_lib` does) and always check that the support forces equal the load; rerun when they do not.
- Nonlinear SPRING tables are ignored without NLGEOM: use an active-set loop (method: `examples/bolted_plate_support_fea.py`).
- Real profiles of all types: `scripts/lib/sections.py` (root, toe and corner radii; `find`, `check`, `beam`, `tee`, `add` for sections found on the internet). Read the `note` of a record: some radii are not printed in the table.
- HXT meshing can fail on slivers: fall back to Delaunay.
- After fuse/fragment, re-check faces and loaded area.

## Inventor Nastran (MCP)
- Flow: start_inventor, open_document (copy), enter_nastran, add_material (ID >= 101), add_solid_idealization, set_mesh, generate_mesh, list_faces (pick by position and area), constraints, pressure, force, run_analysis, show_contour, screenshot, result_files. Method: `examples/inn_run_case.py`; load check: `examples/inn_check_loads.py`.
- Needs the user's iLogic setting "Inspect rules for malicious code" OFF. Claude must not change it. Remind the user to switch it back on.
- XML numbers use the decimal comma; "2.1e11" silently gives E = 20. IDs change after reopen: list faces again. add_force is per face.
- Bolts and manual contacts are not in the API. Options: GUI, or edit the .nas deck and solve with Nastran.exe.
- Contour button toggles. Do not script the Plot dialog (it crashed Inventor). Inventor started by the server closes with it.
- Element edges cannot be hidden reliably in screenshots: make clean pictures from the results.
- Output file can be locked by OneDrive (WinError 32): retry is built in.
- Startup: "Configurator 360" error blocks COM until OK is pressed.

## Inventor Stress Analysis (user's choice; slow)
Hover before clicking, one pin per hole then Apply, mesh first (Mesh View) because too fine fails silently, set the bearing load direction explicitly, save the copy before Report.

## Pictures
No mesh, outlines kept, same colour scale 0 to limit, pink above the limit, probe labels, legend beside the picture. Keep at least one real software screenshot for mesh, loads and result.

## Start from these (in the skill)
- `scripts/lib/fea_lib.py` general gmsh + CalculiX model (fix, pressure, springs, yielding, balance); `scripts/selftest.py` shows its use.
- `scripts/lib/sections.py` real profiles of 13 families; The report builder is in `engineering-common/scripts/lib`.
- `mcp/` Inventor Nastran server.
- `examples/` scripts of old jobs: copy the METHOD (active-set gasket, water under the gasket, contact, Nastran run, pictures). Their sizes, loads, stiffnesses and limits are placeholders and must be replaced by the new job's values.
Put each new job in `FEA/<job>/`, scripts included. Copy `${CLAUDE_PLUGIN_ROOT}/skills/fea-workflow/scripts/lib` into the job folder as `lib/` and add it with `sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))`, so the job keeps working after plugin updates.
