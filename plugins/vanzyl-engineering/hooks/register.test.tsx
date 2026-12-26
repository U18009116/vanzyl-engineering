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
  review: [{ id: '1', sev: 'MAJOR', what: 'Load too low', fix: 'Seal line corrected', state: 'fixed', time: 900 }, { id: '0', sev: 'MINOR', what: 'Old remark', state: 'closed', time: 100 }],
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
  review: [/reviewer is checking now/, /1 noticed, 1 corrected, 0 still open/, /Load too low/, /Seal line corrected/, /Earlier work: 1 noticed/, /Old remark/],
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
const engine = (on: (...a: never[]) => unknown, isFolder: boolean, asked: unknown, preferences = '') => {
  const opened: string[] = []
  const o = on as unknown as (event: string, hook: (_: unknown, e: Record<string, unknown>) => unknown) => void
  o('command.register', () => ({ value: { command: 'progress' } }))
  o('session.root', () => ({ value: '/work' }))
  o('session.id', () => ({ value: 'abc' }))
  o('fs.exists', () => ({ value: isFolder }))
  o('fs.read', () => ({ value: preferences }))
  o('agent.list', () => ({ value: [] }))
  o('process.run', () => ({ value: { exitCode: 0, stdout: JSON.stringify({ job: null, small: null, request: asked, history: [], used: false, now: 1000 }), stderr: '' } }))
  o('ui.open', (_, e) => { opened.push(String(e.id)); return { value: { isPlaced: true } } })
  o('session.start', (_, e) => ({ cwd: e.cwd }))
  o('prompt.submit', (_, e) => e)
  o('classic.Stop', () => ({}))
  return opened
}
const start = { cwd: '/work', surface: 'desktop', isInteractive: true } as const
const stop = { hook_event_name: 'Stop', stop_hook_active: false, session_id: 'abc', transcript_path: '', cwd: '/work' }
const settle = () => new Promise<void>(done => { let n = 0; const go = () => (n++ < 50 ? void Promise.resolve().then(go) : done()); go() })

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
