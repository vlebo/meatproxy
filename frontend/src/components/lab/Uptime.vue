<script setup lang="ts">
import { computed, reactive } from 'vue';
import { calculate, validate, verdict } from '../../lib/lab/uptime';
import ResultActions from './ResultActions.vue';

const defaults = () => ({
  sleep: 8,
  work: 8,
  meetings: 2,
  lunch: 1,
  coffeeBreaks: 2,
  coffeeMinutes: 15,
  procrastination: 1,
  daysPerWeek: 5,
});
const f = reactive(defaults());
const err = computed(() => validate(f));
const r = computed(() => calculate(f));
const pct = (n: number) => `${n.toFixed(1)}%`;
const fields: [keyof ReturnType<typeof defaults>, string, number][] = [
  ['sleep', 'Hours of sleep', 0.5],
  ['work', 'Working hours', 0.5],
  ['meetings', 'Meeting hours (during work)', 0.25],
  ['lunch', 'Lunch break (hours)', 0.25],
  ['coffeeBreaks', 'Coffee breaks per day', 1],
  ['coffeeMinutes', 'Minutes per coffee break', 5],
  ['procrastination', 'Procrastination hours (during work)', 0.25],
  ['daysPerWeek', 'Days worked per week', 1],
];
const text = computed(
  () =>
    `HUMAN AVAILABILITY REPORT\n\nTheoretical availability: ${pct(r.value.theoreticalAvailability)}\nWorking availability: ${pct(r.value.workAvailabilityWeek)} of the week\nFocused work: ${r.value.focusedHoursDay.toFixed(2)} h/day (${pct(r.value.focusedShareOfWork)} of work time)\nProductive availability: Questionable\nMaintenance window: ${r.value.maintenanceWindow}\n\nSLA exclusions:\n- Monday\n- Lunch\n- Unexpected meetings\n- Coffee emergencies\n\nmeatproxy.space/lab/human-uptime`,
);
</script>

<template>
  <div class="grid">
    <form @submit.prevent>
      <div v-for="[k, l, step] in fields" :key="k" class="field">
        <label :for="`up-${k}`">{{ l }}</label><input :id="`up-${k}`" v-model.number="f[k]" type="number" min="0" :step="step" />
      </div>
    </form>
    <div aria-live="polite">
      <p v-if="err" class="form-error" role="alert">{{ err }}</p>
      <template v-else>
        <pre class="terminal">{{ text }}</pre>
        <p class="mono">{{ verdict(r.focusedShareOfWork) }}</p>
        <p class="small muted">
          Self-reported theoretical numbers. Sleep and rest are scheduled maintenance, not failures. Every SLA needs one.
        </p>
        <ResultActions
          :text="text"
          :card="{
            kicker: 'HUMAN AVAILABILITY REPORT',
            title: `Theoretical availability: ${pct(r.theoreticalAvailability)}`,
            lines: [
              `Maintenance window: ${r.maintenanceWindow}`,
              'SLA exclusions: Monday, lunch, unexpected meetings, coffee emergencies.',
            ],
            theme: 'terminal',
          }"
          filename="human-uptime"
          url="https://meatproxy.space/lab/human-uptime"
          title="Human uptime"
          @reset="Object.assign(f, defaults())"
        />
      </template>
    </div>
  </div>
</template>

<style scoped>
.grid {
  display: grid;
  gap: 1.25rem;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr);
  align-items: start;
}
@media (max-width: 820px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
</style>
