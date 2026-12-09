<script setup lang="ts">
import Icon from '@/atoms/Icon.vue';
import { renderBold } from '@/shared/lib/format';
import type { ChatMessage } from '@/shared/types';

interface Props { message: ChatMessage }
defineProps<Props>();
</script>

<template>
  <div :class="['msg', message.role]">
    <span class="who" aria-hidden="true">
      <Icon :name="message.role === 'agent' ? 'paw' : 'chat'" :size="14" />
    </span>
    <span class="sr-only">{{ message.role === 'agent' ? 'Nero:' : 'Tú:' }}</span>
    <!-- renderBold escapa el HTML antes de aplicar negritas -->
    <p v-html="renderBold(message.text)"></p>
  </div>
</template>

<style scoped>
.msg { display: flex; gap: 6px; align-items: flex-start; max-width: 94%; }
.who {
  flex: none; display: grid; place-items: center; width: 22px; height: 22px; margin-top: 1px;
  border: 1px solid var(--edge-dark); background: var(--face); box-shadow: var(--bevel-out); color: var(--primary);
}
.msg p {
  margin: 0; padding: 6px 9px; font-size: 13.5px; line-height: 1.4;
  border: 1px solid var(--line); border-radius: var(--r1); background: var(--surface);
}
.msg.agent p :deep(strong) { color: var(--primary); }
.msg.user { align-self: flex-end; flex-direction: row-reverse; }
.msg.user .who { color: var(--edge-dark); }
.msg.user p { background: var(--primary); border-color: #00268a; color: var(--on-primary); font-weight: 500; }
</style>
