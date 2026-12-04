# Setting up on a PC, and what to do when something is missing

1. `scripts/setup.ps1` without options only checks (`-For FEA` or `CFD` for one). Show the user what is missing with name, source and size, and get a yes. Then run it with `-Install -Yes` after they agreed to the whole list (or the user runs `-Install` and answers per item).
2. Self-tests: `py scripts/selftest.py` here (Word report) and in each discipline. Do not start a job on a PC where they fail.
3. Discipline details: `references/setup.md` there.

| Missing | Do |
|---|---|
| Python | user installs it (python.org or Microsoft Store) |
| Python packages | setup.ps1 after a yes |
| Word | build the report, tell the user to press Ctrl+A, F9 |
| Licensed software | the user installs it from their account; until then say it was not run. A licence server can be unreachable: never make a job depend on it |
| Other software | find the official source, ask with name, source, size, licence for work use; never install silently |

Company PCs can forbid installs: if a step is blocked, stop and tell the user to ask IT.
