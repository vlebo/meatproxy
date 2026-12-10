<script setup lang="ts">
import { computed, reactive, ref } from 'vue';
import { questionnaire as Q } from '~/data/careers';
import { compatibilityReport } from '~/lib/careers';

const answers = reactive({
  family: Q.families[1]!,
  caffeine: Q.caffeine[2]!,
  hours: Q.hours[1]!,
  meetings: Q.meetings[1]!,
  motivation: Q.motivation[4]!,
  excuse: Q.excuses[1]!,
});
const submitted = ref(false);
const report = computed(() => compatibilityReport(answers));
const dialog = ref<HTMLDialogElement>();

function show() {
  submitted.value = false;
  dialog.value?.showModal();
}
function close() {
  dialog.value?.close();
}
</script>

<template>
  <div>
    <button type="button" class="btn btn-primary" data-testid="apply" @click="show">
      Apply: start provisioning questionnaire
    </button>
    <dialog
      ref="dialog"
      class="panel m-auto w-[min(42rem,calc(100vw-2rem))] p-0 text-ink backdrop:bg-black/60"
      aria-labelledby="quiz-h"
    >
      <div class="panel-head">
        <h2 id="quiz-h" class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">
          Biological provisioning questionnaire
        </h2>
        <button type="button" class="underline" @click="close">Close</button>
      </div>
      <form v-if="!submitted" class="grid gap-4 p-5 sm:grid-cols-2" data-testid="quiz-form" @submit.prevent="submitted = true">
        <p class="text-sm text-ink-2 sm:col-span-2">No personal information is collected. Nothing leaves your browser.</p>
        <label class="block"
          ><span class="label">Preferred instance family</span>
          <select v-model="answers.family" class="field mt-1">
            <option v-for="o in Q.families" :key="o">{{ o }}</option>
          </select></label
        >
        <label class="block"
          ><span class="label">Caffeine dependency</span>
          <select v-model="answers.caffeine" class="field mt-1" data-testid="quiz-caffeine">
            <option v-for="o in Q.caffeine" :key="o">{{ o }}</option>
          </select></label
        >
        <label class="block"
          ><span class="label">Preferred operating hours</span>
          <select v-model="answers.hours" class="field mt-1">
            <option v-for="o in Q.hours" :key="o">{{ o }}</option>
          </select></label
        >
        <label class="block"
          ><span class="label">Meeting tolerance</span>
          <select v-model="answers.meetings" class="field mt-1">
            <option v-for="o in Q.meetings" :key="o">{{ o }}</option>
          </select></label
        >
        <label class="block"
          ><span class="label">Motivation source</span>
          <select v-model="answers.motivation" class="field mt-1">
            <option v-for="o in Q.motivation" :key="o">{{ o }}</option>
          </select></label
        >
        <label class="block"
          ><span class="label">Favorite excuse</span>
          <select v-model="answers.excuse" class="field mt-1">
            <option v-for="o in Q.excuses" :key="o">{{ o }}</option>
          </select></label
        >
        <div class="sm:col-span-2">
          <button type="submit" class="btn btn-primary" data-testid="quiz-submit">Generate compatibility report</button>
        </div>
      </form>
      <div v-else class="p-5">
        <pre class="term overflow-x-auto p-5 text-sm" data-testid="quiz-report">{{ report }}</pre>
        <div class="mt-4 flex gap-3">
          <button type="button" class="btn btn-sm" @click="submitted = false">Retake</button>
          <button type="button" class="btn btn-sm" @click="close">Done</button>
        </div>
      </div>
    </dialog>
  </div>
</template>
