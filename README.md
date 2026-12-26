# vanzyl-engineering

A Claude Code plugin that makes Claude do engineering jobs (FEA, CFD and pipe flow) in fixed steps:

**questions → research → hand calculation → STOP for your OK → simple simulation → realistic simulation → independent check → options → report**

It does not replace an engineer. Check the results yourself before anyone relies on them.

## What is in it
| Part | What it does |
|---|---|
| Skill `engineering-common` | The shared way of working: questions first, research before any default value, hand calculations, stop points, honest checking, Word report, temporary files, lessons |
| Skill `fea-workflow` | Strength work: supports and loads, real steel sections, CalculiX (free), Inventor Nastran, Inventor Stress Analysis |
| Skill `product-design-workflow` | Things that get made: 3D-printed cases, latches, mechanisms. Animated concepts first, parts from local shops, assembly proof, test print, print files, assembly video |
| Skill `cfd-workflow` | Flow work: pressure loss, pipe networks, pumps, water hammer, EPANET, OpenFOAM (blueCFD-Core), SU2, ParaView |
| Agent `engineering-reviewer` | Independent checker: at the end of each stage it goes back to the sources, recalculates and reports mistakes; it changes nothing |
| MCP server `inventor-nastran` | Drives Autodesk Inventor Nastran (needs your own licence; tested with 2027) |
| Job progress panel | Live panel beside the chat: steps of the current request, agents and calculations at work, reviewer findings, job stages and a history of earlier work. Opens by itself in an engineering folder and in chats that use this plugin, or with `/progress` (needs Python). It reads the chats of that folder saved on your own PC (in any other folder only the open chat, once, to see if it uses this plugin) and keeps a small cache with your requests in `.claude/vanzyl-progress`; nothing is sent anywhere |
| Reviewer check | In those chats the plugin repeats the main rules with every message and holds bigger work (three steps, or 15 actions) once if no reviewer was used or a serious finding is still open. Off: `reviewer hold: off` in `.engineering/user-preferences.md` |
| Simulation gate | In an engineering folder the plugin refuses to start a solver before the questions, research and hand calculation of that job are recorded as done; Claude then does those first. You can always say "simulate anyway". It is a safety net and can miss a start. Off: `simulation gate: off` in `.engineering/user-preferences.md` |
| MCP server `slicer` | Slices STL files for any 3D printer through OrcaSlicer's command line, without opening a window |

## What you need
1. Windows and Claude Code (the Claude desktop app's Code tab, or the terminal).
2. Python with the `py` launcher (free, python.org).
3. Git (free, git-scm.com). Claude Code uses it to download the plugin.
4. For FEA: CalculiX (free; Claude offers to download it), and optionally Inventor Nastran with your own licence.
5. For CFD: free programs (EPANET, blueCFD-Core for OpenFOAM, SU2, ParaView). Claude lists what is missing.
6. Microsoft Word, for reports.

Claude checks the rest and asks you before it downloads or installs anything.

## Install
In a Claude Code session, type:

```
/plugin marketplace add U18009116/vanzyl-engineering
/plugin install vanzyl-engineering@vanzyl-engineering
```

Then turn on updates: type `/plugin`, open **Marketplaces**, choose `vanzyl-engineering`, and turn on **auto-update**. You then get every improvement when Claude Code starts.

If the add command fails because you have no GitHub SSH key, set the Windows user environment variable `CLAUDE_CODE_PLUGIN_PREFER_HTTPS` to `1`, restart Claude Code and try again. You do not need a GitHub account.

## Start a work folder
1. Make a folder for your engineering work, for example `Documents\Engineering`.
2. Open it in Claude Code and type: **Set up this folder for the engineering skills.**
3. Claude copies a starter `CLAUDE.md` into the folder, asks a few questions once (your programs, where to stop, standards), and saves your answers in `.engineering\user-preferences.md`.
4. Then describe your job in your own words.

Your own files stay in your work folder:

| File | What |
|---|---|
| `.engineering\user-preferences.md` | your answers and wishes |
| `.engineering\lessons.md` | lessons Claude learns in your jobs; send good ones to the maintainer |
| `.engineering\report_template.docx` | optional: your organisation's own Word template (it needs the same `@@` markers as the plain one in the plugin) |

## Good to know
- The plugin's files are read-only on your PC and are replaced by updates. Do not edit them there; changes go through the maintainer.
- Values in the example scripts belong to old jobs. They show a method only.
- Solver files get large. Claude reminds you and deletes nothing without your yes.
- Inventor Nastran only: while Claude drives it, Inventor > Tools > Options > iLogic Configuration > Security, untick "Inspect rules for malicious code". Tick it again afterwards. Only you may change this.
- If your company blocks an install, ask IT. Do not work around it.
- Colleagues without Inventor Nastran or OrcaSlicer: those two servers show as failed in `/mcp`. That is harmless; the skills work without them.

## For the maintainer
Edit the plugin in a clone of this repository, not in the installed copy:

1. Clone it once per PC: `git clone https://github.com/U18009116/vanzyl-engineering.git` into a folder of your choice.
2. In each of your work folders, create `.engineering\plugin-source.txt` holding the full path of that clone's `plugins\vanzyl-engineering` folder. Claude then writes skill changes and lessons into the clone instead of your work folder.
3. Routine: `git pull` when you sit down, let Claude edit, test, then commit and push. Every PC and colleague with auto-update gets it at their next start.
4. To test a change before pushing: `claude --plugin-dir "<clone>\plugins\vanzyl-engineering"`.
5. Check the repository is public-safe before every push: no names, client or project details, email addresses, logos or passwords.
