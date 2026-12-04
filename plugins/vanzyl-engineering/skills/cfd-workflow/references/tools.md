# Flow tools and how they misbehave

## Status: what was proven here (test values, not design values)
| Program | Proven | Not proven, so say so or test first |
|---|---|---|
| EPANET 2.3.5 | one pipe, two parallel pipes, pump duty point: within 0.3 % of Darcy-Weisbach/Colebrook by hand | pressure-driven demand, valves, tanks over time |
| `lib/water_hammer.py` | pipes in series, reservoir, valve, surge tank: Joukowsky, period, Allievi slow closing, jump passed on at a joint, steady state with friction, surge tank rise and period (rigid column, within 0.1 %), wave dies out with friction, vapour flag | friction during the surge against a published case. Without friction the peak between a surge tank and a shut valve grows slowly (130 to 195 m in 1300 s) while the total energy and the energy in that pipe stay constant (checked): the wave gets peakier, it gains nothing. An effect of the idealised no-friction model; with friction it dies out. Use friction for real answers. Pumps, branches, air vessels, air valves, column separation are NOT in it |
| OpenFOAM 12 (blueCFD) | laminar channel 0.01 % on 1 and 4 cores | turbulent pipe: only smooth, Re 1e5, with a very thin first cell, see below; other Re, rough walls, wall functions, 3D, free surface, rotating parts, cavitation |
| SU2 8.6.0 | laminar channel +0.04 %; turbulent smooth pipe on 64 cells across: y+ 0.8 -1.6 %, 0.4 -0.1 %, 0.2 +0.8 %, 0.1 +1.3 % (same trend as OpenFOAM) | residual only reached about -6 (target -11) in 12000 steps; finer mesh 128 across stalled at -4.7 and gave -3.9 %: NOT usable; no free surface found |
| ParaView 5.11.2 | pictures by script and window screenshot of an OpenFOAM result | SU2 results, 3D slices |

### OpenFOAM, turbulent smooth pipe, Re 1e5, k-omega SST, friction against Colebrook
| Mesh (along x across) | Error | Remark |
|---|---|---|
| 200 x 32 | -8.7 % | not converged in 5000 steps |
| 200 x 64 | -5.1 % | converged; the same with two pressure solvers |
| 400 x 64 | -5.1 % | refining along the pipe changes nothing |
| 200 x 128 | -1.9 % | stopped at 5000 steps, residual target not reached |

In that table the first cell centre was at y+ about 1.6, 0.8, 0.8, 0.4. First cell and cell count separated (200 along the pipe):

| Cells across | y+ 0.8 | 0.4 | 0.2 | 0.1 | 0.05 |
|---|---|---|---|---|---|
| 64 | -5.1 % | -2.4 % | -0.5 % | +0.7 % | +1.3 % |
| 128 (not fully converged) | -4.8 % | -1.9 % | - | - | - |

- The first cell height decides, not the cell count (count: 0.3 to 0.4 %). The last steps get smaller by about half each, so the value for an endless thin cell is about +2 % (estimated, not run), plus about 0.3 % for the count.
- **y+ about 1, the usual advice, gave friction 5 % too low here.** The -0.5 % at y+ 0.2 is a crossing, not proof of accuracy.
- Two programs, same trend, so it is the model, not one code. Newer measurements (Zagarola and Smits 1998 with viscous term; McKeon et al. 2005) give friction only 0.6 to 0.7 % above Colebrook at Re 1e5 (McKeon constants 1.930 / 0.537 from memory, not read in the paper). So k-omega SST with a fully resolved wall is about 1 to 2 % high here.
- NASA/NPARC found SST grid independent at y+ 2 on a flat plate in their code (WIND); OpenFOAM here needed y+ 0.1 to 0.2. The official OpenFOAM flat-plate case studies the same y+ effect (doc.openfoam.com, flat-plate-zpg); its numbers were not read.
- Say about +/- 3 % for friction with y+ 0.1 to 0.2 at this Re. Repeat the study at the job's own Re, with its own roughness.
- checkMesh complains about aspect ratio on most of these meshes.
## OpenFOAM (no window of its own)
- Method: `scripts/test_openfoam.py` (writes the whole case as text, runs it through a .bat, reads the fields). Work folder in the session scratchpad; spaces in the path work through the .bat.
- Incompressible p is pressure / density. Cores: the small test took 19 s on 1 and 7 s on 4.
- Look at "No Iterations" of p in the log in the first minute.

## ParaView (the window)
- Open a result by hand: make an empty file `case.foam` in the case folder and open it in ParaView.
- By script: `scripts/pv_view.py` (`pvbatch.exe` = pictures without a window, `paraview.exe --script=` = window). Window screenshots by Claude need the user's permission for screen control; they cost more than script pictures. Close it before the next run (memory).

## EPANET
- The downloaded package has no window; the EPA window version (2.2) is separate.

## SU2
- Text configuration and a .su2 mesh (gmsh can write it). `-t` sets the threads.
- Read the mean velocity from the result: the corner node at the wall has none, so the flow is slightly below the intended one.
