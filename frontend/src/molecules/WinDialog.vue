<script setup lang="ts">
import { onMounted, ref, watch } from 'vue';
import Icon from '@/atoms/Icon.vue';
import type { IconName } from '@/shared/types';

/**
 * Ventana emergente estilo Win95 sobre <dialog> nativo: modal real (foco atrapado, Esc
 * cierra, el fondo no recibe clics), con barra de título y botón de cerrar funcional.
 */
interface Props { open: boolean; title: string; meta?: string; icon?: IconName; width?: string; fullscreen?: boolean }
const props = withDefaults(defineProps<Props>(), { meta: '', icon: 'database', width: '760px', fullscreen: false });
const emit = defineEmits<{ close: [] }>();

const el = ref<HTMLDialogElement | null>(null);
const titleId = `dlg-${Math.random().toString(36).slice(2, 8)}`;

function sync(): void {
  const d = el.value;
  if (!d) return;
  if (props.open && !d.open) d.showModal();
  if (!props.open && d.open) d.close();
}
watch(() => props.open, sync);
onMounted(sync);

// Clic en el fondo (fuera de la ventana) también cierra.
function onBackdrop(e: MouseEvent): void {
  if (e.target === el.value) emit('close');
}
</script>

<template>
  <dialog ref="el" :class="['dlg', { full: fullscreen }]" :style="fullscreen ? undefined : { width: `min(${width}, calc(100vw - 24px))` }" :aria-labelledby="titleId" @close="emit('close')" @click="onBackdrop">
    <div class="win">
      <header class="bar">
        <Icon :name="icon" class="ico" />
        <h2 :id="titleId">{{ title }}</h2>
        <span v-if="meta" class="meta">{{ meta }}</span>
        <button type="button" class="x" aria-label="Cerrar ventana" @click="emit('close')">×</button>
      </header>
      <div class="body"><slot /></div>
    </div>
  </dialog>
</template>

<style scoped>
.dlg { padding: 0; border: 0; background: transparent; max-height: calc(100vh - 32px); overflow: visible; }
.dlg::backdrop { background: rgba(0, 0, 0, .35); }
.dlg[open] { animation: pop .18s steps(3); }
@keyframes pop { from { transform: scale(.92); opacity: .4; } to { transform: scale(1); opacity: 1; } }
.win { display: flex; flex-direction: column; max-height: calc(100vh - 32px); padding: 3px; background: var(--face); box-shadow: var(--bevel-out), 2px 2px 0 #000; }
.bar { display: flex; align-items: center; gap: 8px; min-height: 26px; padding: 2px 3px 2px 8px; background: var(--titlebar); color: var(--titlebar-ink); }
.ico { color: var(--titlebar-ink); }
h2 { font-family: var(--font-title); font-size: 13px; font-weight: 700; }
.meta { margin-left: auto; font-family: var(--font-mono); font-size: var(--fs-meta); color: #c0c0c0; white-space: nowrap; }
.x {
  display: grid; place-items: center; width: 18px; height: 16px; margin-left: 6px; padding: 0;
  font: 700 12px/1 var(--font-title); color: var(--ink); background: var(--face); border: 0; box-shadow: var(--bevel-out); cursor: pointer;
}
.x:active { box-shadow: var(--bevel-in); }
.x:focus-visible { outline: 1px dotted #000; outline-offset: -4px; }
.body { padding: 10px; overflow: auto; display: flex; flex-direction: column; gap: 10px; }
/* Ventana maximizada (Win98): ocupa la pantalla dejando un margen mínimo. */
.dlg.full { width: calc(100vw - 16px); height: calc(100vh - 16px); max-width: none; max-height: none; }
.dlg.full .win { height: 100%; max-height: none; }
.dlg.full .body { flex: 1; min-height: 0; }
@media (prefers-reduced-motion: reduce) { .dlg[open] { animation: none; } }
</style>
