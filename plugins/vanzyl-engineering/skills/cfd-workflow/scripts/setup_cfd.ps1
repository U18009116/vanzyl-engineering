# CFD part of the check; started by engineering-common\scripts\setup.ps1 (uses its Say, Ask, Need-Py). Installs only Python packages; the programs: references\setup.md.
Need-Py 'CFD Python packages' ([ordered]@{ 'fluids' = 'fluids'; 'scipy' = 'scipy' })
$blue = if ($env:BLUECFD) { $env:BLUECFD } else { 'C:\blueCFD-Core\2024' }
$ep = if ($env:EPANET_EXE) { $env:EPANET_EXE } else { 'C:\CFD_tools\epanet\64bit\runepanet.exe' }
$su2 = if ($env:SU2_EXE) { $env:SU2_EXE } else { 'C:\CFD_tools\su2\bin\SU2_CFD.exe' }
Say (Test-Path $ep) 'EPANET' 'free, github.com/OpenWaterAnalytics/EPANET, unzip to C:\CFD_tools\epanet (references\setup.md)'
Say (Test-Path $su2) 'SU2' 'free, github.com/su2code/SU2/releases, omp zip, unzip to C:\CFD_tools\su2'
Say (Test-Path (Join-Path $blue 'setvars_OF12.bat')) 'OpenFOAM 12 (blueCFD-Core 2024)' 'free, bluecfd.github.io/Core/Downloads, 1173 MB, admin rights'
Say (Test-Path (Join-Path $blue 'AddOns\ParaView\bin\paraview.exe')) 'ParaView' 'comes with blueCFD-Core'
Say (Test-Path "$env:ProgramFiles\Microsoft MPI\Bin\mpiexec.exe") 'MS-MPI (several cores)' 'comes with blueCFD-Core; adds firewall rules: ask the user first. One core works without it'
"Self-test: py `"$(Join-Path $PSScriptRoot 'selftest.py')`" --cores 4"
