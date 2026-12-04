---
name: cfd-workflow
description: How to do any flow job in an engineering work folder - pipelines, pipe networks, pumps, water hammer and surge, valves, bends, fittings, outlets, spillways and other CFD - research, hand calculation first, EPANET, OpenFOAM, SU2, checks and pictures in ParaView. Use it for every request about flow, pressure loss, pipes, pumps, surge, cavitation, head loss, CFD, OpenFOAM, SU2, EPANET or ParaView, even a small question or a rerun. Load engineering-common first; it holds the shared stages, questions, report and close out.
---

# CFD and pipe flow

First load `engineering-common` and follow its stages and gates. This skill says what they mean for flow. Jobs go in `CFD/<job>/`, handover in `CFD/HANDOVER.md`. Read `references/lessons.md` every time, and the status table in `references/tools.md`: **it says what each program has been proven to do here.** Do not use a program for something it has not passed without telling the user.

**0 Programs.** `references/questions.md` A. The main program must be free and run on this PC. A licensed server program is only an optional check.

**1 Intake.** `references/questions.md` B. SI units.

**2 Research.** Fluid data at the temperature, roughness of the real pipe (new and old), loss values, pump and valve curves from the maker, limits (velocity, pressure class, lowest pressure, NPSH), the standard. Choose the simplest method that answers the question:

| Question | Method |
|---|---|
| Pressure loss, flow, pump duty, networks | hand calculation, then EPANET |
| Water hammer, pump trip, valve closing | hand (Joukowsky, pipe period), then `scripts/lib/water_hammer.py` within its limits |
| Local loss, velocity spread, force on a part, separation | hand with a published loss value, then 3D CFD |
| Free water surface (outlet, spillway, sump) | published formula or test, then 3D CFD with two fluids; heavy, not yet tested here |
| Pressure as a load for strength | CFD or hand, then hand over to `fea-workflow` as a file with units and coordinates |

**3 Hand calculation.** Reynolds number first (laminar, between, turbulent). Continuity, energy with losses, friction by Colebrook, momentum for forces, Joukowsky for surge, NPSH or lowest pressure against vapour pressure. Low and high case for roughness. Expected flow, loss and force written down before the first run. **STOP for the user's OK.**

**4 Simple simulation.** A straight pipe or channel at the job's Reynolds number, with the same turbulence model and wall mesh as the real run, against friction theory. It shows the error the model already makes before the real geometry.

**5 Realistic simulation.** Enough straight length before and after (check that moving the ends changes nothing). Three meshes, also refined at the wall on their own; report the value on each and the trend. y+ stated, first cell height refined separately (y+ 1 was not enough here). Stop on the wanted result being steady, not only on residuals. Mass balance within 0.1 %, force balance checked. Low and high for each unknown. Steady or not: if it will not settle, say so and run in time.

**6 Independent check.** Another program or a formula or a published test, not the same code with another window.

**7 Options.** Same rules as FEA: cost, time, can it be made and bought.

**8 Self-check, also:** units (OpenFOAM incompressible p is pressure / density), gauge or absolute pressure, where the lowest pressure is and is it below vapour pressure, is the recirculation real or a mesh effect, pictures with the same colour scale.

**Pictures.** ParaView, by script (`scripts/pv_view.py`), no mesh lines, outlines kept; one real window screenshot per job for the report; sketch of boundary conditions always.

| File | Read when |
|---|---|
| `references/lessons.md` | always |
| `references/tools.md` | always the status table; the rest when running something |
| `references/questions.md` | start of every job |
| `references/setup.md` | something is missing |
| `scripts/selftest.py` | proving the tools on a PC |
