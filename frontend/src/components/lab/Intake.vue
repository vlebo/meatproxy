<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ANSWERS, QUESTIONS, diagnose } from '../../lib/lab/intake';
import ResultActions from './ResultActions.vue';
import { labEvent } from './labEvent';

const props = defineProps<{ signedIn?: boolean }>();
const answers = ref<(number | null)[]>(QUESTIONS.map(() => null));
const done = computed(() => answers.value.every((a) => a !== null));
const r = computed(() => diagnose(answers.value.map((a) => a ?? 0)));
watch(done, (d) => d && labEvent('meat-proxy-intake', !!props.signedIn));
const text = computed(
  () =>
    `MEAT PROXY INTAKE FORM (SELF-REPORTED)\n\nLevel ${r.value.level}/5: ${r.value.title}\n${r.value.cause}\n\nPrescription: ${r.value.prescription}\n\nmeatproxy.space/lab/meat-proxy-intake`,
);
</script>

<template>
  <div class="stack">
    <ol class="qs">
      <li v-for="(q, i) in QUESTIONS" :key="q">
        <fieldset>
          <legend>{{ q }}</legend>
          <label v-for="(a, n) in ANSWERS" :key="a" class="check"
            ><input v-model="answers[i]" type="radio" :name="`mp${i}`" :value="n" /> {{ a }}</label
          >
        </fieldset>
      </li>
    </ol>
    <!-- Always present, so screen readers announce the result when it appears -->
    <p class="sr-only" aria-live="polite">{{ done ? `Intake complete: level ${r.level} of 5, ${r.title}` : '' }}</p>
    <div v-if="done" class="terminal">
      <div class="ok">MEAT PROXY INTAKE // FILE CLOSED</div>
      <br />Level <strong class="ok">{{ r.level }}/5</strong>: {{ r.title }} <br /><br />{{ r.cause }}
      <template v-if="r.symptoms.length">
        <br /><br />Daily symptoms:
        <div v-for="s in r.symptoms" :key="s">- {{ s }}</div>
      </template>
      <br />Prescription:<br /><span class="ok">{{ r.prescription }}</span>
    </div>
    <ResultActions
      v-if="done"
      :text="text"
      :card="{
        kicker: 'MEAT PROXY INTAKE (SELF-REPORTED)',
        title: `Level ${r.level}/5: ${r.title}`,
        lines: [r.cause],
        theme: 'night',
      }"
      filename="meat-proxy-intake"
      url="https://meatproxy.space/lab/meat-proxy-intake"
      title="Meat proxy intake"
      @reset="answers = QUESTIONS.map(() => null)"
    />
    <p v-else class="small mono muted">Answer all {{ QUESTIONS.length }} to close your file. Honesty optional, as always.</p>
    <p class="small muted">
      A meat proxy passes AI output along without reading it. Niklas Gruhn named it in 2026;
      <a href="https://meatproxy.me/slang/meat-proxy">meatproxy.me</a> tells you not to be one. Here you can admit that you are,
      and <a href="/meatspace/channel/confessions">confess</a>.
    </p>
  </div>
</template>

<style scoped>
.qs {
  padding-left: 1.2rem;
  display: grid;
  gap: 0.5rem;
}
.qs fieldset {
  display: flex;
  gap: 1.5rem;
  flex-wrap: wrap;
  margin: 0;
}
</style>
