# Lessons for flow work

Same form as the common lessons. No design values. Lessons that hold for FEA too go in the common skill.

## OpenFOAM
- [2026-11-25] Pressure solver GAMG with GaussSeidel used its limit of 1000 cycles in every step on long thin cells (hours) -> DICGaussSeidel smoother and a cycle limit; look at "No Iterations" in the log early.
- [2026-11-25] Both meshes were first refined together, so the cause of the friction error was not visible -> refine along the pipe, the cell count across and the first cell height separately. One error (-0.5 %) looked perfect only because the curve crosses zero there.
- [2026-11-25] checkMesh fails on aspect ratio only, for long thin pipe cells -> read which check failed; judge by the result against theory.
- [2026-11-25] setvars_OF12.bat of blueCFD points to a folder MS-MPI-10.1 that is called MS-MPI-10.1.2 -> add the right one to PATH (`scripts/test_openfoam.py`).

## SU2
- [2026-11-26] Finer mesh with the same step limit stalled and gave a wrong-looking result -> read the residual history before using a value; more steps or a higher CFL on fine meshes.
- [2026-11-26] The PC slept from 02:37 to 07:09 and the night runs stopped -> long runs need the PC kept awake (ask the user; the app has a keep-awake setting).

## Water hammer
- [2026-11-26] A peak grew slowly in a frictionless surge tank case and looked like a bug -> energy check first: total and per-pipe energy stayed constant, the wave only got peakier. Always add friction for real answers.

## ParaView
- [2026-11-25] The first picture was far too small and the streamlines were hidden -> set the camera again after every Show() and Render(), and move lines in front of the surface.
- [2026-11-25] paraview.exe --script works; the first start shows a welcome box over the result -> close it before the screenshot.
- [2026-11-25] With ParaView open and a solver running the PC was at 85 % memory -> close ParaView before the next run.

## Windows
- [2026-11-25] OpenFOAM result files have no extension, so the temporary file check did not count them and reported 0 GB -> check now counts files without extension.
