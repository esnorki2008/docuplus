<script setup lang="ts">
/** Barra de progreso de bloques cuadrados (en vez de spinner genérico). */
interface Props { value: number; blocks?: number; label?: string }
const props = withDefaults(defineProps<Props>(), { blocks: 18, label: 'Progreso' });
</script>

<template>
  <div class="prog" role="progressbar" :aria-label="label" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="Math.round(props.value * 100)">
    <i v-for="i in blocks" :key="i" :class="{ on: i / blocks <= value + 1e-6 }" />
  </div>
</template>

<style scoped>
.prog {
  display: grid; grid-template-columns: repeat(v-bind(blocks), 1fr); gap: 2px;
  padding: 3px; background: var(--surface); box-shadow: var(--bevel-in);
  height: 20px;
}
.prog i { background: transparent; }
.prog i.on { background: var(--primary); animation: blink-in .18s steps(2); }
@keyframes blink-in { from { opacity: 0; } to { opacity: 1; } }
</style>
