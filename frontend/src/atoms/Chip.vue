<script setup lang="ts">
/** Consulta rápida: botón plano Win95 (sin cápsula ni gradiente). */
interface Props { small?: boolean }
withDefaults(defineProps<Props>(), { small: false });
</script>

<template>
  <button type="button" :class="['chip', { small }]"><slot /></button>
</template>

<style scoped>
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  background: var(--face); color: var(--ink); border: 0; border-radius: 0;
  box-shadow: var(--bevel-out);
  padding: 5px 10px; cursor: pointer; font-size: var(--fs-small);
  text-align: left;
}
.chip:hover { background: var(--primary); color: var(--on-primary); }
.chip:active { box-shadow: var(--bevel-in); }
.chip.small { padding: 3px 8px; font-size: var(--fs-meta); }
</style>
