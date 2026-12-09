import type { QueryColumn } from '@/shared/types';

type Cell = string | number | null;

export function slug(text: string): string {
  return text.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'tablero';
}


/** TSV: se pega bien en Excel / Google Sheets. */
export function rowsToTsv(columns: QueryColumn[], rows: Cell[][]): string {
  const clean = (v: Cell): string => (v === null ? '' : String(v).replace(/[\t\n]/g, ' '));
  return [columns.map((c) => c.name).join('\t'), ...rows.map((r) => r.map(clean).join('\t'))].join('\n');
}


