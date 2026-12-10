<script setup lang="ts">
import { computed, ref } from 'vue';
import { translate, FALLBACK_CORPORATE, DICTIONARY } from '../../lib/lab/translator';
import ResultActions from './ResultActions.vue';

const dir = ref<'corporate-to-human' | 'human-to-corporate'>('corporate-to-human');
const input = ref("Let's circle back after the quick sync. We need alignment on the low-hanging fruit.");
const result = computed(() => translate(input.value, dir.value));
const output = computed(() => {
  if (!input.value.trim()) return '';
  if (result.value.matched.length) return result.value.output;
  return dir.value === 'human-to-corporate' ? FALLBACK_CORPORATE(input.value) : '';
});
</script>

<template>
  <div class="stack">
    <div class="row" role="radiogroup" aria-label="Direction">
      <label class="check"><input v-model="dir" type="radio" name="tr-dir" value="corporate-to-human" /> Corporate → Human</label>
      <label class="check"><input v-model="dir" type="radio" name="tr-dir" value="human-to-corporate" /> Human → Corporate</label>
    </div>
    <div class="grid">
      <div class="field">
        <label for="tr-in">{{ dir === 'corporate-to-human' ? 'Enterprise language' : 'Plain English' }}</label><textarea
          id="tr-in"
          v-model="input"
          maxlength="2000"
        />
      </div>
      <div class="field" aria-live="polite">
        <span class="label">{{ dir === 'corporate-to-human' ? 'What they meant' : 'Enterprise-ready' }}</span>
        <div class="terminal" style="min-height: 7rem">
          <template v-if="output">{{ output }}</template>
          <template v-else-if="input.trim()"
            ><span class="dim"
              >No known corporate phrases detected. This translator uses a curated dictionary, not AI and refuses to guess. Either
              this is plain English or a brand-new buzzword. Please suggest it.</span
            ></template
          >
        </div>
        <p v-if="result.matched.length" class="small muted">Matched: {{ result.matched.join(', ') }}</p>
      </div>
    </div>
    <ResultActions
      v-if="output"
      :text="`${input}\n→ ${output}\n\nmeatproxy.space/lab/corporate-translator`"
      :card="{ kicker: 'ENTERPRISE TO HUMAN TRANSLATION SERVICE', title: output || input, lines: [`Original: ${input}`] }"
      filename="meatproxy-translation"
      url="https://meatproxy.space/lab/corporate-translator"
      title="Corporate Translator"
      @reset="input = ''"
    />
    <details>
      <summary class="label">Dictionary ({{ DICTIONARY.length }} entries)</summary>
      <table>
        <thead>
          <tr>
            <th>Corporate</th>
            <th>Human</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="[a, b] in DICTIONARY" :key="a">
            <td>{{ a }}</td>
            <td>{{ b }}</td>
          </tr>
        </tbody>
      </table>
    </details>
  </div>
</template>

<style scoped>
.grid {
  display: grid;
  gap: 1rem;
  grid-template-columns: 1fr 1fr;
}
@media (max-width: 720px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
