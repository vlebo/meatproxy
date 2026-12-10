<script setup lang="ts">
import { computed } from 'vue';

const props = defineProps<{ label: string; value: number; invert?: boolean }>();
// invert: high values are bad (stress, hunger, meeting load)
const tone = computed(() => {
  const v = props.invert ? 100 - props.value : props.value;
  return v < 25 ? 'bg-err' : v < 50 ? 'bg-warn' : 'bg-accent';
});
</script>

<template>
  <div class="grid grid-cols-[6.5rem_1fr_2.5rem] items-center gap-2 font-mono text-xs">
    <span class="text-ink-2">{{ label }}</span>
    <span
      class="h-2.5 border border-line"
      role="meter"
      :aria-label="label"
      :aria-valuenow="Math.round(value)"
      aria-valuemin="0"
      aria-valuemax="100"
    >
      <span class="block h-full transition-[width] duration-500" :class="tone" :style="{ width: `${value}%` }" />
    </span>
    <span class="text-right">{{ Math.round(value) }}</span>
  </div>
</template>
