<script setup lang="ts">
import { ref } from 'vue';
import AvatarBuilder from '../lab/AvatarBuilder.vue';
import type { AvatarConfig } from '../../lib/avatar';

const props = defineProps<{ initial: AvatarConfig }>();
const value = ref<AvatarConfig>({ ...props.initial });
</script>

<template>
  <div>
    <AvatarBuilder v-model="value" />
    <!-- Submitted by the surrounding server-rendered form -->
    <input type="hidden" name="avatar" data-type="json" :value="JSON.stringify(value)" />
  </div>
</template>
