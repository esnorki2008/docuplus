/** Tipos de gráfico que dibuja ChartCard (kpi y table los resuelve el panel). */
export type ChartType = 'line' | 'area' | 'bar' | 'hbar' | 'stacked' | 'donut' | 'scatter';
export type AgentState = 'idle' | 'thinking' | 'drawing' | 'happy' | 'sad';

export interface ChartSpec {
  type: ChartType;
  title: string;
  unit: string;
  labels: string[];
  values: number[];
  color: string;
  /** Varias series (líneas, barras agrupadas o apiladas); si existe, reemplaza a values. */
  series?: Array<{ name: string; values: number[] }>;
  /** Dispersión: pares numéricos (x, y) con etiqueta y serie opcional. */
  points?: Array<{ x: number; y: number; label: string; group: string }>;
  xTitle?: string;
  yTitle?: string;
}

export interface ChatMessage {
  role: 'agent' | 'user';
  text: string;
}

export interface HealthStatus {
  status: string;
  agent: string;
  llm: boolean;
}

export interface SegmentOption {
  value: string;
  label: string;
  icon?: IconName;
}

export type IconName =
  | 'line' | 'bar' | 'donut' | 'table' | 'code' | 'copy' | 'download' | 'source'
  | 'send' | 'history' | 'chat' | 'check' | 'alert' | 'database' | 'bolt' | 'paw' | 'kpi' | 'board' | 'scatter';

/** Consulta ya hecha (historial del panel izquierdo). */
export interface HistoryItem {
  query: string;
  at: Date;
  ok: boolean;
}

/** Estado visible de Nero: el del agente + estados propios de reacción al chat. */
export type NeroMood =
  | AgentState
  | 'attentive' // el usuario está escribiendo
  | 'concerned' // la cifra que llegó no es buena noticia
  | 'love' // caricias o agradecimientos
  | 'drawing' // armando el tablero
  | 'sleepy'; // un rato sin actividad

/** Gestos puntuales que se superponen al estado (salto, sacudida…). */
export type NeroGesture = 'hop' | 'shake' | 'perk' | 'nod' | 'wiggle';

export interface NeroReaction {
  gesture: NeroGesture;
  id: number;
}

/* ------------------------------------------------------------ agente de tableros */
export type PanelChart = ChartType | 'table' | 'kpi';

export interface QueryColumn { name: string; type: string }

export interface DashboardPanel {
  query_id: string;
  title: string;
  chart: PanelChart;
  x: string | null;
  y: string | null;
  series: string | null;
  unit: string;
  columns: QueryColumn[];
  total_rows: number;
}

export interface Dashboard {
  title: string;
  summary: string;
  source: string;
  period: string;
  coverage: string;
  panels: DashboardPanel[];
  preset: boolean;
  notes: string[];
}

export interface RowsPage {
  query_id: string;
  title: string;
  columns: QueryColumn[];
  rows: Array<Array<string | number | null>>;
  page: number;
  page_size: number;
  total_rows: number;
  total_pages: number;
  has_next: boolean;
}

export type AgentEvent =
  | { type: 'step'; tool: string; text: string; warn?: boolean }
  | { type: 'panel_pending'; query_id: string; title: string; total_rows: number }
  | { type: 'dashboard'; dashboard: Dashboard; reply: string }
  | { type: 'reply'; message: string; suggestions: string[] }
  | { type: 'refusal'; reason: string; message: string; suggestions: string[] }
  | { type: 'error'; code: string; message: string; suggestions: string[] }
  | { type: 'done' };

export interface AgentStep { tool: string; text: string; warn: boolean; at: number }

export interface PresetSummary {
  id: string; title: string; description: string; source: string; period: string; coverage: string;
}

export interface CatalogTable {
  table: string; dataset: string; kind: string; description: string; source: string; rows: number; join_keys: string[];
}

export interface AgentError {
  kind: 'refusal' | 'no_data' | 'error';
  query: string;
  message: string;
  suggestions: string[];
}
