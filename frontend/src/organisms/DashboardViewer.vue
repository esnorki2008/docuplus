<script setup lang="ts">
import { computed, ref } from 'vue';
import Badge from '@/atoms/Badge.vue';
import BaseButton from '@/atoms/BaseButton.vue';
import Icon from '@/atoms/Icon.vue';
import SegmentedProgress from '@/atoms/SegmentedProgress.vue';
import AlertBox from '@/molecules/AlertBox.vue';
import AppWindow from '@/molecules/AppWindow.vue';
import DashboardPanel from '@/organisms/DashboardPanel.vue';
import { slug } from '@/shared/lib/export';
import type { AgentError, AgentStep, Dashboard, PresetSummary } from '@/shared/types';

/** Visor derecho: tablero del agente (o precargado), con los pasos en vivo mientras se dibuja. */
interface Props {
  dashboard: Dashboard | null;
  error: AgentError | null;
  loading: boolean;
  steps: AgentStep[];
  pending: Array<{ query_id: string; title: string }>;
  presets: PresetSummary[];
  suggestions: readonly string[];
  llmEnabled: boolean;
}
const props = defineProps<Props>();
const emit = defineEmits<{ ask: [text: string]; preset: [id: string]; dismissError: []; cancel: [] }>();

const showSource = ref(false);
// Cada paso empuja la barra; nunca llega a 100 % hasta que hay tablero.
const progress = computed(() => Math.min(0.08 + props.steps.length * 0.09, 0.94));
const panels = computed(() => {
  if (!props.dashboard) return [];
  const list = props.dashboard.panels.map((p, i) => ({ p, i }));
  return [...list.filter((x) => x.p.chart === 'kpi'), ...list.filter((x) => x.p.chart !== 'kpi')];
});
const meta = computed(() => (props.dashboard ? `TABLERO_${slug(props.dashboard.title).toUpperCase().slice(0, 28)}.DSH` : 'SIN TABLERO'));
// La clave cambia con cada tablero: así los paneles se vuelven a "dibujar".
const boardKey = computed(() => props.dashboard?.panels.map((p) => p.query_id).join('|') ?? '');

</script>

<template>
  <AppWindow id="visor" title="Visor de tableros" :meta="meta" icon="board">
    <template v-if="dashboard && !loading" #toolbar>
      <BaseButton icon="source" :active="showSource" @click="showSource = !showSource">Ver fuente</BaseButton>
      <span class="spacer" />
      <Badge :tone="dashboard.preset ? 'warn' : 'info'" label="ORIGEN">{{ dashboard.preset ? 'PRECARGADO' : 'AGENTE' }}</Badge>
    </template>

    <!-- Nero dibujando: pasos reales del agente + bocetos de los paneles que va guardando -->
    <section v-if="loading" class="live" aria-live="polite">
      <SegmentedProgress :value="progress" label="Armando tablero" />
      <ol class="steps mono">
        <li v-for="(s, i) in steps" :key="i" :class="{ cur: i === steps.length - 1, warn: s.warn }">&gt; {{ s.text }}</li>
        <li v-if="!steps.length" class="cur">&gt; Conectando con el agente…</li>
      </ol>
      <div v-if="pending.length" class="sketches">
        <div v-for="p in pending" :key="p.query_id" class="sketch">
          <span class="mono">{{ p.title }}</span>
          <svg viewBox="0 0 120 50" aria-hidden="true">
            <polyline points="4,44 28,30 52,36 76,14 100,20 116,8" fill="none" stroke="#000080" stroke-width="2" class="trace" />
          </svg>
        </div>
      </div>
      <BaseButton class="cancel" @click="emit('cancel')">Cancelar</BaseButton>
    </section>

    <AlertBox
      v-if="error && !loading"
      :title="error.kind === 'refusal' ? 'Fuera de alcance' : error.kind === 'no_data' ? 'Sin datos suficientes' : 'Error'"
      :message="error.message"
      :suggestions="error.suggestions"
      :tone="error.kind === 'error' ? 'error' : 'warn'"
      @pick="(t) => emit('ask', t)"
      @close="emit('dismissError')"
    />

    <template v-if="dashboard && !loading">
      <header class="dh">
        <h3>{{ dashboard.title }}</h3>
        <p v-if="dashboard.summary" class="summary">{{ dashboard.summary }}</p>
        <div class="tags">
          <Badge label="FUENTE" tone="info">{{ dashboard.source }}</Badge>
          <Badge label="PERIODO">{{ dashboard.period }}</Badge>
          <Badge label="COBERTURA">{{ dashboard.coverage }}</Badge>
          <Badge label="ESTADO" tone="warn">DEMO</Badge>
        </div>
        <ul v-if="dashboard.notes.length" class="notes">
          <li v-for="(n, i) in dashboard.notes" :key="i">{{ n }}</li>
        </ul>
      </header>

      <div :key="boardKey" class="grid">
        <DashboardPanel v-for="x in panels" :key="x.p.query_id + x.i" :panel="x.p" :index="x.i" :source="dashboard.source" />
      </div>

      <section v-if="showSource" class="ficha" aria-label="Ficha técnica">
        <h4><Icon name="source" :size="14" /> Ficha técnica</h4>
        <table class="mono">
          <thead><tr><th>Panel</th><th>query_id</th><th>Columnas</th><th class="r">Reg.</th></tr></thead>
          <tbody>
            <tr v-for="p in dashboard.panels" :key="p.query_id + p.title">
              <td>{{ p.title }}</td>
              <td>{{ p.query_id.slice(0, 8) }}…</td>
              <td>{{ p.columns.map((c) => `${c.name}:${c.type}`).join(', ') }}</td>
              <td class="r">{{ p.total_rows }}</td>
            </tr>
          </tbody>
        </table>
        <p class="mono foot">Filas servidas por el servicio query (solo lectura). Las consultas guardadas caducan en 24 h.</p>
      </section>
    </template>

    <!-- Estado inicial -->
    <section v-if="!dashboard && !loading" class="zero" aria-labelledby="zero-title">
      <h3 id="zero-title">¿Qué tablero quieres ver?</h3>
      <p class="zero-sub">
        Nero consulta la base de datos y dibuja el tablero.
        <template v-if="!llmEnabled"><b>Agente sin llave de OpenRouter:</b> usa un tablero precargado.</template>
      </p>
      <div class="freq">
        <button v-for="s in suggestions" :key="s" type="button" class="freq-btn" :disabled="!llmEnabled" @click="emit('ask', s)">
          <Icon name="board" class="freq-ico" /><span>{{ s }}</span>
        </button>
      </div>
      <h4 class="pre-title">Tableros precargados (demo sin agente)</h4>
      <div class="freq">
        <button v-for="p in presets" :key="p.id" type="button" class="freq-btn" @click="emit('preset', p.id)">
          <Icon name="database" class="freq-ico" />
          <span><b>{{ p.title }}</b><br /><small class="mono">{{ p.source }} · {{ p.period }}</small></span>
        </button>
      </div>
    </section>

    <template #status>
      <span v-if="loading">PASOS: {{ steps.length }} · PANELES: {{ pending.length }}</span>
      <span v-else-if="dashboard">PANELES: {{ dashboard.panels.length }}</span>
      <span v-else>LISTO</span>
      <span>LLM: {{ llmEnabled ? 'ACTIVO' : 'SIN LLAVE' }}</span>
    </template>
  </AppWindow>
</template>

<style scoped>
.spacer { flex: 1; }
.live { display: flex; flex-direction: column; gap: 8px; padding: 10px; background: var(--surface); box-shadow: var(--bevel-in); }
.steps { list-style: none; margin: 0; padding: 6px 8px; max-height: 190px; overflow-y: auto; background: #000; color: #c0c0c0; font-size: var(--fs-small); }
.steps .cur { color: var(--data-lime); }
.steps .warn { color: var(--warn); }
.sketches { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 8px; }
.sketch { padding: 6px; outline: 2px dashed var(--edge-mid); outline-offset: -2px; display: grid; gap: 4px; font-size: var(--fs-meta); }
.trace { stroke-dasharray: 160; animation: trace 1.6s steps(8) infinite; }
@keyframes trace { from { stroke-dashoffset: 160; } to { stroke-dashoffset: 0; } }
.cancel { align-self: flex-end; }

.dh { display: grid; gap: 6px; }
.dh h3 { font-size: 20px; font-weight: 700; }
.summary { margin: 0; font-size: 14px; }
.tags { display: flex; flex-wrap: wrap; gap: 4px; }
.notes { margin: 0; padding: 6px 8px 6px 22px; background: var(--tooltip); border: 1px solid var(--edge-black); font-size: var(--fs-small); }

.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.grid > :deep(.is-kpi) { grid-column: span 1; }
.grid > :deep(.is-table), .grid > :deep(.panel:only-child) { grid-column: 1 / -1; }
@media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }

.ficha { background: var(--surface); box-shadow: var(--bevel-in); padding: 8px 10px; }
.ficha h4 { display: flex; gap: 5px; align-items: center; font-size: 12px; text-transform: uppercase; margin-bottom: 6px; }
.ficha table { width: 100%; border-collapse: collapse; font-size: var(--fs-meta); }
.ficha th, .ficha td { text-align: left; padding: 3px 6px; border-bottom: 1px solid var(--line); vertical-align: top; }
.ficha .r { text-align: right; }
.foot { margin: 6px 0 0; font-size: var(--fs-meta); color: var(--muted); }

.zero h3 { font-size: 20px; }
.zero-sub { margin: 4px 0 10px; color: var(--muted); }
.pre-title { margin: 14px 0 6px; font-size: 13px; text-transform: uppercase; }
.freq { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; }
.freq-btn {
  display: flex; gap: 8px; align-items: flex-start; text-align: left; padding: 10px; cursor: pointer;
  background: var(--face); border: 0; box-shadow: var(--bevel-out); font-size: 13px; color: var(--ink);
}
.freq-btn:hover:not(:disabled) { background: var(--primary); color: var(--on-primary); }
.freq-btn:active:not(:disabled) { box-shadow: var(--bevel-in); }
.freq-btn:disabled { color: var(--edge-mid); cursor: default; }
.freq-ico { flex: none; margin-top: 1px; }
</style>
