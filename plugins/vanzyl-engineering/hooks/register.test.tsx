import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'vanzyl-engineering', component: 'Pane', requestId: 'job-progress',
  props: { title: 'Job progress', isFocused: false, bodyColumns: 46, placement: 'dock', scroll: { offset: 0, bodyRows: 40 }, view: {} },
} as const
const job = {
  title: 'Test gate', updated: 1000, now_time: 1000, say: 'Running', ask: '',
  stages: [{ name: 'Intake', state: 'done', note: 'ok' }, { name: 'Simple FEA', state: 'busy', note: '' }],
  workers: [
    { name: 'Reviewer', kind: 'agent', state: 'busy', start: 880, done: 3, total: 6, step: 'checking contacts' },
    { name: 'Coarse mesh', kind: 'solver', state: 'busy', start: 940, done: 4, total: 20 },
  ],
  review: [{ id: '1', sev: 'MAJOR', what: 'Load too low', fix: 'Seal line corrected', state: 'fixed' }],
}

const seed = (shown: string) => (_: unknown, e: { key?: string; ref?: { key?: string } }) => {
  const key = e.key ?? e.ref?.key
  if (key === 'view') return { value: { value: { shape: 'view-1', value: { job, error: '' } }, version: 1 } }
  if (key === 'tab') return { value: { value: { shape: 'tab-1', value: shown }, version: 1 } }
  return { value: { value: { shape: 'more-1', value: false }, version: 1 } }
}
const VIEWS = {
  now: [/Test gate/, /Simple FEA/, /1 of 2 stages done/, /1 agent busy/, /1 calculation busy/, /^50%$/, /3 of 6, 2 min so far, about 2 min to go/, /checking contacts/],
  review: [/1 noticed, 1 corrected, 0 still open/, /Load too low/, /Seal line corrected/],
  stages: [/0. Intake/, /1. Simple FEA/],
}
for (const [shown, texts] of Object.entries(VIEWS))
  test(`view ${shown} on every surface`, async ($, on) => {
    on('state.get', seed(shown) as never)
    for (const surface of ['desktop', 'terminal', 'vscode', 'mobile'] as const) {
      const ui = await $.ui.mount({ ...PANE, surface })
      for (const text of texts) expect([String(text), (await ui.find({ type: 'Text', text })) !== undefined]).toEqual([String(text), true])
      await ui.unmount()
    }
  })

test('without a job it says so', async $ => {
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect((await ui.find({ type: 'Text' }))?.text).toBe('No job is running.')
  await ui.unmount()
})

test('a press on Reviewer opens that view', async ($, on) => {
  const kept: Record<string, unknown> = { view: { shape: 'view-1', value: { job, error: '' } } }
  const keyOf = (e: unknown) => { const x = e as { key?: string; ref?: { key?: string } }; return (x.key ?? x.ref?.key)! }
  on('state.get', ((_: unknown, e: unknown) => ({ value: { value: kept[keyOf(e)], version: 1 } })) as never)
  on('state.set', ((_: unknown, e: { value: unknown }) => { kept[keyOf(e)] = e.value; return { value: { isSet: true, version: 2 } } }) as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ type: 'Button', key: 'tab-review' } as never)
  expect((kept.tab as { value: string }).value).toBe('review')
  await ui.unmount()
})
