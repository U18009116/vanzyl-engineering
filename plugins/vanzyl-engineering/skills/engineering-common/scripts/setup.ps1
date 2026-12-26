# Checks (default) or installs what the skills need. Windows PowerShell 5.1.
# Run from the work folder (FEA/CFD workspace). The plugin's own folder is read-only; downloads go to the work folder.
#   powershell -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}\skills\engineering-common\scripts\setup.ps1"   -> check only, changes nothing
#   ... setup.ps1 -Install   -> asks Y/N before every download or install (a person must answer)
#   Claude cannot answer the Y/N questions: use -Install -Yes, only when the user has already agreed to the listed downloads
#   -For FEA or -For CFD checks one discipline only
param([switch]$Install, [switch]$Yes, [string]$For = 'Both', [string]$Workspace = (Get-Location).Path)
$skills = Split-Path (Split-Path $PSScriptRoot)
$root = (Resolve-Path $Workspace).Path
$script:miss = 0
function Say($ok, $what, $hint) { if ($ok) { "OK       $what" } else { $script:miss++; "MISSING  $what   -> $hint" } }
function Ask($q) { if (-not $Install) { return $false }; if ($Yes) { return $true }; return ((Read-Host "$q [Y/N]") -match '^[Yy]') }
function Need-Py($title, $need) {
    $todo = @()
    foreach ($k in $need.Keys) { py -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$(($need[$k] -split '\.')[0])') and importlib.util.find_spec('$($need[$k])') else 1)" 2>$null; if ($LASTEXITCODE) { $todo += $k } }
    Say ($todo.Count -eq 0) $title ("pip install " + ($todo -join ' '))
    if ($todo.Count -and (Ask "Install from pypi.org: $($todo -join ', ')?")) { py -m pip install --user @todo; if ($LASTEXITCODE -eq 0) { $script:miss-- } }
}
"Workspace: $root"
# 0 CAD, FEA and office programs found (read only; installed does not mean licensed: ask the user)
$pat = '^(Autodesk )?(Inventor Professional 20\d\d( - English)?|Autodesk Inventor (Professional|Nastran) 20\d\d( - English)?|Fusion.*|AutoCAD 20\d\d.*)$|ANSYS|Abaqus|SIMULIA|SOLIDWORKS 20|Solid Edge|FreeCAD|Salome|PrePoMax|Mecway|Mathcad|Robot Structural|STAAD|Prokon|Strand7|^Pipe20\d\d|KYPipe|EPANET|Femap|HyperWorks|COMSOL|Microsoft 365 Apps.*en-us|Microsoft Office.*20'
$all = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue
$prog = @($all | Where-Object { $_.DisplayName -match $pat -and $_.DisplayName -notmatch 'Update|Language Pack|Content|Catalog|Tutorial|Interoperability|Plug-in' } | ForEach-Object { $_.DisplayName } | Sort-Object -Unique)
# Ansys has no entry in the uninstall list: look at its variables (AWP_ROOT182 = release 18.2)
$prog += @(Get-ChildItem env: | Where-Object { $_.Name -match '^AWP_ROOT(\d\d)(\d)$' -and (Test-Path $_.Value) } | ForEach-Object { $r = $_.Name.Substring(8); "Ansys $($r.Substring(0, 2)).$($r.Substring(2)) ($((@('fluent', 'CFX', 'ansys') | Where-Object { Test-Path (Join-Path ([Environment]::GetEnvironmentVariable('AWP_ROOT' + $r)) $_) }) -join ', '))" })
'Programs found:'
if ($prog.Count) { $prog | ForEach-Object { "         $_" } } else { '         none recognised' }
'Ask the user which of these are licensed, what else they have, and what they want to use.'

# 1 Python
$py = Get-Command py -ErrorAction SilentlyContinue
Say ($null -ne $py) 'Python (py launcher)' 'install Python 3.12 or newer from python.org or the Microsoft Store, then run this again'
if ($null -eq $py) { return }

# 2 Common Python packages (from pypi.org) and Word
Need-Py 'common Python packages' ([ordered]@{ 'numpy' = 'numpy'; 'matplotlib' = 'matplotlib'; 'python-docx' = 'docx'; 'Pillow' = 'PIL'; 'pypdfium2' = 'pypdfium2'; 'mcp>=2' = 'mcp.server.mcpserver' })
Say ([bool](Get-Item 'HKLM:\SOFTWARE\Classes\Word.Application' -ErrorAction SilentlyContinue)) 'Microsoft Word' 'reports can still be built, but contents and references must be updated by hand'

# OrcaSlicer: only for 3D printing (the slicer link of the plugin)
$orca = @($env:ORCA_EXE, "$env:ProgramFiles\OrcaSlicer\orca-slicer.exe", "$env:LOCALAPPDATA\Programs\OrcaSlicer\orca-slicer.exe", 'C:\Tools\OrcaSlicer\orca-slicer.exe') | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $orca) { $orca = Get-ChildItem 'C:\Tools' -Recurse -Depth 3 -Filter orca-slicer.exe -ErrorAction SilentlyContinue | Select-Object -First 1 }
if ($orca) { 'OK       OrcaSlicer (3D printing)' } else { 'INFO     OrcaSlicer not found: only needed for 3D-printed parts (free, github.com/SoftFever/OrcaSlicer)' }

# 3 Disciplines
foreach ($d in 'fea', 'cfd') {
    $f = Join-Path $skills "$d-workflow\scripts\setup_$d.ps1"
    if ((Test-Path $f) -and ($For -in 'Both', $d)) { ''; "--- $($d.ToUpper())"; . $f }
}
''
if ($script:miss -le 0) { 'Everything found. Now run the self-tests.' } else { "$($script:miss) item(s) missing. Run again with -Install, or ask Claude." }
