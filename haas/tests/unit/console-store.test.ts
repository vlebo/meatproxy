import { afterEach, describe, expect, it, vi } from 'vitest';
import { BACKUP_KEY, STORAGE_KEY } from '~/lib/storage/schema';

// The store is a browser singleton: stub the two globals it touches and import it fresh per test.
let onStorage: ((e: { key: string; newValue: string | null }) => void) | undefined;

function stubBrowser(initial: Record<string, string>, hidden = true) {
  const data = new Map(Object.entries(initial));
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
  });
  vi.stubGlobal('window', { addEventListener: (_type: string, fn: typeof onStorage) => (onStorage = fn) });
  // createElement: Vue's DOM runtime touches it when the module loads.
  vi.stubGlobal('document', { hidden, addEventListener: () => {}, createElement: () => ({}) });
  return data;
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe('console store', () => {
  it('backs up an unreadable stored state before replacing it', async () => {
    const data = stubBrowser({ [STORAGE_KEY]: '{"version":2,"sim":"broken"}' });
    const { useConsole } = await import('~/lib/console/store');
    const store = useConsole();
    expect(store.notice.value).toMatch(/unreadable/);
    store.persist();
    expect(data.get(BACKUP_KEY)).toBe('{"version":2,"sim":"broken"}');
    expect(data.get(STORAGE_KEY)).not.toBe('{"version":2,"sim":"broken"}');
  });

  it('writes no backup for a healthy or empty state', async () => {
    const data = stubBrowser({});
    const { useConsole } = await import('~/lib/console/store');
    useConsole().persist();
    expect(data.has(BACKUP_KEY)).toBe(false);
  });

  it('takes over state another tab saved instead of overwriting it', async () => {
    const data = stubBrowser({});
    const { useConsole } = await import('~/lib/console/store');
    const store = useConsole();
    store.loadDemo();
    const otherTab = data.get(STORAGE_KEY)!;
    store.reset();
    expect(store.sim.instances.length).toBe(0);
    onStorage!({ key: STORAGE_KEY, newValue: otherTab });
    expect(store.sim.instances.length).toBeGreaterThan(0);
  });

  it('reset also deletes the backup copy', async () => {
    const data = stubBrowser({ [STORAGE_KEY]: '{"version":2,"sim":"broken"}' });
    const { useConsole } = await import('~/lib/console/store');
    const store = useConsole();
    store.persist();
    expect(data.has(BACKUP_KEY)).toBe(true);
    store.reset();
    expect(data.has(BACKUP_KEY)).toBe(false);
  });

  it('only the tab with the lowest id ticks; the next one takes over when it stops', async () => {
    vi.useFakeTimers();
    let deliver: ((e: { data: number }) => void) | undefined;
    vi.stubGlobal(
      'BroadcastChannel',
      class {
        set onmessage(fn: typeof deliver) {
          deliver = fn;
        }
        postMessage() {}
      },
    );
    stubBrowser({}, false);
    const { useConsole } = await import('~/lib/console/store');
    const store = useConsole();
    const ms = store.prefs.tickMs;
    vi.advanceTimersByTime(ms);
    expect(store.sim.tick).toBe(1); // alone: ticks
    deliver!({ data: 2 }); // a tab with a higher id (ids are in [0, 1)) ticks too: this tab keeps ticking
    vi.advanceTimersByTime(ms);
    expect(store.sim.tick).toBe(2);
    deliver!({ data: -1 }); // a tab with a lower id is ticking: defer to it
    vi.advanceTimersByTime(ms);
    expect(store.sim.tick).toBe(2);
    vi.advanceTimersByTime(2 * ms); // it went quiet (closed or hidden): take over
    expect(store.sim.tick).toBeGreaterThan(2);
  });

  it('keeps the retired cost when another tab or an import replaces the state', async () => {
    const data = stubBrowser({});
    const { useConsole } = await import('~/lib/console/store');
    const store = useConsole();
    const saved = JSON.parse(store.exportJson());
    saved.sim.retiredCost = 123.45;
    expect(store.importJson(JSON.stringify(saved)).ok).toBe(true);
    expect(store.sim.retiredCost).toBe(123.45);
    expect(JSON.parse(data.get(STORAGE_KEY)!).sim.retiredCost).toBe(123.45);
  });
});
