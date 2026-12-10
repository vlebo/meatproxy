<script setup lang="ts">
import { computed, reactive } from 'vue';
import { assess } from '../../lib/lab/airisk';
import ResultActions from './ResultActions.vue';

const defaults = () => ({
  job: 'Software engineer',
  meetings: 6,
  coffee: 6,
  spreadsheets: 4,
  physical: 3,
  dns: 5,
  itDepends: 7,
  responsibility: 6,
  jars: 5,
});
const f = reactive(defaults());
const r = computed(() => assess(f));
const sliders: [keyof ReturnType<typeof defaults>, string][] = [
  ['meetings', 'Number of meetings'],
  ['coffee', 'Coffee dependency'],
  ['spreadsheets', 'Spreadsheet usage'],
  ['physical', 'Amount of physical interaction'],
  ['dns', 'Ability to explain DNS'],
  ['itDepends', 'Frequency of saying "it depends"'],
  ['responsibility', 'Ability to take responsibility'],
  ['jars', 'Ability to open jars'],
];
const text = computed(
  () =>
    `AI REPLACEMENT ASSESSMENT (FICTIONAL)\n\nEstimated fictional replacement risk: ${r.value.risk}%\n\nPrimary defence mechanisms:\n${r.value.defences.map((d) => `- ${d}`).join('\n')}\n\nRecommendation: ${r.value.recommendation}\n\nmeatproxy.space/lab/ai-replacement`,
);
</script>

<template>
  <div class="stack">
    <p class="tag fiction">Fictional entertainment tool · not a prediction of anything</p>
    <div class="grid">
      <form @submit.prevent>
        <div class="field">
          <label for="ai-j">Job category</label
          ><select id="ai-j" v-model="f.job">
            <option>Software engineer</option>
            <option>Sysadmin</option>
            <option>Designer</option>
            <option>Middle management</option>
            <option>Teacher</option>
            <option>Plumber</option>
            <option>Writer</option>
            <option>Other human</option>
          </select>
        </div>
        <div v-for="[k, l] in sliders" :key="k" class="field">
          <label :for="`ai-${k}`">{{ l }}: {{ f[k] }}/10</label
          ><input :id="`ai-${k}`" v-model.number="f[k]" type="range" min="0" max="10" />
        </div>
      </form>
      <div class="terminal" aria-live="polite">
        <div class="ok">AI REPLACEMENT ASSESSMENT</div>
        <br />Estimated <strong>fictional</strong> replacement risk: <strong class="ok">{{ r.risk }}%</strong> <br /><br />Primary
        defence mechanisms:
        <div v-for="d in r.defences" :key="d">- {{ d }}</div>
        <br />Recommendation:<br /><span class="ok">{{ r.recommendation }}</span> <br /><br /><span class="dim"
          >This number is invented. It is computed from sliders about jars.</span
        >
      </div>
    </div>
    <ResultActions
      :text="text"
      :card="{
        kicker: 'AI REPLACEMENT ASSESSMENT (FICTIONAL)',
        title: `Fictional risk: ${r.risk}%. ${r.recommendation}`,
        lines: r.defences.slice(0, 3).map((d) => `- ${d}`),
        theme: 'night',
      }"
      filename="ai-replacement-assessment"
      url="https://meatproxy.space/lab/ai-replacement"
      title="AI replacement assessment"
      @reset="Object.assign(f, defaults())"
    />
  </div>
</template>

<style scoped>
.grid {
  display: grid;
  gap: 1.25rem;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
  align-items: start;
}
@media (max-width: 820px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
