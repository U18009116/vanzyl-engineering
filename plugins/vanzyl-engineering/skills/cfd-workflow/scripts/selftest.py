"""Do the flow tools work on this PC?   py selftest.py [--work DIR] [--cores N]
Runs the quick textbook tests. Not found = skipped and said so. The turbulent tests are slow: run test_openfoam.py / test_su2.py turb by hand."""
import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BLUE = os.environ.get("BLUECFD", r"C:\blueCFD-Core\2024")
PV = os.path.join(BLUE, r"AddOns\ParaView\bin\pvbatch.exe")


def py(name, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, name), *args], capture_output=True, text=True, errors="replace")
    return r.returncode, r.stdout + r.stderr


def lam_ok(txt):   # pressure drop within 0.5 % of theory
    m = re.search(r"theory [\d.]+ \(([+-][\d.]+) %\)", txt)
    return m is not None and abs(float(m[1])) < 0.5


def main(work, cores):
    res = {}
    rc, t = py("test_water_hammer.py")
    res["water hammer tool"] = "PASS" if rc == 0 else "FAIL\n" + t[-800:]
    if os.path.exists(os.environ.get("EPANET_EXE", r"C:\CFD_tools\epanet\64bit\runepanet.exe")):
        rc, t = py("test_epanet.py", os.path.join(work, "epanet"))
        res["EPANET, 4 values"] = "PASS" if rc == 0 else "FAIL\n" + t[-800:]
    if os.path.exists(os.environ.get("SU2_EXE", r"C:\CFD_tools\su2\bin\SU2_CFD.exe")):
        rc, t = py("test_su2.py", os.path.join(work, "su2"), "lam")
        res["SU2 laminar channel"] = "PASS" if rc == 0 and lam_ok(t) else "FAIL\n" + t[-800:]
    if os.path.exists(os.path.join(BLUE, "setvars_OF12.bat")):
        of = os.path.join(work, "of")
        rc, t = py("test_openfoam.py", of, "lam", "1", str(cores))
        res[f"OpenFOAM laminar channel, {cores} core(s)"] = "PASS" if rc == 0 and lam_ok(t) else "FAIL\n" + t[-800:]
        if rc == 0 and os.path.exists(PV):
            out = os.path.join(work, "pictures")
            subprocess.run([PV, os.path.join(HERE, "pv_view.py")], env={**os.environ, "PV_CASE": os.path.join(of, "lam"), "PV_OUT": out, "PV_WINDOW": ""}, capture_output=True)
            good = all(os.path.exists(os.path.join(out, f)) and os.path.getsize(os.path.join(out, f)) > 5000 for f in ("pressure.png", "speed_streamlines.png"))
            res["ParaView pictures (look at them too)"] = "PASS" if good else "FAIL"
    for n in ("EPANET", "SU2", "OpenFOAM", "ParaView"):
        if not any(k.startswith(n) for k in res):
            print(f"SKIPPED  {n}: not found")
    for k, v in res.items():
        print(f"{v.split(chr(10))[0]}  {k}" + ("\n" + v if "\n" in v else ""))
    bad = any(not v.startswith("PASS") for v in res.values())
    print("SOME TESTS FAILED" if bad else "ALL THAT WAS FOUND PASSES")
    return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "cfd_selftest"))
    p.add_argument("--cores", type=int, default=1)
    a = p.parse_args()
    os.makedirs(a.work, exist_ok=True)
    sys.exit(main(os.path.abspath(a.work), a.cores))
