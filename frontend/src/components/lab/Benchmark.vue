<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue';
import { accuracy, classify, type BenchScores } from '../../lib/lab/bench';
import { mulberry32 } from '../../lib/lab/rng';
import ResultActions from './ResultActions.vue';
import { labEvent } from './labEvent';

const props = defineProps<{ signedIn?: boolean }>();
const scores = reactive<BenchScores>({});
const tab = ref<'reaction' | 'memory' | 'typing' | 'pattern' | 'attention' | 'report'>('reaction');
const rnd = mulberry32(Date.now());
const timers: number[] = [];
onBeforeUnmount(() => timers.forEach(clearTimeout));
const after = (ms: number, fn: () => void) => timers.push(window.setTimeout(fn, ms));
function record(k: keyof BenchScores, v: number) {
  scores[k] = v;
  labEvent('human-benchmark', !!props.signedIn);
}

// Reaction time: 3 trials. performance.now() is clamped by browsers (~0.1–1ms) and display latency adds ~10–50ms.
const rx = reactive({ state: 'idle' as 'idle' | 'wait' | 'go' | 'early' | 'done', start: 0, trials: [] as number[] });
let rxRound = 0; // a too-soon click abandons its timer: it must not turn a later wait green early
function rxClick() {
  if (rx.state === 'idle' || rx.state === 'early' || rx.state === 'done') {
    if (rx.state === 'done') rx.trials = [];
    rx.state = 'wait';
    const round = ++rxRound;
    after(1500 + rnd() * 2500, () => {
      if (round === rxRound && rx.state === 'wait') {
        rx.state = 'go';
        rx.start = performance.now();
      }
    });
  } else if (rx.state === 'wait') rx.state = 'early';
  else if (rx.state === 'go') {
    rx.trials.push(Math.round(performance.now() - rx.start));
    if (rx.trials.length >= 3) {
      rx.state = 'done';
      record('reactionMs', Math.round(rx.trials.reduce((a, b) => a + b) / rx.trials.length));
    } else rx.state = 'idle';
  }
}

// Memory: digit sequences growing by one until a mistake.
const mem = reactive({ len: 3, seq: '', show: false, input: '', state: 'idle' as 'idle' | 'show' | 'ask' | 'done', best: 0 });
let memRound = 0; // a timer from before a reset (or an earlier round) must not move the current round on
function memStart() {
  mem.seq = Array.from({ length: mem.len }, () => Math.floor(rnd() * 10)).join('');
  mem.state = 'show';
  mem.input = '';
  const round = ++memRound;
  after(700 * mem.len, () => {
    if (round === memRound && mem.state === 'show') mem.state = 'ask';
  });
}
function memCheck() {
  if (mem.input.trim() === mem.seq) {
    mem.best = mem.len;
    mem.len++;
    memStart();
  } else {
    mem.state = 'done';
    record('memorySpan', mem.best);
  }
}
// autofocus works once per page: focus the answer field every round.
watch(
  () => mem.state,
  (s) => {
    if (s === 'ask') nextTick(() => document.getElementById('mem-in')?.focus());
  },
);
function memReset() {
  memRound++;
  Object.assign(mem, { len: 3, seq: '', input: '', state: 'idle', best: 0 });
}

// Typing
const SENTENCE = 'the quick biological node jumps over the lazy enterprise meeting';
const ty = reactive({ text: '', start: 0, done: false, wpm: 0, acc: 0 });
function tyInput() {
  const first = !ty.start; // the whole sentence in one input (paste, autofill, drop) has no typing time to measure
  if (first && ty.text) ty.start = performance.now();
  if (ty.text.length >= SENTENCE.length) {
    const minutes = (performance.now() - ty.start) / 60000;
    ty.acc = accuracy(ty.text, SENTENCE);
    ty.wpm = !first && minutes > 0 ? Math.round(SENTENCE.length / 5 / minutes) : 0;
    ty.done = true;
    record('wpm', ty.wpm);
    record('accuracy', ty.acc);
  }
}

// Pattern recognition
const PATTERNS: [string, string, string[]][] = [
  ['2, 4, 8, 16, ?', '32', ['24', '32', '18']],
  ['Mon, Wed, Fri, ?', 'Sun', ['Sat', 'Sun', 'Thu']],
  ['A, C, E, G, ?', 'I', ['H', 'I', 'J']],
  ['1, 1, 2, 3, 5, ?', '8', ['7', '8', '9']],
  ['☕ ☕ 😴 ☕ ☕ ?', '😴', ['☕', '😴', '🌱']],
  ['200, 404, 500, 200, 404, ?', '500', ['418', '500', '200']],
];
const pat = reactive({ i: 0, correct: 0, done: false });
function patAnswer(a: string) {
  if (a === PATTERNS[pat.i]![1]) pat.correct++;
  if (++pat.i >= PATTERNS.length) {
    pat.done = true;
    record('patternCorrect', pat.correct);
  }
}

// Attention: find the odd symbol, 10 rounds, 3 seconds each.
const att = reactive({
  round: 0,
  hits: 0,
  odd: 0,
  state: 'idle' as 'idle' | 'run' | 'done',
  pair: ['O', 'Q'] as [string, string],
});
const PAIRS: [string, string][] = [
  ['O', 'Q'],
  ['E', 'F'],
  ['1', 'l'],
  ['M', 'N'],
  ['b', 'd'],
  ['8', 'B'],
];
let attRun = 0; // a timer from an abandoned run must not end a round of the next one
function attNext() {
  if (att.round >= 10) {
    att.state = 'done';
    record('attentionHits', att.hits);
    return;
  }
  att.round++;
  att.odd = Math.floor(rnd() * 16);
  att.pair = PAIRS[Math.floor(rnd() * PAIRS.length)]!;
  const r = att.round,
    run = attRun;
  after(3000, () => {
    if (run === attRun && att.state === 'run' && att.round === r) attNext();
  });
}
function attStart() {
  attRun++;
  Object.assign(att, { round: 0, hits: 0, state: 'run' });
  attNext();
}
// Leaving the tab abandons running timed tests: timers must not score them in the background.
watch(tab, () => {
  if (att.state === 'run') {
    attRun++;
    Object.assign(att, { round: 0, hits: 0, state: 'idle' });
  }
  if (rx.state === 'wait' || rx.state === 'go') {
    rxRound++;
    rx.state = 'idle';
  }
});
function attClick(i: number) {
  if (att.state !== 'run') return;
  if (i === att.odd) att.hits++;
  attNext();
}

const result = computed(() => classify(scores));
const report = computed(() =>
  [
    'MEATBENCH // FICTIONAL PERFORMANCE REPORT',
    '',
    `Reaction time: ${scores.reactionMs !== undefined ? `${scores.reactionMs} ms (avg of 3)` : 'not tested'}`,
    `Memory span: ${scores.memorySpan !== undefined ? `${scores.memorySpan} digits` : 'not tested'}`,
    `Typing: ${scores.wpm !== undefined ? `${scores.wpm} wpm, ${Math.round((scores.accuracy ?? 0) * 100)}% accurate` : 'not tested'}`,
    `Patterns: ${scores.patternCorrect !== undefined ? `${scores.patternCorrect}/${PATTERNS.length}` : 'not tested'}`,
    `Attention: ${scores.attentionHits !== undefined ? `${scores.attentionHits}/10` : 'not tested'}`,
    '',
    `CLASSIFICATION: ${result.value.name.toUpperCase()}`,
    result.value.description,
    '',
    'NO GPU REQUIRED. MEATPROXY.SPACE',
  ].join('\n'),
);
function resetAll() {
  for (const k of Object.keys(scores) as (keyof BenchScores)[]) delete scores[k];
  Object.assign(rx, { state: 'idle', trials: [] });
  memReset();
  Object.assign(ty, { text: '', start: 0, done: false });
  Object.assign(pat, { i: 0, correct: 0, done: false });
  Object.assign(att, { round: 0, hits: 0, state: 'idle' });
}
const tabs = [
  ['reaction', '1. Reaction'],
  ['memory', '2. Memory'],
  ['typing', '3. Typing'],
  ['pattern', '4. Patterns'],
  ['attention', '5. Attention'],
  ['report', 'Report'],
] as const;
// ARIA tabs pattern: arrow keys (and Home/End) move between tabs; only the selected tab is a Tab stop.
function tabKey(e: KeyboardEvent) {
  const i = tabs.findIndex(([k]) => k === tab.value),
    n = tabs.length;
  const j = ({ ArrowRight: i + 1, ArrowLeft: i - 1 + n, Home: 0, End: n - 1 } as Record<string, number>)[e.key];
  if (j === undefined) return;
  e.preventDefault();
  tab.value = tabs[j % n]![0];
  nextTick(() => document.getElementById(`bench-tab-${tab.value}`)?.focus());
}
</script>

<template>
  <div class="stack">
    <div class="row" role="tablist" aria-label="Tests">
      <button
        v-for="[k, l] in tabs"
        :id="`bench-tab-${k}`"
        :key="k"
        type="button"
        role="tab"
        class="btn small"
        :class="{ primary: tab === k }"
        aria-controls="bench-panel"
        :aria-selected="tab === k"
        :tabindex="tab === k ? 0 : -1"
        @click="tab = k"
        @keydown="tabKey"
      >
        {{ l }}
      </button>
    </div>

    <section v-if="tab === 'reaction'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel">
      <div class="body">
        <p>
          Click the box when it turns green. Three trials. Browser timers and screen refresh add some milliseconds; nobody is
          perfect, including your monitor.
        </p>
        <button type="button" class="pad" :class="rx.state" @click="rxClick">
          <span v-if="rx.state === 'idle'">Click to start trial {{ rx.trials.length + 1 }}/3</span>
          <span v-else-if="rx.state === 'wait'">Wait for green…</span>
          <span v-else-if="rx.state === 'go'">CLICK!</span>
          <span v-else-if="rx.state === 'early'">Too soon. Humans, eh. Click to retry.</span>
          <span v-else>Average: {{ scores.reactionMs }} ms. Click to retest.</span>
        </button>
        <p class="mono small">Trials: {{ rx.trials.join(' ms, ') || '—' }}<span v-if="rx.trials.length"> ms</span></p>
      </div>
    </section>

    <section v-if="tab === 'memory'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel">
      <div class="body">
        <p>Memorize the digits, then type them. The sequence grows until your biological cache misses.</p>
        <button v-if="mem.state === 'idle'" type="button" class="btn primary" @click="memStart">Start</button>
        <!-- Always present, so screen readers announce the digits when they appear -->
        <p class="seq pixel" :class="{ 'sr-only': mem.state !== 'show' }" aria-live="assertive">
          {{ mem.state === 'show' ? mem.seq : '' }}
        </p>
        <form v-if="mem.state === 'ask'" class="row" @submit.prevent="memCheck">
          <label for="mem-in" class="sr-only">Digits</label
          ><input
            id="mem-in"
            v-model="mem.input"
            type="text"
            inputmode="numeric"
            autocomplete="off"
            style="max-width: 240px"
          /><button class="btn primary" type="submit">Check</button>
        </form>
        <p v-if="mem.state === 'done'" class="mono">
          Span: {{ mem.best }} digits (missed at {{ mem.len }}: {{ mem.seq }}).
          <button type="button" class="btn small" @click="memReset">Again</button>
        </p>
      </div>
    </section>

    <section v-if="tab === 'typing'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel">
      <div class="body">
        <p>Type this sentence. The clock starts on your first keystroke.</p>
        <p class="mono target">{{ SENTENCE }}</p>
        <label for="ty-in" class="sr-only">Type the sentence</label>
        <input
          id="ty-in"
          v-model="ty.text"
          type="text"
          autocomplete="off"
          spellcheck="false"
          :disabled="ty.done"
          @input="tyInput"
          @paste.prevent
          @drop.prevent
        />
        <p v-if="ty.done" class="mono">
          {{ ty.wpm }} wpm · {{ Math.round(ty.acc * 100) }}% accurate.
          <button type="button" class="btn small" @click="Object.assign(ty, { text: '', start: 0, done: false })">Again</button>
        </p>
      </div>
    </section>

    <section v-if="tab === 'pattern'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel">
      <div class="body">
        <template v-if="!pat.done">
          <p class="label">Question {{ pat.i + 1 }} / {{ PATTERNS.length }}</p>
          <p class="seq">{{ PATTERNS[pat.i]![0] }}</p>
          <div class="row">
            <button v-for="o in PATTERNS[pat.i]![2]" :key="o" type="button" class="btn" @click="patAnswer(o)">{{ o }}</button>
          </div>
        </template>
        <p v-else class="mono">
          {{ pat.correct }}/{{ PATTERNS.length }} correct.
          <button type="button" class="btn small" @click="Object.assign(pat, { i: 0, correct: 0, done: false })">Again</button>
        </p>
      </div>
    </section>

    <section v-if="tab === 'attention'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel">
      <div class="body">
        <p>Ten rounds. Click the odd character out within 3 seconds.</p>
        <button v-if="att.state !== 'run'" type="button" class="btn primary" @click="attStart">
          {{ att.state === 'done' ? `Score ${att.hits}/10. Again?` : 'Start' }}
        </button>
        <div v-else>
          <p class="label">Round {{ att.round }}/10 · hits {{ att.hits }}</p>
          <div class="odd" role="group" aria-label="Find the odd character">
            <button v-for="i in 16" :key="i" type="button" @click="attClick(i - 1)">
              {{ i - 1 === att.odd ? att.pair[1] : att.pair[0] }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <section v-if="tab === 'report'" id="bench-panel" role="tabpanel" :aria-labelledby="`bench-tab-${tab}`" class="panel accent">
      <div class="bar"><span>MeatBench // fictional classification</span></div>
      <div class="body">
        <p class="cls">{{ result.name }}.</p>
        <pre class="terminal">{{ report }}</pre>
        <p class="small muted">
          Not an IQ, medical or psychological assessment. These are browser interactions run through a joke.
        </p>
        <ResultActions
          :text="report"
          :card="{
            kicker: 'MEATBENCH // FICTIONAL CLASSIFICATION',
            title: `${result.name}.`,
            lines: [result.description],
            footer: 'No GPU required. meatproxy.space',
          }"
          filename="meatbench-result"
          url="https://meatproxy.space/lab/human-benchmark"
          title="MeatBench result"
          @reset="resetAll"
        />
      </div>
    </section>
  </div>
</template>

<style scoped>
.pad {
  width: 100%;
  min-height: 180px;
  border: 2px solid var(--border);
  font: 700 1.3rem var(--f-head);
  cursor: pointer;
  background: var(--bg-2);
  color: var(--ink);
}
.pad.wait {
  background: var(--meat-raw);
  color: #fff;
}
.pad.go {
  background: #3fbf4f;
  color: #000;
}
.pad.early {
  background: var(--warn);
  color: #000;
}
.seq {
  font-size: 2.4rem;
  letter-spacing: 0.2em;
  margin: 0.5rem 0 1rem;
}
.target {
  background: var(--bg-2);
  padding: 0.6rem;
  border: 1px dashed var(--border);
}
.odd {
  display: grid;
  grid-template-columns: repeat(4, 56px);
  gap: 6px;
}
.odd button {
  height: 56px;
  font: 700 1.5rem var(--f-mono);
  background: var(--surface);
  border: 1px solid var(--border);
  cursor: pointer;
  color: var(--ink);
}
.cls {
  font: 700 clamp(1.6rem, 4vw, 2.6rem)/1.1 var(--f-head);
}
</style>
