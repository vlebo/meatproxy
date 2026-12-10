<script setup lang="ts">
import { url } from '~/lib/url';
import { computed, onMounted, ref, watch } from 'vue';
import type { InstanceFamily, InstanceType } from '~/types';

const props = defineProps<{
  instances: InstanceType[];
  families: { id: InstanceFamily; name: string }[];
}>();

type SortKey = 'price-asc' | 'price-desc' | 'name' | 'productivity' | 'caffeine';

const q = ref('');
const family = ref<InstanceFamily | 'all'>('all');
const sort = ref<SortKey>('price-asc');
const view = ref<'table' | 'grid'>('table');

// Filters are mirrored to the URL so results are shareable.
onMounted(() => {
  const p = new URLSearchParams(location.search);
  q.value = p.get('q') ?? '';
  const f = p.get('family');
  if (f && props.families.some((x) => x.id === f)) family.value = f as InstanceFamily;
  const s = p.get('sort') as SortKey | null;
  if (s && ['price-asc', 'price-desc', 'name', 'productivity', 'caffeine'].includes(s)) sort.value = s;
});
watch([q, family, sort], () => {
  const p = new URLSearchParams();
  if (q.value) p.set('q', q.value);
  if (family.value !== 'all') p.set('family', family.value);
  if (sort.value !== 'price-asc') p.set('sort', sort.value);
  history.replaceState(null, '', `${location.pathname}${p.size ? `?${p}` : ''}`);
});

const familyName = (id: InstanceFamily) => props.families.find((f) => f.id === id)?.name ?? id;

const results = computed(() => {
  const term = q.value.trim().toLowerCase();
  const list = props.instances.filter(
    (i) =>
      (family.value === 'all' || i.family === family.value) &&
      (!term || [i.id, i.name, i.description, i.os, ...i.recommendedWorkloads].some((s) => s.toLowerCase().includes(term))),
  );
  const by: Record<SortKey, (a: InstanceType, b: InstanceType) => number> = {
    'price-asc': (a, b) => a.hourlyPrice - b.hourlyPrice,
    'price-desc': (a, b) => b.hourlyPrice - a.hourlyPrice,
    name: (a, b) => a.name.localeCompare(b.name),
    productivity: (a, b) => b.productivity - a.productivity,
    caffeine: (a, b) => b.caffeineCupsPerDay - a.caffeineCupsPerDay,
  };
  return [...list].sort(by[sort.value]);
});

const price = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' });
const availClass = { available: 'bg-ok', limited: 'bg-warn', waitlist: 'bg-err' } as const;

function reset() {
  q.value = '';
  family.value = 'all';
  sort.value = 'price-asc';
}
</script>

<template>
  <div>
    <div class="panel grid gap-4 p-4 md:grid-cols-[1.5fr_1fr_1fr_auto] md:items-end">
      <label class="block">
        <span class="label">Search</span>
        <input
          v-model="q"
          type="search"
          class="field mt-1"
          placeholder="e.g. kubernetes, librarian, h3"
          data-testid="catalog-search"
        />
      </label>
      <label class="block">
        <span class="label">Family</span>
        <select v-model="family" class="field mt-1" data-testid="catalog-family">
          <option value="all">All families</option>
          <option v-for="f in families" :key="f.id" :value="f.id">{{ f.name }}</option>
        </select>
      </label>
      <label class="block">
        <span class="label">Sort by</span>
        <select v-model="sort" class="field mt-1" data-testid="catalog-sort">
          <option value="price-asc">Price: low to high</option>
          <option value="price-desc">Price: high to low</option>
          <option value="name">Name</option>
          <option value="productivity">Productivity</option>
          <option value="caffeine">Caffeine consumption</option>
        </select>
      </label>
      <div class="flex gap-2" role="group" aria-label="View">
        <button
          type="button"
          class="btn btn-sm"
          :aria-pressed="view === 'table'"
          :class="{ 'btn-primary': view === 'table' }"
          @click="view = 'table'"
        >
          Table
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :aria-pressed="view === 'grid'"
          :class="{ 'btn-primary': view === 'grid' }"
          @click="view = 'grid'"
        >
          Grid
        </button>
      </div>
    </div>

    <p class="mt-4 font-mono text-xs text-ink-2" aria-live="polite" data-testid="catalog-count">
      {{ results.length }} of {{ instances.length }} instance types
    </p>

    <div v-if="!results.length" class="panel mt-4 p-10 text-center">
      <p class="font-display text-2xl font-bold">No humans match.</p>
      <p class="mt-2 text-ink-2">The human you were looking for has gone for coffee.</p>
      <button type="button" class="btn btn-sm mt-5" @click="reset">Clear filters</button>
    </div>

    <div v-else-if="view === 'table'" class="table-wrap mt-4">
      <table class="spec-table" data-testid="catalog-table">
        <caption class="sr-only">
          Instance types
        </caption>
        <thead>
          <tr>
            <th scope="col">Instance</th>
            <th scope="col">Name</th>
            <th scope="col">Family</th>
            <th scope="col">Cores</th>
            <th scope="col">Productivity</th>
            <th scope="col">Coffee/day</th>
            <th scope="col">Hallucination</th>
            <th scope="col">Availability</th>
            <th scope="col" class="text-right">Price/hr</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="i in results" :key="i.id" data-testid="catalog-row">
            <td class="font-mono text-sm whitespace-nowrap">
              <a :href="url(`/instances/${i.id}`)" class="underline underline-offset-2">{{ i.id }}</a>
            </td>
            <td class="font-semibold whitespace-nowrap">{{ i.name }}</td>
            <td class="text-ink-2 whitespace-nowrap">{{ familyName(i.family) }}</td>
            <td class="font-mono">{{ i.cores }}</td>
            <td>
              <span class="flex items-center gap-2 font-mono text-xs">
                <span class="h-2 w-16 border border-line" aria-hidden="true"
                  ><span class="block h-full bg-ink" :style="{ width: `${i.productivity}%` }"
                /></span>
                {{ i.productivity }}
              </span>
            </td>
            <td class="font-mono">{{ i.caffeineCupsPerDay }}</td>
            <td class="font-mono">{{ i.hallucinationRate }}%</td>
            <td class="whitespace-nowrap">
              <span class="flex items-center gap-1.5 text-sm capitalize"
                ><span class="dot" :class="availClass[i.availability]" />{{ i.availability }}</span
              >
            </td>
            <td class="text-right font-mono font-bold whitespace-nowrap">{{ price(i.hourlyPrice) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <ul v-else class="mt-4 grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
      <li v-for="i in results" :key="i.id" class="panel flex flex-col p-5" data-testid="catalog-row">
        <p class="label">{{ familyName(i.family) }}</p>
        <h3 class="mt-2 text-2xl">
          <a :href="url(`/instances/${i.id}`)" class="hover:underline">{{ i.name }}</a>
        </h3>
        <p class="font-mono text-sm text-ink-2">{{ i.id }} · {{ i.os }}</p>
        <p class="mt-3 flex-1 text-sm text-ink-2">{{ i.description }}</p>
        <div class="mt-5 flex items-end justify-between">
          <span class="font-display text-2xl font-bold"
            >{{ price(i.hourlyPrice) }}<span class="font-mono text-xs font-normal text-ink-2">/hr</span></span
          >
          <a :href="url(`/console?type=${i.id}#provision`)" class="btn btn-sm">Provision</a>
        </div>
      </li>
    </ul>
  </div>
</template>
