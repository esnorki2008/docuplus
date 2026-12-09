/** Cifras pequeñas (tipo de cambio, tasas) con 2 decimales; grandes, con 1. */
export function formatNumber(value: number): string {
  return value.toLocaleString('es-GT', { maximumFractionDigits: Math.abs(value) < 100 ? 2 : 1 });
}

const HTML_ESCAPES: Record<string, string> = {
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
};

export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => HTML_ESCAPES[c] ?? c);
}

/** Escapa todo el HTML y solo después convierte **negritas**: seguro para v-html. */
export function renderBold(text: string): string {
  return escapeHtml(text).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
}
