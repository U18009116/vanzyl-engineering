# FEA questions (in addition to the common ones)

## A. Programs
Ask for: CAD (Inventor, SolidWorks, other), FEA (Inventor Nastran, Ansys, Abaqus, SolidWorks Simulation, other), and which to use for the model, the FEA and the second check.

| The user has | Offer (they choose) |
|---|---|
| Inventor Nastran | Nastran through the MCP server, plus CalculiX for gaskets, bolts and contact |
| Inventor Professional, no Nastran | (a) Inventor's built-in Stress Analysis. **Say that it is slow:** no API was found for it, so Claude must work through the screen click by click, which takes long and uses many credits, or the user clicks while Claude guides. (b) CalculiX, free, quick, scripted. (c) Both: CalculiX for the work, one Stress Analysis run as a check. (d) get Nastran: licence or trial from Autodesk |
| Another FEA program | research its official scripting interface first; use it, or give a step-by-step guide; say if Claude has not used it here before |
| No FEA program | CalculiX with gmsh (free). A window to look at results: research a free one (for example PrePoMax or FreeCAD) and let the user choose |
| No CAD | build the geometry in gmsh from dimensions, or ask for a STEP file or drawing |

## B. The job
- Material, grade, thickness, certificate? Corrosion or wear to allow for?
- Loads: value, direction, where, how often? Working, design or test value? Factor already in? Temperature, lifting, impact, fatigue?
- How is it held: bolts (size, grade, tightening), welds, gasket (type, data sheet), mating part, supports, clearance?
- Sections and plates: what is in stock or preferred, which supplier?
- Which stress or deflection limit?
