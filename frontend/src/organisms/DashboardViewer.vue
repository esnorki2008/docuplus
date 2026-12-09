<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import Badge from '@/atoms/Badge.vue';
import BaseButton from '@/atoms/BaseButton.vue';
import Icon from '@/atoms/Icon.vue';
import SegmentedProgress from '@/atoms/SegmentedProgress.vue';
import AlertBox from '@/molecules/AlertBox.vue';
import AppWindow from '@/molecules/AppWindow.vue';
import WinDialog from '@/molecules/WinDialog.vue';
import DashboardPanel from '@/organisms/DashboardPanel.vue';
import { slug } from '@/shared/lib/export';
import type { AgentError, AgentStep, Dashboard, DashboardPanel as Panel, PresetSummary, RowsPage } from '@/shared/types';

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

// ---- Cuadrícula editable: 4 columnas; filas de 28px. Cada panel tiene ancho (w) y alto (h)
// en celdas; se mueve arrastrando su barra de título y crece con la pestaña de la esquina.
const COLS = 4;
const ROW = 28;
const GAP = 10;
interface Cell { i: number; w: number; h: number }
const cells = ref<Cell[]>([]);
const gridEl = ref<HTMLElement | null>(null);
const dragFrom = ref(-1);
const dragOver = ref(-1);
const resizing = ref(-1);
// Solo se guarda (y se ofrece restablecer) cuando el usuario cambió el diseño.
const edited = ref(false);

function defaultCell(p: Panel, i: number, alone: boolean): Cell {
  if (alone) return { i, w: COLS, h: p.chart === 'kpi' ? 5 : 13 };
  if (p.chart === 'kpi') return { i, w: 1, h: 5 };
  if (p.chart === 'table') return { i, w: COLS, h: 9 };
  const rows = p.total_rows || 10;
  if (p.chart === 'hbar' || (p.chart === 'bar' && rows > 10)) return { i, w: 2, h: Math.min(18, Math.max(10, Math.ceil((rows * 22 + 120) / (ROW + GAP)))) };
  // Series largas (muchas fechas): todo el ancho para que el eje X respire.
  if ((p.chart === 'line' || p.chart === 'area' || p.chart === 'stacked') && rows > 40) return { i, w: COLS, h: 11 };
  // Con leyenda (torta o varias series) necesita más alto para que la gráfica no se encoja.
  if (p.chart === 'donut' || p.series) return { i, w: 2, h: 13 };
  return { i, w: 2, h: 10 };
}
const storeKey = computed(() => `nero.layout.${boardKey.value.length}.${boardKey.value.slice(0, 24)}.${boardKey.value.slice(-24)}`);
function resetLayout(): void {
  const d = props.dashboard;
  if (!d) { cells.value = []; return; }
  const alone = d.panels.length === 1;
  const list = panels.value.map((x) => defaultCell(x.p, x.i, alone));
  // Los KPI comparten fila con la primera gráfica: ella toma las columnas que sobran y los
  // KPI su mismo alto, para que no queden huecos en la cuadrícula.
  const kpis = list.filter((c) => d.panels[c.i]?.chart === 'kpi');
  const first = list.find((c) => d.panels[c.i]?.chart !== 'kpi');
  if (!alone && kpis.length > 0 && kpis.length < COLS && first) {
    first.w = COLS - kpis.length;
    kpis.forEach((c) => { c.h = first.h; });
  }
  cells.value = list;
  edited.value = false;
  localStorage.removeItem(storeKey.value);
}
watch(boardKey, () => {
  resetLayout();
  try {
    const saved = JSON.parse(localStorage.getItem(storeKey.value) ?? 'null') as Cell[] | null;
    const n = props.dashboard?.panels.length ?? 0;
    if (Array.isArray(saved) && saved.length === n && saved.every((c) => c.i >= 0 && c.i < n)) {
      cells.value = saved;
      edited.value = true;
    }
  } catch { /* diseño guardado ilegible: se usa el de por defecto */ }
}, { immediate: true });
watch(cells, (v) => { if (edited.value && v.length) localStorage.setItem(storeKey.value, JSON.stringify(v)); }, { deep: true });

const customLayout = computed(() => !!props.dashboard && edited.value);
function panelAt(i: number): Panel | undefined { return props.dashboard?.panels[i]; }

function move(from: number, to: number): void {
  if (from === to || from < 0 || to < 0) return;
  const list = [...cells.value];
  const [c] = list.splice(from, 1);
  if (c) list.splice(to, 0, c);
  edited.value = true;
  cells.value = list;
}
/** Mover con puntero (mouse, táctil o lápiz): se toma la barra de título y se suelta sobre
 *  otro panel, que intercambia su lugar. Umbral de 6px para no robar los clics. */
function onHeaderDown(e: PointerEvent, k: number): void {
  const target = e.target as HTMLElement;
  if (e.button !== 0 || !target.closest('.ph') || target.closest('button')) return;
  const start = { x: e.clientX, y: e.clientY };
  let active = false;
  const onMove = (ev: PointerEvent): void => {
    if (!active && Math.hypot(ev.clientX - start.x, ev.clientY - start.y) < 6) return;
    if (!active) { active = true; dragFrom.value = k; }
    ev.preventDefault();
    const el = document.elementFromPoint(ev.clientX, ev.clientY)?.closest<HTMLElement>('.cell');
    dragOver.value = el?.dataset.k !== undefined ? Number(el.dataset.k) : -1;
  };
  const onUp = (): void => {
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', onUp);
    if (active && dragOver.value >= 0) move(k, dragOver.value);
    dragFrom.value = -1;
    dragOver.value = -1;
  };
  window.addEventListener('pointermove', onMove);
  window.addEventListener('pointerup', onUp);
}

function startResize(e: PointerEvent, k: number): void {
  const grid = gridEl.value;
  const cell = cells.value[k];
  if (!grid || !cell) return;
  e.preventDefault();
  const colW = (grid.clientWidth - GAP * (COLS - 1)) / COLS;
  const start = { x: e.clientX, y: e.clientY, w: cell.w, h: cell.h };
  resizing.value = k;
  const onMove = (ev: PointerEvent): void => {
    const pxW = start.w * colW + (start.w - 1) * GAP + (ev.clientX - start.x);
    const pxH = start.h * ROW + (start.h - 1) * GAP + (ev.clientY - start.y);
    const w = Math.min(COLS, Math.max(1, Math.round((pxW + GAP) / (colW + GAP))));
    const h = Math.min(26, Math.max(4, Math.round((pxH + GAP) / (ROW + GAP))));
    if (w !== cell.w || h !== cell.h) {
      edited.value = true;
      cells.value[k] = { ...cell, w, h };
    }
  };
  const onUp = (): void => {
    resizing.value = -1;
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', onUp);
  };
  window.addEventListener('pointermove', onMove);
  window.addEventListener('pointerup', onUp);
}
/** Teclado: flechas en la pestaña cambian el tamaño; Alt + ←/→ en el panel lo mueven. */
function onGripKey(e: KeyboardEvent, k: number): void {
  const c = cells.value[k];
  if (!c) return;
  const d: Record<string, [number, number]> = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] };
  const step = d[e.key];
  if (!step) return;
  e.preventDefault();
  edited.value = true;
  cells.value[k] = { ...c, w: Math.min(COLS, Math.max(1, c.w + step[0])), h: Math.min(26, Math.max(4, c.h + step[1])) };
}
function onCellKey(e: KeyboardEvent, k: number): void {
  if (!e.altKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
  e.preventDefault();
  move(k, Math.min(cells.value.length - 1, Math.max(0, k + (e.key === 'ArrowLeft' ? -1 : 1))));
}

// ---- Pantalla completa
const maxed = ref<{ p: Panel; i: number; page: RowsPage | null } | null>(null);
function maximize(i: number, page: RowsPage | null): void {
  const p = panelAt(i);
  if (p) maxed.value = { p, i, page };
}

</script>

<template>
  <AppWindow id="visor" title="Visor de tableros" :meta="meta" icon="board">
    <template v-if="dashboard && !loading" #toolbar>
      <BaseButton v-if="customLayout" icon="board" @click="resetLayout">Restablecer diseño</BaseButton>
      <span class="spacer" />
      <Badge :tone="dashboard.preset ? 'warn' : 'info'" label="ORIGEN">{{ dashboard.preset ? 'PRECARGADO' : 'AGENTE' }}</Badge>
    </template>

    <!-- Nero dibujando: pasos reales del agente + bocetos de los paneles que va guardando -->
    <section v-if="loading" class="live" aria-live="polite">
      <SegmentedProgress :value="progress" label="Armando tablero" />
      <ol class="steps mono">
        <li v-for="(s, i) in steps" :key="i" :class="{ cur: i === steps.length - 1, warn: s.warn }">{{ s.text }}</li>
        <li v-if="!steps.length" class="cur">Conectando con el agente…</li>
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
        </div>
      </header>

      <div :key="boardKey" ref="gridEl" :class="['grid', { resizing: resizing >= 0 }]" :style="{ '--row': `${ROW}px`, '--gap': `${GAP}px` }">
        <div
          v-for="(c, k) in cells" :key="c.i"
          :class="['cell', `is-${panelAt(c.i)?.chart}`, { over: dragOver === k && dragFrom !== k, dragging: dragFrom === k }]"
          :style="{ gridColumn: `span ${c.w}`, gridRow: `span ${c.h}` }" :data-k="k"
          @pointerdown="onHeaderDown($event, k)" @keydown="onCellKey($event, k)"
        >
          <DashboardPanel
            v-if="panelAt(c.i)" :panel="panelAt(c.i)!" :index="k" :source="dashboard.source" fill
            @maximize="(pg) => maximize(c.i, pg)"
          />
          <span
            class="grip" role="slider" tabindex="0" :aria-label="`Tamaño del panel: ${c.w} de ${COLS} columnas, ${c.h} filas. Usa las flechas.`"
            :aria-valuenow="c.w" aria-valuemin="1" :aria-valuemax="COLS"
            @pointerdown="startResize($event, k)" @keydown="onGripKey($event, k)"
          ><svg viewBox="0 0 14 14" width="14" height="14" aria-hidden="true" shape-rendering="crispEdges">
            <path d="M13 3 3 13M13 7 7 13M13 11 11 13" stroke="#ffffff" stroke-width="1" />
            <path d="M13 4 4 13M13 8 8 13M13 12 12 13" stroke="#808080" stroke-width="1.4" />
          </svg></span>
        </div>
      </div>

      <WinDialog
        :open="!!maxed" :title="maxed?.p.title ?? ''" :meta="`${maxed?.p.total_rows ?? 0} REG.`"
        icon="board" fullscreen @close="maxed = null"
      >
        <DashboardPanel
          v-if="maxed" :key="`max-${maxed.i}`" :panel="maxed.p" :index="0" :source="dashboard.source"
          fill maximized :preloaded="maxed.page"
        />
      </WinDialog>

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
      <h4 class="pre-title">Tableros precargados (sin agente)</h4>
      <div class="freq">
        <button v-for="p in presets" :key="p.id" type="button" class="freq-btn" @click="emit('preset', p.id)">
          <Icon name="database" class="freq-ico" />
          <span><b>{{ p.title }}</b><br /><small class="mono">{{ p.source }}</small></span>
        </button>
      </div>
    </section>

    <template #status>
      <template v-if="loading"><span>PASOS: {{ steps.length }}</span><span>PANELES: {{ pending.length }}</span></template>
      <span v-else-if="dashboard">PANELES: {{ dashboard.panels.length }}</span>
      <span v-else>LISTO</span>
      <span>{{ llmEnabled ? 'ACTIVO' : 'SIN LLAVE' }}</span>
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

.grid {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-auto-rows: var(--row); gap: var(--gap);
  grid-auto-flow: row dense;
}
.grid.resizing { user-select: none; cursor: nwse-resize; }
.grid:has(.dragging) { user-select: none; cursor: grabbing; }
.cell { position: relative; min-width: 0; min-height: 0; }
.cell.dragging { opacity: .45; }
/* Destino al soltar: contorno punteado como la selección de Windows. */
.cell.over::after { content: ''; position: absolute; inset: -4px; outline: 2px dashed #000; pointer-events: none; }
/* Pestaña de redimensionar Win98: tres diagonales grabadas en la esquina inferior derecha. */
.grip {
  position: absolute; right: 2px; bottom: 2px; width: 14px; height: 14px; cursor: nwse-resize; touch-action: none;
  display: block; line-height: 0;
}
.grip:focus-visible { outline: 1px dotted #000; }
@media (max-width: 760px) {
  .grid { grid-template-columns: 1fr; grid-auto-rows: auto; }
  .cell { grid-column: 1 / -1 !important; grid-row: auto !important; height: 380px; }
  .cell.is-kpi { height: auto; }
  .grip { display: none; }
}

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
