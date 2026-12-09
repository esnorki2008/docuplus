<script setup lang="ts">
/** Globo de ayuda clásico (amarillo, borde negro de 1px) que apunta hacia Nero. */
interface Props { text: string }
defineProps<Props>();
</script>

<template>
  <div class="balloon-wrap">
    <Transition name="pop" mode="out-in">
      <p :key="text" class="balloon" role="status" aria-live="polite">{{ text }}</p>
    </Transition>
  </div>
</template>

<style scoped>
.balloon-wrap { position: relative; }
.balloon {
  position: relative; margin: 0;
  background: var(--tooltip); color: var(--edge-black);
  border: 1px solid var(--edge-black); border-radius: var(--r1);
  padding: 7px 10px; font-size: var(--fs-small); line-height: 1.35;
  box-shadow: var(--drop);
}
/* colita hacia la izquierda (donde está Nero) */
.balloon::before, .balloon::after {
  content: ''; position: absolute; top: 12px; width: 0; height: 0; border-style: solid;
}
.balloon::before { left: -9px; border-width: 6px 9px 6px 0; border-color: transparent var(--edge-black) transparent transparent; }
.balloon::after { left: -7px; top: 13px; border-width: 5px 8px 5px 0; border-color: transparent var(--tooltip) transparent transparent; }

.pop-enter-active { transition: transform .18s steps(3), opacity .18s; }
.pop-leave-active { transition: opacity .08s; }
.pop-enter-from { transform: translateX(-4px); opacity: 0; }
.pop-leave-to { opacity: 0; }
</style>
