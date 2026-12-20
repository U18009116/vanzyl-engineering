# Helpers to drive Inventor 2027 through COM (all inputs in mm, Inventor API uses cm)
$script:app = [Runtime.InteropServices.Marshal]::GetActiveObject("Inventor.Application")
$script:tg = $app.TransientGeometry
$JOIN = 20481; $CUT = 20482
$POS = 20993; $NEG = 20994; $SYM = 20995

function Get-Def { $app.ActiveDocument.ComponentDefinition }

# plane: 'XY','YZ','XZ' + offset (mm) along its normal
function New-Sk([string]$plane, [double]$off) {
    $cd = Get-Def
    $idx = @{ 'YZ' = 1; 'XZ' = 2; 'XY' = 3 }[$plane]
    $base = $cd.WorkPlanes.Item($idx)
    if ($off -ne 0) {
        $wp = $cd.WorkPlanes.AddByPlaneAndOffset($base, $off / 10)
        $wp.Visible = $false
        $base = $wp
    }
    $cd.Sketches.Add($base)
}

function Pt($sk, [double]$x, [double]$y, [double]$z) {
    $sk.ModelToSketchSpace($tg.CreatePoint($x / 10, $y / 10, $z / 10))
}

# rounded rectangle on an XY sketch, centre (cx,cy), size w x h, radius r, at height z
function Add-RRect($sk, [double]$cx, [double]$cy, [double]$w, [double]$h, [double]$r, [double]$z) {
    $x1 = $cx - $w / 2; $x2 = $cx + $w / 2; $y1 = $cy - $h / 2; $y2 = $cy + $h / 2
    $L = $sk.SketchLines
    $A = $sk.SketchArcs
    $p = @(
        (Pt $sk ($x1 + $r) $y1 $z), (Pt $sk ($x2 - $r) $y1 $z),
        (Pt $sk $x2 ($y1 + $r) $z), (Pt $sk $x2 ($y2 - $r) $z),
        (Pt $sk ($x2 - $r) $y2 $z), (Pt $sk ($x1 + $r) $y2 $z),
        (Pt $sk $x1 ($y2 - $r) $z), (Pt $sk $x1 ($y1 + $r) $z))
    $l1 = $L.AddByTwoPoints($p[0], $p[1])
    $l2 = $L.AddByTwoPoints($p[2], $p[3])
    $l3 = $L.AddByTwoPoints($p[4], $p[5])
    $l4 = $L.AddByTwoPoints($p[6], $p[7])
    $c = @((Pt $sk ($x2 - $r) ($y1 + $r) $z), (Pt $sk ($x2 - $r) ($y2 - $r) $z), (Pt $sk ($x1 + $r) ($y2 - $r) $z), (Pt $sk ($x1 + $r) ($y1 + $r) $z))
    $null = $A.AddByCenterStartEndPoint($c[0], $l1.EndSketchPoint, $l2.StartSketchPoint, $true)
    $null = $A.AddByCenterStartEndPoint($c[1], $l2.EndSketchPoint, $l3.StartSketchPoint, $true)
    $null = $A.AddByCenterStartEndPoint($c[2], $l3.EndSketchPoint, $l4.StartSketchPoint, $true)
    $null = $A.AddByCenterStartEndPoint($c[3], $l4.EndSketchPoint, $l1.StartSketchPoint, $true)
}

# plain rectangle from model corner points (two opposite corners)
function Add-Rect($sk, $a, $b) { $null = $sk.SketchLines.AddAsTwoPointRectangle((Pt $sk $a[0] $a[1] $a[2]), (Pt $sk $b[0] $b[1] $b[2])) }
function Add-Circle($sk, $c, [double]$r) { $null = $sk.SketchCircles.AddByCenterRadius((Pt $sk $c[0] $c[1] $c[2]), $r / 10) }
function Add-Hex($sk, $c, [double]$af) {
    $rv = $af / [Math]::Sqrt(3)
    $cp = Pt $sk $c[0] $c[1] $c[2]
    $ep = $tg.CreatePoint2d($cp.X + $rv / 10, $cp.Y)
    $null = $sk.SketchLines.AddAsPolygon(6, $cp, $ep, $true)
}

function New-Part([string]$file) {
    $t = $app.FileManager.GetTemplateFile(12290, 8834)
    $d = $app.Documents.Add(12290, $t, $true)
    # if the save fails, close the new part and stop: an unsaved part would later open a Save As window in whatever
    # folder Inventor used last (once that was one of the user's own project folders)
    $app.SilentOperation = $true
    try { $d.SaveAs($file, $false) } catch { $d.Close($true); $app.SilentOperation = $false; throw "New-Part: could not save $file ($($_.Exception.Message))" }
    $app.SilentOperation = $false
    $d
}
# closed polygon on an XY sketch at height z, points as @(x,y)
function Add-PolyXY($sk, [double]$z, $pts) {
    $L = $sk.SketchLines; $n = $pts.Count
    $first = $L.AddByTwoPoints((Pt $sk $pts[0][0] $pts[0][1] $z), (Pt $sk $pts[1][0] $pts[1][1] $z))
    $prev = $first
    for ($i = 2; $i -lt $n; $i++) { $prev = $L.AddByTwoPoints($prev.EndSketchPoint, (Pt $sk $pts[$i][0] $pts[$i][1] $z)) }
    $null = $L.AddByTwoPoints($prev.EndSketchPoint, $first.StartSketchPoint)
}
# closed polygon from model points @(x,y,z) (any sketch plane that contains them)
function Add-Poly3($sk, $pts) {
    $L = $sk.SketchLines; $n = $pts.Count
    $first = $L.AddByTwoPoints((Pt $sk $pts[0][0] $pts[0][1] $pts[0][2]), (Pt $sk $pts[1][0] $pts[1][1] $pts[1][2]))
    $prev = $first
    for ($i = 2; $i -lt $n; $i++) { $prev = $L.AddByTwoPoints($prev.EndSketchPoint, (Pt $sk $pts[$i][0] $pts[$i][1] $pts[$i][2])) }
    $null = $L.AddByTwoPoints($prev.EndSketchPoint, $first.StartSketchPoint)
}
function ExtrudeSym($sk, [int]$op, [double]$dist) { Extrude $sk $op $dist $SYM }
# closed polygon on a YZ sketch at x, points as @(y,z)
function Add-Poly($sk, [double]$x, $pts) {
    $L = $sk.SketchLines; $n = $pts.Count
    $first = $L.AddByTwoPoints((Pt $sk $x $pts[0][0] $pts[0][1]), (Pt $sk $x $pts[1][0] $pts[1][1]))
    $prev = $first
    for ($i = 2; $i -lt $n; $i++) { $prev = $L.AddByTwoPoints($prev.EndSketchPoint, (Pt $sk $x $pts[$i][0] $pts[$i][1])) }
    $null = $L.AddByTwoPoints($prev.EndSketchPoint, $first.StartSketchPoint)
}

function Extrude($sk, [int]$op, [double]$dist, [int]$dir) {
    $cd = Get-Def
    $prof = $sk.Profiles.AddForSolid()
    $def = $cd.Features.ExtrudeFeatures.CreateExtrudeDefinition($prof, $op)
    $def.SetDistanceExtent($dist / 10, $dir)
    $cd.Features.ExtrudeFeatures.Add($def)
}
function ExtrudeThrough($sk, [int]$op, [int]$dir) {
    $cd = Get-Def
    $prof = $sk.Profiles.AddForSolid()
    $def = $cd.Features.ExtrudeFeatures.CreateExtrudeDefinition($prof, $op)
    $def.SetThroughAllExtent($dir)
    $cd.Features.ExtrudeFeatures.Add($def)
}
