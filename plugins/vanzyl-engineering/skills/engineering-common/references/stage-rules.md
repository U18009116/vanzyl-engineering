# The rules that matter most, per stage
`progress.py JOB stage N busy` prints the rules of that stage, and the plugin repeats them with each message while the stage is busy. At most five per stage, so they can all be held at once. They are reminders of SKILL.md, which wins; change both together. The script adds one fixed line to every stage: reviewer check and popups.

## 0 Programs
- Start the standing reviewer now and let it check the question list before the first popup.
- Copy the checklist (`intake-questions.md` D) to `intake.md` in the job folder.
- Popup: which programs the user has and wants. What the preferences already answer is only confirmed.
- Name the textbooks that would help, and look in `textbooks/` first.
- Write every wish of the user down at once, in their own words.

## 1 Intake
- Ask by popup, one topic at a time, the most deciding first. Never a question in plain text.
- No empty line in `intake.md`: an answer, a source, or "asked, not answered".
- Read dimensions from the model or drawing and report every difference.
- Values of an old job are never an input.
- End with one short table of the answers and have the reviewer audit the intake before any calculation.

## 2 Research
- Every load, support and limit gets a source someone else can check: page or URL, and date.
- Tell the user which books and standards are needed; they confirm and upload.
- Split the reading over several agents; open the source of every deciding number yourself.
- Not found: say what was searched and ask. Never a default or typical value without the user's yes.
- Say what is real, what is assumed, and give a low and a high value for what is unknown.

## 3 Hand calculation
- Formula, numbers and result, simple enough for the user to follow with a calculator.
- Include the moment something starts to move or open, not only the final position.
- Write the expected stress and deflection down before any simulation.
- STOP: show assumptions, loads, limits and results, and get the go-ahead by popup. Ask then too if a report is wanted.

## 4 Simple FEA or CFD
- Only the case the hand calculation can check: same loads, simple supports.
- Reactions or flows must balance; within about 5 % of the hand calculation, or explained.
- One solver at a time; time one small run first.

## 5 Realistic FEA or CFD
- Real supports, contacts, bolts and gaps, as researched. Low and high value for every unknown.
- Balance: forces within 0.5 % (FEA), flow in equals flow out (CFD); a mesh study where results are read.
- For every peak: is it real, what kind is it, how far away is the stress judged?
- FEA: look at the thin plate between a stiffener end and its support.

## 6 Independent check
- A model of its own in another program or method, not the same mesh solved again.
- Write down which program solved which case. "Confirmed" only for what it really solved.
- Explain every difference above 5 %.

## 7 Options
- Something that will be made: several different concepts first, before detail.
- Compare all options on the same loads and assumptions: as it is, the client's idea, simpler, cheaper.
- Sizes that can be bought in South Africa; few parts, little welding, can be assembled.
- An option that depends on something not yet measured is "preferred, once proven".
- Recommendation, second choice and why not the others; the user chooses by popup.

## 8 Self-check
- Recalculate the printed results from the printed numbers.
- Tick the result against every wish of the user, next to their photos.
- Look at every page and picture yourself.
- Search for own overclaims: passes, confirmed, all, every, conservative.
- List what was not done.

## 9 Report
- Only if the user wants one. The first two pages carry the whole answer; details in appendices.
- Sketches of loads and supports, result pictures and a comparison table.
- Every value has its source. Names, signatures and numbers stay blank unless given.
- A fresh reviewer checks the final version before the user sees it.

## 10 Close out
- Update the top of the handover and add new lessons.
- Run `temp_check.ps1`, tell the user what is left. Delete nothing without a clear yes.
- Say what the user still has to verify, and list the information still missing.
- Take the job off the panel with `hide`.
