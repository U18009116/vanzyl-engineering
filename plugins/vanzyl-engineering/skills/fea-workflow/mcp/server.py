"""MCP server: control Autodesk Inventor 2027 + Inventor Nastran 2027 (Windows, local, stdio).

Run:  py server.py        (registered in ../.mcp.json as "inventor-nastran")
Units: lengths in tool arguments are mm, pressure MPa, force N, unless stated. The Nastran XML itself uses SI with
units in brackets; helpers convert. All COM work runs on one dedicated thread.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pythoncom  # noqa: E402
from mcp.server.mcpserver import MCPServer  # noqa: E402

import core  # noqa: E402
import dialogs  # noqa: E402

_pool = cf.ThreadPoolExecutor(max_workers=1, initializer=pythoncom.CoInitialize)
_inv = core.Inventor()


def _c360_watch():
    """Inventor's start-up 'Configurator 360' add-in error can pop up late (e.g. during a STEP import) and blocks
    every COM call until OK is pressed. Keep OK-ing it in the background (only that dialog)."""
    import threading
    import time

    def loop():
        while True:
            try:
                for d in dialogs.list_dialogs():
                    if d.get("title") == "Configurator 360":
                        dialogs.press(d, "OK")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)
    threading.Thread(target=loop, daemon=True, name="c360-watch").start()


_c360_watch()


def _call(fn, *a, **kw):
    """Run on the COM thread; return a JSON string (errors are returned, not raised)."""
    def job():
        try:
            return fn(*a, **kw)
        except Exception as e:  # noqa: BLE001
            return {"error": f"{type(e).__name__}: {e}", "dialogs": [
                {"title": d["title"], "buttons": list(d["buttons"]), "texts": d["texts"][:5]}
                for d in dialogs.list_dialogs()]}
    return json.dumps(_pool.submit(job).result(), indent=1, default=str)


mcp = MCPServer(
    "inventor-nastran",
    instructions=(
        "Controls Autodesk Inventor 2027 and Inventor Nastran 2027 on this PC. Typical flow: open_document "
        "(STEP/IPT/IAM, copied to a work folder) -> enter_nastran -> list_faces (pick faces by centroid/normal/area) "
        "-> add_material -> add_solid_idealization -> set_mesh -> generate_mesh -> add_constraint / add_pressure / "
        "add_force -> run_analysis (waits) -> show_contour -> screenshot -> result_files. Numbers in raw XML must use "
        "the Windows decimal symbol (see inventor_status.decimal_symbol). Use IDs >= 101 for own materials and "
        "idealizations (ID 1 = default 'Generic'). Run one solve at a time (16 GB PC). Touching parts/bodies need "
        "auto_contacts (else E5000 singularity). Bolt connectors and manual contacts are not in the API: they need "
        "the Inventor Nastran GUI (execute_command opens their dialogs). Numbers: point_results (mm, MPa)."),
)


@mcp.tool()
def inventor_status() -> str:
    """Inventor connection state: active document, current environment, open dialogs, decimal symbol."""
    return _call(_inv.status)


@mcp.tool()
def start_inventor() -> str:
    """Attach to Inventor, starting it (normal GUI start, registers for COM) if it is not running.
    Dismisses the Configurator 360 start-up error dialog."""
    return _call(lambda: (_inv.connect(start=True), _inv.status())[1])


@mcp.tool()
def open_document(path: str, work_dir: str = "") -> str:
    """Open a STEP (.stp/.step), part (.ipt) or assembly (.iam). With work_dir, IPT/IAM files are COPIED there first
    and a STEP is imported and saved there as .ipt/.iam - use this so the user's own files are never modified."""
    return _call(_inv.open_document, path, work_dir or None)


@mcp.tool()
def save_document(path: str = "") -> str:
    """Save the active document (optionally Save As to `path`)."""
    return _call(_inv.save, path or None)


@mcp.tool()
def close_document(path: str = "", save: bool = False) -> str:
    """Close an open document by full path (default: the active one). save=False discards changes."""
    def job():
        app = _inv.connect()
        target = os.path.abspath(path).lower() if path else None
        closed = []
        for i in range(app.Documents.Count, 0, -1):
            d = app.Documents.Item(i)
            if (target and d.FullFileName.lower() == target) or (not target and d is not None
                                                                 and d.FullFileName == app.ActiveDocument.FullFileName):
                closed.append(d.FullFileName)
                d.Close(not save)
                if not target:
                    break
        return {"closed": closed}
    return _call(job)


@mcp.tool()
def enter_nastran() -> str:
    """Switch the active document to the Inventor Nastran environment."""
    return _call(_inv.enter_nastran)


@mcp.tool()
def list_faces(max_faces: int = 2000, surface: str = "", min_area_mm2: float = 0.0,
               normal: list[float] | None = None, normal_tol: float = 0.02,
               near_mm: list[float] | None = None, within_mm: float = 0.0, radius_mm: float = 0.0,
               radius_tol_mm: float = 0.05) -> str:
    """List faces with Nastran GeometryID (use as entity id in loads/constraints), component name, surface type,
    area (mm2), area centroid (mm), mean unit normal (flat faces; 'flatness' 1 = planar) and cylinder radius (mm).
    Optional filters: surface ('plane','cylinder',...), min_area_mm2, normal [x,y,z] within normal_tol,
    near_mm [x,y,z] within within_mm of the centroid, radius_mm within radius_tol_mm.
    GeometryIDs are NOT stable: they change after reopening a document or adding contacts - always call this
    right before creating loads/constraints and pick faces by geometry, never reuse old IDs."""
    def job():
        r = _inv.list_faces(max_faces=max_faces)
        fs = r["faces"]
        if surface:
            fs = [f for f in fs if f["surface"] == surface]
        if min_area_mm2:
            fs = [f for f in fs if f["area_mm2"] >= min_area_mm2]
        if normal:
            fs = [f for f in fs if f["normal"] and all(abs(a - b) <= normal_tol for a, b in zip(f["normal"], normal))]
        if near_mm and within_mm:
            fs = [f for f in fs if sum((a - b) ** 2 for a, b in zip(f["centroid_mm"], near_mm)) ** 0.5 <= within_mm]
        if radius_mm:
            fs = [f for f in fs if f["radius_mm"] and abs(f["radius_mm"] - radius_mm) <= radius_tol_mm]
        r["faces"] = fs
        r["shown"] = len(fs)
        return r
    return _call(job)


@mcp.tool()
def run_command(xml: str) -> str:
    """Run one raw Inventor Nastran iLogic XML command via NINIlogic.InCadAddin.Run (e.g. '<GenerateMesh/>').
    Return code 0 normally means success. Syntax: research_notes/inventor_nastran_ilogic_api.md."""
    return _call(_inv.run_command, xml)


@mcp.tool()
def run_ilogic(vb_body: str, enter_env: bool = True) -> str:
    """Advanced: run VB.NET statements inside an iLogic rule. Available: doc (active Document), nin
    (NINIlogic.InCadAddin), ThisApplication, Out(text) to return a line, F(double) invariant number format."""
    return _call(_inv.run_rule, vb_body, enter_env=enter_env)


def _cmd(xml):
    return _call(_inv.run_command, xml)


@mcp.tool()
def list_edges(max_edges: int = 5000, radius_mm: float = 0.0, radius_tol_mm: float = 0.05,
               near_mm: list[float] | None = None, within_mm: float = 0.0) -> str:
    """List edges of the active part with Nastran GeometryID (constraint/load geometry_type 1), length, mid point
    and for full circles centre/radius/axis. Filters: radius_mm (+tol), near_mm [x,y,z] within within_mm of the
    mid point. Same caveat as list_faces: IDs change after reopening; list right before use.
    Use edges for LINE supports - a constrained face band also stops rotation (clamps)."""
    def job():
        r = _inv.list_edges(max_edges=max_edges)
        es = r["edges"]
        if radius_mm:
            es = [e for e in es if e.get("radius_mm") and abs(e["radius_mm"] - radius_mm) <= radius_tol_mm]
        if near_mm and within_mm:
            es = [e for e in es if sum((a - b) ** 2 for a, b in zip(e["mid_mm"], near_mm)) ** 0.5 <= within_mm]
        r["edges"] = es
        r["shown"] = len(es)
        return r
    return _call(job)


@mcp.tool()
def add_material(name: str, id: int, E_MPa: float, nu: float, density_kg_m3: float, yield_MPa: float,
                 tensile_MPa: float) -> str:
    """Create an isotropic material. Every value must be given and have a source (certificate, standard, data sheet);
    nothing is filled in. id: 101 or higher, lower numbers can clash with Inventor Nastran's own 'Generic'."""
    if id < 101:
        return "ERROR: use a material id of 101 or higher; lower numbers can clash with the program's own materials."
    n = core.num
    xml = (f'<NewMaterial Name="{name}" ID="{id}" Type="0" IdealisationIDList="" DENS="{n(density_kg_m3, "kg/m^3")}" '
           f'GE="0" REFT="[K]" EX="{n(E_MPa * 1e6, "Pa")}" GXY="[Pa]" NUXY="{n(nu)}" ALPX="[/K]" '
           f'SIGXT="{n(tensile_MPa * 1e6, "Pa")}" SIGXC="[Pa]" SIGYLD="{n(yield_MPa * 1e6, "Pa")}" '
           f'C="[J/(kg K)]" KX="[W/m K]" FailureTheory_Type="1" HasConductivityTable="0" '
           f'HasYoungsModulusTable="0" NonLinearType="0" HasPPFA="0"/>')
    return _cmd(xml)


@mcp.tool()
def add_solid_idealization(name: str, id: int, material_id: int) -> str:
    """Create a solid idealization (property) using material_id, applied to the whole model. id: 101 or higher."""
    if id < 101:
        return "ERROR: use an idealization id of 101 or higher; lower numbers can clash with the program's own."
    # NB: the DLL spells the attribute "CoodinateSystemID" (sic); without it PSOLID gets an undefined CORDM.
    return _cmd(f'<NewIdealization Name="{name}" ID="{id}" Type="2" AddToFEModel="1" Color="11087083" '
                f'CoodinateSystemID="0" MaterialID="{material_id}" EntitiesCount="0"/>')


@mcp.tool()
def set_mesh(element_size_mm: float = 10.0, parabolic: bool = True, analysis_id: int = 1,
             continuous_meshing: bool = False, max_growth_rate: float = 1.5,
             min_triangle_angle_deg: float = 0, max_triangle_angle_deg: float = 0) -> str:
    """Edit the mesh model settings (global element size, element order)."""
    import math
    n = core.num
    def ang(d):
        return n(math.radians(d), "rad") if d else "[rad]"
    xml = (f'<MeshModel AnalysisID="{analysis_id}" HasContiniousMeshing="{int(continuous_meshing)}" HasMeshTable="0" '
           f'ElementSize="{n(element_size_mm / 1000, "m")}" Tolerance="[m]" ElementOrder="{3 if parabolic else 2}" '
           f'HasRefinmentRatio="0" RefinmentRatio="" MinTriangleAngle="{ang(min_triangle_angle_deg)}" '
           f'MaxTriangleAngle="{ang(max_triangle_angle_deg)}" MaxElementGrowthRate="{n(max_growth_rate)}" '
           f'SuppressShortFeature="" MinFeatureAngle="[rad]" HasProjectMidsideNodes="0"/>')
    return _cmd(xml)


@mcp.tool()
def generate_mesh() -> str:
    """Generate the mesh (can take minutes on big models)."""
    return _cmd("<GenerateMesh/>")


def _ents(face_ids, component):
    return [{"id": int(i), "type": 2, "component": component} for i in face_ids]


@mcp.tool()
def add_pressure(face_ids: list[int], pressure_MPa: float, name: str = "Pressure", id: int = 1,
                 component: str = "", subcase: int = 1) -> str:
    """Pressure normal to the given faces (Nastran GeometryIDs from list_faces). Positive = into the surface."""
    xml = (f'<Load Name="{name}" ID="{id}" Type="2" SubType="0" EntitiesCount="{len(face_ids)}" Subcases="{subcase}" '
           f'ArrowLength="50" ArrowColor="65280" DisplayDensity="4" Direction="1" CoordinateSystemID="0" Display="1" '
           f'Magnitude="{core.num(pressure_MPa * 1e6, "Pa")}" HasVariableLoad="0">'
           f'{core.entities_xml(_ents(face_ids, component))}</Load>')
    return _cmd(xml)


@mcp.tool()
def add_force(face_ids: list[int], fx_N: float = 0, fy_N: float = 0, fz_N: float = 0, name: str = "Force",
              id: int = 1, component: str = "", subcase: int = 1) -> str:
    """Force by components (N) applied to EACH given face (verified 2026-11-24: 40 faces with Fz = W wrote 40 x W
    into the deck). For a total force over n faces pass F / n."""
    n = core.num
    xml = (f'<Load Name="{name}" ID="{id}" Type="0" SubType="0" EntitiesCount="{len(face_ids)}" Subcases="{subcase}" '
           f'ArrowLength="50" ArrowColor="65280" DisplayDensity="4" Direction="0" CoordinateSystemID="0" Display="1" '
           f'Fx="{n(fx_N, "N")}" Fy="{n(fy_N, "N")}" Fz="{n(fz_N, "N")}" HasVariableLoad="0">'
           f'{core.entities_xml(_ents(face_ids, component))}</Load>')
    return _cmd(xml)


@mcp.tool()
def add_constraint(face_ids: list[int], tx: bool = True, ty: bool = True, tz: bool = True, rx: bool = False,
                   ry: bool = False, rz: bool = False, name: str = "Fixed", id: int = 1, component: str = "",
                   subcase: int = 1, geometry_type: int = 2) -> str:
    """Constraint on faces (geometry_type 2), edges (1) or vertices (0). True = fixed DOF."""
    ents = [{"id": int(i), "type": geometry_type, "component": component} for i in face_ids]
    xml = (f'<Constraint Name="{name}" ID="{id}" Type="0" CoordinateSystemID="0" Tx="{int(tx)}" Ty="{int(ty)}" '
           f'Tz="{int(tz)}" Rx="{int(rx)}" Ry="{int(ry)}" Rz="{int(rz)}" EntitiesCount="{len(ents)}" ArrowLength="50" '
           f'ArrowColor="14803200" DisplayDensity="4" SubcaseCount="1" Subcases="{subcase}">'
           f'{core.entities_xml(ents)}</Constraint>')
    return _cmd(xml)


@mcp.tool()
def add_subcase(load_ids: list[int], constraint_ids: list[int], name: str = "Subcase 1", id: int = 1,
                analysis_id: int = 1) -> str:
    """Create a subcase that includes the given loads and constraints."""
    return _cmd(f'<NewSubcase Name="{name}" ID="{id}" AnalysisID="{analysis_id}" '
                f'IncludedLoads="{";".join(map(str, load_ids))}" '
                f'IncludedConstraints="{";".join(map(str, constraint_ids))}"/>')


@mcp.tool()
def delete_item(kind: str, id: int) -> str:
    """Delete a Load, Constraint, Material, Idealization, Subcase or Analysis by ID."""
    return _cmd(f'<Delete{kind} ID="{id}"/>')


@mcp.tool()
def run_analysis(wait: bool = True, timeout_s: int = 3600) -> str:
    """Run the active analysis (blocks until the solve ends; ~1 min small models). Then show_contour,
    screenshot, point_results. Check result_files/.OUT for FATAL errors (e.g. E5000 = unconnected parts)."""
    def job():
        r = _inv.run_command("<RunAnalysis/>")
        if wait and not r.get("error"):
            r["state"] = _inv.wait_analysis(timeout=timeout_s)
        return r
    return _call(job)


@mcp.tool()
def analysis_state() -> str:
    """Is the analysis running, are results loaded (the API's max-displacement call throws on 2027 -> reported as
    'no results'; use point_results for numbers)."""
    return _call(_inv.analysis_state)


@mcp.tool()
def show_contour(id: int = 1) -> str:
    """Display a result contour plot (<Contour ID=.../>; ID 1 = solid von Mises with deformed shape).
    The first call right after a solve is often ignored while results load, so it is sent twice."""
    import time

    def job():
        _inv.run_command(f'<Contour ID="{id}"/>')
        time.sleep(4)
        return _inv.run_command(f'<Contour ID="{id}"/>')
    return _call(job)


@mcp.tool()
def screenshot(path: str, view: str = "iso", zoom: float = 1.0, width: int = 2400, height: int = 1600,
               eye_mm: list[float] | None = None, target_mm: list[float] | None = None,
               up: list[float] | None = None, fit: bool = True) -> str:
    """Save the Inventor view as an image at any resolution. view: iso, iso_top_left, iso_bottom_right, top,
    bottom, front, back, left, right, current. eye_mm/target_mm/up override view. zoom>1 zooms in after fit."""
    return _call(_inv.screenshot, path, view, zoom, width, height, eye_mm, target_mm, up, fit)


@mcp.tool()
def list_commands(contains: str = "NEi:InCAD") -> str:
    """List Inventor ribbon commands (ControlDefinitions) whose internal or display name contains the text.
    Inventor Nastran's are 'NEi:InCAD:command_*'. Run one with execute_command."""
    def job():
        cds = _inv.connect().CommandManager.ControlDefinitions
        out = []
        for i in range(1, cds.Count + 1):
            try:
                c = cds.Item(i)
                if contains.lower() in (c.InternalName + " " + c.DisplayName).lower():
                    out.append({"name": c.InternalName, "display": c.DisplayName, "enabled": bool(c.Enabled)})
            except Exception:  # noqa: BLE001
                pass
        return {"commands": out}
    return _call(job)


@mcp.tool()
def execute_command(name: str, wait_s: float = 3.0) -> str:
    """Execute an Inventor ribbon command by internal name (like clicking it), then report open dialogs.
    Commands that need picks (e.g. Connectors) open their dialog and need the GUI."""
    import time

    def job():
        c = _inv.connect().CommandManager.ControlDefinitions.Item(name)
        c.Execute()
        time.sleep(wait_s)
        return {"executed": name, "dialogs": [{"title": d["title"], "buttons": list(d["buttons"]),
                                               "texts": d["texts"][:5]} for d in dialogs.list_dialogs()]}
    return _call(job)


@mcp.tool()
def auto_contacts() -> str:
    """Inventor Nastran 'Contacts > Auto': creates surface contacts between all touching faces of different
    parts/bodies (written as BSCONP/BSSEG; default type observed TYPE 4 in the deck). Without contacts touching
    parts are NOT connected (solve fails with E5000 singularity)."""
    return execute_command("NEi:InCAD:command_ContactAuto", 5.0)


@mcp.tool()
def list_dialogs() -> str:
    """List open Inventor dialogs (titles, texts, buttons) - they block COM."""
    return json.dumps([{"title": d["title"], "buttons": list(d["buttons"]), "texts": d["texts"][:10]}
                       for d in dialogs.list_dialogs()], indent=1)


@mcp.tool()
def press_dialog_button(title: str, button: str) -> str:
    """Press a button (by caption) in the Inventor dialog with this title (closes it if the button is missing).
    Never use this to approve an iLogic 'Security Alert' - that is the user's decision."""
    if title == "Security Alert" and button.lower().startswith("run"):
        return json.dumps({"error": "refused: approving iLogic security alerts is left to the user"})
    done = []
    for d in dialogs.list_dialogs():
        if d["title"] == title:
            done.append(dialogs.press(d, button))
    return json.dumps({"matched": len(done), "pressed": done})


@mcp.tool()
def result_files() -> str:
    """List the Inventor Nastran files (.nas/.out/.fno/.log) written next to the active document, newest first."""
    return _call(_inv.result_files)


@mcp.tool()
def read_result_file(path: str, pattern: str = "", tail_lines: int = 0, context: int = 0,
                     max_lines: int = 200) -> str:
    """Read an Inventor Nastran text output (.out/.log/.f06/.nas): grep `pattern` (regex) with context lines,
    or the last tail_lines. For .out files with no pattern/tail, returns the max total displacement node."""
    if pattern:
        return json.dumps(core.grep(path, pattern, max_lines, context), indent=0)
    if tail_lines:
        return core.tail(path, tail_lines)
    return json.dumps(core.parse_out_displacements(path))


@mcp.tool()
def point_results(points_mm: list[list[float]] | None = None, radius_mm: float = 0.0, nas_path: str = "",
                  work_dir: str = "", timeout_s: int = 3600) -> str:
    """Numeric results (mm, MPa): re-solves the .nas that Inventor Nastran wrote (same model/mesh/loads, only the
    output requests switched to PRINT) with Autodesk Nastran.exe and parses the .OUT. Returns max total
    displacement, max corner and centre von Mises, and per point [x,y,z] mm the nearest node's displacement and
    von Mises (max corner and nodal average; with radius_mm also the max nodal average within the radius).
    points_mm None = all nodes (slow/big on large models). nas_path defaults to the newest .nas of the active doc.
    Runs a solve: one at a time."""
    import results

    def job():
        nas = nas_path
        if not nas:
            fs = [f["path"] for f in _inv.result_files()["files"] if f["path"].lower().endswith(".nas")]
            if not fs:
                return {"error": "no .nas found next to the active document - run_analysis first"}
            nas = fs[0]
        wd = work_dir or os.path.join(os.path.dirname(nas), "print_results")
        return results.point_results(nas, wd, points_mm, radius_mm, timeout_s)
    return _call(job)


@mcp.tool()
def set_decimal_symbol(symbol: str = "auto") -> str:
    """Decimal symbol used when helpers write numbers into the Nastran XML: ',' or '.' or 'auto' (Windows)."""
    core.set_decimal(symbol)
    return json.dumps({"decimal_symbol": core.decimal_symbol()})


if __name__ == "__main__":
    mcp.run()
