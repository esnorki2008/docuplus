<script setup lang="ts">
import Icon from '@/atoms/Icon.vue';
import type { IconName } from '@/shared/types';

/**
 * gel  → botón por defecto de Win95: gris, borde negro extra y texto en negrita.
 * tool → botón de barra de herramientas con bisel de 2px. Colores planos, sin gradientes.
 */
interface Props {
  variant?: 'gel' | 'tool';
  icon?: IconName;
  active?: boolean;
  disabled?: boolean;
  type?: 'button' | 'submit';
}
withDefaults(defineProps<Props>(), { variant: 'tool', icon: undefined, active: false, disabled: false, type: 'button' });
</script>

<template>
  <button :type="type" :disabled="disabled" :class="['btn', variant, { on: active }]" :aria-pressed="variant === 'tool' ? active : undefined">
    <Icon v-if="icon" :name="icon" />
    <span v-if="$slots.default" class="label"><slot /></span>
  </button>
</template>

<style scoped>
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  cursor: pointer; white-space: nowrap; line-height: 1; color: var(--ink);
  background: var(--face); border: 0; border-radius: 0; box-shadow: var(--bevel-out);
}
.btn:disabled { cursor: default; color: var(--edge-mid); text-shadow: 1px 1px 0 var(--edge-light); }
.btn:focus-visible { outline: 1px dotted var(--edge-black); outline-offset: -5px; }
.btn:active:not(:disabled), .btn.on { box-shadow: var(--bevel-in); }
.btn:active:not(:disabled) .label, .btn:active:not(:disabled) :deep(svg) { transform: translate(1px, 1px); }

.tool { height: 28px; padding: 0 9px; font-size: var(--fs-small); }
.tool.on { background: var(--surface-alt); font-weight: 700; }

/* botón por defecto: marco negro de 1px por fuera del bisel */
.gel {
  height: 34px; padding: 0 16px; font-size: var(--fs-body); font-weight: 700;
  outline: 1px solid var(--edge-black);
}
.gel:hover:not(:disabled) { background: #d4d4d4; }
.gel:disabled { outline-color: var(--edge-mid); }
</style>
