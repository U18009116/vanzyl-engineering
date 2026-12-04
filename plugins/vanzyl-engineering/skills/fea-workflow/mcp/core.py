"""Core control of Autodesk Inventor 2027 + Inventor Nastran 2027 (no MCP code here, usable from scripts).

How it works
- Inventor is driven through COM (`Inventor.Application`).
- Inventor Nastran's automation API (NINIlogic.InCadAddin, which P/Invokes the native NINAutomation.dll inside the
  Nastran add-in) only works inside the Inventor process, so every Nastran call is done by writing a small iLogic
  rule (VB.NET) to RULES_DIR and running it with the iLogic add-in's RunExternalRule. The rule writes its output to
  a text file which is read back here.
- iLogic security: the RULES_DIR folder must be an iLogic *trusted folder* (Inventor: Tools > Application Options >
  iLogic tab / iLogic Security), otherwise every rule shows a "Security Alert" dialog. The watcher answers that alert
  with "Don't run the rule" and reports it - it never approves it.
- Modal dialogs block COM. A watcher thread reads every Inventor dialog during a call, closes compile-error dialogs
  (their text is returned), presses OK on the Configurator 360 start-up error, and reports anything else.
"""
from __future__ import annotations

import glob
import math
import os
import re
import shutil
import subprocess
import threading
import time
import uuid

import pythoncom
import win32com.client as wc

import dialogs

HERE = os.path.dirname(os.path.abspath(__file__))
RULES_DIR = os.path.join(HERE, "rules")
OUT_DIR = os.path.join(HERE, "rules", "out")
def _installed(pattern: str, fallback: str) -> str:
    """Newest installed year wins. Tested on 2027 only; env FEA_AUTODESK_YEAR forces a year."""
    year = os.environ.get("FEA_AUTODESK_YEAR")
    hits = sorted(glob.glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Autodesk", pattern.replace("*", year or "*", 1))))
    return hits[-1] if hits else fallback


NIN_DLL = _installed(r"Inventor Nastran *\In-CAD\System\NINIlogic.dll", r"C:\Program Files\Autodesk\Inventor Nastran 2027\In-CAD\System\NINIlogic.dll")
_year = re.search(r"Nastran (\d{4})", NIN_DLL)
INVENTOR_EXE = _installed(rf"Inventor {_year.group(1)}\Bin\Inventor.exe" if _year else r"Inventor *\Bin\Inventor.exe", r"C:\Program Files\Autodesk\Inventor 2027\Bin\Inventor.exe")
NASTRAN_ADDIN = "{4E5B55CA-564E-472F-8310-04F21EFC1399}"
ILOGIC_ADDIN = "{3BDD8D79-2179-4B11-8A5A-257B1C0263AC}"
NASTRAN_ENV = "NEi:InCAD:Environment"

VIEWS = {"default": 10753, "top": 10754, "right": 10755, "back": 10756, "bottom": 10757, "left": 10758,
         "iso": 10759, "iso_top_right": 10759, "iso_top_left": 10760, "iso_bottom_right": 10761,
         "iso_bottom_left": 10762, "front": 10764, "current": 10765}
SURF = {5889: "unknown", 5890: "plane", 5891: "cylinder", 5892: "ellcylinder", 5893: "cone", 5894: "ellcone",
        5895: "torus", 5896: "sphere", 5897: "bspline"}

# Decimal symbol for numbers inside the Nastran XML. Autodesk: it must match the Windows setting (this PC: comma).
# Set by set_decimal(); "auto" = read from Windows.
_decimal = None


def windows_decimal() -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
            return winreg.QueryValueEx(k, "sDecimal")[0]
    except OSError:
        return "."


def decimal_symbol() -> str:
    return _decimal or windows_decimal()


def set_decimal(sym: str | None):
    global _decimal
    _decimal = None if sym in (None, "", "auto") else sym


def num(x: float, unit: str = "") -> str:
    """Format a number for the Nastran XML, e.g. num(6.89e5, 'Pa') -> '689000[Pa]' with the right decimal symbol."""
    s = repr(float(x)) if not float(x).is_integer() else str(int(x)) if abs(x) < 1e15 else repr(float(x))
    s = s.replace(".", decimal_symbol())
    return f"{s}[{unit}]" if unit else s


def vb_str(s: str) -> str:
    return '"' + s.replace('"', '""') + '"'


# Inventor Nastran informational messages that are safe to confirm with OK automatically.
AUTO_OK_NASTRAN = ("resulted in Parts containing multiple Idealizations", "Nastran Solution Complete",
                   "Nastran Solution Failed", "must be completed before proceeding")


class InventorError(RuntimeError):
    pass


class Inventor:
    """Holds the COM connection. All COM work must run on one thread (see server.py)."""

    def __init__(self):
        self.app = None
        self.events: list[str] = []
        os.makedirs(OUT_DIR, exist_ok=True)

    # ---------- connection ----------
    def connect(self, start: bool = True, timeout: float = 300):
        if self.app is not None:
            try:
                _ = self.app.Caption
                return self.app
            except pythoncom.com_error:
                self.app = None
        try:
            self.app = wc.GetActiveObject("Inventor.Application")
            return self.app
        except pythoncom.com_error:
            if not start:
                raise InventorError("Inventor is not running (or not registered for COM).")
        # Start Inventor the normal way so it registers in the ROT (COM-started instances do not).
        subprocess.Popen([INVENTOR_EXE])
        t0 = time.time()
        while time.time() - t0 < timeout:
            self._handle_dialogs()
            try:
                self.app = wc.GetActiveObject("Inventor.Application")
                break
            except pythoncom.com_error:
                time.sleep(3)
        if self.app is None:
            raise InventorError("Inventor did not start within the timeout.")
        while not self.app.Ready and time.time() - t0 < timeout:
            self._handle_dialogs()
            time.sleep(2)
        return self.app

    def _handle_dialogs(self, policy: dict | None = None) -> list[dict]:
        """One pass over Inventor dialogs. Returns the dialogs seen, with the action taken."""
        seen = []
        for d in dialogs.list_dialogs():
            title = d["title"]
            act = None
            if title in ("iLogic Security", "Advanced iLogic Configuration") or "Option" in title:
                act = None  # settings windows belong to the user: never touch them
            elif title == "Configurator 360":
                act = "pressed OK" if dialogs.press(d, "OK") else "closed"
            elif title.startswith("Rule Compile Errors") or title.startswith("Error in rule"):
                dialogs.press(d, "OK")
                act = "closed"
            elif title == "Autodesk Inventor Nastran" and any(
                    k in " ".join(d["texts"]) for k in AUTO_OK_NASTRAN):
                act = "pressed OK" if dialogs.press(d, "OK") else "closed"
            elif title == "Security Alert":
                dialogs.press(d, "Don't run the rule")
                act = "answered 'Don't run the rule' - add the rules folder to iLogic trusted folders"
            elif policy and title in policy:
                act = "pressed " + policy[title] if dialogs.press(d, policy[title]) else "closed"
            seen.append({"title": title, "texts": [t[:2000] for t in d["texts"]],
                         "buttons": list(d["buttons"]), "action": act})
        return seen

    def status(self) -> dict:
        app = self.connect(start=False)
        docs = []
        for i in range(1, app.Documents.Count + 1):
            d = app.Documents.Item(i)
            docs.append({"file": d.FullFileName, "type": d.DocumentType, "dirty": bool(d.Dirty)})
        act = app.ActiveDocument
        env = None
        if act is not None:
            try:
                e, _ = act.EnvironmentManager.GetCurrentEnvironment()
                env = e.InternalName
            except Exception:  # noqa: BLE001
                env = "?"
        return {"caption": app.Caption, "ready": bool(app.Ready), "visible": bool(app.Visible),
                "active": act.FullFileName if act is not None else None, "environment": env,
                "documents": docs, "dialogs": [{"title": d["title"], "buttons": list(d["buttons"])}
                                               for d in dialogs.list_dialogs()],
                "decimal_symbol": decimal_symbol()}

    # ---------- documents ----------
    def open_document(self, path: str, work_dir: str | None = None) -> dict:
        """Open a STEP/IPT/IAM. With work_dir the file is copied there first (never edit the user's originals).
        A STEP file is imported and saved as <work_dir>/<name>.ipt or .iam."""
        app = self.connect()
        path = os.path.abspath(path)
        if not os.path.exists(path):
            raise InventorError(f"not found: {path}")
        ext = os.path.splitext(path)[1].lower()
        src = path
        if work_dir:
            work_dir = os.path.abspath(work_dir)
            os.makedirs(work_dir, exist_ok=True)
            if ext in (".ipt", ".iam"):
                src = os.path.join(work_dir, os.path.basename(path))
                if os.path.abspath(src) != path:
                    shutil.copy2(path, src)
        doc = app.Documents.Open(src, True)
        saved = None
        if ext in (".stp", ".step") and work_dir:
            tgt = os.path.join(work_dir, os.path.splitext(os.path.basename(path))[0]
                               + (".iam" if doc.DocumentType == 12291 else ".ipt"))
            doc.SaveAs(tgt, False)
            saved = tgt
        doc.Activate()
        return {"opened": doc.FullFileName, "type": {12290: "part", 12291: "assembly"}.get(doc.DocumentType,
                                                                                            doc.DocumentType),
                "saved_as": saved}

    def save(self, path: str | None = None) -> str:
        doc = self.connect().ActiveDocument
        if path:
            doc.SaveAs(os.path.abspath(path), False)
        else:
            doc.Save()
        return doc.FullFileName

    # ---------- iLogic rule runner ----------
    def run_rule(self, body: str, timeout: float = 600, enter_env: bool = True,
                 dialog_policy: dict | None = None) -> dict:
        """Run VB.NET statements inside an iLogic rule with `nin` (NINIlogic.InCadAddin), `doc` (active document)
        and `Out(text)` (append a line to the result) available. Returns {"lines", "dialogs", "error"}."""
        app = self.connect()
        doc = app.ActiveDocument
        if doc is None:
            raise InventorError("no active document")
        tag = uuid.uuid4().hex[:10]
        out_path = os.path.join(OUT_DIR, f"out_{tag}.txt")
        rule_path = os.path.join(RULES_DIR, f"mcp_{tag}.iLogicVb")
        env = (f"\t\tDim ad As ApplicationAddIn = ThisApplication.ApplicationAddIns.ItemById({vb_str(NASTRAN_ADDIN)})\n"
               "\t\tIf Not ad.Activated Then ad.Activate\n"
               f"\t\tDim env As Inventor.Environment = ThisApplication.UserInterfaceManager.Environments.Item({vb_str(NASTRAN_ENV)})\n"
               "\t\tdoc.EnvironmentManager.SetCurrentEnvironment(env)\n") if enter_env else ""
        text = (f'AddReference {vb_str(NIN_DLL)}\n'
                "Imports System.Text\n"
                "Imports System.Globalization\n"
                "Sub Main()\n"
                "\tTry\n"
                "\t\tDim doc As Document = ThisApplication.ActiveDocument\n"
                f"{env}"
                "\t\tDim nin As New NINIlogic.InCadAddin\n"
                f"{body}\n"
                "\tCatch ex As Exception\n"
                "\t\tOut(\"ERROR|\" & ex.ToString().Replace(vbCrLf, \" \").Replace(vbLf, \" \"))\n"
                "\tEnd Try\n"
                f"\tSystem.IO.File.WriteAllText({vb_str(out_path)}, _sb.ToString())\n"
                "End Sub\n"
                "Dim _sb As New StringBuilder\n"
                "Sub Out(s As String)\n\t_sb.AppendLine(s)\nEnd Sub\n"
                "Function F(x As Double) As String\n\tReturn x.ToString(\"R\", CultureInfo.InvariantCulture)\nEnd Function\n")
        with open(rule_path, "w", encoding="utf-8") as fh:
            fh.write(text)
        il = app.ApplicationAddIns.ItemById(ILOGIC_ADDIN).Automation
        # watcher thread handles dialogs while the (blocking) COM call runs
        stop = threading.Event()
        seen: list[dict] = []

        def watch():
            while not stop.is_set():
                for d in self._handle_dialogs(dialog_policy):
                    if d not in seen:
                        seen.append(d)
                stop.wait(0.4)

        th = threading.Thread(target=watch, daemon=True)
        th.start()
        com_err = None
        t0 = time.time()
        try:
            il.RunExternalRule(doc, rule_path)
        except pythoncom.com_error as e:  # compile errors / declined rules end here
            com_err = str(e)
        finally:
            stop.set()
            th.join(2)
        lines = []
        ran = os.path.exists(out_path)
        if ran:
            for attempt in range(20):  # OneDrive / antivirus can hold the file for a moment (WinError 32, 2026-11-24)
                try:
                    with open(out_path, encoding="utf-8-sig") as fh:
                        lines = fh.read().splitlines()
                    break
                except PermissionError:
                    if attempt == 19:
                        raise
                    time.sleep(0.5)
            for _ in range(10):
                try:
                    os.remove(out_path)
                    break
                except OSError:
                    time.sleep(0.5)
        err = [ln[6:] for ln in lines if ln.startswith("ERROR|")]
        if not ran and com_err is None:
            com_err = "rule did not run (see dialogs)"
        if ran and not err:  # keep failing rules for inspection
            try:
                os.remove(rule_path)
            except OSError:
                pass
        return {"lines": [ln for ln in lines if not ln.startswith("ERROR|")], "error": (err or [None])[0] or com_err,
                "dialogs": seen, "seconds": round(time.time() - t0, 2),
                "rule_file": rule_path if os.path.exists(rule_path) else None}

    # ---------- Nastran commands ----------
    def run_command(self, xml: str) -> dict:
        r = self.run_rule(f"\t\tDim i As Integer = nin.Run({vb_str(xml)})\n\t\tOut(\"RET|\" & i)")
        ret = [ln[4:] for ln in r["lines"] if ln.startswith("RET|")]
        r["return_code"] = int(ret[0]) if ret else None
        return r

    def enter_nastran(self) -> dict:
        return self.run_rule("\t\tOut(\"ENV|ok\")")

    def list_faces(self, max_faces: int = 2000, facet_tol_mm: float = 0.5) -> dict:
        """Every face of the active part/assembly with its Nastran GeometryID, area, centroid, mean normal."""
        tol_cm = facet_tol_mm / 10.0
        body = r"""
        Dim ctx As Integer = 0
        nin.GetContextID(ctx)
        Out("CTX|" & ctx)
        Dim km As ReferenceKeyManager = doc.ReferenceKeyManager
        Dim n As Integer = 0
        Dim items As New List(Of Object())
        If doc.DocumentType = DocumentTypeEnum.kPartDocumentObject Then
            For Each b As SurfaceBody In CType(doc, PartDocument).ComponentDefinition.SurfaceBodies
                For Each fc As Face In b.Faces
                    items.Add(New Object() {fc, ""})
                Next
            Next
        Else
            For Each occ As ComponentOccurrence In CType(doc, AssemblyDocument).ComponentDefinition.Occurrences.AllLeafOccurrences
                If occ.Suppressed Then Continue For
                For Each b As SurfaceBody In occ.SurfaceBodies
                    For Each fc As Face In b.Faces
                        items.Add(New Object() {fc, occ.Name})
                    Next
                Next
            Next
        End If
        For Each it In items
            n += 1
            If n > MAXF Then Exit For
            Dim fc As Face = it(0)
            Dim key() As Byte = {}
            fc.GetReferenceKey(key, ctx)
            Dim ks As String = km.KeyToString(key)
            Dim gid As Integer = 0
            Dim gt As Integer = 0
            Dim comp As New StringBuilder(1024)
            Dim ok As Boolean = nin.GetNastranEntityParams(ks, gid, gt, comp)
            Dim vc As Integer, fcnt As Integer
            Dim co() As Double = {}, nr() As Double = {}, ix() As Integer = {}
            fc.CalculateFacets(TOL, vc, fcnt, co, nr, ix)
            Dim A As Double = 0, cx As Double = 0, cy As Double = 0, cz As Double = 0
            Dim nx As Double = 0, ny As Double = 0, nz As Double = 0
            For t As Integer = 0 To fcnt - 1
                Dim a1 As Integer = (ix(3 * t) - 1) * 3, b1 As Integer = (ix(3 * t + 1) - 1) * 3, c1 As Integer = (ix(3 * t + 2) - 1) * 3
                Dim ux As Double = co(b1) - co(a1), uy As Double = co(b1 + 1) - co(a1 + 1), uz As Double = co(b1 + 2) - co(a1 + 2)
                Dim vx As Double = co(c1) - co(a1), vy As Double = co(c1 + 1) - co(a1 + 1), vz As Double = co(c1 + 2) - co(a1 + 2)
                Dim qx As Double = uy * vz - uz * vy, qy As Double = uz * vx - ux * vz, qz As Double = ux * vy - uy * vx
                Dim ar As Double = 0.5 * Math.Sqrt(qx * qx + qy * qy + qz * qz)
                A += ar
                cx += ar * (co(a1) + co(b1) + co(c1)) / 3 : cy += ar * (co(a1 + 1) + co(b1 + 1) + co(c1 + 1)) / 3 : cz += ar * (co(a1 + 2) + co(b1 + 2) + co(c1 + 2)) / 3
                nx += 0.5 * qx : ny += 0.5 * qy : nz += 0.5 * qz
            Next
            If A > 0 Then cx /= A : cy /= A : cz /= A
            Dim rad As Double = 0
            Try
                If fc.SurfaceType = SurfaceTypeEnum.kCylinderSurface Then rad = CType(fc.Geometry, Cylinder).Radius
            Catch
            End Try
            Out("F|" & ok & "|" & gid & "|" & gt & "|" & comp.ToString() & "|" & CStr(it(1)) & "|" & CInt(fc.SurfaceType) & "|" & F(fc.Evaluator.Area * 100) & "|" & F(cx * 10) & "|" & F(cy * 10) & "|" & F(cz * 10) & "|" & F(nx * 100) & "|" & F(ny * 100) & "|" & F(nz * 100) & "|" & F(rad * 10) & "|" & fc.Edges.Count & "|" & F(A * 100))
        Next
        Out("N|" & items.Count)
""".replace("MAXF", str(int(max_faces))).replace("TOL", repr(tol_cm))
        r = self.run_rule(body)
        faces = []
        total = None
        for ln in r["lines"]:
            p = ln.split("|")
            if p[0] == "F":
                A = float(p[7])
                nvec = [float(p[11]), float(p[12]), float(p[13])]
                nn = math.sqrt(sum(v * v for v in nvec))
                # normalise by the FACET area (facets of small round faces cover noticeably less than the exact
                # area, which made |normal| < 1 and dropped small disks from normal filters)
                Af = float(p[16]) if len(p) > 16 and float(p[16]) > 0 else A
                faces.append({"geometry_id": int(p[2]), "geometry_type": int(p[3]), "ok": p[1] == "True",
                              "component": p[4], "occurrence": p[5], "surface": SURF.get(int(p[6]), p[6]),
                              "area_mm2": round(A, 3),
                              "centroid_mm": [round(float(p[8]), 3), round(float(p[9]), 3), round(float(p[10]), 3)],
                              # |mean normal| = 1 for flat faces, < 1 for curved ones
                              "normal": [round(v / Af, 4) for v in nvec] if Af > 0 else None,
                              "flatness": round(nn / Af, 4) if Af > 0 else None,
                              "radius_mm": round(float(p[14]), 3) or None, "edges": int(p[15])})
            elif p[0] == "N":
                total = int(p[1])
        return {"faces": faces, "total_faces": total, "error": r["error"], "dialogs": r["dialogs"]}

    def list_edges(self, max_edges: int = 5000) -> dict:
        """Every edge of the active PART with its Nastran GeometryID, curve type, length, mid point and, for circles,
        centre / radius / axis (mm). Use for line supports (constraint geometry_type 1)."""
        body = r"""
        Dim ctx As Integer = 0
        nin.GetContextID(ctx)
        Out("CTX|" & ctx)
        Dim km As ReferenceKeyManager = doc.ReferenceKeyManager
        Dim n As Integer = 0
        For Each b As SurfaceBody In CType(doc, PartDocument).ComponentDefinition.SurfaceBodies
            For Each ed As Edge In b.Edges
                n += 1
                If n > MAXE Then Exit For
                Dim key() As Byte = {}
                ed.GetReferenceKey(key, ctx)
                Dim ks As String = km.KeyToString(key)
                Dim gid As Integer = 0
                Dim gt As Integer = 0
                Dim comp As New StringBuilder(1024)
                Dim ok As Boolean = nin.GetNastranEntityParams(ks, gid, gt, comp)
                Dim mn As Double, mx As Double, L As Double
                ed.Evaluator.GetParamExtents(mn, mx)
                ed.Evaluator.GetLengthAtParam(mn, mx, L)
                Dim pm() As Double = {(mn + mx) / 2}
                Dim pt() As Double = {}
                ed.Evaluator.GetPointAtParam(pm, pt)
                Dim cx As Double = 0, cy As Double = 0, cz As Double = 0, rr As Double = 0, ax As Double = 0, ay As Double = 0, az As Double = 0
                Try
                    If ed.GeometryType = CurveTypeEnum.kCircleCurve Then
                        Dim c As Circle = ed.Geometry
                        cx = c.Center.X : cy = c.Center.Y : cz = c.Center.Z : rr = c.Radius
                        ax = c.Normal.X : ay = c.Normal.Y : az = c.Normal.Z
                    End If
                Catch
                End Try
                Out("E|" & ok & "|" & gid & "|" & gt & "|" & comp.ToString() & "|" & CInt(ed.GeometryType) & "|" & F(L * 10) & "|" & F(pt(0) * 10) & "|" & F(pt(1) * 10) & "|" & F(pt(2) * 10) & "|" & F(cx * 10) & "|" & F(cy * 10) & "|" & F(cz * 10) & "|" & F(rr * 10) & "|" & F(ax) & "|" & F(ay) & "|" & F(az))
            Next
        Next
        Out("N|" & n)
""".replace("MAXE", str(int(max_edges)))
        r = self.run_rule(body)
        edges, total = [], None
        for ln in r["lines"]:
            p = ln.split("|")
            if p[0] == "E":
                v = [float(x) for x in p[6:]]
                e = {"geometry_id": int(p[2]), "geometry_type": int(p[3]), "ok": p[1] == "True", "component": p[4],
                     "curve_type_enum": int(p[5]), "full_circle": v[7] > 0, "length_mm": round(v[0], 3),
                     "mid_mm": [round(x, 3) for x in v[1:4]]}
                if v[7] > 0:
                    e.update({"centre_mm": [round(x, 3) for x in v[4:7]], "radius_mm": round(v[7], 3),
                              "axis": [round(x, 4) for x in v[8:11]]})
                edges.append(e)
            elif p[0] == "N":
                total = int(p[1])
        return {"edges": edges, "total_edges": total, "error": r["error"], "dialogs": r["dialogs"]}

    # ---------- analysis state ----------
    def analysis_state(self) -> dict:
        r = self.run_rule("""
        Out("RUN|" & nin.IsAnalysisRunning_())
        Out("LOADED|" & nin.IsResultsLoadingComplete_())
        Try
            Dim s As String = ""
            Dim v As Boolean = False
            Dim d As Double = nin.GetResultMaxTotalDisplacement_(s, v)
            Out("DMAX|" & F(d) & "|" & v & "|" & s)
        Catch exd As Exception
            Out("DMAX|0|False|no results (" & exd.GetType().Name & ")")
        End Try""")
        st = {"error": r["error"], "dialogs": r["dialogs"]}
        for ln in r["lines"]:
            p = ln.split("|")
            if p[0] == "RUN":
                st["running"] = p[1] == "True"
            elif p[0] == "LOADED":
                st["results_loaded"] = p[1] == "True"
            elif p[0] == "DMAX":
                st["max_total_displacement"] = float(p[1])
                st["max_displacement_valid"] = p[2] == "True"
                st["max_displacement_text"] = p[3]
        return st

    def wait_analysis(self, timeout: float = 3600, poll: float = 5) -> dict:
        t0 = time.time()
        st = {}
        while time.time() - t0 < timeout:
            st = self.analysis_state()
            if st.get("error") or (not st.get("running") and st.get("results_loaded", True)):
                break
            time.sleep(poll)
        st["waited_s"] = round(time.time() - t0, 1)
        return st

    # ---------- view / screenshot ----------
    def screenshot(self, path: str, view: str = "iso", zoom: float = 1.0, width: int = 2400, height: int = 1600,
                   eye: list | None = None, target: list | None = None, up: list | None = None,
                   fit: bool = True) -> dict:
        """Set the camera and save the active view as an image (png/jpg/bmp). eye/target in mm (model coords)
        override `view`. zoom > 1 zooms in after fitting."""
        app = self.connect()
        v = app.ActiveView
        cam = v.Camera
        tg = app.TransientGeometry
        if eye and target:
            cam.Eye = tg.CreatePoint(*(c / 10 for c in eye))
            cam.Target = tg.CreatePoint(*(c / 10 for c in target))
            cam.UpVector = tg.CreateUnitVector(*(up or [0, 0, 1]))
        elif view != "current":
            cam.ViewOrientationType = VIEWS[view]
        if fit:
            cam.Fit()
        if zoom and zoom != 1:
            w, h = cam.GetExtents()
            cam.SetExtents(w / zoom, h / zoom)
        cam.Apply()
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        v.SaveAsBitmap(path, int(width), int(height))
        return {"saved": path, "width": width, "height": height}

    # ---------- result files ----------
    def result_files(self) -> dict:
        """Find the Inventor Nastran analysis files (.nas/.out/.fno/.log) written for the active document."""
        doc = self.connect().ActiveDocument
        base = os.path.splitext(doc.FullFileName)[0]
        folder = os.path.dirname(doc.FullFileName)
        cands = []
        for pat in ("**/*.nas", "**/*.out", "**/*.OUT", "**/*.fno", "**/*.FNO", "**/*.log", "**/*.LOG", "**/*.f06"):
            cands += glob.glob(os.path.join(folder, pat), recursive=True)
        name = os.path.basename(base).lower()
        files = sorted({c for c in cands if name in c.lower() and "print_results" not in c.lower()},
                       key=os.path.getmtime, reverse=True)
        return {"document": doc.FullFileName,
                "files": [{"path": f, "bytes": os.path.getsize(f),
                           "modified": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(f)))}
                          for f in files[:40]]}


# ---------- XML builders ----------
def xml_attrs(**kw) -> str:
    return " ".join(f'{k}="{v}"' for k, v in kw.items() if v is not None)


def entities_xml(entities: list[dict]) -> str:
    """entities: [{"id": 12, "type": 2, "component": "part"}] (type 0 vertex, 1 edge, 2 face)."""
    return "".join(f'<Entity{i} GeometryType="{e.get("type", 2)}" GeometryID="{e["id"]}" '
                   f'ComponentName="{e.get("component", "")}"/>' for i, e in enumerate(entities, 1))


def parse_out_displacements(path: str) -> dict:
    """Max |T| from the DISPLACEMENT table of an Autodesk Nastran .OUT file (lines: GRID CID T1 T2 T3 R1 R2 R3)."""
    best = (0.0, None)
    n = 0
    with open(path, errors="replace") as fh:
        mode = False
        for ln in fh:
            u = ln.upper()
            if "D I S P L A C E M E N T" in u:
                mode = True
                continue
            if mode and ("S T R E S S" in u or "F O R C E" in u or "S P C" in u):
                mode = False
            if mode:
                p = ln.split()
                if len(p) >= 8 and p[0].isdigit():
                    try:
                        t = [float(x) for x in p[2:5]]
                    except ValueError:
                        continue
                    m = math.sqrt(sum(x * x for x in t))
                    n += 1
                    if m > best[0]:
                        best = (m, int(p[0]))
    return {"nodes": n, "max_total": best[0], "node": best[1]}


def tail(path: str, n: int = 60) -> str:
    with open(path, errors="replace") as fh:
        return "".join(fh.readlines()[-n:])


def grep(path: str, pattern: str, max_lines: int = 200, context: int = 0) -> list[str]:
    rx = re.compile(pattern, re.I)
    out = []
    with open(path, errors="replace") as fh:
        lines = fh.readlines()
    for i, ln in enumerate(lines):
        if rx.search(ln):
            out += [x.rstrip() for x in lines[max(0, i - context): i + context + 1]]
            if len(out) >= max_lines:
                break
    return out
