# slicer MCP server

Slices STL files for any 3D printer without opening a slicer window. It reports print time, grams of filament, layers, extruded length per feature type (including how much is support) and slicer warnings.

## How it works
- It runs **OrcaSlicer's command line** (documented at https://www.orcaslicer.com/wiki/cli/cli_mode).
- Printer, process and filament profiles come from any OrcaSlicer-family slicer installed on the PC: OrcaSlicer, Bambu Studio, Creality Print, Elegoo Slicer, Snapmaker Orca. Your own saved user profiles in those slicers are found too. Profiles are flattened (the `inherits` chain resolved) into plain JSON files.
- Creality Print 7.3 has no working headless command line (tested 2026-11-29: `--slice` opens the GUI and writes nothing). That is why OrcaSlicer is used with Creality's profiles.
- Vendor start/end G-code is replaced by a plain heat-home-purge routine, because some vendors use variables OrcaSlicer rejects. This changes the time by about a minute and nothing else.

## Needs
- OrcaSlicer (free, https://github.com/SoftFever/OrcaSlicer; the portable build is enough). It is found in Program Files, `%LOCALAPPDATA%\Programs`, `C:\Tools\OrcaSlicer`, or wherever `ORCA_EXE` points.
- Python (`py`) with the `mcp` package.

## Settings (environment variables, all optional)
| Variable | Meaning |
|---|---|
| `ORCA_EXE` | full path of `orca-slicer.exe` |
| `SLICER_PROFILES` | extra profile folders, separated by `;` |
| `SLICER_MACHINE`, `SLICER_PROCESS`, `SLICER_FILAMENT` | default profile names, for example `Bambu Lab P1S 0.4 nozzle`, `0.20mm Standard @BBL X1C`, `Bambu PETG Basic @BBL X1C` |

A Bambu PETG profile can stop with "Cool Plate does not support filament 1": give `overrides={"curr_bed_type": "Textured PEI Plate"}` (the plate you really use).

Without defaults, Claude asks for your printer once, looks up the exact names with `list_profiles`, and keeps them in your `.engineering/user-preferences.md`.

## Tools
`slicer_status`, `list_profiles(kind, contains)`, `check_fit(stl, machine | bed_x, bed_y, bed_z)`, `slice(stl_paths, out_dir, machine, process, filament, overrides, arrange)`.
Orient the STL first (Z up = print direction): the slicer keeps the given orientation. Keep about 10 mm margin on the bed, because wipes and supports reach further than the part.

## Registered
The plugin starts it as `plugin:vanzyl-engineering:slicer` (see `/mcp`). The tools appear as `mcp__plugin_vanzyl-engineering_slicer__*`.
