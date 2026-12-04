"""End-to-end example, ONLY through the inventor-nastran MCP tools (stdio), from a STEP file:
import -> Nastran env -> material -> solid idealization -> mesh -> pick faces by geometry -> constraint + pressure
-> solve -> von Mises contour -> screenshots -> numeric point results.

  py examples/cantilever_from_step.py STEP WORK_DIR

Test case: plate 200 x 50 x 10 mm (x, y, z), fixed at x = 0, 0.1 MPa on the top face (z = 10).
Hand calc: tip deflection q L^4 / 8EI = 1.143 mm; mid-span top stress 30.0 MPa; root 120 MPa (beam theory).
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


async def call(s, tool, **args):
    name = tool
    res = await s.call_tool(tool, args)
    txt = res.content[0].text if res.content else "{}"
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        data = {"text": txt}
    short = {k: v for k, v in data.items() if k not in ("faces",)} if isinstance(data, dict) else data
    print(f"--- {name}: {json.dumps(short, default=str)[:600]}")
    if isinstance(data, dict) and data.get("error"):
        raise SystemExit(f"{name} failed: {data['error']}")
    return data


async def main(step, work):
    shots = os.path.join(work, "shots")
    params = StdioServerParameters(command=sys.executable, args=[os.path.join(HERE, "server.py")],
                                   env=dict(os.environ))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            await call(s, "start_inventor")
            await call(s, "close_document", path=os.path.join(work, os.path.splitext(os.path.basename(step))[0]
                                                              + ".ipt"), save=False)
            await call(s, "open_document", path=step, work_dir=work)
            await call(s, "enter_nastran")
            await call(s, "add_material", name="S355JR", id=101, E_MPa=210000, nu=0.3, density_kg_m3=7850,
                       yield_MPa=355, tensile_MPa=470)
            await call(s, "add_solid_idealization", name="Solid S355JR", id=101, material_id=101)
            await call(s, "set_mesh", element_size_mm=5, parabolic=True)
            await call(s, "generate_mesh")
            await call(s, "screenshot", path=os.path.join(shots, "01_mesh.png"), view="iso")
            faces = (await call(s, "list_faces"))["faces"]
            fixed = [f["geometry_id"] for f in faces if f["normal"] and f["normal"][0] < -0.99
                     and abs(f["centroid_mm"][0]) < 1e-3]
            top = [f["geometry_id"] for f in faces if f["normal"] and f["normal"][2] > 0.99]
            comp = faces[0]["component"]
            print("fixed faces", fixed, "top faces", top, "component", comp)
            await call(s, "add_constraint", face_ids=fixed, name="Fixed end", id=1, component=comp)
            await call(s, "add_pressure", face_ids=top, pressure_MPa=0.1, name="p 0.1 MPa", id=1, component=comp)
            await call(s, "screenshot", path=os.path.join(shots, "02_setup.png"), view="iso")
            await call(s, "run_analysis", wait=True, timeout_s=1800)
            await call(s, "show_contour", id=1)
            await call(s, "screenshot", path=os.path.join(shots, "03_von_mises_iso.png"), view="iso")
            await call(s, "screenshot", path=os.path.join(shots, "04_von_mises_root_zoom.png"), view="iso",
                       zoom=3, eye_mm=[150, -150, 150], target_mm=[0, 25, 5], up=[0, 0, 1], fit=False)
            res = await call(s, "point_results", points_mm=[[0, 25, 10], [100, 25, 10], [200, 25, 10]],
                             radius_mm=3)
            with open(os.path.join(work, "point_results.json"), "w") as fh:
                json.dump(res, fh, indent=1)
            await call(s, "save_document")


if __name__ == "__main__":
    asyncio.run(main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])))
