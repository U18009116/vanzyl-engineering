# FEA set-up (general: engineering-common/references/setup.md)

1. `engineering-common/scripts/setup.ps1 -For FEA` checks; `py scripts/selftest.py` proves gmsh, CalculiX, springs, yielding and section tables on textbook problems.
2. Inventor Nastran: the MCP server is in `mcp/` and comes with the plugin as `plugin:vanzyl-engineering:inventor-nastran` (see `/mcp`). It needs Python with `mcp` and `pywin32`. Test with `py mcp/examples/cantilever_from_step.py STEP WORK_DIR` (any small STEP file, for example a 200 x 50 x 10 block) against the hand value.

| Missing | Do |
|---|---|
| CalculiX | setup.ps1 after a yes |
| Inventor, Inventor Nastran | licensed: the user installs. Until then hand calculations and CalculiX, and say Nastran was not run |
| MCP server not listed or failed | `/mcp` shows the error; check `py` works and `mcp`, `pywin32` are installed (setup.ps1); `/reload-plugins` or restart |
| MCP server broken or a newer Inventor year | in the maintainer's copy (`.engineering/plugin-source.txt`): fix `mcp/core.py` or rebuild it with `references/inventor_nastran_api.md` (iLogic NINIlogic, 16 functions); env FEA_AUTODESK_YEAR forces a year. Tested only on 2027 |
| A tool the MCP server does not have | in the maintainer's copy: add it to `mcp/server.py`, test on a small part, log it in lessons |
| iLogic "Security Alert" | only the user may change that setting (untick "Inspect rules for malicious code", tick again afterwards). Never work around it |
