import { onMounted, ref, type Ref } from 'vue';
import { api, ApiError, streamAgent } from '@/shared/api/client';
import type {
  AgentError,
  AgentEvent,
  AgentState,
  AgentStep,
  CatalogTable,
  ChatMessage,
  Dashboard,
  HistoryItem,
  PresetSummary,
} from '@/shared/types';

const SUGGESTIONS: readonly string[] = [
  'Natalidad y mortalidad por departamento en 2024',
  'Precio promedio de la gasolina por día y tipo',
  'Altas de vehículos por categoría en 2025',
  'Evolución del tipo de cambio',
  'Accidentes de tránsito 2024 vs 2025',
  'Licencias de construcción por departamento',
];

const INTRO =
  'Soy **Nero**. Pídeme un tablero con datos públicos de Guatemala y lo dibujo en el visor. ' +
  'Si el agente no está disponible, abre un tablero precargado.';

/**
 * Estado del agente de tableros: stream de pasos (Nero "dibuja" mientras llegan), tablero
 * final, rechazos y errores. Solo se envían al backend las preguntas previas del usuario.
 */
export function useDashboardAgent() {
  const agentState: Ref<AgentState> = ref('idle');
  const messages: Ref<ChatMessage[]> = ref([{ role: 'agent', text: INTRO }]);
  const input = ref('');
  const loading = ref(false);
  const steps: Ref<AgentStep[]> = ref([]);
  const pending: Ref<Array<{ query_id: string; title: string }>> = ref([]);
  const dashboard: Ref<Dashboard | null> = ref(null);
  const error: Ref<AgentError | null> = ref(null);
  const history: Ref<HistoryItem[]> = ref([]);
  const presets: Ref<PresetSummary[]> = ref([]);
  const catalog: Ref<CatalogTable[]> = ref([]);
  const apiConnected: Ref<boolean | null> = ref(null);
  const llmEnabled = ref(false);
  const presetLoading: Ref<string | null> = ref(null);
  let controller: AbortController | null = null;
  let settleTimer: number | undefined;

  function settle(state: AgentState, ms = 2600): void {
    agentState.value = state;
    window.clearTimeout(settleTimer);
    settleTimer = window.setTimeout(() => { agentState.value = 'idle'; }, ms);
  }

  function say(text: string): void {
    messages.value.push({ role: 'agent', text });
  }

  // Opinión de Nero sobre lo que hay en pantalla: llega después del tablero, solo si sigue visible.
  const OPINION_ASK = /\b(qu[eé]\s+(opinas|piensas|te\s+parece)|tu\s+opini[oó]n|qu[eé]\s+dices\s+de\s+(esto|estos))\b/i;
  // Cada tablero nuevo invalida el análisis que aún venga en camino del anterior.
  let boardTurn = 0;
  async function opine(dash: Dashboard, onEmpty?: string, mode: 'analysis' | 'opinion' = 'analysis'): Promise<void> {
    if (!llmEnabled.value) { if (onEmpty) say(onEmpty); return; }
    const turn = boardTurn;
    try {
      const { opinion } = await api.opinion(dash, mode);
      if (turn !== boardTurn) return;
      if (opinion) { say(opinion); settle('happy'); } else if (onEmpty) say(onEmpty);
    } catch {
      if (onEmpty) say(onEmpty);
    }
  }

  function onEvent(q: string, e: AgentEvent): void {
    switch (e.type) {
      case 'step':
        steps.value.push({ tool: e.tool, text: e.text, warn: !!e.warn, at: Date.now() });
        if (e.tool === 'save_query' || e.tool === 'render_dashboard') agentState.value = 'drawing';
        break;
      case 'panel_pending':
        agentState.value = 'drawing';
        pending.value.push({ query_id: e.query_id, title: e.title });
        break;
      case 'dashboard':
        dashboard.value = e.dashboard;
        boardTurn += 1;
        error.value = null;
        say(e.reply || `Listo: **${e.dashboard.title}**.`);
        history.value.unshift({ query: q, at: new Date(), ok: true });
        settle('happy');
        void opine(e.dashboard);
        break;
      case 'reply':
      case 'refusal':
      case 'error': {
        const kind = e.type === 'refusal' ? (e.reason === 'no_data' ? 'no_data' : 'refusal') : e.type === 'reply' ? 'no_data' : 'error';
        error.value = { kind, query: q, message: e.message, suggestions: e.suggestions ?? [...SUGGESTIONS] };
        say(e.message);
        history.value.unshift({ query: q, at: new Date(), ok: false });
        settle('sad', 3200);
        break;
      }
      case 'done':
        break;
    }
  }

  async function send(text?: string): Promise<void> {
    const q = (text ?? input.value).trim();
    if (!q || loading.value) return;
    input.value = '';
    const previous = history.value.slice(0, 3).map((h) => h.query).reverse();
    messages.value.push({ role: 'user', text: q });
    if (dashboard.value && OPINION_ASK.test(q) && q.length < 80) {
      loading.value = true;
      agentState.value = 'thinking';
      try { await opine(dashboard.value, 'Por ahora no tengo nada que agregar sobre este tablero.', 'opinion'); }
      finally { loading.value = false; if (agentState.value === 'thinking') agentState.value = 'idle'; }
      return;
    }
    loading.value = true;
    steps.value = [];
    pending.value = [];
    error.value = null;
    agentState.value = 'thinking';
    controller = new AbortController();
    try {
      await streamAgent(q, previous, (e) => onEvent(q, e), controller.signal);
    } catch (err) {
      const detail = err instanceof ApiError ? (err.detail as { message?: string } | null) : null;
      const message = detail?.message ?? 'No hay conexión con el backend. Prueba un tablero precargado.';
      onEvent(q, { type: 'error', code: 'network', message, suggestions: [...SUGGESTIONS] });
    } finally {
      loading.value = false;
      if (agentState.value === 'thinking' || agentState.value === 'drawing') agentState.value = 'idle';
      controller = null;
    }
  }

  function cancel(): void {
    controller?.abort();
  }

  async function openPreset(id: string): Promise<void> {
    if (presetLoading.value) return;
    presetLoading.value = id;
    agentState.value = 'drawing';
    error.value = null;
    try {
      const res = await api.preset(id);
      dashboard.value = res.dashboard;
      boardTurn += 1;
      say(`Abrí el tablero precargado **${res.dashboard.title}**.`);
      settle('happy');
      void opine(res.dashboard);
    } catch (err) {
      const detail = err instanceof ApiError ? (err.detail as { message?: string } | null) : null;
      error.value = { kind: 'error', query: id, message: detail?.message ?? 'No pude abrir el tablero.', suggestions: [] };
      settle('sad', 3000);
    } finally {
      presetLoading.value = null;
    }
  }

  function dismissError(): void {
    error.value = null;
  }

  onMounted(async () => {
    try {
      const h = await api.health();
      apiConnected.value = true;
      llmEnabled.value = h.llm;
    } catch {
      apiConnected.value = false;
    }
    const [p, c] = await Promise.allSettled([api.presets(), api.catalog()]);
    if (p.status === 'fulfilled') presets.value = p.value.presets;
    if (c.status === 'fulfilled') catalog.value = c.value.tables.filter((t) => t.kind === 'view' || t.kind === 'relational');
  });

  return {
    agentState, messages, input, loading, steps, pending, dashboard, error, history,
    presets, catalog, apiConnected, llmEnabled, presetLoading,
    suggestions: SUGGESTIONS, send, cancel, openPreset, dismissError,
  };
}
