<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { useConsole } from '~/lib/console/store';
import { accruedCost, hourlyRate, overview, totalAccrued as accruedTotal } from '~/lib/simulation/engine';
import { STATUS_LABEL, isActive } from '~/lib/simulation/machine';
import Terminal from '~/components/terminal/Terminal.vue';
import InstancesPanel from './InstancesPanel.vue';
import ClustersPanel from './ClustersPanel.vue';
import ActivityPanel from './ActivityPanel.vue';
import { statusTone, time, usd } from './status';

const TABS = ['overview', 'instances', 'clusters', 'activity', 'billing', 'terminal'] as const;
type Tab = (typeof TABS)[number];

const store = useConsole();
const tab = ref<Tab>('overview');
const msg = ref('');
const fileInput = ref<HTMLInputElement>();

function fromHash() {
  const h = location.hash.slice(1);
  if (h === 'provision') {
    tab.value = 'instances';
    requestAnimationFrame(() => document.getElementById('provision')?.scrollIntoView());
  } else if ((TABS as readonly string[]).includes(h)) tab.value = h as Tab;
}
onMounted(() => {
  fromHash();
  addEventListener('hashchange', fromHash);
});
onUnmounted(() => removeEventListener('hashchange', fromHash));
function go(t: Tab) {
  tab.value = t;
  history.replaceState(null, '', `${location.pathname}${location.search}#${t}`);
}

const o = computed(() => overview(store.sim));
const recent = computed(() => store.sim.logs.slice(-8).reverse());
const billing = computed(() =>
  store.sim.instances.map((i) => ({ i, rate: hourlyRate(i), accrued: accruedCost(i) })).sort((a, b) => b.accrued - a.accrued),
);
const totalAccrued = computed(() => accruedTotal(store.sim));

function exportState() {
  const blob = new Blob([store.exportJson()], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `meatproxy-state-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
  msg.value = 'State exported.';
}
async function importState(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0];
  if (!f) return;
  if (f.size > 2_000_000) {
    // Check before reading: f.text() on a huge file can freeze the tab before importJson's own limit runs.
    msg.value = 'Import failed: File too large (max 2 MB).';
    (e.target as HTMLInputElement).value = '';
    return;
  }
  const r = store.importJson(await f.text());
  msg.value = r.ok ? 'State imported.' : `Import failed: ${r.error}`;
  (e.target as HTMLInputElement).value = '';
}
function reset() {
  if (!confirm('Reset the simulation? All fictional humans will be released back into the wild.')) return;
  store.reset();
  msg.value = 'Simulation reset.';
}
function demo() {
  store.loadDemo();
  msg.value = 'Demonstration environment loaded.';
  go('overview');
}
const tiles = computed(() => [
  ['Total instances', o.value.total, 'tile-total'],
  ['Running', o.value.running, 'tile-running'],
  ['Sleeping', o.value.sleeping, 'tile-sleeping'],
  ['In meetings', o.value.meeting, 'tile-meeting'],
  ['Avg productivity', `${o.value.avgProductivity}%`, 'tile-prod'],
  ['Avg caffeine', `${o.value.avgCaffeine}%`, 'tile-caffeine'],
  ['Est. monthly spend', usd(o.value.monthly), 'tile-spend'],
  ['Active incidents', o.value.incidents, 'tile-incidents'],
  ['Cluster morale', `${o.value.morale}%`, 'tile-morale'],
]);
</script>

<template>
  <div class="grid min-h-[calc(100vh-6rem)] lg:grid-cols-[14rem_1fr]" data-testid="console">
    <nav class="border-b-2 border-line bg-surface lg:border-b-0 lg:border-r-2" aria-label="Console">
      <div class="hidden border-b-2 border-line p-4 lg:block">
        <p class="label">MeatProxy Console</p>
        <p class="mt-1 font-mono text-xs">
          project: default · {{ store.sim.instances.filter((i) => isActive(i.status)).length }}/100
        </p>
      </div>
      <ul class="flex overflow-x-auto lg:block lg:p-2" role="tablist" aria-orientation="vertical">
        <li v-for="t in TABS" :key="t" role="presentation">
          <button
            type="button"
            role="tab"
            :aria-selected="tab === t"
            :data-testid="`tab-${t}`"
            class="w-full whitespace-nowrap px-4 py-3 text-left font-mono text-sm uppercase tracking-wide hover:bg-bg-2 aria-selected:bg-ink aria-selected:text-bg"
            @click="go(t)"
          >
            {{ t }}
          </button>
        </li>
      </ul>
    </nav>

    <div class="min-w-0">
      <div class="flex flex-wrap items-center gap-2 border-b-2 border-line bg-bg-2 px-4 py-2 font-mono text-xs">
        <span class="flex items-center gap-2">
          <span class="dot" :class="store.prefs.paused ? 'bg-warn' : 'bg-ok'" />
          sim {{ store.prefs.paused ? 'paused' : 'running' }} · tick {{ store.sim.tick }} (1 tick = 5 sim-min)
        </span>
        <span class="ml-auto flex flex-wrap gap-2">
          <button type="button" class="btn btn-sm" data-testid="sim-toggle" @click="store.prefs.paused = !store.prefs.paused">
            {{ store.prefs.paused ? 'Resume' : 'Pause' }}
          </button>
          <button type="button" class="btn btn-sm" data-testid="sim-step" @click="store.step()">Step</button>
          <label class="sr-only" for="speed">Simulation speed</label>
          <select id="speed" v-model.number="store.prefs.tickMs" class="field !min-h-8 !w-auto !py-0 !text-xs">
            <option :value="1000">fast</option>
            <option :value="3000">normal</option>
            <option :value="10000">slow</option>
          </select>
          <button type="button" class="btn btn-sm" data-testid="sim-demo" @click="demo">Load demo</button>
          <button type="button" class="btn btn-sm" @click="exportState">Export</button>
          <button type="button" class="btn btn-sm" @click="fileInput?.click()">Import</button>
          <input
            ref="fileInput"
            type="file"
            accept="application/json,.json"
            class="hidden"
            data-testid="sim-import"
            @change="importState"
          />
          <button type="button" class="btn btn-sm" data-testid="sim-reset" @click="reset">Reset</button>
        </span>
      </div>
      <p
        v-if="store.notice.value || msg"
        class="border-b-2 border-line bg-accent px-4 py-2 font-mono text-xs text-on-accent"
        role="status"
      >
        {{ msg || store.notice.value }}
      </p>

      <div class="p-4 md:p-6" role="tabpanel">
        <section v-if="tab === 'overview'" aria-label="Overview" class="space-y-6">
          <dl class="grid grid-cols-2 border-l-2 border-t-2 border-line sm:grid-cols-3 xl:grid-cols-5">
            <div v-for="[k, v, id] in tiles" :key="k" class="border-b-2 border-r-2 border-line bg-surface p-4">
              <dt class="label">{{ k }}</dt>
              <dd class="mt-2 font-display text-3xl font-bold" :data-testid="id">{{ v }}</dd>
            </div>
          </dl>
          <div v-if="!o.total" class="panel p-8">
            <p class="font-display text-2xl font-bold">No humans provisioned.</p>
            <p class="mt-2 text-ink-2">Your infrastructure is currently 100% artificial.</p>
            <div class="mt-5 flex flex-wrap gap-3">
              <button type="button" class="btn btn-primary" @click="go('instances')">Provision Meat</button>
              <button type="button" class="btn" @click="demo">Load demonstration environment</button>
            </div>
          </div>
          <div class="grid gap-6 xl:grid-cols-2">
            <section class="panel">
              <h2 class="panel-head !font-mono !text-[0.72rem] !font-medium">Fleet</h2>
              <ul class="divide-y divide-line/30">
                <li
                  v-for="i in store.sim.instances.filter((x) => isActive(x.status)).slice(0, 10)"
                  :key="i.id"
                  class="flex items-center justify-between gap-3 px-4 py-2 text-sm"
                >
                  <span class="truncate"
                    ><span class="font-mono text-xs">{{ i.id }}</span> {{ i.name }}</span
                  >
                  <span class="flex items-center gap-1.5 whitespace-nowrap"
                    ><span class="dot" :class="statusTone[i.status]" />{{ STATUS_LABEL[i.status] }}</span
                  >
                </li>
                <li v-if="!o.total" class="px-4 py-3 text-sm text-ink-2">Empty.</li>
              </ul>
            </section>
            <section class="panel">
              <h2 class="panel-head !font-mono !text-[0.72rem] !font-medium">Recent activity</h2>
              <div class="term p-4 text-xs">
                <p v-for="l in recent" :key="l.id" class="truncate">
                  <span class="text-[var(--mp-term-dim)]">{{ time(l.t) }}</span> {{ l.level }} {{ l.instanceId }} {{ l.msg }}
                </p>
                <p v-if="!recent.length" class="text-[var(--mp-term-dim)]">Nothing has happened yet. Enjoy it.</p>
              </div>
            </section>
          </div>
        </section>

        <InstancesPanel v-else-if="tab === 'instances'" />
        <ClustersPanel v-else-if="tab === 'clusters'" />
        <ActivityPanel v-else-if="tab === 'activity'" />

        <section v-else-if="tab === 'billing'" aria-label="Billing" class="space-y-6">
          <div class="grid gap-6 md:grid-cols-2">
            <div class="panel p-5">
              <p class="label">Accrued (simulated uptime)</p>
              <p class="mt-2 font-display text-4xl font-bold" data-testid="billing-accrued">{{ usd(totalAccrued) }}</p>
            </div>
            <div class="panel p-5">
              <p class="label">Monthly estimate (8h × 21 days)</p>
              <p class="mt-2 font-display text-4xl font-bold">{{ usd(o.monthly) }}</p>
            </div>
          </div>
          <p class="hazard p-1">
            <span class="block bg-surface px-4 py-3 font-mono text-sm"
              >No money has changed hands. Unlike most cloud providers, we consider this a feature.</span
            >
          </p>
          <div class="table-wrap">
            <table class="spec-table">
              <thead>
                <tr>
                  <th scope="col">Instance</th>
                  <th scope="col">Type</th>
                  <th scope="col">Region</th>
                  <th scope="col">Status</th>
                  <th scope="col" class="text-right">Rate/h</th>
                  <th scope="col" class="text-right">Accrued</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="b in billing" :key="b.i.id">
                  <td class="font-mono text-xs">{{ b.i.id }}</td>
                  <td class="font-mono text-xs">{{ b.i.type }}</td>
                  <td class="font-mono text-xs">{{ b.i.region }}</td>
                  <td>{{ STATUS_LABEL[b.i.status] }}</td>
                  <td class="text-right font-mono">{{ usd(b.rate) }}</td>
                  <td class="text-right font-mono">{{ usd(b.accrued) }}</td>
                </tr>
                <tr v-if="store.sim.retiredCost > 0">
                  <td colspan="5" class="text-ink-2">Instances removed from the list (oldest decommissioned)</td>
                  <td class="text-right font-mono">{{ usd(store.sim.retiredCost) }}</td>
                </tr>
                <tr v-if="!billing.length">
                  <td colspan="6" class="text-ink-2">Nothing to bill. Your finance team is suspicious.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <section v-else aria-label="Terminal">
          <Terminal height="30rem" />
        </section>
      </div>
    </div>
  </div>
</template>
