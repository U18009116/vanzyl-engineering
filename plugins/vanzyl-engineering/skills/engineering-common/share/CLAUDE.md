# Engineering workspace (FEA and CFD)

Always open this top folder in Claude. FEA jobs are in `FEA/`, CFD jobs in `CFD/`.

At the start of every chat here:
1. Load the skill `engineering-common` for any engineering, FEA, CFD, calculation, research or report request, however small, and follow it.
2. Then load `fea-workflow` (strength), `cfd-workflow` (flow, pipes), `product-design-workflow` (3D prints, mechanisms, cases) or several (plugin vanzyl-engineering).
3. Read `.engineering/user-preferences.md`. Missing = first use: create it from the template, ask its questions, run `setup.ps1` (check only), show what is missing, run the self-tests.
4. Read the top of `HANDOVER.md` here and in `FEA/` or `CFD/`.
5. Before any work: ask which programs the user has and wants to use, then the other questions. Do not assume values: research, and say so when nothing is found.

The plugin's files are read-only. Personal wishes go in `.engineering/user-preferences.md`; changes to the way of working follow `engineering-common` ("The user says a thing once").

At the end of every job or pause:
6. Add new lessons as `engineering-common` says (maintainer's copy, else `.engineering/lessons.md`). Correct entries that turned out wrong.
7. Update the top of the handover.
8. Run the plugin's `engineering-common/scripts/temp_check.ps1` from this folder (read only) and remind the user of temporary files. Delete nothing without a clear yes.

Work only in this folder. Never change the user's own parts, delete any installed program, or change security settings.
