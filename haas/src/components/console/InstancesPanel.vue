<script setup lang="ts">
import { computed, ref } from 'vue';
import { useConsole } from '~/lib/console/store';
import { hourlyRate, TICK_MINUTES } from '~/lib/simulation/engine';
import { ACTION_LABEL, availableActions, isActive, STATUS_LABEL, type InstanceAction } from '~/lib/simulation/machine';
import MetricBar from './MetricBar.vue';
import ProvisionForm from './ProvisionForm.vue';
import { statusTone, usd } from './status';

const store = useConsole();
const selectedId = ref<string | null>(null);
const showTerminated = ref(false);
const flash = ref('');

const list = computed(() =>
  store.sim.instances
    .filter((i) => showTerminated.value || isActive(i.status))
    .slice()
    .reverse(),
);
const selected = computed(() => store.sim.instances.find((i) => i.id === selectedId.value) ?? null);
const actions = computed(() => (selected.value ? availableActions(selected.value.status) : []));

function run(a: InstanceAction) {
  if (!selected.value) return;
  if (a === 'decommission' && !confirm(`Decommission ${selected.value.id}? A farewell cake will be served.`)) return;
  flash.value = store.act(selected.value.id, a).message;
}
function doClone() {
  if (!selected.value) return;
  const r = store.clone(selected.value.id);
  flash.value = r.message;
  if (r.ok && r.instance) selectedId.value = r.instance.id;
}
const uptime = (ticks: number) => {
  const m = ticks * TICK_MINUTES;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
};
</script>

<template>
  <div class="space-y-6">
    <ProvisionForm @done="(id) => (selectedId = id)" />

    <div class="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
      <section class="panel" aria-labelledby="inst-h">
        <div class="panel-head">
          <h2 id="inst-h" class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Instances ({{ list.length }})</h2>
          <label class="flex items-center gap-2 normal-case"
            ><input v-model="showTerminated" type="checkbox" /> show terminated</label
          >
        </div>
        <p v-if="!list.length" class="p-6 text-ink-2">No instances yet. Provision one above, or load the demo environment.</p>
        <div v-else class="overflow-x-auto">
          <table class="spec-table" data-testid="instances-table">
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Name</th>
                <th scope="col">Type</th>
                <th scope="col">Status</th>
                <th scope="col">Prod.</th>
                <th scope="col">Caff.</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="i in list"
                :key="i.id"
                class="cursor-pointer hover:bg-bg-2"
                :class="{ '!bg-accent !text-on-accent': i.id === selectedId }"
                data-testid="instance-row"
                @click="selectedId = i.id"
              >
                <td class="font-mono text-xs whitespace-nowrap">
                  <button type="button" class="underline" :aria-label="`Select ${i.id}`" @click.stop="selectedId = i.id">
                    {{ i.id }}
                  </button>
                </td>
                <td class="max-w-[10rem] truncate">{{ i.name }}</td>
                <td class="font-mono text-xs">{{ i.type }}</td>
                <td class="whitespace-nowrap">
                  <span class="flex items-center gap-1.5 text-sm"
                    ><span class="dot" :class="statusTone[i.status]" />{{ STATUS_LABEL[i.status] }}</span
                  >
                </td>
                <td class="font-mono text-xs">{{ Math.round(i.metrics.productivity) }}%</td>
                <td class="font-mono text-xs">{{ Math.round(i.metrics.caffeine) }}%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel self-start xl:sticky xl:top-24" aria-labelledby="detail-h" data-testid="instance-detail">
        <div class="panel-head">
          <h2 id="detail-h" class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Instance detail</h2>
        </div>
        <p v-if="!selected" class="p-6 text-ink-2">Select an instance to inspect and operate it.</p>
        <div v-else class="p-5">
          <p class="font-mono text-xs text-ink-2">{{ selected.id }} · {{ selected.type }} · {{ selected.region }}</p>
          <p class="mt-1 font-display text-2xl font-bold">{{ selected.name }}</p>
          <p class="mt-2 flex items-center gap-2 font-mono text-sm" data-testid="detail-status">
            <span class="dot" :class="statusTone[selected.status]" />{{ STATUS_LABEL[selected.status] }}
          </p>
          <dl class="mt-3 grid grid-cols-2 gap-1 font-mono text-xs text-ink-2">
            <dt>Uptime</dt>
            <dd>{{ uptime(selected.uptimeTicks) }}</dd>
            <dt>Rate</dt>
            <dd>{{ usd(hourlyRate(selected)) }}/h</dd>
            <dt>Motivation src</dt>
            <dd class="capitalize">{{ selected.config.motivation }}</dd>
            <dt>Workload</dt>
            <dd>{{ Math.round(selected.workload) }}%</dd>
            <dt>Tags</dt>
            <dd>{{ selected.tags.join(', ') || '—' }}</dd>
          </dl>
          <div class="mt-5 space-y-2">
            <MetricBar label="Brain util." :value="selected.metrics.brain" invert />
            <MetricBar label="Memory util." :value="selected.metrics.memory" invert />
            <MetricBar label="Caffeine" :value="selected.metrics.caffeine" />
            <MetricBar label="Motivation" :value="selected.metrics.motivation" />
            <MetricBar label="Productivity" :value="selected.metrics.productivity" />
            <MetricBar label="Energy" :value="selected.metrics.energy" />
            <MetricBar label="Stress" :value="selected.metrics.stress" invert />
            <MetricBar label="Hunger" :value="selected.metrics.hunger" invert />
            <MetricBar label="Meeting load" :value="selected.metrics.meetingLoad" invert />
            <MetricBar label="Mood" :value="selected.metrics.mood" />
          </div>
          <div class="mt-5 flex flex-wrap gap-2" role="group" aria-label="Instance actions">
            <button v-for="a in actions" :key="a" type="button" class="btn btn-sm" :data-testid="`action-${a}`" @click="run(a)">
              {{ ACTION_LABEL[a] }}
            </button>
            <button type="button" class="btn btn-sm" data-testid="action-clone" @click="doClone">Clone configuration</button>
          </div>
          <p class="mt-3 min-h-5 font-mono text-xs" aria-live="polite" data-testid="action-result">{{ flash }}</p>
        </div>
      </section>
    </div>
  </div>
</template>
