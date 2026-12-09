<script setup lang="ts">
import WinDialog from '@/molecules/WinDialog.vue';
import type { CatalogTable } from '@/shared/types';

/** Ventana emergente con el catálogo real de la base (servicio query). */
interface Props { open: boolean; tables: CatalogTable[] }
defineProps<Props>();
const emit = defineEmits<{ close: [] }>();
</script>

<template>
  <WinDialog :open="open" title="Catálogo de datos" :meta="`${tables.length} TABLAS · SOLO LECTURA`" icon="database" width="980px" @close="emit('close')">
    <p class="hint">Tablas y vistas que Nero puede consultar. Las vistas <code>query_views.*</code> ya vienen listas para cruzar por año y departamento.</p>
    <div class="wrap">
      <table>
        <caption class="sr-only">Tablas y vistas que el agente puede consultar</caption>
        <colgroup><col class="c-t" /><col class="c-d" /><col /><col class="c-s" /><col class="c-n" /></colgroup>
        <thead><tr><th scope="col">Tabla</th><th scope="col">Dataset</th><th scope="col">Descripción</th><th scope="col">Fuente</th><th scope="col" class="r">Filas</th></tr></thead>
        <tbody>
          <tr v-for="t in tables" :key="t.table">
            <td class="mono">{{ t.table.replace('query_views.', '') }}</td>
            <td>{{ t.dataset }}</td>
            <td class="wrapcell">{{ t.description }}</td>
            <td class="wrapcell">{{ t.source }}</td>
            <td class="r mono">{{ t.rows }}</td>
          </tr>
          <tr v-if="!tables.length"><td colspan="5" class="empty mono">&gt; Servicio query no disponible.</td></tr>
        </tbody>
      </table>
    </div>
  </WinDialog>
</template>

<style scoped>
.hint { margin: 0; font-size: var(--fs-small); color: var(--muted); }
.wrap { max-height: 62vh; overflow: auto; background: var(--surface); box-shadow: var(--bevel-in); }
table { width: 100%; border-collapse: collapse; font-size: 12.5px; table-layout: fixed; }
.c-t { width: 200px; } .c-d { width: 124px; } .c-s { width: 190px; } .c-n { width: 60px; }
th, td { padding: 5px 8px; text-align: left; vertical-align: top; border-bottom: 1px solid var(--line); overflow-wrap: break-word; }
th { position: sticky; top: 0; z-index: 1; background: var(--face); box-shadow: var(--bevel-out); font-family: var(--font-title); font-size: 11.5px; }
.wrapcell { white-space: normal; line-height: 1.35; }
tbody tr:nth-child(even) td { background: var(--surface-alt); }
tbody tr:hover td { background: var(--primary); color: var(--on-primary); }
.r { text-align: right; }
.empty { color: var(--faint); }
</style>
