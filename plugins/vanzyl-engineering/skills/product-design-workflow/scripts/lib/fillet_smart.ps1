# Round every sharp edge of the active part: try 3 mm, then 1.5, then 0.8 (PETG print needs no less).
# Edges in $Skip regions (fits, holes, logo) are left alone. Uses bisection: a group that fails is split until it works.
param([string]$Part, [string]$SkipName = 'none', [double]$TiltX = 0)   # TiltX: half length (mm) of a part printed tilted about Y, 0 = not tilted
. "$PSScriptRoot\lib.ps1"
$doc = $app.Documents.Open($Part, $true)
$cd = $doc.ComponentDefinition
# Make one entry per part (mm): return $true where edges must stay sharp (fits, holes, logo, moving faces).
$Skip = @{
    none    = { param($x, $y, $z) $false }
    example = { param($x, $y, $z) ([Math]::Abs($x) -lt 20.4 -and $z -gt 10.6) }
}[$SkipName]

$OK = 11778
$failed = @{}
function Key($p, $r) { "{0:F1}|{1:F1}|{2:F1}|{3}" -f $p[0], $p[1], $p[2], $r }
function Mid($e) {
    $ev = $e.Evaluator; [double]$mn = 0; [double]$mx = 0; $ev.GetParamExtents([ref]$mn, [ref]$mx)
    [double[]]$p = @((($mn + $mx) / 2)); [double[]]$pt = @(0, 0, 0); $ev.GetPointAtParam([ref]$p, [ref]$pt); , $pt
}
function Sharp($e, [double[]]$pt) {
    if ($e.Faces.Count -ne 2) { return $false }
    [double[]]$n1 = @(0, 0, 0); [double[]]$n2 = @(0, 0, 0); [double[]]$q = $pt
    try { $e.Faces.Item(1).Evaluator.GetNormalAtPoint([ref]$q, [ref]$n1); $q = $pt; $e.Faces.Item(2).Evaluator.GetNormalAtPoint([ref]$q, [ref]$n2) } catch { return $false }
    ($n1[0] * $n2[0] + $n1[1] * $n2[1] + $n1[2] * $n2[2]) -lt 0.966
}
function Candidates($r) {
    $list = New-Object System.Collections.ArrayList
    foreach ($e in $cd.SurfaceBodies.Item(1).Edges) {
        if ($null -eq $e.StartVertex -or $e.StartVertex -eq $e.StopVertex) { continue }   # closed loops (holes)
        $pt = Mid $e; $mm = @(($pt[0] * 10), ($pt[1] * 10), ($pt[2] * 10))
        if (& $Skip $mm[0] $mm[1] $mm[2]) { continue }
        # tilt-print rule (v6): edges running along Y on the short sides stay sharp - rounding them makes a face that
        # points straight down when the part prints tilted 45 deg about Y
        if ($TiltX -gt 0 -and [Math]::Abs($mm[0]) -gt $TiltX -and $null -ne $e.StopVertex) {
            $a = $e.StartVertex.Point; $b = $e.StopVertex.Point
            $dx = [Math]::Abs($b.X - $a.X); $dy = [Math]::Abs($b.Y - $a.Y); $dz = [Math]::Abs($b.Z - $a.Z)
            if ($dy -gt 2 * [Math]::Max($dx, $dz)) { continue }
        }
        if ($failed.ContainsKey((Key $mm $r))) { continue }
        if (-not (Sharp $e $pt)) { continue }
        [void]$list.Add(@($e, $mm))
    }
    , $list
}
function TryF($items, $r) {
    $col = $app.TransientObjects.CreateEdgeCollection(); foreach ($i in $items) { [void]$col.Add($i[0]) }
    try { $f = $cd.Features.FilletFeatures.AddSimple($col, $r / 10) } catch { return $false }
    if ($f.HealthStatus -ne $OK) { $f.Delete(); return $false }
    $true
}
function FindOne($items, $r) {
    if (TryF $items $r) { return $true }
    if ($items.Count -eq 1) { $failed[(Key $items[0][1] $r)] = 1; return $false }
    $h = [int][Math]::Floor($items.Count / 2)
    if (FindOne $items[0..($h - 1)] $r) { return $true }
    FindOne $items[$h..($items.Count - 1)] $r
}
$done = @{3 = 0; 1.5 = 0; 0.8 = 0 }
foreach ($r in @(3, 1.5, 0.8)) {
    for ($guard = 0; $guard -lt 400; $guard++) {
        $c = Candidates $r
        if ($c.Count -eq 0) { break }
        $before = $c.Count
        if (FindOne $c $r) { $done[$r]++ } elseif ((Candidates $r).Count -eq 0) { break }
    }
}
$left = (Candidates 0.1).Count
$doc.Save()
"{0}: fillet features R3={1} R1.5={2} R0.8={3}; sharp edges left (excl. skipped zones) = {4}" -f (Split-Path $Part -Leaf), $done[3], $done[1.5], $done[0.8], $left

