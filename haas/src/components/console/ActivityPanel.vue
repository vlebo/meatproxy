<script setup lang="ts">
import { computed, ref } from 'vue';
import { useConsole } from '~/lib/console/store';
import type { LogLevel, LogType } from '~/lib/simulation/engine';
import { time } from './status';

const store = useConsole();
const level = ref<LogLevel | 'all'>('all');
const type = ref<LogType | 'all'>('all');
const instance = ref('all');
const TYPES: LogType[] = ['lifecycle', 'caffeine', 'meeting', 'workload', 'hr', 'cluster', 'nutrition'];

const sources = computed(() => [...new Set(store.sim.logs.map((l) => l.instanceId))].sort());
const rows = computed(() =>
  store.sim.logs
    .filter(
      (l) =>
        (level.value === 'all' || l.level === level.value) &&
        (type.value === 'all' || l.type === type.value) &&
        (instance.value === 'all' || l.instanceId === instance.value),
    )
    .slice(-200)
    .reverse(),
);
const tone = {
  INFO: 'text-[var(--mp-term-dim)]',
  WARN: 'text-[var(--mp-term-warn)]',
  ERROR: 'text-[var(--mp-term-err)]',
} as const;
</script>

<template>
  <section class="panel" aria-labelledby="act-h">
    <div class="panel-head">
      <h2 id="act-h" class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Activity log</h2>
      <span>{{ store.sim.logs.length }} entries (max 500)</span>
    </div>
    <div class="grid gap-3 border-b-2 border-line p-4 sm:grid-cols-3">
      <label class="block"
        ><span class="label">Severity</span>
        <select v-model="level" class="field mt-1" data-testid="log-level">
          <option value="all">All</option>
          <option>INFO</option>
          <option>WARN</option>
          <option>ERROR</option>
        </select>
      </label>
      <label class="block"
        ><span class="label">Event type</span>
        <select v-model="type" class="field mt-1">
          <option value="all">All</option>
          <option v-for="t in TYPES" :key="t" :value="t">{{ t }}</option>
        </select>
      </label>
      <label class="block"
        ><span class="label">Instance / cluster</span>
        <select v-model="instance" class="field mt-1">
          <option value="all">All</option>
          <option v-for="s in sources" :key="s" :value="s">{{ s }}</option>
        </select>
      </label>
    </div>
    <div class="term max-h-[32rem] overflow-y-auto p-4 text-xs" data-testid="activity-log">
      <p v-if="!rows.length" class="text-[var(--mp-term-dim)]">No matching events. Suspiciously quiet.</p>
      <p v-for="l in rows" :key="l.id" class="whitespace-pre-wrap">
        <span class="text-[var(--mp-term-dim)]">{{ time(l.t) }}</span> <span :class="tone[l.level]">{{ l.level.padEnd(5) }}</span>
        <span class="text-[var(--mp-term-accent)]">{{ l.instanceId }}</span> {{ l.msg }}
      </p>
    </div>
  </section>
</template>
