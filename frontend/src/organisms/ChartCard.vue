<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { formatNumber as fmt } from '@/shared/lib/format';
import type { ChartSpec } from '@/shared/types';

/**
 * Gráfico SVG estilo Excel 97: barras rectas, líneas guía grises sutiles, texto Tahoma 11px.
 * El lienzo mide lo mismo que el contenedor (ResizeObserver): el texto nunca se escala.
 * Los huecos de datos (NaN) no se dibujan como cero.
 */
interface Props { chart: ChartSpec; compact?: boolean; fill?: boolean }
/** fill: la gráfica ocupa todo el alto disponible del contenedor (celda de la cuadrícula o
 *  ventana a pantalla completa) en vez de calcular su alto a partir del ancho. */
const props = withDefaults(defineProps<Props>(), { compact: false, fill: false });

const hover = ref(-1);
// Paleta VGA plana de alto contraste (Win95), sin gradientes.
const PALETTE: readonly string[] = [
  '#000080', '#008080', '#800000', '#008000', '#808000',
  '#0000ff', '#ff0000', '#404040', '#00a0a0', '#a05000',
];
const INK = '#000000';

interface Series { name: string; values: number[]; color: string }
const series = computed<Series[]>(() =>
  props.chart.series && props.chart.series.length
    ? props.chart.series.map((s, i) => ({ ...s, color: PALETTE[i % PALETTE.length] ?? '#000080' }))
    : [{ name: props.chart.title, values: props.chart.values, color: props.chart.color }],
);
const multi = computed(() => series.value.length > 1);
const allValues = computed(() => {
  const t = props.chart.type;
  if (t === 'scatter') return (props.chart.points ?? []).map((p) => p.y).filter(Number.isFinite);
  if (t === 'stacked') {
    // El eje cubre la suma de cada pila.
    return props.chart.labels.map((_, i) => series.value.reduce((acc, s) => acc + (Number.isFinite(s.values[i]) ? Math.max(0, s.values[i] ?? 0) : 0), 0));
  }
  return series.value.flatMap((s) => s.values).filter(Number.isFinite);
});
const horizontal = computed(() => props.chart.type === 'hbar');
const scatter = computed(() => props.chart.type === 'scatter');
const WHITE = '#ffffff';

const plot = ref<HTMLElement | null>(null);
const width = ref(props.compact ? 440 : 720);
const plotH = ref(0);
let observer: ResizeObserver | undefined;
onMounted(() => {
  if (!plot.value || typeof ResizeObserver === 'undefined') return;
  observer = new ResizeObserver(([entry]) => {
    const w = Math.round(entry?.contentRect.width ?? 0);
    const h = Math.round(entry?.contentRect.height ?? 0);
    if (w > 0) width.value = Math.max(220, w);
    if (h > 0) plotH.value = h;
  });
  observer.observe(plot.value);
});
onUnmounted(() => observer?.disconnect());
const W = computed(() => width.value);
const baseH = computed(() => Math.round(Math.min(330, Math.max(210, width.value * 0.5))));
const H = computed(() => {
  if (props.fill && plotH.value > 0) return Math.max(150, plotH.value);
  return props.chart.type === 'hbar' ? Math.max(baseH.value, props.chart.labels.length * 26 + 40) : baseH.value;
});
// Etiquetas giradas solo si no caben en su espacio (≈6px por carácter en Tahoma 11px).
// Eje X: etiquetas giradas solo si son pocas (≤ 12) y no caben; si son muchas, se muestra una
// de cada `labelStep` (como el «intervalo entre etiquetas» de Excel) para que nunca se encimen.
const longestLabel = computed(() => Math.max(1, ...props.chart.labels.map((l) => l.length)));
// Misma medida para girar y para espaciar: ≈6.2px por carácter en Tahoma 11px + margen.
const labelNeed = computed(() => longestLabel.value * 6.2 + 10);
const labelPer = computed(() => (W.value - 70) / Math.max(props.chart.labels.length, 1));
const rotate = computed(() => {
  const n = props.chart.labels.length;
  if (['donut', 'hbar', 'scatter'].includes(props.chart.type) || !n || n > 12) return false;
  return labelNeed.value > labelPer.value;
});
// Hasta 12 categorías se muestran todas (giradas si hace falta); con más, una de cada `step`.
const labelStep = computed(() => {
  const n = props.chart.labels.length;
  if (!n || n <= 12) return 1;
  return Math.max(1, Math.ceil(labelNeed.value / labelPer.value));
});
function showLabel(i: number): boolean {
  const n = props.chart.labels.length;
  const step = labelStep.value;
  if (step === 1) return true;
  // la última siempre (es el dato más reciente) y se omite la anterior si quedaría encima
  if (i === n - 1) return true;
  return i % step === 0 && n - 1 - i >= step * 0.7;
}
// Serie densa: sin marcadores fijos (taparían la línea); aparecen al pasar el cursor.
const dense = computed(() => props.chart.labels.length > 24);
// Valores sobre los puntos solo si caben entre punto y punto (si no, se leen al pasar el cursor).
const pointValues = computed(() => {
  const n = props.chart.labels.length;
  if (multi.value || !n) return false;
  const widest = Math.max(...props.chart.values.filter(Number.isFinite).map((v) => fmt(v).length), 1);
  return iw.value / Math.max(n - 1, 1) >= widest * 6.6 + 8;
});
const PAD = computed(() => {
  if (horizontal.value) {
    const longest = Math.max(4, ...props.chart.labels.map((l) => l.length));
    return { l: Math.min(170, Math.round(longest * 6.2) + 14), r: 46, t: 8, b: 26 };
  }
  if (scatter.value) return { l: 56, r: 18, t: 18, b: 44 };
  const tail = props.chart.type === 'line' || props.chart.type === 'area' ? 26 : 12;
  return { l: 52, r: tail, t: 18, b: rotate.value ? 76 : 30 };
});

const iw = computed(() => W.value - PAD.value.l - PAD.value.r);
const ih = computed(() => H.value - PAD.value.t - PAD.value.b);

/** Paso "redondo" (1, 2, 2.5, 5 × 10^n) para que el eje lea 0 · 4,000 · 8,000… como en Excel. */
function niceStep(span: number, ticks: number): number {
  const raw = span / Math.max(ticks, 1) || 1;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const f = raw / mag;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
}
function scale(vals: number[], fromZeroWanted: boolean): { min: number; max: number; step: number } {
  const v = vals.length ? vals : [0];
  const lo = Math.min(...v);
  const hi = Math.max(...v);
  const fromZero = fromZeroWanted || lo <= 0;
  const base = fromZero ? Math.min(0, lo) : lo;
  const step = niceStep((hi - base) || Math.abs(hi) || 1, 5);
  const min = fromZero ? Math.floor(base / step) * step : Math.max(0, Math.floor((lo - step * 0.5) / step) * step);
  let max = Math.ceil(hi / step) * step;
  if (max - hi < step * 0.15) max += step; // aire para la etiqueta del valor más alto
  return { min, max, step };
}
// Líneas y dispersión: el eje se ajusta al rango (si no, una serie 28–32 se ve plana).
// Barras, área y torta: siempre desde cero para no exagerar diferencias.
const range = computed(() => scale(allValues.value, !['line', 'scatter'].includes(props.chart.type)));
const xRange = computed(() => scale((props.chart.points ?? []).map((p) => p.x).filter(Number.isFinite), false));
const maxV = computed(() => range.value.max);
const minV = computed(() => range.value.min);

function y(v: number): number {
  return PAD.value.t + ih.value - ((v - minV.value) / (maxV.value - minV.value)) * ih.value;
}
function xCenter(i: number, n: number): number {
  return PAD.value.l + (iw.value / Math.max(n, 1)) * (i + 0.5);
}

interface Bar { x: number; y: number; w: number; h: number; cx: number; label: string; v: number; color: string; key: string; idx: number; sname: string }
const bars = computed<Bar[]>(() => {
  const n = props.chart.labels.length;
  const k = series.value.length;
  const group = Math.min(k > 1 ? 30 * k : 48, (iw.value / n) * 0.72);
  const bw = group / k;
  const out: Bar[] = [];
  series.value.forEach((s, j) => {
    s.values.forEach((v, i) => {
      if (!Number.isFinite(v)) return; // hueco: sin barra (no es cero)
      const left = xCenter(i, n) - group / 2 + j * bw;
      out.push({
        x: left, y: Math.min(y(v), y(0)), w: Math.max(bw - (k > 1 ? 2 : 0), 1), h: Math.abs(y(v) - y(0)),
        cx: left + bw / 2, label: props.chart.labels[i] ?? '', v, color: s.color, key: `${j}-${i}`, idx: i, sname: s.name,
      });
    });
  });
  return out;
});

// ---- barras horizontales (ranking / etiquetas largas)
function hx(v: number): number {
  return PAD.value.l + ((v - minV.value) / (maxV.value - minV.value)) * iw.value;
}
const hbars = computed(() => {
  const n = props.chart.labels.length;
  const rowH = ih.value / Math.max(n, 1);
  const bh = Math.min(18, rowH * 0.7);
  return props.chart.values.map((v, i) => ({
    i, v, label: props.chart.labels[i] ?? '', ok: Number.isFinite(v),
    y: PAD.value.t + rowH * i + (rowH - bh) / 2, h: bh, x: hx(Math.min(0, v)), w: Math.abs(hx(v) - hx(0)), cy: PAD.value.t + rowH * (i + 0.5),
  }));
});
const gridXs = computed(() => {
  const out: Array<{ v: number; x: number }> = [];
  const { min, max, step } = horizontal.value ? range.value : xRange.value;
  for (let v = min; v <= max + step / 1000; v += step) {
    out.push({ v, x: horizontal.value ? hx(v) : sx(v) });
  }
  return out;
});

// ---- barras apiladas (composición)
const stacks = computed(() => {
  const n = props.chart.labels.length;
  const bw = Math.min(48, (iw.value / Math.max(n, 1)) * 0.62);
  const out: Array<{ key: string; x: number; y: number; w: number; h: number; color: string; v: number; idx: number; sname: string }> = [];
  props.chart.labels.forEach((_, i) => {
    let acc = 0;
    series.value.forEach((s, j) => {
      const v = s.values[i];
      if (v === undefined || !Number.isFinite(v) || v <= 0) return;
      const y0 = y(acc);
      acc += v;
      const y1 = y(acc);
      out.push({ key: `${j}-${i}`, x: xCenter(i, n) - bw / 2, y: y1, w: bw, h: y0 - y1, color: s.color, v, idx: i, sname: s.name });
    });
  });
  return out;
});

// ---- dispersión (relación entre dos medidas)
function sx(v: number): number {
  return PAD.value.l + ((v - xRange.value.min) / (xRange.value.max - xRange.value.min)) * iw.value;
}
const groups = computed(() => {
  const pts = props.chart.points ?? [];
  const names = [...new Set(pts.map((p) => p.group))];
  // Si cada punto es su propio "grupo" (o hay demasiados), colorear no aporta: un solo color.
  if (names.length > 8 || (names.length > 1 && names.length === pts.length)) return [{ name: props.chart.title, color: '#000080', all: true }];
  return names.map((name, i) => ({ name, color: PALETTE[i % PALETTE.length] ?? '#000080', all: false }));
});
const dots = computed(() => {
  const list = (props.chart.points ?? [])
    .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y))
    .map((p, i) => ({ ...p, i, cx: sx(p.x), cy: y(p.y), showLabel: false,
      color: groups.value[0]?.all ? '#000080' : groups.value.find((g) => g.name === p.group)?.color ?? '#000080' }));
  // Etiquetas sin encimarse: se omite la de un punto si choca con una ya colocada.
  if (list.length <= 12) {
    const placed: Array<{ x: number; y: number; w: number }> = [];
    for (const d of list) {
      const w = d.label.length * 6.2;
      const hit = placed.some((p) => Math.abs(p.y - d.cy) < 13 && d.cx + 8 < p.x + p.w && p.x < d.cx + 8 + w);
      if (!hit) { placed.push({ x: d.cx + 8, y: d.cy, w }); d.showLabel = true; }
    }
  }
  return list;
});

interface LineGeom { line: string; area: string; pts: Array<[number, number]>; color: string; name: string; values: number[] }
const lines = computed<LineGeom[]>(() => series.value.map((s) => {
  const n = s.values.length;
  const all: Array<[number, number] | null> = s.values.map((v, i) =>
    Number.isFinite(v) ? [PAD.value.l + (iw.value / Math.max(n - 1, 1)) * i, y(v)] : null);
  const pts = all.filter((p): p is [number, number] => p !== null);
  // Polilínea recta; un hueco corta la línea (M) en lugar de bajarla a cero.
  let pen = false;
  const line = all.map((p) => {
    if (!p) { pen = false; return ''; }
    const cmd = pen ? 'L' : 'M';
    pen = true;
    return `${cmd} ${p[0]} ${p[1]}`;
  }).join(' ').trim();
  const first = pts[0];
  const last = pts[pts.length - 1];
  const area = first && last && pts.length === all.length && pts.length > 1
    ? `${line} L ${last[0]} ${y(minV.value)} L ${first[0]} ${y(minV.value)} Z` : '';
  return { line, area, pts: all as Array<[number, number]>, color: s.color, name: s.name, values: s.values };
}));
const xLabels = computed(() => {
  const n = props.chart.labels.length;
  return props.chart.labels.map((l, i) => ({ l, i, x: PAD.value.l + (iw.value / Math.max(n - 1, 1)) * i })).filter((x) => showLabel(x.i));
});

interface DonutSeg { d: string; color: string; label: string; v: number; pct: number }
const donut = computed<DonutSeg[]>(() => {
  const total = props.chart.values.reduce((a, b) => a + b, 0) || 1;
  const cx = W.value / 2;
  const cy = H.value / 2;
  const rO = Math.min(H.value * 0.44, W.value * 0.3);
  const rI = rO * 0.6;
  let angle = -Math.PI / 2;
  const p = (r: number, a: number): [number, number] => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  return props.chart.values.map((v, i) => {
    const sweep = Math.min((v / total) * Math.PI * 2, Math.PI * 2 - 1e-4);
    const a0 = angle;
    const a1 = angle + sweep;
    angle = a1;
    const [x0, y0] = p(rO, a0);
    const [x1, y1] = p(rO, a1);
    const [x2, y2] = p(rI, a1);
    const [x3, y3] = p(rI, a0);
    const large = sweep > Math.PI ? 1 : 0;
    return {
      d: `M ${x0} ${y0} A ${rO} ${rO} 0 ${large} 1 ${x1} ${y1} L ${x2} ${y2} A ${rI} ${rI} 0 ${large} 0 ${x3} ${y3} Z`,
      color: PALETTE[i % PALETTE.length] ?? '#0044cc',
      label: props.chart.labels[i] ?? '',
      v,
      pct: (v / total) * 100,
    };
  });
});

const gridYs = computed(() => {
  const out: Array<{ v: number; y: number }> = [];
  const { min, max, step } = range.value;
  for (let v = min; v <= max + step / 1000; v += step) out.push({ v, y: y(v) });
  return out;
});

/** Etiqueta de eje con los decimales que exige el paso (0.005 → 3), para que no se repitan. */
function tickDecimals(step: number): number {
  if (!Number.isFinite(step) || step >= 1) return 0;
  let d = 0;
  while (d < 6 && Math.abs(Math.round(step * 10 ** d) - step * 10 ** d) > 1e-9) d += 1;
  return d;
}
function fmtTick(v: number, step: number): string {
  const d = tickDecimals(step);
  return v.toLocaleString('es-GT', { minimumFractionDigits: d, maximumFractionDigits: d });
}

/** Último valor existente de una serie, con su etiqueta: «06 nov: 30.35». */
function lastPoint(values: number[]): { label: string; v: number } | null {
  for (let i = values.length - 1; i >= 0; i--) {
    const v = values[i];
    if (v !== undefined && Number.isFinite(v)) return { label: props.chart.labels[i] ?? '', v };
  }
  return null;
}
// Valores sobre las barras solo si hay espacio (si no, se leen al pasar el cursor).
const showBarValues = computed(() => !multi.value && (bars.value[0]?.w ?? 0) >= 26);

const centerLabel = computed<{ big: string; small: string }>(() => {
  if (hover.value >= 0 && donut.value[hover.value]) {
    const s = donut.value[hover.value] as DonutSeg;
    return { big: `${s.pct.toFixed(1)} %`, small: s.label };
  }
  const total = props.chart.values.reduce((a, b) => a + b, 0);
  return { big: total.toLocaleString('es-GT', { maximumFractionDigits: 0 }), small: props.chart.unit ? `Total ${props.chart.unit}` : 'Total' };
});
</script>

<template>
  <figure :class="['chart-wrap', { fill }]">
    <div ref="plot" class="plot">
    <svg :viewBox="`0 0 ${W} ${H}`" :height="fill ? H : undefined" class="chart" role="img" :aria-label="`${chart.title} (${chart.unit})`">
      <!-- ejes y rejilla: verticales (valores en X) para barras horizontales -->
      <template v-if="horizontal">
        <g v-for="(g, i) in gridXs" :key="`gx-${i}`">
          <line :x1="g.x" :x2="g.x" :y1="PAD.t" :y2="H - PAD.b" class="grid" />
          <text :x="g.x" :y="H - PAD.b + 16" class="axis" text-anchor="middle">{{ fmtTick(g.v, range.step) }}</text>
        </g>
        <line :x1="hx(Math.max(minV, 0))" :x2="hx(Math.max(minV, 0))" :y1="PAD.t" :y2="H - PAD.b" class="axis-line" />
        <g
          v-for="b in hbars" :key="`hb-${b.i}`" class="point" tabindex="0"
          @mouseenter="hover = b.i" @mouseleave="hover = -1" @focus="hover = b.i" @blur="hover = -1"
        >
          <text :x="PAD.l - 6" :y="b.cy + 4" class="axis" text-anchor="end">{{ b.label }}</text>
          <template v-if="b.ok">
            <rect :x="b.x" :y="b.y" :width="b.w" :height="b.h" :fill="hover === b.i ? INK : chart.color" class="bar-rect" />
            <text :x="b.x + b.w + 4" :y="b.cy + 4" class="val">{{ fmt(b.v) }}</text>
          </template>
          <title>{{ b.label }}: {{ fmt(b.v) }} {{ chart.unit }}</title>
        </g>
      </template>

      <template v-else-if="chart.type !== 'donut'">
        <template v-if="scatter">
          <g v-for="(g, i) in gridXs" :key="`sx-${i}`">
            <line :x1="g.x" :x2="g.x" :y1="PAD.t" :y2="H - PAD.b" class="grid" />
            <text :x="g.x" :y="H - PAD.b + 16" class="axis" text-anchor="middle">{{ fmtTick(g.v, xRange.step) }}</text>
          </g>
          <text :x="PAD.l + iw / 2" :y="H - 6" class="axis-title" text-anchor="middle">{{ chart.xTitle }}</text>
          <text :x="12" :y="PAD.t + ih / 2" class="axis-title" text-anchor="middle" :transform="`rotate(-90 12 ${PAD.t + ih / 2})`">{{ chart.yTitle }}</text>
        </template>
        <g v-for="(g, i) in gridYs" :key="i">
          <line :x1="PAD.l" :x2="W - PAD.r" :y1="g.y" :y2="g.y" class="grid" />
          <text :x="PAD.l - 8" :y="g.y + 4" class="axis" text-anchor="end">{{ fmtTick(g.v, range.step) }}</text>
        </g>
        <line :x1="PAD.l" :x2="PAD.l" :y1="PAD.t" :y2="H - PAD.b" class="axis-line" />
        <line :x1="PAD.l" :x2="W - PAD.r" :y1="y(Math.max(minV, 0))" :y2="y(Math.max(minV, 0))" class="axis-line" />
      </template>

      <template v-if="chart.type === 'stacked'">
        <g
          v-for="b in stacks" :key="b.key" class="point" tabindex="0"
          @mouseenter="hover = b.idx" @mouseleave="hover = -1" @focus="hover = b.idx" @blur="hover = -1"
        >
          <rect :x="b.x" :y="b.y" :width="b.w" :height="b.h" :fill="b.color" stroke="#ffffff" stroke-width="1" class="bar-rect" />
          <title>{{ chart.labels[b.idx] }}, {{ b.sname }}: {{ fmt(b.v) }} {{ chart.unit }}</title>
        </g>
        <text
          v-for="(l, i) in chart.labels" v-show="showLabel(i)" :key="`sl-${i}`"
          :x="xCenter(i, chart.labels.length)" :y="H - PAD.b + 18" class="axis" text-anchor="middle"
        >{{ l }}</text>
      </template>

      <template v-else-if="scatter">
        <g
          v-for="d in dots" :key="`d-${d.i}`" class="point" tabindex="0"
          @mouseenter="hover = d.i" @mouseleave="hover = -1" @focus="hover = d.i" @blur="hover = -1"
        >
          <rect :x="d.cx - (hover === d.i ? 6 : 4.5)" :y="d.cy - (hover === d.i ? 6 : 4.5)" :width="hover === d.i ? 12 : 9" :height="hover === d.i ? 12 : 9"
            :fill="d.color" stroke="#000" stroke-width="1" />
          <text v-if="d.showLabel" :x="d.cx + 8" :y="d.cy - 6" class="axis">{{ d.label }}</text>
          <title>{{ d.label }}: {{ chart.xTitle }} {{ fmt(d.x) }}, {{ chart.yTitle }} {{ fmt(d.y) }}</title>
        </g>
      </template>

      <template v-else-if="chart.type === 'bar'">
        <g
          v-for="b in bars"
          :key="b.key"
          class="point"
          tabindex="0"
          @mouseenter="hover = b.idx"
          @mouseleave="hover = -1"
          @focus="hover = b.idx"
          @blur="hover = -1"
        >
          <rect :x="b.x" :y="b.y" :width="b.w" :height="b.h" :fill="hover === b.idx && !multi ? INK : b.color" class="bar-rect" />
          <text v-if="showBarValues" :x="b.cx" :y="b.y - 5" class="val" text-anchor="middle">{{ fmt(b.v) }}</text>
          <title>{{ b.label }}<template v-if="multi">, {{ b.sname }}</template>: {{ fmt(b.v) }} {{ chart.unit }}</title>
        </g>
        <g v-for="(l, i) in chart.labels" :key="`xl-${i}`">
          <template v-if="showLabel(i)">
          <text
            v-if="rotate"
            :x="xCenter(i, chart.labels.length)" :y="H - PAD.b + 14" class="axis" text-anchor="end"
            :transform="`rotate(-35 ${xCenter(i, chart.labels.length)} ${H - PAD.b + 14})`"
          >{{ l }}</text>
          <text v-else :x="xCenter(i, chart.labels.length)" :y="H - PAD.b + 18" class="axis" text-anchor="middle">{{ l }}</text>
          </template>
        </g>
      </template>

      <template v-else-if="chart.type === 'line' || chart.type === 'area'">
        <g v-for="(lg, j) in lines" :key="`ln-${j}`">
          <path v-if="!multi || chart.type === 'area'" :d="lg.area" :fill="lg.color" :opacity="chart.type === 'area' ? 0.28 : 0.1" />
          <path :d="lg.line" fill="none" :stroke="lg.color" stroke-width="2.5" stroke-linejoin="miter" pathLength="1000" class="line-anim" />
          <template v-for="(pt, i) in lg.pts" :key="i">
          <g
            v-if="pt"
            class="point"
            tabindex="0"
            @mouseenter="hover = i"
            @mouseleave="hover = -1"
            @focus="hover = i"
            @blur="hover = -1"
          >
            <!-- zona sensible invisible: toda la columna del punto (fácil de apuntar en series densas) -->
            <rect v-if="dense" :x="pt[0] - iw / chart.labels.length / 2" :y="PAD.t" :width="iw / chart.labels.length" :height="ih" fill="transparent" />
            <line v-if="dense && hover === i && j === 0" :x1="pt[0]" :x2="pt[0]" :y1="PAD.t" :y2="H - PAD.b" stroke="#808080" stroke-dasharray="2 2" />
            <rect
              v-if="!dense || hover === i"
              :x="pt[0] - (hover === i ? 5 : 4)" :y="pt[1] - (hover === i ? 5 : 4)"
              :width="hover === i ? 10 : 8" :height="hover === i ? 10 : 8"
              :fill="hover === i ? INK : WHITE" :stroke="lg.color" stroke-width="2"
            />
            <text v-if="!multi && (pointValues || hover === i)" :x="pt[0]" :y="pt[1] - 12" class="val" text-anchor="middle">{{ fmt(lg.values[i] ?? 0) }}</text>
            <title>{{ chart.labels[i] }}<template v-if="multi">, {{ lg.name }}</template>: {{ fmt(lg.values[i] ?? 0) }} {{ chart.unit }}</title>
          </g>
          </template>
        </g>
        <text v-for="(xl, i) in xLabels" :key="`lx-${i}`" :x="xl.x" :y="H - PAD.b + 18" class="axis" text-anchor="middle">{{ xl.l }}</text>
      </template>

      <template v-else-if="chart.type === 'donut'">
        <g
          v-for="(s, i) in donut"
          :key="i"
          class="point"
          tabindex="0"
          @mouseenter="hover = i"
          @mouseleave="hover = -1"
          @focus="hover = i"
          @blur="hover = -1"
        >
          <path :d="s.d" :fill="s.color" :stroke="WHITE" stroke-width="2" :opacity="hover === -1 || hover === i ? 1 : 0.35" />
          <title>{{ s.label }}: {{ fmt(s.v) }} {{ chart.unit }} ({{ s.pct.toFixed(1) }} %)</title>
        </g>
        <text :x="W / 2" :y="H / 2 + 2" class="donut-big" text-anchor="middle">{{ centerLabel.big }}</text>
        <text :x="W / 2" :y="H / 2 + 22" class="axis" text-anchor="middle">{{ centerLabel.small }}</text>
      </template>
    </svg>
    </div>

    <ul v-if="scatter && groups.length > 1" class="legend">
      <li v-for="g in groups" :key="g.name"><i :style="{ background: g.color }"></i><span class="lbl">{{ g.name }}</span><span /><span /></li>
    </ul>
    <ul v-if="multi && !['donut', 'scatter', 'hbar'].includes(chart.type)" class="legend">
      <li v-for="sr in series" :key="sr.name">
        <i :style="{ background: sr.color }"></i><span class="lbl">{{ sr.name }}</span>
        <template v-if="lastPoint(sr.values)">
          <span class="pct">{{ lastPoint(sr.values)?.label }}</span>
          <span class="num">{{ fmt(lastPoint(sr.values)?.v ?? 0) }}</span>
        </template>
        <template v-else><span class="pct">sin datos</span><span /></template>
      </li>
    </ul>
    <ul v-if="chart.type === 'donut'" class="legend">
      <li
        v-for="(s, i) in donut"
        :key="i"
        :class="{ on: hover === i }"
        @mouseenter="hover = i"
        @mouseleave="hover = -1"
      >
        <i :style="{ background: s.color }"></i>
        <span class="lbl">{{ s.label }}</span>
        <span class="num">{{ fmt(s.v) }}</span>
        <span class="num pct">{{ s.pct.toFixed(1) }} %</span>
      </li>
    </ul>

    <figcaption class="readout" aria-live="polite">
      <template v-if="hover >= 0 && scatter && dots[hover]">
        {{ dots[hover]?.label }}: {{ chart.xTitle }} = <b>{{ fmt(dots[hover]?.x ?? 0) }}</b>; {{ chart.yTitle }} = <b>{{ fmt(dots[hover]?.y ?? 0) }}</b>
      </template>
      <template v-else-if="hover >= 0 && chart.type !== 'donut'">
        {{ chart.labels[hover] }}:
        <template v-for="sr in series" :key="sr.name"><template v-if="multi"> {{ sr.name }}</template> = <b>{{ fmt(sr.values[hover] ?? 0) }}</b>;</template>
        {{ chart.unit }}
      </template>
    </figcaption>
  </figure>
</template>

<style scoped>
.chart-wrap { margin: 0; background: var(--surface); box-shadow: var(--bevel-in); padding: 8px 8px 4px; }
.chart { width: 100%; height: auto; display: block; overflow: visible; }
/* Modo llenar: el lienzo toma el alto de su caja (posición absoluta para no realimentar el tamaño). */
.chart-wrap.fill { height: 100%; min-height: 0; display: flex; flex-direction: column; }
.fill .plot { position: relative; flex: 1; min-height: 120px; }
.fill .chart { position: absolute; inset: 0; height: 100%; }
.fill .legend { max-height: 30%; overflow-y: auto; flex: none; }
.grid { stroke: #e2e2e2; stroke-width: 1; shape-rendering: crispEdges; }
.axis-title { fill: #404040; font-size: 11px; font-weight: 700; font-family: Tahoma, Verdana, sans-serif; }
.axis-line { stroke: #808080; stroke-width: 1; shape-rendering: crispEdges; }
.axis { fill: #000; font-size: 11px; font-family: Tahoma, 'MS Sans Serif', Verdana, sans-serif; font-variant-numeric: tabular-nums; }
.val { fill: #000; font-size: 11px; font-weight: 700; font-family: Tahoma, 'MS Sans Serif', Verdana, sans-serif; font-variant-numeric: tabular-nums; }
.bar-rect { transition: fill .1s; shape-rendering: crispEdges; }
.point { cursor: crosshair; outline: none; }
.point:focus-visible rect, .point:focus-visible path { stroke: var(--primary); stroke-width: 2; }
/* pathLength=1000: el trazo animado cubre la línea completa a cualquier tamaño (incluida pantalla completa). */
.line-anim { stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: draw .7s steps(14) forwards; }
@keyframes draw { to { stroke-dashoffset: 0; } }
.donut-big { fill: #000; font-size: 20px; font-weight: 700; font-family: Tahoma, Verdana, sans-serif; font-variant-numeric: tabular-nums; }
.legend {
  font-family: Tahoma, Verdana, sans-serif; font-size: 11px;
  list-style: none; margin: 6px 0 0; padding: 0;
  display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 0 12px;
  font-size: var(--fs-small);
}
.legend li { display: grid; grid-template-columns: 10px 1fr auto auto; gap: 8px; align-items: center; padding: 3px 4px; border-bottom: 1px dotted var(--line); cursor: default; }
.legend li.on { background: var(--primary); color: var(--on-primary); }
.legend i { width: 10px; height: 10px; display: inline-block; border: 1px solid var(--edge-dark); }
.legend .pct { color: var(--muted); min-width: 52px; text-align: right; }
.legend .num { font-family: Tahoma, Verdana, sans-serif; font-weight: 700; text-align: right; }
.readout { margin: 4px 2px 2px; font-size: 11px; font-family: Tahoma, Verdana, sans-serif; color: var(--muted); min-height: 18px; }
.readout b { color: var(--primary); }
</style>
