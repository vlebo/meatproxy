<script setup lang="ts">
import { computed } from 'vue';
import { avatarSvg, LABELS, OPTIONS, resolve, type AvatarConfig } from '../../lib/avatar';

const model = defineModel<AvatarConfig>({ required: true });
const resolved = computed(() => resolve(model.value));
const svg = computed(() => avatarSvg(model.value, 128, 'Your biological representation preview'));
const keys = Object.keys(OPTIONS) as (keyof typeof OPTIONS)[];
const names: Record<string, string> = {
  base: 'Base',
  palette: 'Colour palette',
  head: 'Hair / head',
  glasses: 'Glasses',
  hat: 'Hat',
  accessory: 'Accessory',
  bg: 'Background',
};
function set(k: keyof typeof OPTIONS, v: number) {
  model.value = { ...model.value, [k]: v };
}
function randomize() {
  model.value = { seed: Math.random().toString(36).slice(2, 10) };
}
</script>

<template>
  <div class="builder">
    <!-- eslint-disable-next-line vue/no-v-html -- SVG built from numeric palette indices (lib/avatar.ts) -->
    <div class="preview" v-html="svg" />
    <div class="opts">
      <div v-for="k in keys" :key="k" class="field">
        <label :for="`av-${k}`">{{ names[k] }}</label>
        <select :id="`av-${k}`" :value="resolved[k]" @change="set(k, Number(($event.target as HTMLSelectElement).value))">
          <option v-for="(l, i) in LABELS[k]" :key="i" :value="i">{{ l }}</option>
        </select>
      </div>
      <button type="button" class="btn small" @click="randomize">Randomize</button>
    </div>
  </div>
</template>

<style scoped>
.builder {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 1rem;
  align-items: start;
}
.preview {
  border: 1px solid var(--border);
  width: 130px;
  height: 130px;
  line-height: 0;
}
.opts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 0 0.8rem;
}
@media (max-width: 520px) {
  .builder {
    grid-template-columns: 1fr;
  }
}
</style>
