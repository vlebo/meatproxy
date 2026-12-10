<script setup lang="ts">
import { computed, reactive, watch } from 'vue';
import { calculate, commentary, validate, money, CURRENCIES } from '../../lib/lab/meeting';
import ResultActions from './ResultActions.vue';
import { labEvent } from './labEvent';

const props = withDefaults(defineProps<{ compact?: boolean; signedIn?: boolean }>(), { compact: false, signedIn: false });
const defaults = { participants: 8, minutes: 60, hourly: 75, perWeek: 4, weeks: 46, currency: 'EUR' as keyof typeof CURRENCIES };
const s = reactive({ ...defaults });
const error = computed(() => validate(s));
const r = computed(() => calculate(s));
const sym = computed(() => CURRENCIES[s.currency]);
const text = computed(
  () =>
    `THIS COULD HAVE BEEN AN EMAIL\n\nAnnual meeting cost: ${money(r.value.perYear, sym.value)}\n${Math.round(r.value.hoursPerYear).toLocaleString('en-GB')} human hours per year.\n\nmeatproxy.space/lab/meeting-cost`,
);
const card = computed(() => ({
  kicker: 'MEATLAB // FINANCIAL DAMAGE REPORT',
  title: `This could have been an email. ${money(r.value.perYear, sym.value)}`,
  lines: [
    'Illustrative annual meeting expenditure.',
    `${Math.round(r.value.hoursPerYear).toLocaleString('en-GB')} human hours · ${Math.round(r.value.workingDays)} working days`,
  ],
  footer: 'meatproxy.space/lab/meeting-cost',
}));
let pinged = false;
watch(
  () => ({ ...s }),
  () => {
    if (!pinged) {
      pinged = true;
      labEvent('meeting-cost', props.signedIn);
    }
  },
);
const reset = () => Object.assign(s, defaults);
</script>

<template>
  <div class="grid" :class="{ compact }">
    <form class="inputs" @submit.prevent>
      <div class="field">
        <label for="mc-p">Participants</label
        ><input id="mc-p" v-model.number="s.participants" type="number" min="1" max="10000" />
      </div>
      <div class="field">
        <label for="mc-d">Duration (minutes)</label
        ><input id="mc-d" v-model.number="s.minutes" type="number" min="1" max="1440" />
      </div>
      <div class="field">
        <label for="mc-h">Average hourly employment cost</label
        ><input id="mc-h" v-model.number="s.hourly" type="number" min="0" step="1" />
      </div>
      <template v-if="!compact">
        <div class="field">
          <label for="mc-w">Meetings per week</label
          ><input id="mc-w" v-model.number="s.perWeek" type="number" min="0" max="100" />
        </div>
        <div class="field">
          <label for="mc-y">Working weeks per year</label
          ><input id="mc-y" v-model.number="s.weeks" type="number" min="0" max="52" />
        </div>
        <div class="field">
          <label for="mc-c">Currency</label
          ><select id="mc-c" v-model="s.currency">
            <option v-for="(v, k) in CURRENCIES" :key="k" :value="k">{{ k }}</option>
          </select>
        </div>
      </template>
    </form>
    <div class="out" aria-live="polite">
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <template v-else>
        <p class="label">Cost per meeting</p>
        <p class="big">{{ money(r.perMeeting, sym) }}</p>
        <table v-if="!compact">
          <tbody>
            <tr>
              <th scope="row">Per week</th>
              <td class="mono">{{ money(r.perWeek, sym) }}</td>
            </tr>
            <tr>
              <th scope="row">Per year</th>
              <td class="mono">
                <strong>{{ money(r.perYear, sym) }}</strong>
              </td>
            </tr>
            <tr>
              <th scope="row">Human hours / year</th>
              <td class="mono">{{ Math.round(r.hoursPerYear).toLocaleString('en-GB') }}</td>
            </tr>
            <tr>
              <th scope="row">Equivalent working days</th>
              <td class="mono">{{ Math.round(r.workingDays).toLocaleString('en-GB') }}</td>
            </tr>
          </tbody>
        </table>
        <p v-else class="mono small">
          Per year at 4/week: <strong>{{ money(r.perMeeting * 4 * 46, sym) }}</strong>
        </p>
        <p class="comment">{{ commentary(r) }}</p>
        <p class="small muted">
          Real arithmetic on the numbers you entered. Not every meeting is wasted money; some are merely expensive.
        </p>
        <ResultActions
          v-if="!compact"
          :text="text"
          :card="card"
          filename="meatproxy-meeting-cost"
          url="https://meatproxy.space/lab/meeting-cost"
          title="This could have been an email"
          @reset="reset"
        />
      </template>
    </div>
  </div>
</template>

<style scoped>
.grid.compact {
  grid-template-columns: 1fr;
}
.grid {
  display: grid;
  gap: 1.25rem;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
}
.compact .big {
  font-size: 2.2rem;
}
@media (max-width: 720px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
.big {
  font: 700 clamp(2rem, 6vw, 3.2rem)/1 var(--f-head);
  margin: 0.2rem 0 1rem;
}
.comment {
  font-family: var(--f-mono);
  border-left: 4px solid var(--meat-raw);
  padding-left: 0.7rem;
  margin-top: 1rem;
}
</style>
