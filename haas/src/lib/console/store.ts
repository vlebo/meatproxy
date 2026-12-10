import { reactive, ref, watch } from 'vue';
import {
  act,
  clone,
  createCluster,
  deleteCluster,
  loadDemo,
  provision,
  tick,
  type ClusterInput,
  type ProvisionInput,
  type SimState,
} from '~/lib/simulation/engine';
import type { InstanceAction } from '~/lib/simulation/machine';
import { BACKUP_KEY, freshStored, importJson, load, serialize, STORAGE_KEY, type Prefs } from '~/lib/storage/schema';

/** Browser-only singleton shared by the console and the terminal. Mount with client:only. */
function createStore() {
  const raw = safeGet();
  const loaded = load(raw);
  // The next tick overwrites the key, so keep an unreadable state recoverable (for a bug report or a manual fix).
  if (!loaded.ok && raw) {
    try {
      localStorage.setItem(BACKUP_KEY, raw);
    } catch {
      /* storage full or blocked: nothing more we can do */
    }
  }
  const sim = reactive<SimState>(loaded.data.sim);
  const prefs = reactive<Prefs>(loaded.data.prefs);
  const notice = ref(loaded.ok ? '' : loaded.error);
  let timer: ReturnType<typeof setInterval> | undefined;

  function safeGet(): string | null {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  }

  function persist() {
    try {
      localStorage.setItem(STORAGE_KEY, serialize(sim, prefs));
    } catch {
      notice.value = 'Could not save to localStorage. Changes will be lost on reload.';
    }
  }

  function replace(next: SimState) {
    sim.instances = next.instances;
    sim.clusters = next.clusters;
    sim.logs = next.logs;
    sim.rng = next.rng;
    sim.tick = next.tick;
    sim.logSeq = next.logSeq;
    sim.retiredCost = next.retiredCost;
  }

  // Several open tabs (console, terminal) share one simulation, so only one may tick: each ticking tab announces
  // itself, and a tab defers while a tab with a lower id announced within two intervals. Ties can't happen, so two
  // tabs never both defer; a leader that closes or goes hidden stops announcing and the next tab takes over.
  // performance.now(): OS clock changes must not stall ticks.
  const tabId = Math.random();
  let leaderSeen = -Infinity;
  const channel = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel('meatproxy.console');
  if (channel)
    channel.onmessage = (e: MessageEvent<number>) => {
      if (e.data < tabId) leaderSeen = performance.now();
    };
  const step = () => {
    if (performance.now() - leaderSeen < 2 * prefs.tickMs) return;
    channel?.postMessage(tabId);
    tick(sim, Date.now());
    persist();
  };

  function schedule() {
    clearInterval(timer);
    timer = undefined;
    // Suspend updates while the page is hidden or paused.
    if (prefs.paused || document.hidden) return;
    timer = setInterval(step, prefs.tickMs);
  }

  document.addEventListener('visibilitychange', schedule);
  // Another tab (console or terminal) saved: take its state, or this tab's next tick would overwrite it.
  window.addEventListener('storage', (e) => {
    if (e.key !== STORAGE_KEY || !e.newValue) return;
    const r = load(e.newValue);
    if (!r.ok) return;
    replace(r.data.sim);
    Object.assign(prefs, r.data.prefs);
  });
  watch(
    () => [prefs.paused, prefs.tickMs],
    () => {
      schedule();
      persist();
    },
  );
  schedule();

  const mutate = <T>(fn: () => T): T => {
    const r = fn();
    persist();
    return r;
  };

  return {
    sim,
    prefs,
    notice,
    step: () => mutate(() => tick(sim, Date.now())),
    provision: (input: ProvisionInput) => mutate(() => provision(sim, input, Date.now())),
    act: (id: string, a: InstanceAction) => mutate(() => act(sim, id, a, Date.now())),
    clone: (id: string) => mutate(() => clone(sim, id, Date.now())),
    createCluster: (input: ClusterInput) => mutate(() => createCluster(sim, input, Date.now())),
    deleteCluster: (id: string) => mutate(() => deleteCluster(sim, id, Date.now())),
    loadDemo: () =>
      mutate(() => {
        replace(freshStored(42).sim);
        loadDemo(sim, Date.now());
      }),
    reset: () =>
      mutate(() => {
        replace(freshStored().sim);
        try {
          localStorage.removeItem(BACKUP_KEY); // the privacy page promises Reset deletes everything
        } catch {
          /* blocked storage: nothing stored either */
        }
      }),
    exportJson: () => serialize(sim, prefs),
    importJson: (text: string) => {
      const r = importJson(text);
      if (!r.ok) return r;
      replace(r.data.sim);
      Object.assign(prefs, r.data.prefs);
      persist();
      return r;
    },
    persist,
  };
}

let store: ReturnType<typeof createStore> | undefined;
export const useConsole = () => (store ??= createStore());
