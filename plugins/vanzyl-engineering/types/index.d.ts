export type State = 'done' | 'busy' | 'wait' | 'open' | 'stopped' | 'fixed' | 'closed'
export type Stage = { name: string; state: State; note?: string }
export type Worker = { name: string; kind: string; state: State; task?: string; start?: number; end?: number; done?: number; total?: number; step?: string }
export type Finding = { id: string; sev: string; what: string; fix?: string; state: State }
export type Job = { title: string; stages: Stage[]; workers: Worker[]; review: Finding[]; say?: string; ask?: string; updated: number; now_time: number }
export type Tab = 'now' | 'review' | 'stages'
export type View = { job: Job | null; error: string }

declare module 'claude-code' {
  interface PluginState {
    'vanzyl-engineering': { view: Shaped<View>; tab: Shaped<Tab>; more: Shaped<boolean> }
  }
}
