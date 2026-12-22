# Traps when scripting Inventor, STL files and slicers

**Inventor from PowerShell**
- Lengths are cm, volumes cm3. Convert in one place (`scripts/lib/lib.ps1`).
- A function that returns a collection: `return , $col`, or PowerShell unrolls it.
- `[Math]::Min(5, $x)` rounds; write `5.0`. `$O` and `$o` are one variable.
- Close the open copy before rebuilding a part; a failed save otherwise opens "Save As" somewhere else.
- Fillets fail without a message: catch, split the edge group, print NOT DONE, look at a picture.
- Interference check: threads in nuts always overlap (ignore that pair), missing material never shows, and a call that threw shows "0" unless you print NOT CHECKED.
- To move a part: Grounded false, set Transformation, Grounded true. For a film, delete the constraints in a copy.
- Pictures without screen control: `Camera.SaveAsBitmap`, with `SetExtents` for a fixed scale.
- STL: translator add-in, Resolution 0, binary, units mm; then check open edges, size and bed limits.

**Print files**
- A project file can be made by replacing mesh and settings inside one project saved by the user's slicer. Changed keys must also be listed in `different_settings_to_system`.
- Creality Print has no command line: open the project, click Slice, wait, read; Export G-code is in the menu next to Send print. Its window can open behind others: bring it to the front first.
- Read the exported file: layers, limits per axis, walls, infill, support type.
- Support clash by vertical lines and winding count: overlapping solids break simple inside tests.

**Video**
- Old ffmpeg builds (one ships with Pipe2024) have H.264: check the PC before asking for a download. Use `yuv420p`, profile main, even sizes, or phones will not play it.

**PowerShell**
- Variable names are case-insensitive: a local `$zt` overwrote the global `$ZT` and Inventor failed later with "Value does not fall within the expected range". Give locals names that differ by more than case.
- Section pictures with pyvista: clip the whole closed part, then box-clip to the area behind the cut plane; clipping to a box first opens the part, and the camera then looks into the front walls. Draw solid plates as filled strips.
