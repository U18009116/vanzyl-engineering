# Inventor Nastran MCP server

Lets Claude drive Inventor Nastran (materials, mesh, loads, run, pictures). Windows with Inventor and Inventor Nastran; tested only on 2027.

- Register: `engineering-common/scripts/setup.ps1 -Install` writes the entry in the workspace `.mcp.json`. Restart Claude and approve it.
- The user must untick Inventor > Tools > Options > iLogic Configuration > Security > "Inspect rules for malicious code" while it is used, and tick it again afterwards. Claude must never change it.
- Test: `py examples/cantilever_from_step.py` with a small STEP block, compare with beam theory.
- `FEA_AUTODESK_YEAR` forces a year; otherwise the newest installed one is used.
- How it works and how to rebuild it: `../references/inventor_nastran_api.md`.