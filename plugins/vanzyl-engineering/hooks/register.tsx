import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Finding, Job, Live, Request, Stage, Step, Tab, View, Worker } from '../types'

const PANE = 'job-progress'
const EVERY = 5000
const none: View = { job: null, small: null, request: null, history: [], agents: [], now: 0, error: '' }
const view = atom({ plugin: 'vanzyl-engineering', key: 'view' } as const, none, { shape: 'view-3' })

const tab = atom({ plugin: 'vanzyl-engineering', key: 'tab' } as const, 'now' as Tab, { shape: 'tab-2' })
const more = atom({ plugin: 'vanzyl-engineering', key: 'more' } as const, false, { shape: 'more-1' })
// The start time of the earlier request that is unfolded in History, 0 for none.
const picked = atom({ plugin: 'vanzyl-engineering', key: 'picked' } as const, 0, { shape: 'picked-1' })

const SEVERITY: Record<string, string> = { CRITICAL: 'Critical', MAJOR: 'Serious', MINOR: 'Minor' }

const time = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h} h ${m} min` : m > 0 ? `${m} min` : `${s} s`
}
const count = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

const DAY = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const MONTH = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const day = (seconds: number) => {
  const d = new Date(seconds * 1000)
  return `${DAY[d.getDay()]} ${d.getDate()} ${MONTH[d.getMonth()]}`
}
const clock = (seconds: number) => {
  const d = new Date(seconds * 1000)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}
const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase()
// Work of this size needs the standing reviewer: three steps, or many actions without a step list.
const isBig = (r: Request) => r.steps.length >= 3 || r.calls >= 15
// Python stands under one of these names; after this many failures in a row the panel stops trying.
const PYTHON = ['python', 'python3', 'py']
const GIVE_UP = 5
const RELOAD =
  'The plugin was updated after this chat read its rules. Load the skill vanzyl-engineering:engineering-common again before going on, and the discipline skill of the job.'
const REMINDER =
  'vanzyl-engineering plugin, standing rules for engineering folders: (1) keep the independent reviewer (agent vanzyl-engineering:engineering-reviewer) ' +
  'busy from the start of every request of three steps or more, small and non-calculation work included, continue the same one with SendMessage, and record its findings with progress.py find; ' +
  '(2) keep the step list (update_plan) true at every step, the Job progress panel on the right shows it; (3) every question to the user is a popup.'

// Only these commands are worth a look; solver.py then reads what is really started, also inside a script.
const WORTH = /\.(py|ps1|sh|bat|cmd)\b|\bpy(thon[\d.]*)?\b|ccx|nastran|su2|foam|fluent|cfx|ansys|mapdl|epanet|solver-/i
type Snapshot = {
  job: Job | null; small: Job | null; request: Request | null; history: Request[]; used: boolean; now: number
  stage?: { n: number; name: string; rules: string[] } | null; open?: string[]; recorded?: number; stale?: boolean
}
const progress = async ($: EngineInterface, args: string[], stdin?: string) => {
  const root = await $.session.root()
  let why = ''
  for (const python of PYTHON) {
    const ran = await $.process
      .run([python, `${$.plugin.root}/skills/engineering-common/scripts/progress/progress.py`, root, ...args], { timeoutMs: stdin === undefined ? 60000 : 15000, stdin: stdin ?? '' })
      .catch(error => ({ exitCode: 1, stdout: '', stderr: String(error) }))
    if (ran.exitCode === 0) return JSON.parse(ran.stdout) as unknown
    // The first real message counts: the other names only fail because they do not exist.
    if (why === '') why = ran.stderr.trim().split('\n').pop() ?? ''
  }
  throw new Error(why === '' ? 'no answer' : why)
}
const snapshot = async ($: EngineInterface) => (await progress($, ['snapshot', await $.session.id()])) as Snapshot
const preferences = async ($: EngineInterface) => await $.fs.read(`${await $.session.root()}/.engineering/user-preferences.md`).catch(() => '')

// No simulation before the questions and the hand calculation are done. Off: the line "simulation gate: off" in the preferences.
// `command` is what a shell is asked to run; without it a simulation starts for certain.
const refusal = async ($: EngineInterface, command?: string, shell = 'Bash') => {
  if (command !== undefined && !WORTH.test(command)) return ''
  if (!(await $.fs.exists(`${await $.session.root()}/.engineering`).catch(() => false))) return ''
  if (/simulation gate:\s*off/i.test(await preferences($))) return ''
  // The gate itself does not work: never stop the work for that.
  return ((await progress($, ['gate', await $.session.id(), ...(command === undefined ? [] : ['check', shell])], command ?? '').catch(() => ({ deny: '' }))) as { deny: string }).deny
}

export const register: Register = on => {
  let isOpen = false
  let isReading = false
  let isWanted = false
  let warned = 0
  let isIdle = false
  let failures = 0
  let extra: string[] = []

  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'progress', description: 'Show the live progress of the work, the reviewer and the history' })
    // An engineering folder: the panel opens by itself, in new and in resumed sessions, before anything was asked.
    isWanted = await $.fs.exists(`${await $.session.root()}/.engineering`).catch(() => false)
    let isFirst = true
    let ticks = 0
    let tries = 0
    const refresh = async () => {
      ticks += 1
      // Nothing is running: look every 20 seconds. Python does not work here: stop.
      if (isReading || (!isWanted && !isFirst) || (isIdle && ticks % 4 !== 0) || failures >= GIVE_UP) return
      isReading = true
      try {
        // Open it, and try again when the app could not place it yet. Once it was on screen, closing it is the person's choice.
        if (isWanted && !isOpen && tries < 60) {
          tries += 1
          isOpen = (await $.ui.open({ id: PANE, title: 'Job progress' }).catch(() => ({ isPlaced: false }))).isPlaced
        }
        const found = await snapshot($)
        // Another folder: only a chat that already uses this plugin gets the panel.
        if (found.used) isWanted = true
        extra = [
          ...(found.stale === true ? [RELOAD] : []),
          ...(found.stage ? [`Job "${found.job?.title ?? ''}", stage ${found.stage.n} (${found.stage.name}) is busy. Its rules: ${found.stage.rules.join(' ')}`] : []),
        ]
        const agents = (await $.agent.list().catch(() => [])).map((a): Live => ({
          name: a.description, start: a.startTime / 1000, label: a.label,
          isBusy: a.status === 'running' || a.status === 'waiting' || a.status === 'pending',
          isReviewer: /review/i.test(`${a.type} ${a.description}`),
        }))
        failures = 0
        isIdle = found.request?.state !== 'busy' && !agents.some(a => a.isBusy) && ![...(found.job?.workers ?? []), ...(found.small?.workers ?? [])].some(w => w.state === 'busy')
        await update($, view, () => ({ job: found.job, small: found.small, request: found.request, history: found.history, agents, now: found.now, error: '' }))
      } catch (error) {
        failures += 1
        // Nothing to write to when the session is closing.
        await update($, view, old => ({ ...old, error: failures >= GIVE_UP ? `${String(error)}. Stopped, type /progress to try again.` : String(error) })).catch(() => undefined)
      } finally {
        isFirst = false
        isReading = false
      }
    }
    void refresh()
    $.clock.every(EVERY, () => void refresh())
    return next(e)
  })

  on('tool.call', { tool: 'Skill' }, ($, e, next) => {
    if (e.skill.startsWith('vanzyl-engineering')) isWanted = true
    return next(e)
  })

  on('command.run', { command: 'progress' }, async $ => {
    isOpen = true
    isWanted = true
    failures = 0
    await $.ui.open({ id: PANE, title: 'Job progress' })
    return { text: 'Job progress panel opened.' }
  })

  // The rules reach the model with every request, not only when a skill happens to be read.
  on('prompt.submit', ($, e, next) => {
    isIdle = false
    return isWanted && e.command === undefined ? next({ ...e, context: [...(e.context ?? []), REMINDER, ...extra] }) : next(e)
  })

  on('tool.call', { tool: 'Bash' }, async ($, e, next) => {
    const deny = await refusal($, e.command)
    return deny === '' ? next(e) : { deny }
  })
  on('tool.call', { tool: 'PowerShell' }, async ($, e, next) => {
    const deny = await refusal($, e.command, 'PowerShell')
    return deny === '' ? next(e) : { deny }
  })
  on('tool.call', { tool: 'mcp__plugin_vanzyl-engineering_inventor-nastran__run_analysis' }, async ($, e, next) => {
    const deny = await refusal($)
    return deny === '' ? next(e) : { deny }
  })

  // Bigger work cannot end without a reviewer, or with a serious finding still open. Asked once per request, so it can never loop.
  // Switched off with the line "reviewer hold: off" in .engineering/user-preferences.md.
  on('classic.Stop', async ($, e, next) => {
    const beneath = await next(e)
    if (!isWanted || e.stop_hook_active || e.agent_id !== undefined || beneath.block !== undefined) return beneath
    if (/reviewer hold:\s*off/i.test(await preferences($))) return beneath
    const { request, open = [], recorded = 0 } = await snapshot($)
    if (request === null || !isBig(request) || warned === request.start) return beneath
    // Agents still work: this is a pause, not the end.
    if ((await $.agent.list().catch(() => [])).some(a => a.status === 'running' || a.status === 'pending')) return beneath
    if (open.length > 0) {
      warned = request.start
      return { ...beneath, block: `Serious findings of the reviewer are still open: ${open.join(' | ')}. Correct them and have the reviewer look again, or tell the user plainly that they are open. Then record the state with progress.py find.` }
    }
    if (request.reviewer && recorded < request.start) {
      warned = request.start
      return { ...beneath, block: 'A reviewer was used, but none of its findings was recorded for the panel. Record them with progress.py find. If it found nothing, just finish.' }
    }
    if (request.reviewer) return beneath
    warned = request.start
    return { ...beneath, block: 'No reviewer was used for this request, and the user wants one the whole time. Start vanzyl-engineering:engineering-reviewer on what was done, fix what it finds, then finish. Skip it only if the user said so; then tell them it was not reviewed.' }
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const { job, small, request, history, agents, now, error } = await read($, view)
    const shown = await read($, tab)
    const isMore = await read($, more)
    const unfolded = await read($, picked)

    const isWorking = request !== null && request.state === 'busy'
    const since = request?.start ?? 0
    const recorded = [...(small?.workers ?? []), ...(job?.workers ?? [])]
    const live = agents.filter(a => a.isBusy)
    // An agent that writes its count is recorded too: one line for both.
    const busyAgents: Worker[] = [
      ...live.map((a): Worker => ({ kind: 'agent', state: 'busy', start: a.start, step: same(a.label, a.name) ? '' : a.label.slice(0, 140), ...recorded.find(w => same(w.name, a.name)), name: a.name })),
      ...recorded.filter(w => w.kind !== 'solver' && w.state === 'busy' && !agents.some(a => same(a.name, w.name))),
    ]
    const solvers = recorded.filter(w => w.kind === 'solver' && w.state === 'busy')
    const finished = [
      ...agents.filter(a => !a.isBusy && a.start >= since).map(a => ({ name: a.name, note: 'done' })),
      ...recorded.filter(w => (w.state === 'done' || w.state === 'stopped') && (w.start ?? 0) >= since && !agents.some(a => same(a.name, w.name)))
        .map(w => ({ name: w.name, note: w.state === 'stopped' ? 'stopped' : w.start !== undefined && w.end !== undefined ? time(w.end - w.start) : 'done' })),
    ]
    const all = [...(small?.review ?? []), ...(job?.review ?? [])].reverse()
    const findings = all.filter(f => (f.time ?? 0) >= since)
    const earlier = all.filter(f => (f.time ?? 0) < since)
    const open = findings.filter(f => f.state === 'open')
    const solved = findings.filter(f => f.state !== 'open')
    const accepted = solved.filter(f => f.state === 'accepted').length
    const stages = job?.stages ?? []
    const at = stages.findIndex(s => s.state === 'busy' || s.state === 'wait')
    const steps = request?.steps ?? []
    const doneSteps = steps.filter(s => s.state === 'completed').length
    const step = steps.find(s => s.state === 'in_progress')
    const isReviewing = live.some(a => a.isReviewer)
    const isUnreviewed = request !== null && isBig(request) && !request.reviewer && !isReviewing
    // What was recorded before this request is about older work.
    const spoken = [small, job].filter((j): j is Job => j !== null && j.updated >= since).sort((x, y) => y.updated - x.updated)
    const say = spoken.find(j => j.say !== undefined && j.say !== '')?.say
    const ask = spoken.find(j => j.ask !== undefined && j.ask !== '')?.ask

    // One bar for everything: a filled part and the rest, no frame.
    const bar = (share: number, color: 'suggestion' | 'success') => {
      const percent = Math.round(100 * Math.min(1, Math.max(0, share)))
      return (
        <Box flexDirection="row" width="100%" height={0.5} backgroundColor="promptBorder">
          {percent > 0 && <Box width={`${percent}%`} height={0.5} backgroundColor={color} />}
        </Box>
      )
    }
    const pick = (to: Tab, label: string) => (
      <Button key={`tab-${to}`} label={label} variant={shown === to ? 'primary' : 'secondary'} onPress={async () => {
        await update($, tab, () => to)
        await update($, more, () => false)
      }} />
    )
    const expand = (count: number, what: string) => (
      <Box flexDirection="row">
        <Button key="more" dimColor onPress={() => update($, more, old => !old)}>{isMore ? `Hide ${what}` : `Show ${count} ${what}`}</Button>
      </Box>
    )
    const worker = (w: Worker) => {
      const spent = w.start === undefined ? 0 : now - w.start
      const share = w.total !== undefined && w.total > 0 && w.done !== undefined ? w.done / w.total : undefined
      // A time to go only once there is enough behind it to count on.
      const left = share !== undefined && share >= 0.05 && share < 1 && spent > 30 ? `, about ${time((spent * (1 - share)) / share)} to go` : ''
      return (
        <Box flexDirection="column" gap={0.4}>
          <Box flexDirection="row" justifyContent="space-between" alignItems="flex-end" gap={2}>
            <Text weight="semibold">{w.name}</Text>
            {share !== undefined && <Text weight="semibold" tabular color="suggestion">{Math.floor(100 * share)}%</Text>}
          </Box>
          {share !== undefined && bar(share, 'suggestion')}
          <Text size="footnote" dimColor tabular>
            {share === undefined ? `Working for ${time(spent)}` : `${w.done} of ${w.total}, ${time(spent)} so far${left}`}
          </Text>
          {w.step !== undefined && w.step !== '' && <Text size="footnote">{w.step}</Text>}
        </Box>
      )
    }
    const finding = (f: Finding) => (
      <Box flexDirection="column" gap={0.2}>
        <Text>
          <Text weight="semibold" color={f.state === 'accepted' ? 'warning' : f.state !== 'open' ? 'success' : f.sev === 'MINOR' ? 'warning' : 'error'}>{f.state === 'open' ? 'Open' : f.state === 'accepted' ? 'Accepted by you' : 'Corrected'}</Text>
          <Text dimColor>, {(SEVERITY[f.sev] ?? f.sev).toLowerCase()}</Text>
        </Text>
        <Text>{f.what}</Text>
        {f.fix !== undefined && f.fix !== '' && <Text size="footnote" dimColor>{f.fix}</Text>}
      </Box>
    )
    const stage = (s: Stage, i: number) => {
      const isNow = i === at
      return (
        <Box flexDirection="column" gap={0.2}>
          <Box flexDirection="row" justifyContent="space-between" gap={2}>
            <Text weight={isNow ? 'bold' : 'regular'} dimColor={s.state === 'open'}>{i}. {s.name}</Text>
            {s.state !== 'open' && <Text size="footnote" weight="semibold" color={s.state === 'done' ? 'success' : s.state === 'busy' ? 'suggestion' : 'warning'}>{s.state === 'done' ? 'Done' : s.state === 'busy' ? 'Now' : 'Waiting for you'}</Text>}
          </Box>
          {isNow && s.note !== undefined && s.note !== '' && <Text size="footnote" dimColor>{s.note}</Text>}
        </Box>
      )
    }

    const mark = (s: Step) => (
      <Box flexDirection="row" justifyContent="space-between" gap={2}>
        <Text weight={s.state === 'in_progress' ? 'bold' : 'regular'} dimColor={s.state === 'pending'}>{s.name}</Text>
        {s.state !== 'pending' && <Text size="footnote" weight="semibold" color={s.state === 'completed' ? 'success' : 'suggestion'}>{s.state === 'completed' ? 'Done' : 'Now'}</Text>}
      </Box>
    )
    const past = (r: Request) => {
      const isUnfolded = unfolded === r.start
      const all = r.steps.length
      const done = r.steps.filter(s => s.state === 'completed').length
      return (
        <Box flexDirection="column" gap={0.4}>
          <Text weight="semibold">{r.title === '' ? r.asked.slice(0, 120) : r.title}</Text>
          <Box flexDirection="row" justifyContent="space-between" alignItems="center" gap={2}>
            <Text size="footnote" dimColor tabular>{clock(r.start)}, {time(r.spent)}{all > 0 ? `, ${done} of ${all} steps` : ''}{r.state === 'stopped' ? ', stopped' : ''}</Text>
            {all > 0 && <Button key={`past-${r.start}`} dimColor onPress={() => update($, picked, old => (old === r.start ? 0 : r.start))}>{isUnfolded ? 'Hide' : 'Steps'}</Button>}
          </Box>
          {isUnfolded && (
            <Box flexDirection="column" gap={0.5} paddingLeft={1}>
              <Text size="footnote" dimColor>You asked: {r.asked}</Text>
              {r.steps.map(s => (
                <Box flexDirection="row" justifyContent="space-between" gap={2}>
                  <Text size="footnote">{s.name}</Text>
                  <Text size="footnote" color={s.state === 'completed' ? 'success' : 'warning'}>{s.state === 'completed' ? 'Done' : 'Not finished'}</Text>
                </Box>
              ))}
              <Text size="footnote" dimColor>{r.reviewer ? 'Checked by the reviewer.' : 'No reviewer was used.'}</Text>
            </Box>
          )}
        </Box>
      )
    }
    const seen = history.slice(0, isMore ? undefined : 12)
    const days = [...new Set(seen.map(r => day(r.start)))]

    return (
      <Box flexDirection="column" gap={1.4}>
        <Box flexDirection="column" gap={0.6}>
          <Text size="footnote" dimColor>{request === null ? 'Ready' : request.title === '' ? request.asked.slice(0, 120) : request.title}</Text>
          <Text size="title" weight="bold">{isWorking ? step?.name ?? 'Working on it' : request === null ? 'Nothing asked yet' : 'Finished, your turn'}</Text>
          {steps.length > 0 && (
            <Box flexDirection="row" gap={0.4} width="100%">
              {steps.map(s => <Box flexGrow={1} height={0.7} backgroundColor={s.state === 'completed' ? 'success' : s.state === 'in_progress' ? 'suggestion' : 'promptBorder'} />)}
            </Box>
          )}
          {request !== null && <Text size="footnote" dimColor tabular>{steps.length > 0 ? `${doneSteps} of ${steps.length} steps done, ` : ''}{time(request.spent)} of work</Text>}
        </Box>

        {ask !== undefined && (
          <Box flexDirection="column" borderStyle="round" borderColor="warning" paddingX={1} paddingY={0.5}>
            <Text weight="semibold" color="warning">Waiting for you</Text>
            <Text>{ask}</Text>
          </Box>
        )}
        {isUnreviewed && <Text color="warning">No reviewer yet on this request.</Text>}
        {error !== '' && <Text color="error">Not live at the moment: {error}</Text>}

        <Box flexDirection="row" flexWrap="wrap" gap={1}>
          {pick('now', 'Now')}
          {pick('review', open.length === 0 ? 'Reviewer' : `Reviewer (${open.length} open)`)}
          {stages.length > 0 && pick('stages', 'Job')}
          {pick('history', 'History')}
        </Box>

        {shown === 'now' && (
          <Box flexDirection="column" gap={1.4}>
            {steps.length > 0 && <Box flexDirection="column" gap={0.6}>{steps.map(mark)}</Box>}
            {say !== undefined && <Text>{say}</Text>}
            {busyAgents.length + solvers.length === 0 && <Text dimColor>No agent or calculation is running.</Text>}
            {busyAgents.length > 0 && <Text size="heading" weight="semibold">{count(busyAgents.length, 'agent')} busy</Text>}
            {busyAgents.map(worker)}
            {solvers.length > 0 && <Text size="heading" weight="semibold">{count(solvers.length, 'calculation')} busy</Text>}
            {solvers.map(worker)}
            {finished.length > 0 && expand(finished.length, 'finished')}
            {isMore && (
              <Box flexDirection="column" gap={0.5}>
                {finished.map(w => (
                  <Box flexDirection="row" justifyContent="space-between" gap={2}>
                    <Text dimColor>{w.name}</Text>
                    <Text size="footnote" dimColor tabular>{w.note}</Text>
                  </Box>
                ))}
              </Box>
            )}
          </Box>
        )}

        {shown === 'review' && (
          <Box flexDirection="column" gap={1.2}>
            <Text weight="semibold" color={isReviewing ? 'suggestion' : isUnreviewed ? 'warning' : 'success'}>
              {isReviewing ? 'The reviewer is checking now' : isUnreviewed ? 'No reviewer yet on this request' : request?.reviewer ? 'The reviewer has looked at this request' : 'Small request, no reviewer needed'}
            </Text>
            <Text dimColor>{findings.length === 0 ? 'Nothing recorded for this request yet.' : `This request: ${findings.length} noticed, ${solved.length - accepted} corrected, ${accepted > 0 ? `${accepted} accepted by you, ` : ''}${open.length} still open`}</Text>
            {open.map(finding)}
            {solved.slice(0, isMore ? undefined : 3).map(finding)}
            {solved.length > 3 && expand(solved.length - 3, 'more')}
            {earlier.length > 0 && <Text size="heading" weight="semibold">Earlier work: {earlier.length} noticed, {earlier.filter(f => f.state === 'open').length} still open</Text>}
            {earlier.slice(0, 5).map(finding)}
          </Box>
        )}

        {shown === 'stages' && (
          <Box flexDirection="column" gap={0.8}>
            <Text dimColor>{job?.title}: {stages.filter(s => s.state === 'done').length} of {stages.length} stages done</Text>
            {stages.map(stage)}
          </Box>
        )}

        {shown === 'history' && (
          <Box flexDirection="column" gap={1.4}>
            {history.length === 0 && <Text dimColor>No earlier work in this folder.</Text>}
            {days.map(d => (
              <Box flexDirection="column" gap={1}>
                <Text size="heading" weight="semibold">{d}</Text>
                {seen.filter(r => day(r.start) === d).map(past)}
              </Box>
            ))}
            {history.length > 12 && expand(history.length - 12, 'older')}
          </Box>
        )}
      </Box>
    )
  })
}
