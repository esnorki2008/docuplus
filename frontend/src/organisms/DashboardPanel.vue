<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import BaseButton from '@/atoms/BaseButton.vue';
import Icon from '@/atoms/Icon.vue';
import ChartCard from '@/organisms/ChartCard.vue';
import { api, ApiError } from '@/shared/api/client';
import { rowsToTsv } from '@/shared/lib/export';
import { formatNumber } from '@/shared/lib/format';
import { isNumericType, labelOf, toChartSpec, toKpi } from '@/shared/lib/panel';
import type { DashboardPanel, IconName, PanelChart, RowsPage } from '@/shared/types';

const ICON: Record<PanelChart, IconName> = {
  line: 'line', area: 'line', bar: 'bar', hbar: 'bar', stacked: 'bar', donut: 'donut', scatter: 'scatter', table: 'table', kpi: 'kpi',
};

/**
 * Un panel del tablero. Pide sus filas al backend (que las trae de `query`): el LLM nunca
 * tocó estos números. Aparece "dibujándose" con un retraso según su posición.
 */
interface Props {
  panel: DashboardPanel; index: number; source: string;
  /** Ocupa todo el alto de su celda / ventana (cuadrícula y pantalla completa). */
  fill?: boolean;
  /** Dentro de la ventana maximizada: sin botón de maximizar ni arrastre. */
  maximized?: boolean;
  /** Filas ya cargadas (al maximizar no se vuelven a pedir). */
  preloaded?: RowsPage | null;
}
const props = withDefaults(defineProps<Props>(), { fill: false, maximized: false, preloaded: null });
const emit = defineEmits<{ maximize: [page: RowsPage | null] }>();

const page = ref<RowsPage | null>(props.preloaded);
const failed = ref('');
const showTable = ref(props.panel.chart === 'table');
const notice = ref('');

onMounted(async () => {
  if (page.value) return;
  // Pequeña espera escalonada: los paneles se dibujan uno tras otro.
  await new Promise((r) => window.setTimeout(r, props.index * 260));
  try {
    // Solo lo que se dibuja: una página pequeña (las consultas del agente ya vienen agregadas).
    page.value = await api.rows(props.panel.query_id);
  } catch (err) {
    const detail = err instanceof ApiError ? (err.detail as { message?: string } | null) : null;
    failed.value = detail?.message ?? 'No se pudieron cargar las filas.';
  }
});

const spec = computed(() => (page.value && props.panel.chart !== 'table' && props.panel.chart !== 'kpi' ? toChartSpec(props.panel, page.value) : null));
const kpi = computed(() => (page.value && props.panel.chart === 'kpi' ? toKpi(props.panel, page.value) : null));
const truncated = computed(() => !!page.value && page.value.total_rows > page.value.rows.length);

function cell(v: string | number | null, type: string): string {
  if (v === null) return '—';
  if (isNumericType(type) && typeof v === 'number') return formatNumber(v);
  return labelOf(v);
}

function flash(t: string): void {
  notice.value = t;
  window.setTimeout(() => { notice.value = ''; }, 1800);
}
async function copy(): Promise<void> {
  if (!page.value) return;
  try {
    await navigator.clipboard.writeText(rowsToTsv(page.value.columns, page.value.rows));
    flash('COPIADO');
  } catch {
    flash('SIN PORTAPAPELES');
  }
}
</script>

<template>
  <article :class="['panel', `is-${panel.chart}`, { fill, max: maximized }]" :style="{ animationDelay: maximized ? '0s' : `${index * 0.26}s` }">
    <header :class="['ph', { movable: !maximized }]" :title="panel.title">
      <Icon :name="ICON[panel.chart]" :size="14" />
      <h4>{{ panel.title }}</h4>
      <span class="rows mono">{{ panel.total_rows }} reg.</span>
      <button
        v-if="!maximized" type="button" class="ctl"
        :aria-label="`Ver «${panel.title}» en pantalla completa`" title="Pantalla completa"
        @click="emit('maximize', page)"
      ><span class="max-glyph" aria-hidden="true"></span></button>
    </header>

    <div v-if="!page && !failed" class="sketch" aria-busy="true">
      <span class="mono">Dibujando panel…</span>
    </div>
    <p v-else-if="failed" class="fail mono" role="alert">! {{ failed }}</p>

    <template v-else-if="page">
      <div v-if="kpi" class="kpi">
        <span class="kpi-label mono">{{ kpi.label }}</span>
        <span class="kpi-num num">{{ formatNumber(kpi.value) }}</span>
        <span class="kpi-unit">{{ panel.unit }}</span>
        <span v-if="kpi.delta !== null" :class="['kpi-delta', 'mono', kpi.delta >= 0 ? 'up' : 'down']">
          {{ kpi.delta >= 0 ? '▲' : '▼' }} {{ formatNumber(Math.abs(kpi.delta)) }}
          <template v-if="kpi.pct !== null">({{ kpi.pct >= 0 ? '+' : '' }}{{ kpi.pct.toFixed(1) }} %)</template>
          vs {{ kpi.fromLabel }}
        </span>
      </div>

      <div v-else-if="spec && !showTable" class="chart-slot">
        <ChartCard :chart="spec" :compact="!maximized" :fill="fill" />
      </div>

      <div v-else-if="panel.chart !== 'kpi'" class="grid-wrap">
        <table>
          <thead><tr><th v-for="c in page.columns" :key="c.name" :class="{ r: isNumericType(c.type) }" scope="col">{{ c.name }}</th></tr></thead>
          <tbody>
            <tr v-for="(r, i) in page.rows" :key="i">
              <td v-for="(v, j) in r" :key="j" :class="{ r: isNumericType(page.columns[j]?.type ?? '') }">{{ cell(v, page.columns[j]?.type ?? '') }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer class="pf">
        <BaseButton v-if="panel.chart !== 'table' && panel.chart !== 'kpi'" :icon="showTable ? 'line' : 'table'" @click="showTable = !showTable">
          {{ showTable ? 'Gráfico' : 'Tabla' }}
        </BaseButton>
        <BaseButton icon="copy" @click="copy">Copiar</BaseButton>
        <span class="mono note">{{ notice || (truncated ? `Mostrando ${page.rows.length} de ${page.total_rows}` : '') }}</span>
      </footer>
    </template>
  </article>
</template>

<style scoped>
.panel {
  display: flex; flex-direction: column; gap: 6px; min-width: 0; min-height: 0; padding: 6px;
  background: var(--face); box-shadow: var(--bevel-out);
  animation: draw-in .5s steps(5) both;
}
/* aparece "trazándose": primero el marco, luego el contenido (pasos, sin suavizado) */
@keyframes draw-in {
  0% { clip-path: inset(0 100% 100% 0); }
  40% { clip-path: inset(0 0 100% 0); }
  100% { clip-path: inset(0 0 0 0); }
}
.ph { display: flex; align-items: center; gap: 6px; padding: 2px 3px 2px 4px; background: var(--titlebar-inactive); color: var(--on-primary); flex: none; }
.ph.movable { cursor: grab; touch-action: none; user-select: none; }
.panel:focus-within .ph, .panel:hover .ph { background: var(--titlebar); }
/* Botón de maximizar de barra de título Win98: cuadro con borde superior grueso. */
.ctl {
  display: grid; place-items: center; width: 16px; height: 14px; padding: 0; flex: none;
  background: var(--face); border: 0; box-shadow: var(--bevel-out); cursor: pointer;
}
.ctl:active { box-shadow: var(--bevel-in); }
.ctl:focus-visible { outline: 1px dotted #000; outline-offset: -3px; }
.max-glyph { width: 9px; height: 8px; border: 1px solid #000; border-top-width: 2px; box-sizing: border-box; }

/* Modo llenar: el contenido central crece y la gráfica toma ese alto. */
.panel.fill { height: 100%; }
.chart-slot { min-width: 0; }
.fill .chart-slot { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.fill .grid-wrap { flex: 1; min-height: 0; max-height: none; }
.fill .kpi { flex: 1; align-content: center; }
.fill .pf { flex: none; }
.panel.max { animation: none; box-shadow: none; padding: 0; background: transparent; }
.panel.max .ph { display: none; }
.ph h4 { font-size: 12.5px; font-weight: 700; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rows { font-size: var(--fs-meta); }

.sketch {
  display: grid; place-items: center; min-height: 160px;
  background: var(--surface); box-shadow: var(--bevel-in);
  outline: 2px dashed var(--edge-mid); outline-offset: -10px; color: var(--muted); font-size: var(--fs-small);
}
.fail { margin: 0; padding: 10px; background: var(--surface); box-shadow: var(--bevel-in); color: var(--danger); font-size: var(--fs-small); }

.kpi { display: grid; gap: 2px; padding: 12px 14px; background: var(--surface); box-shadow: var(--bevel-in); border-left: 6px solid var(--primary); }
.kpi-label { font-size: var(--fs-meta); color: var(--muted); text-transform: uppercase; }
.kpi-num { font-size: 38px; font-weight: 600; line-height: 1.05; color: var(--ink); }
.kpi-unit { font-size: var(--fs-small); color: var(--muted); }
.kpi-delta { font-size: var(--fs-small); font-weight: 600; }
.kpi-delta.up { color: var(--data-good); }
.kpi-delta.down { color: var(--data-bad); }

.grid-wrap { max-height: 320px; overflow: auto; background: var(--surface); box-shadow: var(--bevel-in); }
table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
th, td { padding: 4px 8px; text-align: left; white-space: nowrap; border-bottom: 1px solid var(--line); }
th { position: sticky; top: 0; background: var(--face); box-shadow: var(--bevel-out); font-family: var(--font-title); font-size: 11.5px; }
tbody tr:nth-child(even) td { background: var(--surface-alt); }
tbody tr:hover td { background: var(--primary); color: var(--on-primary); }
.r { text-align: right; }

.pf { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.note { margin-left: auto; font-size: var(--fs-meta); color: var(--muted); }
@media (prefers-reduced-motion: reduce) { .panel { animation: none; } }
</style>
