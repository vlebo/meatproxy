<script setup lang="ts">
import { computed, ref } from 'vue';
import { cardSvg, cardText, CARD_THEMES, type CardTheme } from '../../lib/meatcard';
import { copyText, downloadSvg } from '../../lib/sharecard';

// Only public profile fields are passed in from the server.
const props = defineProps<{
  meatId: string;
  username: string;
  avatar: Record<string, string | number>;
  rows: [string, string][];
  url: string;
}>();
const theme = ref<CardTheme>('beige');
const data = computed(() => ({
  id: props.meatId,
  alias: props.username,
  rows: props.rows,
  avatar: props.avatar,
  theme: theme.value,
}));
const svg = computed(() => cardSvg(data.value));
const note = ref('');
async function copy(what: 'text' | 'url') {
  note.value = (await copyText(what === 'text' ? cardText(data.value) : props.url)) ? 'Copied.' : 'Copy failed.';
}
</script>

<template>
  <div>
    <!-- eslint-disable-next-line vue/no-v-html -- SVG built by lib/meatcard.ts, user strings escaped -->
    <div class="card" v-html="svg" />
    <div class="row" style="margin-top: 0.6rem">
      <label class="label" for="pc-theme">Card theme</label>
      <select id="pc-theme" v-model="theme" style="width: auto">
        <option v-for="(t, k) in CARD_THEMES" :key="k" :value="k">{{ t.label }}</option>
      </select>
      <button type="button" class="btn small" @click="downloadSvg(svg, `${meatId}.png`, true, 1200)">PNG</button>
      <button type="button" class="btn small" @click="downloadSvg(svg, `${meatId}.svg`)">SVG</button>
      <button type="button" class="btn small" @click="copy('text')">Copy text</button>
      <button type="button" class="btn small" @click="copy('url')">Copy URL</button>
      <span class="small mono muted" role="status">{{ note }}</span>
    </div>
  </div>
</template>

<style scoped>
.card :deep(svg) {
  width: 100%;
  height: auto;
  display: block;
}
</style>
