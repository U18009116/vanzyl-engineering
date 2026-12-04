"""Equilibrium check of an Inventor Nastran deck: re-run it with OLOAD/SPCFORCE PRINT and report the load and
reaction resultants (N) from the .OUT.   py inn_check_loads.py DECK.nas"""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp"))
import results as R  # noqa: E402

nas = os.path.abspath(sys.argv[1])
wd = os.path.join(os.path.dirname(nas), "eqcheck")
os.makedirs(wd, exist_ok=True)
out = os.path.join(wd, "eq_" + os.path.basename(nas))
txt0 = open(nas, encoding="latin-1").read()
head, sep, bulk = txt0.partition("BEGIN BULK")  # edit the CASE CONTROL only (bulk has FORCE cards!)
new = []
for ln in head.splitlines():
    u = ln.strip().upper()
    if re.match(r"^(DISPLACEMENT|STRESS|STRAIN|SPCFORCES|OLOAD|GPFORCE|ESE|FORCE)\b", u):
        continue
    new.append(ln)
    if u.startswith("SUBCASE"):
        new += ["  OLOAD(PRINT) = ALL", "  SPCFORCES(PRINT) = ALL", "  DISPLACEMENT(PRINT) = NONE"]
open(out, "w", encoding="latin-1").write("\n".join(new) + "\n" + sep + bulk)
r = R.run(out, 7200)
txt = open(r["out"], encoding="latin-1", errors="replace").read() if r.get("out") else ""
for key in ("OLOAD RESULTANT", "SPCFORCE RESULTANT"):
    i = txt.find(key)
    print(key, "found" if i >= 0 else "NOT FOUND")
    if i >= 0:
        print(txt[i:i + 900])
# fallback: sum the SPC force table T3
tot = [0.0, 0.0, 0.0]
up = 0.0
n = 0
blk = txt.split("F O R C E S   O F   S I N G L E - P O I N T   C O N S T R A I N T")
for b in blk[1:]:
    for ln in b.splitlines():
        p = ln.split()
        # Autodesk format: GRID  CID  T1 T2 T3 R1 R2 R3   (CID is a number, usually 0)
        if len(p) == 8 and p[0].isdigit() and p[1].isdigit():
            t = [R.nfloat(x) for x in p[2:5]]
            n += 1
            for k in range(3):
                tot[k] += t[k]
            up += max(t[2], 0.0)
print(f"SPC force sum (table) N: {[round(v) for v in tot]}  (sum of positive Tz {up:.0f}, {n} grids)  "
      f"applied W = pressure load = {0.689 * 3.141592653589793 * 800 ** 2:.0f}  run normal: {r.get('normal')}")
