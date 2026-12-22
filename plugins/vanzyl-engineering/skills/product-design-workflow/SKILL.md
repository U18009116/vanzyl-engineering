---
name: product-design-workflow
description: How to design a product or mechanism that will be made - 3D-printed cases, brackets, latches, hinges, handles, enclosures, holders, sheet or assembled products. Questions first, research of parts sold locally, several animated concepts before any CAD, design for bad prints, proof that it can be assembled, test print, ready-to-print files, assembly video. Use it for every request to design, model, improve, print or animate a part, case, mechanism or assembly in Inventor or for a 3D printer, even a small change. Load engineering-common first; add fea-workflow when strength matters.
---

# Product design (3D printing and assemblies)

Load `engineering-common` first and follow its stages. This skill says what they mean for a thing that will be made. Read `references/lessons.md` every time; `references/numbers.md` before choosing a gap, hole or support; `references/traps.md` before writing scripts.

It was written after one carry case took 13 versions in 3.5 weeks. Nearly all the rework came from five skipped steps: material not asked, no concepts, parts not looked up in local shops, orientation not checked in the slicer, full print before a test print. Do not skip them.

## The steps
Do them in this order. Each ends with something the user can see.

**1 Ask (once, with a recommendation each).** Printer, bed size, material and colours, the slicer they trust, what is already made or bought and must not change, real measured sizes (not the catalogue), how it is used, carried and opened, how often, loads, budget, where they shop, look. Ask for photos of examples they like.

**2 Research, before drawing.** With source, price, link and date:
- screws, nuts, hinges, handles: what the user's **local hardware shops** really stock (compare 4-5 shops). Design around those lengths and the biggest head sold under that name. Use as few different items as possible. Plain nuts, no special parts.
- how the real product works (toggle latch, case hinge, snap): proven sizes and rules
- the material's clearances, shrink, layer strength; the printer's limits
- logos: official vector file only

**3 Concepts, before CAD (user rule).** At least 5 that work in *different* ways, each as a simple animated 3D model, on one page:
- show it opening and closing, and **once with the part 3 mm out of place**: can it cope with a bad print?
- table: how it holds, what happens when the print is bad, parts to buy, how it prints, weak point, looks. Give a recommendation.
- one page for the PC plus GIF or MP4 for the phone. The user picks; mix or improve the favourites in one more round if they ask.
- how: one HTML page with plain WebGL (extruded outlines, one pose function per concept driven by a slider), pictures with headless Edge, GIF with Python PIL using one palette for all frames. Reuse scripts of an earlier job in the work folder if there are any.
If a mechanism fails later, come back here. Do not polish the failed idea.

**4 Decide how it prints, before detail.** For every part: which face is down, supports needed, layer direction against the load, bed fit with margin, balance (centre of gravity over the base at every height). Looks and printing together: a nice part that cannot be printed is not a concept.

**5 Detail design in CAD.** Bought parts (locks, hinges, struts, fasteners): first look for the maker's or a supplier's CAD model on the internet (maker's site, TraceParts, GrabCAD, Content Center) and use it, edited to the exact size of the part the user will buy; draw one yourself only when none is found, and say so (user, 2026-12-21). Downloads need the user's OK (name, source, size). Geometry by script, shared sizes in one json. Generous gaps, lead-ins, an adjustable or size-graded part where the fit matters. Parts already printed are frozen: copy them, never edit. Fillets last, logo after the fillets; look at a picture after automatic rounding. Letters and logo as separate pieces with pins, so colours and reprints are easy.

**6 Prove it.** Run and report each one; "not checked" is an answer, "should be fine" is not:
- every part against every other, hardware included, closed
- every moving part through its full travel, also with the lid lifted 3 mm and with every size variant
- every screw, nut and loose part driven out along the way it goes in, and a **model of the screwdriver** (shaft and handle) or spanner in place
- the order of assembly: does part A block part B?
- strength: hand calculation, FEA of the changed and weakest parts, with the grade of screw the shop sells
- confirm a check really ran: a known overlap must be found

**7 Print preparation.** Orient in the file. Build the stability fins and posts into the model with small break-off tips. Slice in the user's own slicer, read warnings, look at the layers, read time and grams from there only. Deliver `.stl` and a project file with the settings, and the sliced file if the printer takes it.

**8 Test print first.** A small plate with the real mechanism, the real corner of the big part and all size variants, each numbered *on the part*. The long print waits for that result. A small piece that fits does not prove the big part fits: big parts bend 1-3 mm.

**9 Deliver.**
- numbered files in print order, names with the version, ready to print, small enough for the phone
- shopping list for one shop visit, with a fallback
- video (MP4, H.264, square, under 16 MB) of assembly and use: pictures per step from the CAD program, captions with PIL, ffmpeg
- one page of instructions: print order, settings, assembly, what to do when it is too tight or too loose, do-not-print list
- what was proven in a print, what is only calculated, what is assumed

**10 Close out** as in engineering-common; put the lessons of the real print in `references/lessons.md` and `numbers.md` (status PRINTED).

## Working with the user
- Answer the exact question first. Short, plain. Say what is running when it takes long.
- Test the user's own idea for a mechanism honestly before defending yours.
- Show the whole assembly in a picture with every new version, unasked, and judge the looks yourself first.
- Optional extras (texture, pockets) only after they say yes.
