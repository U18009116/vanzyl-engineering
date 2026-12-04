# Setup for flow work

1. `engineering-common/scripts/setup.ps1 -For CFD` checks; `py scripts/selftest.py` proves the tools on textbook problems.
2. Give the user name, source, size and licence of each item and get a yes per item. Compare the file's fingerprint with the maker's.

| Item | Source | Notes |
|---|---|---|
| fluids (Python, MIT) | pypi.org | friction and loss formulas |
| EPANET 2.3.5 (MIT) | github.com/OpenWaterAnalytics/EPANET | unzip to `C:\CFD_tools\epanet`; no window |
| SU2 8.6.0 omp (LGPL) | github.com/su2code/SU2/releases | unzip to `C:\CFD_tools\su2` |
| blueCFD-Core 2024-1 (OpenFOAM 12, ParaView 5.11.2) | bluecfd.github.io/Core/Downloads | 1173 MB, asks for admin rights, path without spaces; installer not signed by its maker |
| MS-MPI 10.1.2 (several cores) | inside blueCFD, Microsoft licence | its setup adds firewall rules and can hang: run it alone, ask the user first. Only the inbound LaunchSvc rule is for several PCs |

Other places than these: set EPANET_EXE, SU2_EXE, BLUECFD.

Never change firewall or antivirus settings; show the user the command and let them run it.
