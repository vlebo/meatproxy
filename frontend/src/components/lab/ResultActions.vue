<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue';
import { copyText, downloadCard, nativeShare, type Card } from '../../lib/sharecard';

const props = defineProps<{ text: string; card?: Card; filename: string; url: string; title: string }>();
const emit = defineEmits<{ reset: [] }>();
const note = ref('');
let timer = 0; // one at a time: an older message's timer must not clear a newer one
const flash = (m: string) => {
  clearTimeout(timer);
  note.value = m;
  timer = window.setTimeout(() => (note.value = ''), 2500);
};
onUnmounted(() => clearTimeout(timer));
// After mount: the server can't know, and a different first render would be a hydration mismatch.
const canShare = ref(false);
onMounted(() => {
  canShare.value = 'share' in navigator;
});

async function copy() {
  flash((await copyText(props.text)) ? 'Copied to clipboard.' : 'Copy failed. Select the text manually.');
}
async function copyLink() {
  flash((await copyText(props.url)) ? 'Link copied. (Your inputs are not in it.)' : 'Copy failed.');
}
async function png() {
  if (props.card) {
    await downloadCard(props.card, props.filename);
    flash('PNG generated locally.');
  }
}
async function share() {
  if (!(await nativeShare(props.title, props.text, props.url))) flash('Sharing was cancelled or is unavailable.');
}
</script>

<template>
  <div class="row actions no-print">
    <button type="button" class="btn small" @click="copy">Copy result</button>
    <button v-if="card" type="button" class="btn small" @click="png">Download PNG</button>
    <button type="button" class="btn small" @click="copyLink">Copy link</button>
    <button v-if="canShare" type="button" class="btn small" @click="share">Share…</button>
    <button type="button" class="btn small ghost" @click="emit('reset')">Reset</button>
    <span class="small mono muted" role="status" aria-live="polite">{{ note }}</span>
  </div>
</template>

<style scoped>
.actions {
  margin-top: 1rem;
}
</style>
