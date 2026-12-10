<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { instances } from '~/data/instances';
import { provisionableRegions } from '~/data/regions';
import { useConsole } from '~/lib/console/store';
import { MOTIVATION_SOURCES, type MotivationSource } from '~/lib/simulation/engine';

const emit = defineEmits<{ done: [id: string] }>();
const store = useConsole();

const STEPS = [
  'Allocating biological resources...',
  'Locating available meat...',
  'Negotiating compensation...',
  'Initializing consciousness...',
  'Applying corporate policies...',
  'Injecting caffeine...',
  'Waiting for onboarding...',
];

const form = reactive({
  name: '',
  type: 'h2.standard',
  region: 'eu-west-pub-1',
  replicas: 1,
  caffeine: true,
  remote: false,
  meetings: true,
  motivation: 'coffee' as MotivationSource,
  tags: '',
});
const log = ref<string[]>([]);
const busy = ref(false);
const error = ref('');

onMounted(() => {
  const t = new URLSearchParams(location.search).get('type');
  if (t && instances.some((i) => i.id === t)) form.type = t;
});

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function submit() {
  error.value = '';
  form.replicas = Math.max(1, Math.min(10, Math.floor(Number(form.replicas) || 1)));
  busy.value = true;
  log.value = [];
  const fast = matchMedia('(prefers-reduced-motion: reduce)').matches;
  for (const s of STEPS) {
    log.value.push(s);
    if (!fast) await wait(320);
  }
  const r = store.provision({
    name: form.name,
    type: form.type,
    region: form.region,
    replicas: form.replicas,
    caffeine: form.caffeine,
    remote: form.remote,
    meetings: form.meetings,
    motivation: form.motivation,
    tags: form.tags
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean),
  });
  busy.value = false;
  if (!r.ok) {
    log.value.push(`ERROR: ${r.message}`);
    error.value = r.message;
    return;
  }
  log.value.push(`Instance provisioned. ${r.created.map((c) => c.id).join(', ')}`);
  if (form.remote) log.value.push('WARNING: Human has requested remote work.');
  form.name = '';
  emit('done', r.created[0]!.id);
}
</script>

<template>
  <form id="provision" class="panel scroll-mt-24" data-testid="provision-form" @submit.prevent="submit">
    <div class="panel-head">
      <h2 class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Provision instance</h2>
      <span>Fictional</span>
    </div>
    <div class="grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-3">
      <label class="block">
        <span class="label">Instance name</span>
        <input v-model="form.name" class="field mt-1" maxlength="40" placeholder="e.g. prod-firefighter" data-testid="pv-name" />
      </label>
      <label class="block">
        <span class="label">Instance type</span>
        <select v-model="form.type" class="field mt-1" data-testid="pv-type">
          <option v-for="i in instances" :key="i.id" :value="i.id">{{ i.id }} · {{ i.name }}</option>
        </select>
      </label>
      <label class="block">
        <span class="label">Region</span>
        <select v-model="form.region" class="field mt-1" data-testid="pv-region">
          <option v-for="r in provisionableRegions" :key="r.id" :value="r.id">{{ r.id }}</option>
          <option value="moon-1">moon-1 (planned)</option>
        </select>
      </label>
      <label class="block">
        <span class="label">Replicas (1–10)</span>
        <input
          v-model.number="form.replicas"
          type="number"
          min="1"
          max="10"
          step="1"
          class="field mt-1"
          data-testid="pv-replicas"
        />
      </label>
      <label class="block">
        <span class="label">Motivation source</span>
        <select v-model="form.motivation" class="field mt-1" data-testid="pv-motivation">
          <option v-for="m in MOTIVATION_SOURCES" :key="m" :value="m" class="capitalize">
            {{ m[0]!.toUpperCase() + m.slice(1) }}
          </option>
        </select>
      </label>
      <label class="block">
        <span class="label">Tags (comma separated)</span>
        <input v-model="form.tags" class="field mt-1" maxlength="120" placeholder="prod, team-a" />
      </label>
      <fieldset class="flex flex-wrap gap-x-6 gap-y-2 sm:col-span-2 xl:col-span-3">
        <legend class="sr-only">Options</legend>
        <label class="flex items-center gap-2 font-mono text-sm"
          ><input v-model="form.caffeine" type="checkbox" class="h-4 w-4" /> Caffeine enabled</label
        >
        <label class="flex items-center gap-2 font-mono text-sm"
          ><input v-model="form.remote" type="checkbox" class="h-4 w-4" /> Remote work</label
        >
        <label class="flex items-center gap-2 font-mono text-sm"
          ><input v-model="form.meetings" type="checkbox" class="h-4 w-4" /> Meetings enabled</label
        >
      </fieldset>
    </div>
    <div class="flex flex-wrap items-center gap-4 border-t-2 border-line p-4">
      <button type="submit" class="btn btn-primary" :disabled="busy" data-testid="pv-submit">
        {{ busy ? 'Provisioning…' : 'Provision Meat' }}
      </button>
      <p v-if="error" class="font-mono text-sm text-err" role="alert">{{ error }}</p>
    </div>
    <pre
      v-if="log.length"
      class="term m-0 max-h-60 overflow-auto border-t-2 border-line p-4 text-xs"
      aria-live="polite"
      data-testid="pv-log"
      >{{ log.join('\n') }}</pre>
  </form>
</template>
