# Flow questions (in addition to the common ones)

## A. Programs
Ask for: CAD, CFD, pipe network and surge programs, licences, and which to use for the work and for the check.

| The user has | Offer (they choose) |
|---|---|
| nothing | EPANET (networks), OpenFOAM through blueCFD-Core (3D), ParaView (pictures), SU2 (second 3D program). All free. blueCFD needs admin rights |
| Ansys Fluent or CFX | optional check when the licence is up; old releases need journal files, test that a licence is obtained first |
| KYPipe or another surge program | second check for surge; read what a demo may be used for and its size limit |
| a 2D or teaching program | quick look only, not for signed work |

Where is there a window to click in? EPANET's free window is the separate EPA package; ParaView shows OpenFOAM and SU2 results; OpenFOAM and SU2 themselves have none (BARAM is a free window on OpenFOAM, not tested here).

## B. The job
- Fluid, temperature (lowest and highest), solids or air in it?
- Flow or pressure: what is known, where, normal, lowest, highest? Gauge or absolute? Which altitude?
- Geometry: lengths, inside diameters, levels, material, lining, age; fittings and valves with data sheets; CAD file?
- Pumps: curve, speed, inertia, number running, check valve type. Valves: type, loss curve, closing time and law.
- What must not happen: pressure class, vacuum, cavitation, vibration, erosion, too little flow?
- What is the answer used for: flow, loss, force, pressure for FEA, choice between options?
- Are there measurements to compare with?
