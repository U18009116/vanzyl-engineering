# Boundary conditions, loads and limits

## Method
1. Draw the load path: where does force enter, through which surfaces, where is it reacted, what can only push, what can slide, what has clearance.
2. Research it: code basis, published FEA practice, product data. If the workspace has `research_notes/` or `reports/`, read them for method and sources, then research the new job.
3. Write each condition as: surface, direction held or force, reason, source, effect if wrong.
4. Run two models when reality lies between them: a simple severe one (hand-checkable) and the realistic one.
5. Check reactions: total, per support, and that stabilising constraints carry about 0.

## Typical cases
| Situation | Do | Do not |
|---|---|---|
| Bolt in clearance hole | Force on the washer annulus; bolt as spring with preload | Fix the hole wall |
| Gasket | Springs that only push; stiff and soft value; open where tension | Fixed face |
| Pressure at a gasket | On the bore, plus where the gasket has opened and connects to the bore (iterate) | Bore only, if the gasket opens |
| Simple support | Edge (line) held in one direction, free to rotate | A held band (it clamps) |
| Rigid body modes | Smallest possible in-plane stops, reaction about 0 | Extra fixed faces |
| Mating flange | Ask and research; if unknown, tell the user and bracket (rigid and flexible) | Silently ignore |
| Pin in holes | Bracket: line at band centre, full band, contact with clearance | One assumption only |
| Weld | Bonded for screening; weld size by hand from shear flow | Assume the weld is fine |
| Lifting part | Code factors given by the user; say clause numbers are not verified if the standard was not read | Invent clauses |

## Where values come from (every job is new)
Order: (1) the user's input; (2) a named standard, code or product data sheet, stated with clause and source; (3) a recognised textbook (ask which one the user wants); (4) not found: tell the user what was searched and ask; (5) only with their OK an assumption, marked ASSUMED, bracketed low and high. No default value before (1) to (3) were tried. Wait for the user's input when a value decides the result.
Old jobs in this folder are only a guideline for order of magnitude and for method. Never copy their loads, limits, preloads, stiffnesses, gasket data, sizes or results into a new job, and never quote them as evidence. Typical numbers in the example scripts are placeholders.
## Limits
- If the user gives a limit, use it. If not, research it first and find the standard that states it (clause, edition, source), and show it before running. For the user's materials and jobs this is mostly **SANS 10162** (normally SANS 10162-1, hot-rolled steel). 0.9 x yield is only a starting value after that research, stated as such.
- A limit and its loads belong together. In limit-states design such as SANS 10162-1 the 0.9 is a resistance factor that goes with FACTORED loads. Find the load factor too (SANS 10160 for actions, or the code of the job). If the load is not factored, say so plainly: it is then a check against 0.9 x yield, not a full SANS 10162-1 check.
- Use the standard that fits the job: for example lifting or pressure codes next to SANS. If a standard could not be read, say the clause is not verified and ask the user for the page.
- Record the limit, load factor, clause and source in the report's chapter 2.
- Yield depends on grade and thickness: look it up in the material standard for that thickness, and ask for the certificate.
- Primary bending, local peak and fatigue are different questions. For a one-off test a local peak in a ductile part is not failure by itself: show it with linearised stress, elastic-plastic strain or limit load.
- Sealing is a separate question from strength. Never let "passes" imply "does not leak".
- Near the limit, quote the range from mesh, gasket and probe type.

## Nonlinear check (does it really yield?)
Perfectly plastic at yield (small hardening for numerics), same loads and gasket state as the elastic run, report plastic strain in the critical part and where. `fea_lib`: `solve(..., yield_MPa=...)`.

## South African supply
Sections: SAISC database of structural steel sections (I, H, channels, angles, hollow, cold-formed lipped; in `scripts/lib/sections.json`). Not in it: rails, bulb flats, plate and floor plate, pipes to SANS 62 / 719, special and old sections: find the mill's or supplier's table on the internet for the job. Inventor Content Center is handy for drawing, but compare its radii and properties with the table. Stock lists: Macsteel S355JR universal beams and flat bars. Say catalogue, not stock; ask for a quote.
