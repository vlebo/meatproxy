<script setup lang="ts">
import { BASE } from '~/lib/url';
import { computed, onMounted, ref } from 'vue';

interface Preset {
  method: 'GET' | 'POST';
  path: string;
  body?: string;
  label: string;
}

const presets: Preset[] = [
  { method: 'GET', path: BASE + '/api/v1', label: 'API information' },
  { method: 'GET', path: BASE + '/api/v1/health', label: 'Service health' },
  { method: 'GET', path: BASE + '/api/v1/instances', label: 'Instance catalog' },
  { method: 'GET', path: BASE + '/api/v1/instances/h3.devops', label: 'Instance specification' },
  { method: 'GET', path: BASE + '/api/v1/regions', label: 'Regions' },
  { method: 'GET', path: BASE + '/api/v1/pricing', label: 'Pricing' },
  { method: 'GET', path: BASE + '/api/v1/benchmarks', label: 'Benchmarks' },
  { method: 'GET', path: BASE + '/api/v1/status', label: 'Status' },
  {
    method: 'POST',
    path: BASE + '/api/v1/humans',
    label: 'Provision a human',
    body: JSON.stringify({ instance_type: 'h3.devops', region: 'eu-west-pub-1', caffeine_enabled: true }, null, 2),
  },
  {
    method: 'POST',
    path: BASE + '/api/v1/humans/meat_8f92a/coffee',
    label: 'Refuel',
    body: JSON.stringify({ cups: 2, type: 'espresso' }, null, 2),
  },
  {
    method: 'POST',
    path: BASE + '/api/v1/humans/meat_8f92a/sleep',
    label: 'Maintenance',
    body: JSON.stringify({ hours: 8 }, null, 2),
  },
  {
    method: 'POST',
    path: BASE + '/api/v1/humans/meat_8f92a/meeting',
    label: 'Meeting',
    body: JSON.stringify({ topic: 'Quick sync', minutes: 60 }, null, 2),
  },
  { method: 'GET', path: BASE + '/api/v1/errors/418', label: 'Error description' },
  { method: 'GET', path: BASE + '/api/v1/fortune', label: 'Corporate excuse' },
];

const method = ref<'GET' | 'POST'>('GET');
const path = ref(BASE + '/api/v1/health');
const body = ref('');
const loading = ref(false);
const res = ref<{ status: number; statusText: string; ms: number; headers: [string, string][]; body: string } | null>(null);
const err = ref('');

// Origin is set after mount so server and client render the same markup.
const origin = ref('https://meatproxy.space');
onMounted(() => (origin.value = location.origin));

function load(p: Preset) {
  method.value = p.method;
  path.value = p.path;
  body.value = p.body ?? '';
  res.value = null;
}

const curl = computed(() => {
  const url = `${origin.value}${path.value}`;
  // Single-quote for the shell: a ' in the body or & in the URL must not break the copied command.
  const q = (s: string) => `'${s.replace(/'/g, `'\\''`)}'`;
  if (method.value === 'GET') return `curl ${q(url)}`;
  return `curl -X POST ${q(url)} \\\n  -H "Content-Type: application/json" \\\n  -d ${q(body.value.replace(/\s*\n\s*/g, ' '))}`;
});

async function send() {
  err.value = '';
  // Same-origin only: the playground never calls third-party URLs.
  if (!path.value.startsWith(BASE + '/api/')) {
    err.value = `Path must start with ${BASE}/api/.`;
    return;
  }
  loading.value = true;
  const t0 = performance.now();
  try {
    const r = await fetch(path.value, {
      method: method.value,
      ...(method.value === 'POST' ? { headers: { 'Content-Type': 'application/json' }, body: body.value } : {}),
    });
    const text = await r.text();
    let pretty = text;
    try {
      pretty = JSON.stringify(JSON.parse(text), null, 2);
    } catch {}
    res.value = {
      status: r.status,
      statusText: r.statusText,
      ms: Math.round(performance.now() - t0),
      headers: [...r.headers.entries()].filter(([k]) => k.startsWith('x-') || k === 'content-type' || k === 'retry-after'),
      body: pretty,
    };
  } catch {
    err.value = 'Request failed. The human may be offline.';
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="grid gap-6 lg:grid-cols-[17rem_1fr]" data-testid="playground">
    <nav class="panel self-start" aria-label="Endpoints">
      <p class="panel-head">Endpoints</p>
      <ul>
        <li v-for="p in presets" :key="p.method + p.path">
          <button type="button" class="w-full border-b border-line/30 px-3 py-2 text-left hover:bg-bg-2" @click="load(p)">
            <span class="font-mono text-[0.65rem] font-bold" :class="p.method === 'POST' ? 'text-meat' : 'text-ok'">{{
              p.method
            }}</span>
            <span class="block text-sm">{{ p.label }}</span>
          </button>
        </li>
      </ul>
    </nav>

    <div class="min-w-0 space-y-5">
      <form class="panel" @submit.prevent="send">
        <div class="flex flex-wrap gap-2 p-4">
          <label class="sr-only" for="pg-method">Method</label>
          <select id="pg-method" v-model="method" class="field !w-28">
            <option>GET</option>
            <option>POST</option>
          </select>
          <label class="sr-only" for="pg-path">Path</label>
          <input
            id="pg-path"
            v-model="path"
            class="field min-w-0 flex-1"
            maxlength="200"
            spellcheck="false"
            data-testid="pg-path"
          />
          <button type="submit" class="btn btn-primary" :disabled="loading" data-testid="pg-send">
            {{ loading ? 'Waiting for management approval…' : 'Send' }}
          </button>
        </div>
        <label v-if="method === 'POST'" class="block border-t-2 border-line p-4">
          <span class="label">JSON body</span>
          <textarea v-model="body" rows="7" class="field mt-1 font-mono text-sm" spellcheck="false" data-testid="pg-body" />
        </label>
        <pre class="term m-0 overflow-x-auto border-t-2 border-line p-4 text-xs" aria-label="Equivalent cURL command">{{
          curl
        }}</pre>
      </form>

      <p v-if="err" class="font-mono text-sm text-err" role="alert">{{ err }}</p>

      <section v-if="res" class="panel" aria-live="polite" data-testid="pg-response">
        <div class="panel-head">
          <span data-testid="pg-status">{{ res.status }} {{ res.statusText }}</span
          ><span>{{ res.ms }} ms</span>
        </div>
        <ul class="border-b-2 border-line px-4 py-2 font-mono text-xs text-ink-2">
          <li v-for="[k, v] in res.headers" :key="k">{{ k }}: {{ v }}</li>
        </ul>
        <pre class="term m-0 max-h-[32rem] overflow-auto p-4 text-xs">{{ res.body }}</pre>
      </section>
    </div>
  </div>
</template>
