<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { benchCategories, competitors, overall, scores } from '~/data/benchmarks';

const selected = ref<string[]>(benchCategories.map((c) => c.id));
const sortBy = ref<'overall' | string>('overall');
const focus = ref<string | null>(null);
const copied = ref('');

onMounted(() => {
  const p = new URLSearchParams(location.search);
  const cats = p
    .get('cats')
    ?.split(',')
    .filter((c) => benchCategories.some((b) => b.id === c));
  if (cats?.length) selected.value = [...new Set(cats)];
  const s = p.get('sort');
  if (s && (s === 'overall' || benchCategories.some((b) => b.id === s))) sortBy.value = s;
  const f = p.get('competitor');
  if (f && competitors.some((c) => c.id === f)) focus.value = f;
});

const shareUrl = computed(() => {
  const p = new URLSearchParams();
  if (selected.value.length !== benchCategories.length) p.set('cats', selected.value.join(','));
  if (sortBy.value !== 'overall') p.set('sort', sortBy.value);
  if (focus.value) p.set('competitor', focus.value);
  return `${typeof location === 'undefined' ? '' : location.origin + location.pathname}${p.size ? `?${p}` : ''}`;
});
watch(shareUrl, (u) => history.replaceState(null, '', u));

const rows = computed(() =>
  competitors
    .map((c) => ({
      c,
      sortScore: sortBy.value === 'overall' ? overall(c.id, selected.value) : (scores[c.id]?.[sortBy.value] ?? 0),
    }))
    .sort((a, b) => b.sortScore - a.sortScore),
);
const focused = computed(() => competitors.find((c) => c.id === focus.value) ?? null);

function toggleAll(on: boolean) {
  selected.value = on ? benchCategories.map((c) => c.id) : [];
}
async function share() {
  try {
    await navigator.clipboard.writeText(shareUrl.value);
    copied.value = 'Link copied.';
  } catch {
    copied.value = shareUrl.value;
  }
}
</script>

<template>
  <div class="grid gap-6 xl:grid-cols-[18rem_1fr]" data-testid="leaderboard">
    <fieldset class="panel self-start p-4">
      <legend class="sr-only">Categories</legend>
      <p class="label">Categories ({{ selected.length }}/{{ benchCategories.length }})</p>
      <div class="mt-2 flex gap-2">
        <button type="button" class="btn btn-sm" @click="toggleAll(true)">All</button>
        <button type="button" class="btn btn-sm" @click="toggleAll(false)">None</button>
      </div>
      <ul class="mt-3 space-y-1.5">
        <li v-for="c in benchCategories" :key="c.id">
          <label class="flex items-center gap-2 text-sm"
            ><input v-model="selected" type="checkbox" :value="c.id" class="h-4 w-4" :data-testid="`cat-${c.id}`" />
            {{ c.name }}</label
          >
        </li>
      </ul>
    </fieldset>

    <div class="space-y-6">
      <div class="panel flex flex-wrap items-end gap-4 p-4">
        <label class="block min-w-56 flex-1">
          <span class="label">Rank by</span>
          <select v-model="sortBy" class="field mt-1" data-testid="bench-sort">
            <option value="overall">Overall (selected categories)</option>
            <option v-for="c in benchCategories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </label>
        <button type="button" class="btn btn-sm" @click="share">Share these results</button>
        <span class="font-mono text-xs" aria-live="polite">{{ copied }}</span>
      </div>

      <div class="table-wrap">
        <table class="spec-table" data-testid="bench-table">
          <caption class="sr-only">
            MeatBench leaderboard
          </caption>
          <thead>
            <tr>
              <th scope="col">#</th>
              <th scope="col">Competitor</th>
              <th scope="col" class="w-1/2">Score</th>
              <th scope="col"><span class="sr-only">Profile</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in rows" :key="r.c.id" data-testid="bench-row">
              <td class="font-mono">{{ i + 1 }}</td>
              <th scope="row" class="whitespace-nowrap font-semibold">
                {{ r.c.name }} <span class="tag ml-1 !text-[0.6rem]">{{ r.c.kind }}</span>
              </th>
              <td>
                <div class="flex items-center gap-3 font-mono text-sm">
                  <span class="h-4 flex-1 border-2 border-line" aria-hidden="true">
                    <span
                      class="block h-full transition-[width] duration-300"
                      :class="r.c.kind === 'biological' ? 'bg-accent' : 'bg-ink-2'"
                      :style="{ width: `${r.sortScore}%` }"
                    />
                  </span>
                  <span class="w-12 text-right" :data-testid="`score-${r.c.id}`">{{ r.sortScore }}</span>
                </div>
              </td>
              <td>
                <button
                  type="button"
                  class="btn btn-sm"
                  :aria-pressed="focus === r.c.id"
                  @click="focus = focus === r.c.id ? null : r.c.id"
                >
                  Profile
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <section v-if="focused" class="panel" aria-live="polite" data-testid="bench-profile">
        <div class="panel-head">
          <span>Competitor profile</span><button type="button" class="underline" @click="focus = null">Close</button>
        </div>
        <div class="grid gap-6 p-5 md:grid-cols-[1fr_1.4fr]">
          <div>
            <h3 class="text-2xl">{{ focused.name }}</h3>
            <p class="mt-1 font-mono text-xs uppercase text-ink-2">{{ focused.kind }}</p>
            <p class="mt-3">{{ focused.profile }}</p>
            <p class="mt-3 text-sm text-ink-2">{{ focused.notes }}</p>
          </div>
          <ul class="space-y-1.5">
            <li
              v-for="c in benchCategories"
              :key="c.id"
              class="grid grid-cols-[11rem_1fr_2.5rem] items-center gap-2 font-mono text-xs"
            >
              <span class="truncate text-ink-2">{{ c.name }}</span>
              <span class="h-2.5 border border-line"
                ><span class="block h-full bg-ink" :style="{ width: `${scores[focused.id]?.[c.id] ?? 0}%` }"
              /></span>
              <span class="text-right">{{ scores[focused.id]?.[c.id] }}</span>
            </li>
          </ul>
        </div>
      </section>
    </div>
  </div>
</template>
