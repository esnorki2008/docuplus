import type { ChartSpec, ChartType, DashboardPanel, RowsPage } from '@/shared/types';

type Cell = string | number | null;
const NUMERIC = /^(int|numeric|float|double|real|decimal|bigint|smallint)/i;
const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

export function isNumericType(type: string): boolean {
  return NUMERIC.test(type);
}

/** Fechas ISO → «02 nov»; lo demás tal cual. */
export function labelOf(v: Cell): string {
  if (v === null) return '—';
  const s = String(v);
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  if (m) return `${m[3]} ${MONTHS[Number(m[2]) - 1] ?? m[2]}`;
  return s;
}

function num(v: Cell): number {
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : 0;
}

/** Filas de `query` → especificación del gráfico (pivotea la columna series si existe). */
export function toChartSpec(panel: DashboardPanel, page: RowsPage): ChartSpec | null {
  const cols = page.columns.map((c) => c.name);
  const xi = panel.x ? cols.indexOf(panel.x) : -1;
  const yi = panel.y ? cols.indexOf(panel.y) : -1;
  if (yi < 0 || (xi < 0 && panel.chart !== 'kpi')) return null;
  const type: ChartType = panel.chart === 'table' || panel.chart === 'kpi' ? 'bar' : panel.chart;
  const base = { type, title: panel.title, unit: panel.unit || panel.y || '', color: '#000080' };
  const si0 = panel.series ? cols.indexOf(panel.series) : -1;

  if (type === 'scatter') {
    // Etiqueta de cada punto: primera columna de texto que no sea x/y/series.
    const li = page.columns.findIndex((c, i) => i !== xi && i !== yi && i !== si0 && !isNumericType(c.type));
    const points = page.rows.map((r, i) => ({
      x: Number(r[xi] ?? NaN), y: Number(r[yi] ?? NaN),
      label: li >= 0 ? labelOf(r[li] ?? null) : `#${i + 1}`,
      group: si0 >= 0 ? String(r[si0] ?? '—') : panel.title,
    }));
    return { ...base, labels: points.map((p) => p.label), values: points.map((p) => p.y), points, xTitle: panel.x ?? '', yTitle: panel.y ?? '' };
  }

  const si = panel.series ? cols.indexOf(panel.series) : -1;
  if (si >= 0) {
    const labels: string[] = [];
    const names: string[] = [];
    const cell = new Map<string, number>();
    for (const r of page.rows) {
      const l = labelOf(r[xi] ?? null);
      const n = String(r[si] ?? '—');
      if (!labels.includes(l)) labels.push(l);
      if (!names.includes(n)) names.push(n);
      cell.set(`${n}\u0000${l}`, num(r[yi] ?? null));
    }
    // Combinación sin dato = NaN (hueco), nunca 0: un cero falso cambia la lectura.
    const series = names.map((n) => ({ name: n, values: labels.map((l) => cell.get(`${n}\u0000${l}`) ?? Number.NaN) }));
    return { ...base, labels, values: series[0]?.values ?? [], series };
  }
  const xcol = page.columns[xi];
  const timeLike = !!xcol && (/date|time/i.test(xcol.type) || /^(year|anio|año|fecha|date|mes|month|periodo)$/i.test(xcol.name));
  // Categorías de texto: un gráfico legible no pasa de ~40. Series de tiempo: todas las fechas
  // (cortarlas escondería justo los días más recientes; el eje X ya espacia las etiquetas).
  const rows = timeLike || type === 'line' || type === 'area' ? page.rows : page.rows.slice(0, 40);
  // Barras con muchas categorías de texto (departamentos, municipios, marcas): horizontales,
  // así cada nombre se lee completo en vez de amontonarse girado bajo el eje X.
  const finalType: ChartType = type === 'bar' && rows.length > 10 && !timeLike ? 'hbar' : type;
  return { ...base, type: finalType, labels: rows.map((r) => labelOf(r[xi] ?? null)), values: rows.map((r) => num(r[yi] ?? null)) };
}

export interface KpiValue { value: number; label: string; delta: number | null; pct: number | null; fromLabel: string }

/** KPI: última fila de y; variación contra la primera si hay más de una. */
export function toKpi(panel: DashboardPanel, page: RowsPage): KpiValue | null {
  const cols = page.columns.map((c) => c.name);
  const yi = panel.y ? cols.indexOf(panel.y) : -1;
  if (yi < 0 || !page.rows.length) return null;
  const TIME = /^(year|anio|año|fecha|date|mes|month|periodo)$/i;
  const timeIdx = page.columns.findIndex((c) => TIME.test(c.name));
  const labelIdx = panel.x ? cols.indexOf(panel.x) : timeIdx >= 0 ? timeIdx : page.columns.findIndex((c) => !isNumericType(c.type));
  const first = page.rows[0] as Cell[];
  const last = page.rows[page.rows.length - 1] as Cell[];
  const value = num(last[yi] ?? null);
  const base = num(first[yi] ?? null);
  const many = page.rows.length > 1;
  return {
    value,
    label: labelIdx >= 0 ? labelOf(last[labelIdx] ?? null) : '',
    delta: many ? value - base : null,
    pct: many && base !== 0 ? ((value - base) / Math.abs(base)) * 100 : null,
    fromLabel: many && labelIdx >= 0 ? labelOf(first[labelIdx] ?? null) : '',
  };
}
