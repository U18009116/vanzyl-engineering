# READ ONLY. Lists what FEA and CFD work left on the disk. Deletes nothing.
# Run from the work folder:
#   powershell -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}\skills\engineering-common\scripts\temp_check.ps1"
# Solver files in Claude's temporary folders (of this folder's chats; folders of other chats are listed apart), test scripts in the project root, saved models, free space.
param([string]$Workspace = (Get-Location).Path)
$root = (Resolve-Path $Workspace).Path
$types = '(?i)^$|^\.(out|fno|frd|nas|inp|ipt|dat|cvg|sta|12d|rsf|log|ain|cas|msh|res|def|foam|vtu|vtk|su2|h5|cgns)$'
$temp = Join-Path $env:LOCALAPPDATA 'Temp\claude'
$chats = @(Get-ChildItem (Join-Path $env:USERPROFILE ('.claude\projects\' + ($root -replace '[^A-Za-z0-9]', '-'))) -Filter *.jsonl -ErrorAction SilentlyContinue)
$ids = @($chats | ForEach-Object BaseName)
function Gb($f) { [math]::Round((($f | Measure-Object Length -Sum).Sum) / 1e9, 2) }
"Free on C: $([math]::Round((Get-PSDrive C).Free / 1e9, 1)) GB"
"--- temporary solver files (safe to delete only after the keep-list is saved and the user says yes)"
$tot = 0
$other = @()
# Two layouts: claude\<project>\<chat id>\scratchpad (older) and claude\s\<number>\scratchpad (since December 2026).
foreach ($p in @(Get-ChildItem $temp -Directory -ErrorAction SilentlyContinue)) {
    foreach ($s in @(Get-ChildItem $p.FullName -Directory -ErrorAction SilentlyContinue)) {
        $sp = Join-Path $s.FullName 'scratchpad'
        if (-not (Test-Path $sp)) { continue }
        $rows = @(); $sum = 0; $top = Get-Item $sp -Force
        foreach ($d in @(Get-ChildItem $sp -Directory -Force) + @($top)) {
            # the scratchpad itself: only the files that lie loose in it
            $f = @(Get-ChildItem $d.FullName -Recurse:($d.FullName -ne $top.FullName) -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.Extension -match $types })
            $g = Gb $f
            if ($g -ge 0.05) { $sum += $g; $rows += "{0,7} GB  {1,4} files  {2}  (last {3:yyyy-MM-dd})" -f $g, $f.Count, $d.FullName.Substring($temp.Length + 1), ($f | Measure-Object LastWriteTime -Maximum).Maximum }
        }
        if (-not $rows.Count) { continue }
        # A number says nothing about the folder it belongs to: look which chat of this folder was given it (a chat can also just mention it).
        $mine = if ($p.Name -eq 's') { [bool]($chats | Where-Object { Select-String -LiteralPath $_.FullName -Pattern ('"scratchpadDirectory":"[^"]*[\\/]' + $s.Name + '[\\/]') -Quiet } | Select-Object -First 1) } else { $ids -contains $s.Name }
        if ($mine) { $tot += $sum; $rows } else { $other += $rows }
    }
}
"total temporary solver files of this folder's chats: $([math]::Round($tot, 2)) GB"
if ($other.Count) { '--- of chats of OTHER folders (leave them; ask in that chat)'; $other }
"--- saved models (KEEP unless the user names one)"
foreach ($d in @('C:\FEA_models') + @(Get-ChildItem $root -Directory -Filter 'results*' | ForEach-Object FullName) + @('FEA', 'CFD' | ForEach-Object { Get-ChildItem (Join-Path $root $_) -Directory -ErrorAction SilentlyContinue } | ForEach-Object FullName)) {
    if (Test-Path $d) { "{0,7} GB  {1}" -f (Gb @(Get-ChildItem $d -Recurse -File -Force -ErrorAction SilentlyContinue)), $d }
}
"--- Inventor / solver processes still running"
Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^(Inventor|Nastran|ccx_static|FEAComputeServer|fl\d+.*|fluent|cfx5solve|solver-.*|simpleFoam|foamRun|SU2_CFD|paraview)$' } | ForEach-Object { "$($_.Name) $($_.Id) window: '$($_.MainWindowTitle)'" }
"--- NEVER delete: any installed Inventor or its installers (C:\Autodesk, C:\Inventor), the user's own parts and reports"
