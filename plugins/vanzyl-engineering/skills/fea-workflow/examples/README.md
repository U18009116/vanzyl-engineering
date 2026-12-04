# Examples: method only

Scripts of finished jobs, kept because they work. **Do not reuse their values.** Sizes, pressures, bolt loads, gasket stiffness, limits and file names belong to one old job and its results were not checked by a person. Copy a script to the new job's folder, replace every value by the user's input or a named standard, and set the paths at the top (they expect an old `results_...` folder that is not supplied).

| Script | Method it shows |
|---|---|
| `plate_pressure_fea.py`, `stiffened_fea.py` | plate with pressure, gmsh mesh, CalculiX deck, results |
| `bolted_plate_support_fea.py` | gasket that only pushes, washers, bolt preload, water under an opened gasket, yielding |
| `pin_fea.py`, `pin_contact.py`, `contact_common.py` | pin in hook, contact |
| `benchmark_curved_beam.py` | check against a known answer |
| `inn_models.py`, `inn_run_case.py`, `inn_check_loads.py` | build the model and run Inventor Nastran through `mcp/` |
| `inn_render.py`, `ccx_render.py` | clean pictures with outlines and probes |
| `steel_sections.py` | old section table; use `scripts/lib/sections.py` instead |