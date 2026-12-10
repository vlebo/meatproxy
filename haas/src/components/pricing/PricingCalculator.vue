<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { instances } from '~/data/instances';
import { addons, plans, pricingModels } from '~/data/pricing';
import { provisionableRegions } from '~/data/regions';
import { calculate, defaultInput, LIMITS, sanitize, summary, usd, type PricingInput } from '~/lib/pricing/calculate';

const fresh = (): PricingInput => structuredClone(defaultInput);
const form = reactive<PricingInput>(fresh());
const copied = ref('');

onMounted(() => {
  const id = new URLSearchParams(location.search).get('instance');
  if (id && instances.some((i) => i.id === id)) form.instanceId = id;
});

const result = computed(() => calculate(form));

/** Keep numeric fields valid as the user types: clamp on blur/change, never NaN. */
function fix(key: 'replicas' | 'hoursPerDay' | 'daysPerMonth') {
  form[key] = sanitize(form)[key];
}

function reset() {
  Object.assign(form, fresh());
}

async function copy() {
  try {
    await navigator.clipboard.writeText(summary(form));
    copied.value = 'Summary copied.';
  } catch {
    copied.value = 'Copy failed. Your clipboard may be in a meeting.';
  }
  setTimeout(() => (copied.value = ''), 2500);
}
</script>

<template>
  <div class="grid gap-6 lg:grid-cols-[1.25fr_1fr]" data-testid="pricing-calculator">
    <form class="panel" @submit.prevent>
      <div class="panel-head"><span>Configuration</span><span>All prices fictional</span></div>
      <div class="grid gap-5 p-5 sm:grid-cols-2">
        <label class="block sm:col-span-2">
          <span class="label">Instance type</span>
          <select v-model="form.instanceId" class="field mt-1" data-testid="calc-instance">
            <option v-for="i in instances" :key="i.id" :value="i.id">
              {{ i.id }} · {{ i.name }} · {{ usd(i.hourlyPrice) }}/hr
            </option>
          </select>
        </label>
        <label class="block">
          <span class="label">Number of instances</span>
          <input
            v-model.number="form.replicas"
            type="number"
            inputmode="numeric"
            :min="LIMITS.replicas.min"
            :max="LIMITS.replicas.max"
            step="1"
            class="field mt-1"
            data-testid="calc-replicas"
            @change="fix('replicas')"
          />
        </label>
        <label class="block">
          <span class="label">Operating hours / day</span>
          <input
            v-model.number="form.hoursPerDay"
            type="number"
            inputmode="numeric"
            :min="LIMITS.hoursPerDay.min"
            :max="LIMITS.hoursPerDay.max"
            step="1"
            class="field mt-1"
            data-testid="calc-hours"
            @change="fix('hoursPerDay')"
          />
        </label>
        <label class="block">
          <span class="label">Working days / month</span>
          <input
            v-model.number="form.daysPerMonth"
            type="number"
            inputmode="numeric"
            :min="LIMITS.daysPerMonth.min"
            :max="LIMITS.daysPerMonth.max"
            step="1"
            class="field mt-1"
            data-testid="calc-days"
            @change="fix('daysPerMonth')"
          />
        </label>
        <label class="block">
          <span class="label">Pricing model</span>
          <select v-model="form.model" class="field mt-1" data-testid="calc-model">
            <option v-for="m in pricingModels" :key="m.id" :value="m.id">{{ m.name }} (×{{ m.multiplier }})</option>
          </select>
        </label>
        <label class="block">
          <span class="label">Region</span>
          <select v-model="form.regionId" class="field mt-1" data-testid="calc-region">
            <option v-for="r in provisionableRegions" :key="r.id" :value="r.id">{{ r.id }} (×{{ r.priceMultiplier }})</option>
          </select>
        </label>
        <label class="block">
          <span class="label">Platform plan</span>
          <select v-model="form.plan" class="field mt-1" data-testid="calc-plan">
            <option v-for="p in plans" :key="p.id" :value="p.id">
              {{ p.name }} ({{ usd(p.monthlyFee) }}/mo{{ p.id === 'enterprise' ? ', indicative' : '' }})
            </option>
          </select>
        </label>
        <fieldset class="sm:col-span-2">
          <legend class="label">Add-ons</legend>
          <div class="mt-2 grid gap-2 sm:grid-cols-2">
            <label
              v-for="a in addons"
              :key="a.id"
              class="flex cursor-pointer items-start gap-3 border-2 border-line p-3 has-[:checked]:bg-accent has-[:checked]:text-on-accent"
            >
              <input
                v-model="form.addons[a.id]"
                type="checkbox"
                class="mt-1 h-4 w-4 accent-[var(--mp-ink)]"
                :data-testid="`calc-addon-${a.id}`"
              />
              <span>
                <span class="block font-mono text-sm font-medium">{{ a.name }}</span>
                <span class="block text-xs opacity-80"
                  >{{ usd(a.price) }}
                  {{ a.unit === 'per-instance-day' ? 'per instance per working day' : 'per instance per month' }}</span
                >
              </span>
            </label>
          </div>
        </fieldset>
      </div>
    </form>

    <section class="panel self-start lg:sticky lg:top-24" aria-labelledby="estimate-h">
      <div class="panel-head">
        <h3 id="estimate-h" class="!font-mono !text-[0.72rem] !font-medium !tracking-[0.08em]">Monthly estimate</h3>
        <span>USD</span>
      </div>
      <div class="p-5">
        <p class="font-display text-5xl font-bold" data-testid="calc-total" aria-live="polite">{{ usd(result.totalMonthly) }}</p>
        <p class="font-mono text-xs text-ink-2">per month · {{ usd(result.annual) }} per year</p>

        <table class="mt-6 w-full font-mono text-sm">
          <caption class="sr-only">
            Cost breakdown
          </caption>
          <tbody>
            <tr class="border-t border-line/30">
              <th scope="row" class="py-1.5 text-left font-normal text-ink-2">Hourly compute</th>
              <td class="text-right" data-testid="calc-hourly">{{ usd(result.hourlyCompute) }}</td>
            </tr>
            <tr class="border-t border-line/30">
              <th scope="row" class="py-1.5 text-left font-normal text-ink-2">Monthly compute</th>
              <td class="text-right" data-testid="calc-compute">{{ usd(result.monthlyCompute) }}</td>
            </tr>
            <tr class="border-t border-line/30">
              <th scope="row" class="py-1.5 text-left font-normal text-ink-2">Add-ons</th>
              <td class="text-right" data-testid="calc-addons">{{ usd(result.monthlyAddons) }}</td>
            </tr>
            <tr class="border-t border-line/30">
              <th scope="row" class="py-1.5 text-left font-normal text-ink-2">Platform fee</th>
              <td class="text-right">{{ usd(result.platformFee) }}</td>
            </tr>
            <tr class="border-t-2 border-line">
              <th scope="row" class="py-1.5 text-left">Annual</th>
              <td class="text-right font-bold">{{ usd(result.annual) }}</td>
            </tr>
          </tbody>
        </table>

        <dl class="mt-6 grid grid-cols-2 gap-3 font-mono text-xs">
          <div class="border-2 border-line p-3">
            <dt class="text-ink-2">COFFEE</dt>
            <dd class="mt-1 text-lg font-bold">~{{ result.coffeeCupsPerMonth.toLocaleString() }} cups</dd>
          </div>
          <div class="border-2 border-line p-3">
            <dt class="text-ink-2">BIO CORES</dt>
            <dd class="mt-1 text-lg font-bold">{{ result.cores }}</dd>
          </div>
          <div class="col-span-2 border-2 border-line p-3">
            <dt class="text-ink-2">SINGLE POINTS OF FAILURE</dt>
            <dd class="mt-1">{{ result.singlePointsOfFailure.join('; ') }}</dd>
          </div>
        </dl>

        <ul v-if="result.warnings.length" class="mt-5 space-y-2" data-testid="calc-warnings">
          <li v-for="w in result.warnings" :key="w" class="border-l-4 border-warn bg-bg-2 px-3 py-2 text-sm" role="status">
            {{ w }}
          </li>
        </ul>

        <div class="mt-6 flex flex-wrap gap-3">
          <button type="button" class="btn btn-sm" data-testid="calc-copy" @click="copy">Copy summary</button>
          <button type="button" class="btn btn-sm" data-testid="calc-reset" @click="reset">Reset</button>
        </div>
        <p class="mt-2 min-h-5 font-mono text-xs" aria-live="polite">{{ copied }}</p>
      </div>
    </section>
  </div>
</template>
