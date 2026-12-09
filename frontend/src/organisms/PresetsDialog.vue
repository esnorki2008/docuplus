<script setup lang="ts">
import BaseButton from '@/atoms/BaseButton.vue';
import WinDialog from '@/molecules/WinDialog.vue';
import type { PresetSummary } from '@/shared/types';

/** Ventana emergente de tableros precargados: demo que funciona aunque el agente LLM falle. */
interface Props { open: boolean; presets: PresetSummary[]; loadingId: string | null }
defineProps<Props>();
const emit = defineEmits<{ open: [id: string]; close: [] }>();
</script>

<template>
  <WinDialog :open="open" title="Tableros precargados" :meta="`${presets.length} DEMO · SIN LLM`" icon="board" width="640px" @close="emit('close')">
    <p class="hint">Consultas fijas guardadas por el backend en el servicio query. Úsalas si el agente no responde.</p>
    <ul class="list">
      <li v-for="p in presets" :key="p.id">
        <div class="txt">
          <b>{{ p.title }}</b>
          <span>{{ p.description }}</span>
          <span class="mono meta">{{ p.source }} · {{ p.period }} · {{ p.coverage }}</span>
        </div>
        <BaseButton icon="board" :disabled="!!loadingId" @click="emit('open', p.id)">
          {{ loadingId === p.id ? 'Abriendo…' : 'Abrir' }}
        </BaseButton>
      </li>
      <li v-if="!presets.length" class="mono empty">&gt; Sin conexión con el backend.</li>
    </ul>
  </WinDialog>
</template>

<style scoped>
.hint { margin: 0; font-size: var(--fs-small); color: var(--muted); }
.list { list-style: none; margin: 0; padding: 0; background: var(--surface); box-shadow: var(--bevel-in); }
.list li { display: flex; gap: 10px; align-items: center; padding: 8px 10px; border-bottom: 1px solid var(--line); }
.list li:last-child { border-bottom: 0; }
.txt { display: grid; gap: 2px; flex: 1; min-width: 0; font-size: 13px; }
.meta { font-size: var(--fs-meta); color: var(--muted); }
.empty { color: var(--faint); font-size: var(--fs-small); }
</style>
