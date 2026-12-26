export type State = 'done' | 'busy' | 'wait' | 'open' | 'stopped' | 'fixed' | 'closed' | 'accepted'
export type Stage = { name: string; state: State; note?: string }
export type Worker = { name: string; kind: string; state: State; task?: string; start?: number; end?: number; done?: number; total?: number; step?: string }
export type Finding = { id: string; sev: string; what: string; fix?: string; state: State; time?: number }
export type Job = { title: string; stages: Stage[]; workers: Worker[]; review: Finding[]; say?: string; ask?: string; updated: number; now_time: number }
export type Tab = 'now' | 'review' | 'stages' | 'history'
export type Step = { name: string; state: string }
export type Request = { asked: string; title: string; start: number; end: number; spent: number; state: string; steps: Step[]; reviewer: boolean; calls: number; also: string[] }
export type Live = { name: string; start: number; label: string; isBusy: boolean; isReviewer: boolean }
export type View = { job: Job | null; small: Job | null; request: Request | null; history: Request[]; agents: Live[]; now: number; error: string }

declare module 'claude-code' {
  interface PluginState {
    'vanzyl-engineering': { view: Shaped<View>; tab: Shaped<Tab>; more: Shaped<boolean>; picked: Shaped<number> }
  }
}
