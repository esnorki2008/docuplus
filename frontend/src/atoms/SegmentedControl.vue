<script setup lang="ts">
import Icon from '@/atoms/Icon.vue';
import type { SegmentOption } from '@/shared/types';

/** Grupo de botones de alternancia con bisel (estilo barra de herramientas). */
interface Props { options: SegmentOption[]; label: string }
defineProps<Props>();

const model = defineModel<string>({ required: true });
</script>

<template>
  <div class="seg" role="radiogroup" :aria-label="label">
    <button
      v-for="opt in options"
      :key="opt.value"
      type="button"
      role="radio"
      :class="{ active: model === opt.value }"
      :aria-checked="model === opt.value"
      @click="model = opt.value"
    >
      <Icon v-if="opt.icon" :name="opt.icon" />
      <span>{{ opt.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.seg { display: inline-flex; border: 1px solid var(--edge-dark); border-radius: var(--r1); background: var(--face); }
.seg button {
  display: inline-flex; align-items: center; gap: 5px; height: 26px; padding: 0 9px;
  border: 0; border-right: 1px solid var(--edge-mid); background: transparent;
  box-shadow: var(--bevel-out); color: var(--ink); cursor: pointer;
  font-size: var(--fs-small); font-weight: 600;
}
.seg button:last-child { border-right: 0; }
.seg button:hover { color: var(--primary); }
.seg button.active { background: var(--primary-soft); color: var(--primary); box-shadow: var(--bevel-in); }
</style>
