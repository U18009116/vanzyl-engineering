import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Finding, Job, Stage, Tab, View, Worker } from '../types'

const PANE = 'job-progress'
const EVERY = 5000
const none: View = { job: null, error: '' }
const view = atom({ plugin: 'vanzyl-engineering', key: 'view' } as const, none, { shape: 'view-1' })

const tab = atom({ plugin: 'vanzyl-engineering', key: 'tab' } as const, 'now' as Tab, { shape: 'tab-1' })
const more = atom({ plugin: 'vanzyl-engineering', key: 'more' } as const, false, { shape: 'more-1' })

const SEVERITY: Record<string, string> = { CRITICAL: 'Critical', MAJOR: 'Serious', MINOR: 'Minor' }

const time = (seconds: number) => {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h} h ${m} min` : m > 0 ? `${m} min` : `${s} s`
}
const count = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

export const register: Register = on => {
  let isOpen = false
  let isReading = false

  on('session.start', async ($, e, next) => {
    await $.command.register({ name: 'progress', description: 'Show the live progress of the engineering job' })
    const refresh = async () => {
      if (isReading) return
      isReading = true
      try {
        const root = await $.session.root()
        // No job in this folder: start nothing, this runs in every session.
        const pointer = await $.fs.read(`${root}/.engineering/progress-job.txt`).catch(() => '')
        if (pointer.trim() === '') {
          await update($, view, old => (old.job === null && old.error === '' ? old : none))
          return
        }
        const ran = await $.process.run(['python', `${$.plugin.root}/skills/engineering-common/scripts/progress/progress.py`, root, 'snapshot'], { timeoutMs: 15000 })
        if (ran.exitCode !== 0) throw new Error(ran.stderr.trim().split('\n').pop() ?? 'no answer')
        const found = JSON.parse(ran.stdout) as Partial<Job>
        const job = found.title === undefined ? null : (found as Job)
        await update($, view, () => ({ job, error: '' }))
        if (job !== null && !isOpen) {
          isOpen = true
          await $.ui.open({ id: PANE, title: 'Job progress' })
        }
      } catch (error) {
        await update($, view, old => ({ ...old, error: String(error) }))
      } finally {
        isReading = false
      }
    }
    void refresh()
    $.clock.every(EVERY, () => void refresh())
    return next(e)
  })

  on('command.run', { command: 'progress' }, async $ => {
    isOpen = true
    await $.ui.open({ id: PANE, title: 'Job progress' })
    return { text: 'Job progress panel opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const { job, error } = await read($, view)
    if (job === null) return <Text dimColor>{error === '' ? 'No job is running.' : `No progress to show: ${error}`}</Text>
    const shown = await read($, tab)
    const isMore = await read($, more)

    const busy = job.workers.filter(w => w.state === 'busy')
    const next = job.workers.filter(w => w.state === 'open')
    const finished = job.workers.filter(w => w.state === 'done' || w.state === 'stopped').reverse()
    const findings = [...job.review].reverse()
    const open = findings.filter(f => f.state === 'open')
    const solved = findings.filter(f => f.state !== 'open')
    const at = job.stages.findIndex(s => s.state === 'busy' || s.state === 'wait')
    const isDone = job.stages.every(s => s.state === 'done')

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
      const spent = w.start === undefined ? 0 : job.now_time - w.start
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
          <Text weight="semibold" color={f.state !== 'open' ? 'success' : f.sev === 'MINOR' ? 'warning' : 'error'}>{f.state === 'open' ? 'Open' : 'Corrected'}</Text>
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

    return (
      <Box flexDirection="column" gap={1.4}>
        <Box flexDirection="column" gap={0.6}>
          <Text size="footnote" dimColor>{job.title}</Text>
          <Text size="title" weight="bold">{isDone ? 'All stages done' : at < 0 ? 'Between stages' : job.stages[at]?.name}</Text>
          <Box flexDirection="row" gap={0.4} width="100%">
            {job.stages.map(s => (
              <Box flexGrow={1} height={0.7} backgroundColor={s.state === 'done' ? 'success' : s.state === 'busy' ? 'suggestion' : s.state === 'wait' ? 'warning' : 'promptBorder'} />
            ))}
          </Box>
          <Text size="footnote" dimColor tabular>{job.stages.filter(s => s.state === 'done').length} of {job.stages.length} stages done</Text>
        </Box>

        {job.ask !== undefined && job.ask !== '' && (
          <Box flexDirection="column" borderStyle="round" borderColor="warning" paddingX={1} paddingY={0.5}>
            <Text weight="semibold" color="warning">Waiting for you</Text>
            <Text>{job.ask}</Text>
          </Box>
        )}
        {error !== '' && <Text color="error">Not live at the moment: {error}</Text>}

        <Box flexDirection="row" gap={1}>
          {pick('now', `Now (${busy.length})`)}
          {pick('review', open.length === 0 ? 'Reviewer' : `Reviewer (${open.length} open)`)}
          {pick('stages', 'Stages')}
        </Box>

        {shown === 'now' && (
          <Box flexDirection="column" gap={1.4}>
            {job.say !== undefined && job.say !== '' && <Text>{job.say}</Text>}
            {busy.length === 0 && <Text dimColor>No agent or calculation is running.</Text>}
            {busy.some(w => w.kind !== 'solver') && <Text size="heading" weight="semibold">{count(busy.filter(w => w.kind !== 'solver').length, 'agent')} busy</Text>}
            {busy.filter(w => w.kind !== 'solver').map(worker)}
            {busy.some(w => w.kind === 'solver') && <Text size="heading" weight="semibold">{count(busy.filter(w => w.kind === 'solver').length, 'calculation')} busy</Text>}
            {busy.filter(w => w.kind === 'solver').map(worker)}
            {next.length > 0 && <Text dimColor>Next: {next.map(w => w.name).join('; ')}</Text>}
            {finished.length > 0 && expand(finished.length, 'finished')}
            {isMore && (
              <Box flexDirection="column" gap={0.5}>
                {finished.map(w => (
                  <Box flexDirection="row" justifyContent="space-between" gap={2}>
                    <Text dimColor>{w.name}</Text>
                    <Text size="footnote" dimColor tabular>{w.state === 'stopped' ? 'stopped' : w.start !== undefined && w.end !== undefined ? time(w.end - w.start) : 'done'}</Text>
                  </Box>
                ))}
              </Box>
            )}
          </Box>
        )}

        {shown === 'review' && (
          <Box flexDirection="column" gap={1.2}>
            <Text dimColor>{findings.length === 0 ? 'The reviewer has not reported yet.' : `${findings.length} noticed, ${solved.length} corrected, ${open.length} still open`}</Text>
            {open.map(finding)}
            {solved.slice(0, isMore ? undefined : 3).map(finding)}
            {solved.length > 3 && expand(solved.length - 3, 'older')}
          </Box>
        )}

        {shown === 'stages' && <Box flexDirection="column" gap={0.8}>{job.stages.map(stage)}</Box>}
      </Box>
    )
  })
}
