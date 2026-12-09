<script setup lang="ts">
import BaseButton from '@/atoms/BaseButton.vue';
import Chip from '@/atoms/Chip.vue';
import Icon from '@/atoms/Icon.vue';

/** Cuadro de alerta clásico: borde sólido, qué faltó y qué probar en su lugar. */
interface Props {
  title: string;
  message: string;
  suggestions?: string[];
  tone?: 'warn' | 'error';
}
withDefaults(defineProps<Props>(), { suggestions: () => [], tone: 'warn' });
const emit = defineEmits<{ pick: [text: string]; close: [] }>();
</script>

<template>
  <div :class="['alert', tone]" role="alert">
    <div class="head">
      <Icon name="alert" class="ico" />
      <strong>{{ title }}</strong>
      <BaseButton class="close" aria-label="Cerrar alerta" @click="emit('close')">Cerrar</BaseButton>
    </div>
    <p class="msg">{{ message }}</p>
    <div v-if="suggestions.length" class="alts">
      <span class="mono">Prueba con:</span>
      <Chip v-for="s in suggestions" :key="s" @click="emit('pick', s)">{{ s }}</Chip>
    </div>
  </div>
</template>

<style scoped>
.alert { border: 2px solid var(--data-bad-fill); background: #fff7f2; border-radius: var(--r0); }
.alert.error { border-color: var(--danger); background: #fff4f4; }
.head {
  display: flex; align-items: center; gap: 8px; padding: 6px 8px;
  border-bottom: 1px solid currentColor; color: var(--data-bad);
}
.error .head { color: var(--danger); }
.head strong { font-family: var(--font-title); font-size: 14px; letter-spacing: .02em; }
.close { margin-left: auto; }
.msg { margin: 0; padding: 8px 10px 4px; color: var(--ink); }
.alts { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; padding: 6px 10px 10px; }
.alts .mono { font-size: var(--fs-small); color: var(--muted); }
</style>
