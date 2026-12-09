<script setup lang="ts">
import Icon from '@/atoms/Icon.vue';
import type { IconName } from '@/shared/types';

/** Ventana de escritorio Y2K: barra de título técnica + barra de herramientas opcional. */
interface Props {
  title: string;
  /** Metadato técnico a la derecha, p. ej. «SYS://GT-DATA-V1.0». */
  meta?: string;
  icon?: IconName;
  /** id para aria-labelledby. */
  id: string;
}
withDefaults(defineProps<Props>(), { meta: '', icon: 'database' });
</script>

<template>
  <section class="win" :aria-labelledby="`${id}-title`">
    <header class="bar">
      <Icon :name="icon" class="bar-icon" />
      <h2 :id="`${id}-title`" class="title">{{ title }}</h2>
      <span v-if="meta" class="meta">{{ meta }}</span>
      <span class="ctl" aria-hidden="true"><i>_</i><i>□</i><i>×</i></span>
    </header>
    <div v-if="$slots.toolbar" class="toolbar"><slot name="toolbar" /></div>
    <div class="body"><slot /></div>
    <footer v-if="$slots.status" class="status"><slot name="status" /></footer>
  </section>
</template>

<style scoped>
.win {
  display: flex; flex-direction: column; min-width: 0;
  background: var(--face);
  border: 0; border-radius: 0; padding: 3px;
  box-shadow: var(--bevel-out);
}
.bar {
  display: flex; align-items: center; gap: 8px; min-height: 28px; padding: 3px 8px;
  background: var(--titlebar); color: var(--titlebar-ink);
}
.bar-icon { color: var(--titlebar-ink); }
.title {
  font-family: var(--font-title); font-size: 13px; font-weight: 700; letter-spacing: .02em;
}
.meta {
  margin-left: auto; font-family: var(--font-mono); font-size: var(--fs-meta);
  color: #c0c0c0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.toolbar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
  padding: 4px 6px; margin-top: 2px; border-bottom: 1px solid var(--edge-mid);
  box-shadow: 0 1px 0 var(--edge-light);
}
.ctl { display: inline-flex; gap: 2px; margin-left: 6px; }
.ctl i {
  display: grid; place-items: center; width: 16px; height: 14px; font: 700 11px/1 var(--font-title); font-style: normal;
  background: var(--face); color: var(--ink); box-shadow: var(--bevel-out);
}
.ctl i:last-child { margin-left: 2px; }
.body { padding: 10px; min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 10px; }
.status {
  display: flex; gap: 12px; flex-wrap: wrap; padding: 3px 8px;
  margin-top: 2px; box-shadow: var(--bevel-field);
  font-family: var(--font-mono); font-size: var(--fs-meta); color: var(--ink);
}
</style>
