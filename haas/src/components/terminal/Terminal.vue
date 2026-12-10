<script setup lang="ts">
import { nextTick, ref } from 'vue';
import { useConsole } from '~/lib/console/store';
import { run, VERSION } from '~/lib/terminal/commands';

const props = withDefaults(defineProps<{ height?: string }>(), { height: '26rem' });

const store = useConsole();
const input = ref('');
const lines = ref<{ kind: 'in' | 'out'; text: string }[]>([
  { kind: 'out', text: `${VERSION}` },
  { kind: 'out', text: "Type 'help' for commands. State is shared with the console." },
]);
const history = ref<string[]>([]);
let pos = -1;
const screen = ref<HTMLElement>();
const field = ref<HTMLInputElement>();

const MAX_LINES = 400;

async function submit() {
  const cmd = input.value;
  input.value = '';
  pos = -1;
  if (cmd.trim()) {
    history.value.push(cmd);
    if (history.value.length > 100) history.value.shift();
  }
  lines.value.push({ kind: 'in', text: cmd });
  const r = run(cmd, { state: store.sim, now: Date.now() });
  if (r.clear) lines.value = [];
  else lines.value.push(...r.lines.map((text) => ({ kind: 'out' as const, text })));
  if (lines.value.length > MAX_LINES) lines.value.splice(0, lines.value.length - MAX_LINES);
  if (r.changed) store.persist();
  await nextTick();
  screen.value?.scrollTo({ top: screen.value.scrollHeight });
}

function onKey(e: KeyboardEvent) {
  const h = history.value;
  if (e.key === 'ArrowUp' && h.length) {
    e.preventDefault();
    pos = pos < 0 ? h.length - 1 : Math.max(0, pos - 1);
    input.value = h[pos] ?? '';
  } else if (e.key === 'ArrowDown' && pos >= 0) {
    e.preventDefault();
    pos = pos + 1 >= h.length ? -1 : pos + 1;
    input.value = pos < 0 ? '' : (h[pos] ?? '');
  } else if (e.key === 'l' && e.ctrlKey) {
    e.preventDefault();
    lines.value = [];
  }
}
</script>

<template>
  <div class="term flex flex-col border-2 border-line" data-testid="terminal" @click="field?.focus()">
    <div
      ref="screen"
      class="flex-1 overflow-y-auto p-4"
      :style="{ height: props.height }"
      role="log"
      aria-live="polite"
      aria-label="Terminal output"
    >
      <div v-for="(l, i) in lines" :key="i" class="whitespace-pre-wrap break-words">
        <template v-if="l.kind === 'in'"
          ><span class="text-[var(--mp-term-accent)]" aria-hidden="true">$ </span>{{ l.text }}</template
        >
        <span v-else class="text-[var(--mp-term-ink)]">{{ l.text || '&nbsp;' }}</span>
      </div>
    </div>
    <form class="flex items-center gap-2 border-t border-[var(--mp-border)] px-4 py-2" @submit.prevent="submit">
      <label for="term-input" class="text-[var(--mp-term-accent)]">$<span class="sr-only"> Command</span></label>
      <input
        id="term-input"
        ref="field"
        v-model="input"
        class="min-w-0 flex-1 bg-transparent py-1 text-base text-[var(--mp-term-ink)] outline-none sm:text-sm"
        autocomplete="off"
        autocapitalize="off"
        spellcheck="false"
        maxlength="200"
        placeholder="help"
        data-testid="terminal-input"
        @keydown="onKey"
      />
      <button type="submit" class="border border-[var(--mp-border)] px-2 py-1 text-xs uppercase text-[var(--mp-term-dim)]">
        Run
      </button>
    </form>
  </div>
</template>
