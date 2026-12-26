---
name: fea-workflow
description: How to do any strength check or FEA in an engineering work folder - research of supports and loads, hand calculation first, realistic boundary conditions, CalculiX, Inventor Nastran or Inventor Stress Analysis, real steel sections, checking. Use it for every request about FEA, stress, deflection, flanges, pressure tests, stiffeners, bolts, gaskets, welds, lifting parts, steel sections, Inventor, Nastran, CalculiX or meshing of parts, even a small question or a rerun. Load engineering-common first; it holds the shared stages, questions, report and close out.
---

# FEA

First load `engineering-common` and follow its stages and gates. This skill says what they mean for strength work. Jobs go in `FEA/<job>/`, handover in `FEA/HANDOVER.md` (older jobs: top-level `HANDOVER.md`). Read `references/lessons.md` every time.

**0 Programs.** `references/questions.md` A. If the user chose Inventor Nastran and its tools are not there, check `/mcp` for `plugin:vanzyl-engineering:inventor-nastran`, then repair as in `references/setup.md`. No Nastran: offer Inventor's built-in Stress Analysis too and say that it is slow.

**1 Intake.** `references/questions.md` B. **Before any structural design: remind the user first, in the first message, to upload a few textbooks in `textbooks/`** (user, 2026-11-25). Name which ones would help for this job. They may skip it or upload later (`intake-questions.md`, Textbooks).

**2 Research.** How the real part is loaded and held: `references/boundary-conditions.md`. The stress limit: the user's, else the standard (SANS 10162 is usual in South Africa) with its load factors; 0.9 x yield is a starting value only after that research and stated as such. Material limits for that thickness. Real sections only, of every type (channels, angles, hollow, tees, cold-formed, flats, plates, rails, not only I and H): dimensions, radii and properties from the mill's, supplier's or institute's table on the internet; draw the radii and compare A, Ix, Iy with the table (`scripts/lib/sections.py`; `add()` for anything not in it). What is stocked locally.

**3 Hand calculation.** Bracket it (for example simply supported and clamped). Load balance, every stiffener as a composite section, bolt load, weld size, and the plastic limit load when survival is the question. Expected stress and deflection written down before the first FEA. Ask the Nastran question of stage 6.

**4 Simple FEA.** Plain part, simple support, one load. Reactions equal applied loads. New physics: a benchmark with a known answer (`examples/benchmark_curved_beam.py`).

**5 Realistic FEA (CalculiX, scripted).** Washers, preloaded bolts, gasket that only pushes, pressure under an opened gasket, contact or weld bond. Force balance within 0.5 %. **Anything that moves (gate, lid, lift): the first moment of movement is its own load case**, with the supports that let go taken away. An unknown fit (gap, squeeze, wedge tightness): low and high, and report the range.

**6 Independent run in Inventor Nastran, or the program agreed at stage 0.** From the STEP file, loads applied there, screenshots. An independent model, not the CalculiX mesh re-solved. Bolts and contacts are not in its API: the normal way is the simple case in Inventor Nastran and the realistic case in CalculiX, stated clearly. Ask the user first; alternatives are an edited Nastran deck, or the user adding bolts and contacts in the window.

**7 Options.** Straight cuts, no crossings, stock sizes, few parts, little weld. Judge the part that must survive first. Report a local stress concentration but judge the stress away from it; if it touches the critical part, run steel that yields or a limit load. Plot the plate stress of every layout, also between the end of a stiffener and its support. Compare every layout on the same assumptions and show every unknown state for each. A layout that depends on an unmeasured part is "preferred, once that part is proven", with a named fallback. A fast method is checked by a direct run on the new layouts too. Compare stress, deflection, bolts (with prying), gasket, mass, cuts, weld length, availability.

**8 Self-check, also:** surface, nodal average or element corner: say which. Is a peak real? Refine or move away. Never call a peak "only a corner" without a check.

| File | Read when |
|---|---|
| `references/lessons.md` | always |
| `references/questions.md` | start of every job |
| `references/boundary-conditions.md` | supports, loads, contacts, limits |
| `references/tools.md` | gmsh, CalculiX, Inventor Nastran, Stress Analysis, pictures |
| `references/setup.md` | something is missing |
| `references/inventor_nastran_api.md` | extending or rebuilding the MCP server |
| `examples/README.md` | reusing a method from an old job |
| `scripts/selftest.py` | proving the tools on a PC |
