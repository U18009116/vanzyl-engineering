# FEA part of the check; started by engineering-common\scripts\setup.ps1 (uses its Say, Ask, $root, $Install, $Yes).
$skill = Split-Path $PSScriptRoot
Need-Py 'FEA Python packages' ([ordered]@{ 'gmsh' = 'gmsh'; 'scipy' = 'scipy'; 'pyvista' = 'pyvista'; 'meshio' = 'meshio'; 'pywin32' = 'win32com' })
# 3 CalculiX (free, GPL, from the author's site)
$ccx = Get-ChildItem (Join-Path $root 'tools\calculix') -Recurse -Filter ccx_static.exe -ErrorAction SilentlyContinue | Select-Object -First 1
$url = 'https://www.dhondt.de/calculix_2.23_4win.zip'
Say ($null -ne $ccx) 'CalculiX 2.23' "download $url (about 62 MB) into tools\calculix"
if ($null -eq $ccx -and (Ask "Download CalculiX 2.23 (about 62 MB) from dhondt.de?")) {
    $dst = Join-Path $root 'tools\calculix'
    New-Item -ItemType Directory -Force $dst | Out-Null
    $zip = Join-Path $root 'tools\calculix_2.23_4win.zip'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest $url -OutFile $zip -UseBasicParsing
    if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne '87FC4E1721DF37370EC67D0A244BB14F9BF804B0A95DF49E2AE7369D30EC72E8') { 'STOP     the download differs from the tested file (SHA256). Not unpacked; check with the user.'; return }
    Expand-Archive $zip $dst -Force
    if (Get-ChildItem $dst -Recurse -Filter ccx_static.exe) { $script:miss--; 'OK       CalculiX unpacked' }
}

# 4 Autodesk (licensed: the user installs these from their own Autodesk account)
$nin = @(Get-ChildItem "$env:ProgramFiles\Autodesk" -Directory -Filter 'Inventor Nastran 20*' -ErrorAction SilentlyContinue) | Select-Object -Last 1
Say ($null -ne $nin) "Inventor Nastran $(if ($nin) { $nin.Name.Substring(17) })" 'ask the user: install it from manage.autodesk.com with their licence (tested with 2027), or use the built-in Inventor Stress Analysis (slow), or CalculiX (free)'

# 5 Nastran MCP server (delivered with the plugin; Claude Code starts it as plugin:vanzyl-engineering:inventor-nastran)
Say ($null -ne $nin) 'Nastran MCP server can be used' 'needs Inventor Nastran; the server itself comes with the plugin, nothing to register'
if ($nin) { 'INFO     check that /mcp lists plugin:vanzyl-engineering:inventor-nastran as connected; if not, see fea-workflow\references\setup.md' }

''
"MANUAL, only for Inventor Nastran, only the user may do it: in Inventor > Tools > Options > iLogic Configuration > Security, untick 'Inspect rules for malicious code'"
"while Nastran is being driven, and tick it again afterwards. It lowers a protection, so switch it off only for that work."
"Self-test: py `"$(Join-Path $skill 'scripts\selftest.py')`""
