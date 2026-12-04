"""ParaView pictures of an OpenFOAM result, no mesh lines. Works without a window and inside one.
    pvbatch.exe pv_view.py                  pictures only
    paraview.exe --script=pv_view.py        opens the ParaView window with the result loaded
For a flat (2D) flow in the x-y plane; a 3D job needs a Slice first.
Settings come from environment variables: PV_CASE (folder), PV_OUT (picture folder), PV_WINDOW=1 for the window."""
import os
from paraview.simple import *  # noqa: F403

case, out = os.environ["PV_CASE"], os.environ["PV_OUT"]
window = os.environ.get("PV_WINDOW") == "1"
foam = os.path.join(case, "case.foam")
open(foam, "a").close()
os.makedirs(out, exist_ok=True)

r = OpenFOAMReader(FileName=foam)
r.MeshRegions = ["internalMesh"]
r.CellArrays = ["U", "p"]
r.UpdatePipeline()
t = r.TimestepValues[-1] if hasattr(r.TimestepValues, "__len__") else r.TimestepValues
v = GetActiveViewOrCreate("RenderView")
v.ViewTime = t
if not window:
    v.ViewSize = [2400, 900]
v.OrientationAxesVisibility = 0
v.UseColorPaletteForBackground = 0
v.Background = [1, 1, 1]
d = Show(r, v)
d.Representation = "Surface"
b = r.GetDataInformation().GetBounds()

def camera():   # set again before every picture: Show() and Render() reset it
    v.InteractionMode = "2D"
    v.CameraPosition = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, b[5] + (b[1] - b[0])]
    v.CameraFocalPoint = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, b[4]]
    v.CameraViewUp = [0, 1, 0]
    v.CameraParallelProjection = 1
    v.CameraParallelScale = (b[1] - b[0]) * (0.21 if not window else 0.32)
    Render()
def colour(name, title):
    for bar_lut in ("U", "p"):
        GetScalarBar(GetColorTransferFunction(bar_lut), v).Visibility = 0
    ColorBy(d, ("POINTS", name, "Magnitude") if name == "U" else ("POINTS", name))
    d.RescaleTransferFunctionToDataRange(False, True)
    bar = GetScalarBar(GetColorTransferFunction(name), v)
    bar.Title, bar.ComponentTitle = title, ""
    bar.TitleColor = bar.LabelColor = [0, 0, 0]
    bar.Orientation, bar.WindowLocation = "Horizontal", "Lower Center"
    bar.ScalarBarLength = 0.5
    bar.Visibility = 1

Render()
colour("p", "pressure / density (m2/s2)")
camera()
if not window:
    SaveScreenshot(os.path.join(out, "pressure.png"), v)
colour("U", "speed (m/s)")
s = StreamTracer(Input=r, SeedType="Line")
s.Vectors = ["POINTS", "U"]
s.MaximumStreamlineLength = 3 * (b[1] - b[0])
zm = (b[4] + b[5]) / 2
xs = b[0] + 0.163 * (b[1] - b[0])   # streamlines start on an upright line here: change per job
s.SeedType.Point1, s.SeedType.Point2 = [xs, b[2] + 0.002 * (b[3] - b[2]), zm], [xs, b[3] - 0.002 * (b[3] - b[2]), zm]
s.SeedType.Resolution = 40
ds = Show(s, v)
ColorBy(ds, None)
ds.AmbientColor = ds.DiffuseColor = [1, 1, 1]
ds.LineWidth = 2
ds.Position = [0, 0, (b[5] - b[4]) * 2]   # in front of the surface
camera()
if not window:
    SaveScreenshot(os.path.join(out, "speed_streamlines.png"), v)
print("time", t, "cells", r.GetDataInformation().GetNumberOfCells(), "bounds", b)
