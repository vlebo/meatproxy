<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { families, instanceById } from '~/data/instances';
import { provisionableRegions } from '~/data/regions';
import { useConsole } from '~/lib/console/store';
import { clusterMembers, managementOverhead, monthlyEstimate } from '~/lib/simulation/engine';
import type { InstanceFamily } from '~/types';
import { usd } from './status';

const store = useConsole();
const form = reactive({
  name: '',
  region: 'eu-west-pub-1',
  family: 'general' as InstanceFamily,
  desired: 3,
  autoscaling: true,
  min: 1,
  max: 6,
  threshold: 40,
});
const msg = ref('');

const rows = computed(() =>
  store.sim.clusters.map((c) => {
    const members = clusterMembers(store.sim, c.id);
    const n = members.length;
    const avgProd = n ? Math.round(members.reduce((s, i) => s + i.metrics.productivity, 0) / n) : 0;
    const coffee = members.reduce((s, i) => s + (instanceById(i.type)?.caffeineCupsPerDay ?? 0), 0);
    const health = n === 0 ? 'Down' : n < c.desired ? 'Degraded' : avgProd < c.threshold ? 'Underperforming' : 'Healthy';
    return { c, n, avgProd, coffee, health, cost: monthlyEstimate(members), overhead: managementOverhead(n) };
  }),
);

function create() {
  const r = store.createCluster({ ...form, name: form.name || 'meat-cluster' });
  msg.value = r.message;
  if (r.ok) form.name = '';
}
const healthTone = (h: string) => (h === 'Healthy' ? 'bg-ok' : h === 'Down' ? 'bg-err' : 'bg-warn');
</script>

<template>
  <div class="space-y-6">
    <form class="panel" data-testid="cluster-form" @submit.prevent="create">
      <div class="panel-head">
        <h2 class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Create meat cluster</h2>
      </div>
      <div class="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-4">
        <label class="block"
          ><span class="label">Name</span
          ><input v-model="form.name" class="field mt-1" maxlength="40" placeholder="three-daves" data-testid="cl-name"
        /></label>
        <label class="block">
          <span class="label">Region</span>
          <select v-model="form.region" class="field mt-1">
            <option v-for="r in provisionableRegions" :key="r.id" :value="r.id">{{ r.id }}</option>
          </select>
        </label>
        <label class="block">
          <span class="label">Instance family</span>
          <select v-model="form.family" class="field mt-1">
            <option v-for="f in families" :key="f.id" :value="f.id">{{ f.name }}</option>
          </select>
        </label>
        <label class="block"
          ><span class="label">Desired replicas</span
          ><input v-model.number="form.desired" type="number" min="0" max="10" class="field mt-1" data-testid="cl-desired"
        /></label>
        <label class="block"
          ><span class="label">Min replicas</span
          ><input v-model.number="form.min" type="number" min="0" max="10" class="field mt-1"
        /></label>
        <label class="block"
          ><span class="label">Max replicas</span
          ><input v-model.number="form.max" type="number" min="0" max="10" class="field mt-1"
        /></label>
        <label class="block"
          ><span class="label">Productivity threshold (%)</span
          ><input v-model.number="form.threshold" type="number" min="0" max="100" class="field mt-1"
        /></label>
        <label class="flex items-end gap-2 pb-2 font-mono text-sm"
          ><input v-model="form.autoscaling" type="checkbox" class="h-4 w-4" /> Autoscaling enabled</label
        >
      </div>
      <div class="flex flex-wrap items-center gap-4 border-t-2 border-line p-4">
        <button type="submit" class="btn btn-primary" data-testid="cl-submit">Create cluster</button>
        <p class="font-mono text-sm" aria-live="polite">{{ msg }}</p>
      </div>
    </form>

    <p v-if="!rows.length" class="panel p-6 text-ink-2">
      No clusters. A cluster is a group of humans that coordinate by scheduling meetings with each other.
    </p>
    <div class="grid gap-6 lg:grid-cols-2">
      <article v-for="r in rows" :key="r.c.id" class="panel" data-testid="cluster-card">
        <div class="panel-head">
          <span>{{ r.c.id }}</span>
          <span class="flex items-center gap-1.5"><span class="dot" :class="healthTone(r.health)" />{{ r.health }}</span>
        </div>
        <div class="p-5">
          <h3 class="font-display text-2xl font-bold">{{ r.c.name }}</h3>
          <p class="font-mono text-xs text-ink-2">
            {{ r.c.region }} · {{ r.c.family }} · autoscaling
            {{ r.c.autoscaling ? `on (${r.c.min}–${r.c.max}, <${r.c.threshold}%)` : 'off' }}
          </p>
          <dl class="mt-4 grid grid-cols-2 gap-3 font-mono text-xs sm:grid-cols-3">
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">REPLICAS</dt>
              <dd class="text-lg font-bold" data-testid="cluster-replicas">{{ r.n }}/{{ r.c.desired }}</dd>
            </div>
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">AVG PROD.</dt>
              <dd class="text-lg font-bold">{{ r.avgProd }}%</dd>
            </div>
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">COFFEE</dt>
              <dd class="text-lg font-bold">{{ r.coffee }}/day</dd>
            </div>
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">MONTHLY</dt>
              <dd class="text-lg font-bold">{{ usd(r.cost) }}</dd>
            </div>
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">MGMT OVERHEAD</dt>
              <dd class="text-lg font-bold">{{ r.overhead }}%</dd>
            </div>
            <div class="border-2 border-line p-2">
              <dt class="text-ink-2">COMM. PATHS</dt>
              <dd class="text-lg font-bold">{{ (r.n * (r.n - 1)) / 2 }}</dd>
            </div>
          </dl>
          <p v-if="r.n > 5" class="mt-4 border-l-4 border-warn bg-bg-2 px-3 py-2 text-sm">
            Adding more humans to a late project has made the project later.
          </p>
          <button type="button" class="btn btn-sm mt-4" @click="msg = store.deleteCluster(r.c.id).message">Delete cluster</button>
        </div>
      </article>
    </div>
  </div>
</template>
