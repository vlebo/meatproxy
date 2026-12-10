<script setup lang="ts">
import { computed, ref } from 'vue';
import { QUESTIONS, certify } from '../../lib/lab/captcha';
import ResultActions from './ResultActions.vue';

const answers = ref<(boolean | null)[]>(QUESTIONS.map(() => null));
const done = computed(() => answers.value.every((a) => a !== null));
const yes = computed(() => answers.value.filter(Boolean).length);
const r = computed(() => certify(yes.value));
const name = ref('');
</script>

<template>
  <div class="stack">
    <ol class="qs">
      <li v-for="(q, i) in QUESTIONS" :key="q">
        <fieldset>
          <legend>{{ q }}</legend>
          <label class="check"><input v-model="answers[i]" type="radio" :name="`q${i}`" :value="true" /> Yes</label>
          <label class="check"><input v-model="answers[i]" type="radio" :name="`q${i}`" :value="false" /> No (suspicious)</label>
        </fieldset>
      </li>
    </ol>
    <!-- Always present, so screen readers announce the certificate when it appears -->
    <p class="sr-only" aria-live="polite">{{ done ? `Certificate issued: ${r.level}, ${r.pct}% human.` : '' }}</p>
    <div v-if="done" class="cert">
      <p class="label">MEATPROXY // CERTIFICATE</p>
      <p class="pixel big">SELF-DECLARED BIOLOGICAL INTELLIGENCE</p>
      <div class="field" style="max-width: 320px; margin: 0 auto 1rem">
        <label for="cap-n">Name on certificate (optional)</label><input id="cap-n" v-model="name" type="text" maxlength="40" />
      </div>
      <p>
        This certifies that <strong>{{ name || 'the bearer' }}</strong> answered yes to {{ yes }} of
        {{ QUESTIONS.length }} questions and is <strong>{{ r.level }}</strong> ({{ r.pct }}% human, self-reported).
      </p>
      <p class="small muted">
        Not a security check. This questionnaire cannot tell humans from bots and neither can most CAPTCHAs.
      </p>
      <ResultActions
        :text="`SELF-DECLARED BIOLOGICAL INTELLIGENCE\n${name || 'The bearer'}: ${r.level} (${r.pct}%)\n\nmeatproxy.space/lab/human-captcha`"
        :card="{
          kicker: 'SELF-DECLARED BIOLOGICAL INTELLIGENCE',
          title: `${name || 'The bearer'} is ${r.level}.`,
          lines: [`${r.pct}% human, self-reported. Not a security check.`],
          theme: 'lime',
        }"
        filename="human-certificate"
        url="https://meatproxy.space/lab/human-captcha"
        title="Human certificate"
        @reset="
          answers = QUESTIONS.map(() => null);
          name = '';
        "
      />
    </div>
    <p v-else class="small mono muted">Answer all {{ QUESTIONS.length }} questions to receive your certificate.</p>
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
.cert {
  border: 4px double var(--border);
  padding: 1.5rem;
  text-align: center;
  background: var(--surface);
}
.big {
  font-size: clamp(1.1rem, 3vw, 1.8rem);
  margin: 0.5rem 0 1rem;
}
</style>
