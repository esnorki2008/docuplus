<script setup lang="ts">
/** Etiqueta técnica de trazabilidad: «FUENTE: INE» con borde de 1px. */
interface Props {
  label?: string;
  tone?: 'neutral' | 'ok' | 'err' | 'info' | 'warn';
}
withDefaults(defineProps<Props>(), { label: '', tone: 'neutral' });
</script>

<template>
  <span :class="['tag', tone]">
    <span v-if="label" class="k">{{ label }}</span>
    <span class="v"><slot /></span>
  </span>
</template>

<style scoped>
.tag {
  display: inline-flex; align-items: stretch; white-space: nowrap;
  border: 1px solid var(--edge-dark); border-radius: var(--r0);
  font-family: var(--font-mono); font-size: var(--fs-meta); line-height: 1;
  background: var(--surface);
}
.k {
  padding: 4px 6px; background: var(--edge-dark); color: #ffffff;
  text-transform: uppercase; letter-spacing: .06em; font-weight: 600;
}
.v { padding: 4px 7px; font-weight: 500; color: var(--ink); }
.ok { border-color: var(--data-good); } .ok .k { background: var(--data-good); } .ok .v { color: var(--data-good); }
.err { border-color: var(--danger); } .err .k { background: var(--danger); } .err .v { color: var(--danger); }
.info { border-color: var(--primary); } .info .k { background: var(--primary); }
.warn { border-color: var(--data-bad); } .warn .k { background: var(--data-bad); } .warn .v { color: var(--data-bad); }
</style>
