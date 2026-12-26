import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'vanzyl-engineering', component: 'Pane', requestId: 'job-progress',
  props: { title: 'Job progress', isFocused: false, bodyColumns: 46, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const
const job = {
  title: 'Test gate', updated: 1000, now_time: 1000, say: 'Running', ask: '',
  stages: [{ name: 'Intake', state: 'done', note: 'ok' }, { name: 'Simple FEA', state: 'busy', note: '' }],
  workers: [
    { name: 'Standing reviewer', kind: 'agent', state: 'busy', start: 880, done: 3, total: 6, step: 'checking contacts' },
    { name: 'Coarse mesh', kind: 'solver', state: 'busy', start: 940, done: 4, total: 20 },
  ],
  review: [{ id: '1', sev: 'MAJOR', what: 'Load too low', fix: 'Seal line corrected', state: 'fixed', time: 900 }, { id: '0', sev: 'MINOR', what: 'Old remark', state: 'closed', time: 100 }, { id: '2', sev: 'MAJOR', what: 'Thin plate', fix: 'leave it', state: 'accepted', time: 901 }],
}
const steps = [{ name: 'Read drawings', state: 'completed' }, { name: 'Run the model', state: 'in_progress' }, { name: 'Write it up', state: 'pending' }]
const request = { asked: 'check my gate', title: 'Check the gate', start: 800, end: 1000, spent: 200, state: 'busy', steps, reviewer: true, calls: 9, also: [] }
const old = { ...request, asked: 'draw a box', title: 'Draw the box', start: 500, state: 'done', reviewer: false }
const quick = { ...old, asked: 'is it pushed', title: '', start: 400, steps: [] }
const agents = [{ name: 'Standing reviewer', start: 880, label: 'Standing reviewer', isBusy: true, isReviewer: true }]
const full = { job, small: null, request, history: [old, quick], agents, now: 1000, error: '' }

const seed = (view: unknown, tab: string, picked = 0) => (_: unknown, e: { key?: string; ref?: { key?: string } }) => {
  const key = e.key ?? e.ref?.key
  const value = { view: { shape: 'view-3', value: view }, tab: { shape: 'tab-2', value: tab }, more: { shape: 'more-1', value: false }, picked: { shape: 'picked-1', value: picked } }[key ?? '']
  return { value: { value, version: 1 } }
}
const VIEWS = {
  now: [/Check the gate/, /Run the model/, /1 of 3 steps done, 3 min of work/, /1 agent busy/, /1 calculation busy/, /^50%$/, /3 of 6, 2 min so far, about 2 min to go/, /checking contacts/],
  review: [/reviewer is checking now/, /2 noticed, 1 corrected, 1 accepted by you, 0 still open/, /^Accepted by you$/, /Load too low/, /Seal line corrected/, /Earlier work: 1 noticed/, /Old remark/],
  stages: [/1 of 2 stages done/, /0. Intake/, /1. Simple FEA/],
  history: [/Draw the box/, /1 of 3 steps/, /You asked: draw a box/, /No reviewer was used/, /is it pushed/],
}
for (const [shown, texts] of Object.entries(VIEWS))
  test(`view ${shown} on every surface`, async ($, on) => {
    on('state.get', seed(full, shown, 500) as never)
    for (const surface of ['desktop', 'terminal', 'vscode', 'mobile'] as const) {
      const ui = await $.ui.mount({ ...PANE, surface })
      for (const text of texts) expect([String(text), (await ui.find({ type: 'Text', text })) !== undefined]).toEqual([String(text), true])
      await ui.unmount()
    }
  })

test('work without a reviewer says so', async ($, on) => {
  on('state.get', seed({ ...full, agents: [], request: { ...request, reviewer: false } }, 'now') as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text', text: /No reviewer yet/ })) !== undefined).toBe(true)
  await ui.unmount()
})

test('before anything was asked it says so', async $ => {
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text', text: /Nothing asked yet/ })) !== undefined).toBe(true)
  await ui.unmount()
})

test('a press on Reviewer opens that view', async ($, on) => {
  const kept: Record<string, unknown> = { view: { shape: 'view-3', value: full } }
  const keyOf = (e: unknown) => { const x = e as { key?: string; ref?: { key?: string } }; return (x.key ?? x.ref?.key)! }
  on('state.get', ((_: unknown, e: unknown) => ({ value: { value: kept[keyOf(e)], version: 1 } })) as never)
  on('state.set', ((_: unknown, e: { value: unknown }) => { kept[keyOf(e)] = e.value; return { value: { isSet: true, version: 2 } } }) as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ type: 'Button', key: 'tab-review' } as never)
  expect((kept.tab as { value: string }).value).toBe('review')
  await ui.unmount()
})

// The engine around the plugin: a folder with or without .engineering, and what the reader of the chat answers.
const engine = (on: (...a: never[]) => unknown, isFolder: boolean, asked: unknown, preferences = '', extra: Record<string, unknown> = {}, agents: unknown[] = []) => {
  const opened: string[] = []
  const o = on as unknown as (event: string, hook: (_: unknown, e: Record<string, unknown>) => unknown) => void
  o('command.register', () => ({ value: { command: 'progress' } }))
  o('session.root', () => ({ value: '/work' }))
  o('session.id', () => ({ value: 'abc' }))
  o('fs.exists', () => ({ value: isFolder }))
  o('fs.read', () => ({ value: preferences }))
  o('agent.list', () => ({ value: agents }))
  o('process.run', (_, e) => ({ value: { exitCode: 0, stdout: JSON.stringify((e.argv as string[] ?? e.command as string[] ?? []).includes('gate') ? { deny: extra.deny ?? '' } : { job: null, small: null, request: asked, history: [], used: false, now: 1000, recorded: 900, ...extra }), stderr: '' } }))
  o('tool.call', () => ({ result: {} }))
  o('clock.every', () => ({ value: { cancel: () => undefined } }))
  o('ui.open', (_, e) => { opened.push(String(e.id)); return { value: { isPlaced: true } } })
  o('session.start', (_, e) => ({ cwd: e.cwd }))
  o('prompt.submit', (_, e) => e)
  o('classic.Stop', () => ({}))
  return opened
}
const start = { cwd: '/work', surface: 'desktop', isInteractive: true } as const
const stop = { hook_event_name: 'Stop', stop_hook_active: false, session_id: 'abc', transcript_path: '', cwd: '/work' }
const settle = () => new Promise<void>(done => { let n = 0; const go = () => (n++ < 400 ? void Promise.resolve().then(go) : done()); go() })

test('it opens by itself in an engineering folder and carries the rules with each request', async ($, on) => {
  const opened = engine(on as never, true, null)
  await $.session.start(start)
  await settle()
  expect(opened).toEqual(['job-progress'])
  const sent = await $.prompt.submit({ text: 'check my gate', wait: false } as never) as { context?: string[] }
  expect(sent.context?.some(c => /engineering-reviewer/.test(c))).toBe(true)
})

test('it stays away in any other folder', async ($, on) => {
  const opened = engine(on as never, false, null)
  await $.session.start(start)
  await settle()
  expect(opened).toEqual([])
})

for (const [name, reviewer, isBlocked] of [['without', false, true], ['with', true, false]] as const)
  test(`work of three steps ${name} a reviewer ${isBlocked ? 'is held back once' : 'may end'}`, async ($, on) => {
    engine(on as never, true, { ...request, state: 'done', reviewer })
    await $.session.start(start)
    await settle()
    const call = ($ as unknown as { classic: { Stop: (e: unknown) => Promise<{ block?: string }> } }).classic.Stop
    expect((await call(stop)).block !== undefined).toBe(isBlocked)
    expect((await call(stop)).block).toBe(undefined)
  })

test('many actions without a step list are held too', async ($, on) => {
  engine(on as never, true, { ...request, state: 'done', reviewer: false, steps: [], calls: 20 })
  await $.session.start(start)
  await settle()
  expect((await ($ as unknown as { classic: { Stop: (e: unknown) => Promise<{ block?: string }> } }).classic.Stop(stop)).block !== undefined).toBe(true)
})

test('the hold stays away when the preferences say so', async ($, on) => {
  engine(on as never, true, { ...request, state: 'done', reviewer: false }, '- Reviewer hold: off')
  await $.session.start(start)
  await settle()
  expect((await ($ as unknown as { classic: { Stop: (e: unknown) => Promise<{ block?: string }> } }).classic.Stop(stop)).block).toBe(undefined)
})

const NASTRAN = 'mcp__plugin_vanzyl-engineering_inventor-nastran__run_analysis'
for (const [name, call] of [['Bash', { tool: 'Bash', command: 'ccx_static job' }], ['PowerShell', { tool: 'PowerShell', command: 'ccx_static job' }], ['Inventor Nastran', { tool: NASTRAN }]] as const)
  test(`a simulation through ${name} is refused while the gate is closed, and only then`, async ($, on) => {
    const extra: Record<string, unknown> = { deny: 'No simulation yet' }
    engine(on as never, true, null, '', extra)
    const run = $.tool.call as unknown as (e: unknown) => Promise<{ deny?: string }>
    expect((await run(call)).deny).toBe('No simulation yet')
    extra.deny = ''
    expect((await run(call)).deny).toBe(undefined)
  })
test('the gate stays open in other folders', async ($, on) => {
  engine(on as never, false, null, '', { deny: 'No' })
  expect((await ($.tool.call as unknown as (e: unknown) => Promise<{ deny?: string }>)({ tool: 'Bash', command: 'ccx_static job' })).deny).toBe(undefined)
})
test('the switch "simulation gate: off" works', async ($, on) => {
  engine(on as never, true, null, '- simulation gate: off', { deny: 'No' })
  expect((await ($.tool.call as unknown as (e: unknown) => Promise<{ deny?: string }>)({ tool: 'Bash', command: 'ccx_static job' })).deny).toBe(undefined)
})

test('the rules of the busy stage and the reload advice go with each request', async ($, on) => {
  engine(on as never, true, null, '', { stage: { n: 5, name: 'Realistic FEA', rules: ['Force balance.'] }, stale: true })
  await $.session.start(start)
  await settle()
  const sent = (await $.prompt.submit({ text: 'go on', wait: false } as never)) as { context?: string[] }
  expect(sent.context?.some(c => /stage 5 \(Realistic FEA\).*Force balance/.test(c))).toBe(true)
  expect(sent.context?.some(c => /plugin was updated/.test(c))).toBe(true)
})

const held = { ...request, state: 'done', reviewer: true }
for (const [name, extra, agentsNow, isHeld] of [
  ['with an open serious finding is held once', { open: ['3: load too low'] }, [], true],
  ['with unrecorded findings is held once', { recorded: 0 }, [], true],
  ['with everything closed may end', {}, [], false],
  ['while an agent still works may pause', { open: ['3: load too low'] }, [{ id: 'a', type: 'x', description: 'Reader', status: 'running', startTime: 1 }], false],
] as const)
  test(`work ${name}`, async ($, on) => {
    engine(on as never, true, held, '', extra, agentsNow as never)
    await $.session.start(start)
    await settle()
    const call = ($ as unknown as { classic: { Stop: (e: unknown) => Promise<{ block?: string }> } }).classic.Stop
    expect((await call(stop)).block !== undefined).toBe(isHeld)
    expect((await call(stop)).block).toBe(undefined)
  })

test('a command that cannot start a solver is not even looked at', async ($, on) => {
  engine(on as never, true, null, '', { deny: 'No' })
  expect((await ($.tool.call as unknown as (e: unknown) => Promise<{ deny?: string }>)({ tool: 'Bash', command: 'ls -la' })).deny).toBe(undefined)
})
