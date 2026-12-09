<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import BaseButton from '@/atoms/BaseButton.vue';
import Icon from '@/atoms/Icon.vue';
import AppWindow from '@/molecules/AppWindow.vue';
import ChatBubble from '@/molecules/ChatBubble.vue';
import NeroAvatar from '@/molecules/NeroAvatar.vue';
import StatusBubble from '@/molecules/StatusBubble.vue';
import type { ChatMessage, HistoryItem, NeroMood, NeroReaction } from '@/shared/types';

/**
 * Panel izquierdo (nivel 3): Nero acoplado, conversación / historial,
 * consultas rápidas y barra de consulta.
 */
interface Props {
  mood: NeroMood;
  reaction: NeroReaction | null;
  statusText: string;
  messages: ChatMessage[];
  history: HistoryItem[];
  loading: boolean;
  loadingText: string;
  suggestions: readonly string[];
  apiConnected: boolean | null;
}
const props = defineProps<Props>();
const emit = defineEmits<{ submit: []; ask: [text: string]; pet: [] }>();

const input = defineModel<string>({ required: true });
const tab = ref<'chat' | 'history'>('chat');
const box = ref<HTMLElement | null>(null);

watch(
  () => [props.messages.length, props.loading],
  () => {
    void nextTick(() => { if (box.value) box.value.scrollTop = box.value.scrollHeight; });
  },
  { immediate: true },
);

function time(d: Date): string {
  return d.toLocaleTimeString('es-GT', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

// Menú de consultas rápidas (desplegable hacia abajo, estilo menú Win95).
const quickOpen = ref(false);
const quickRoot = ref<HTMLElement | null>(null);
const quickList = ref<HTMLElement | null>(null);
async function toggleQuick(): Promise<void> {
  quickOpen.value = !quickOpen.value;
  if (quickOpen.value) {
    await nextTick();
    quickList.value?.querySelector<HTMLButtonElement>('button')?.focus();
  }
}
function pickQuick(q: string): void {
  quickOpen.value = false;
  tab.value = 'chat';
  emit('ask', q);
}
function moveFocus(e: KeyboardEvent): void {
  const items = [...(quickList.value?.querySelectorAll<HTMLButtonElement>('button') ?? [])];
  const i = items.indexOf(document.activeElement as HTMLButtonElement);
  if (e.key === 'ArrowDown') { e.preventDefault(); items[(i + 1) % items.length]?.focus(); }
  if (e.key === 'ArrowUp') { e.preventDefault(); items[(i - 1 + items.length) % items.length]?.focus(); }
  if (e.key === 'Escape') { quickOpen.value = false; quickRoot.value?.querySelector<HTMLButtonElement>('.quick-btn')?.focus(); }
}
function outside(e: PointerEvent): void {
  if (quickOpen.value && quickRoot.value && !quickRoot.value.contains(e.target as Node)) quickOpen.value = false;
}
onMounted(() => document.addEventListener('pointerdown', outside));
onUnmounted(() => document.removeEventListener('pointerdown', outside));

function rerun(q: string): void {
  tab.value = 'chat';
  emit('ask', q);
}
</script>

<template>
  <AppWindow id="consulta" title="Panel de consulta" meta="SYS://GT-DATA-V1.0" icon="chat">
    <!-- Nero acoplado: flota y reacciona a la conversación -->
    <div class="dock">
      <NeroAvatar class="nero-av" :mood="mood" :reaction="reaction" :size="84" @pet="emit('pet')" />
      <div class="dock-side">
        <StatusBubble :text="statusText" />
        <span class="dock-hint mono">clic sobre Nero = caricia</span>
      </div>
    </div>

    <div ref="quickRoot" class="quick" @keydown="moveFocus">
      <button
        type="button" class="quick-btn" aria-haspopup="true" :aria-expanded="quickOpen" aria-controls="quick-menu"
        :disabled="!suggestions.length" @click="toggleQuick"
      >
        <Icon name="bolt" :size="14" />
        <span>Consultas rápidas</span>
        <span class="arrow" aria-hidden="true">▼</span>
      </button>
      <div v-show="quickOpen" id="quick-menu" ref="quickList" class="quick-menu" role="menu" aria-label="Consultas rápidas">
        <button v-for="(q, i) in suggestions" :key="i" type="button" role="menuitem" @click="pickQuick(q)">{{ q }}</button>
      </div>
    </div>

    <div class="tabs" role="tablist" aria-label="Vista del panel">
      <button
        id="tab-chat" type="button" role="tab" :aria-selected="tab === 'chat'" aria-controls="pane-chat"
        :class="{ on: tab === 'chat' }" @click="tab = 'chat'"
      >
        <Icon name="chat" :size="14" /> Conversación
      </button>
      <button
        id="tab-history" type="button" role="tab" :aria-selected="tab === 'history'" aria-controls="pane-history"
        :class="{ on: tab === 'history' }" @click="tab = 'history'"
      >
        <Icon name="history" :size="14" /> Historial <span class="mono count">{{ history.length }}</span>
      </button>
    </div>

    <div v-show="tab === 'chat'" id="pane-chat" ref="box" class="pane messages" role="tabpanel" aria-labelledby="tab-chat" aria-live="polite">
      <ChatBubble v-for="(m, i) in messages" :key="i" :message="m" />
      <p v-if="loading" class="busy mono">{{ loadingText }}<span class="caret">_</span></p>
    </div>

    <div v-show="tab === 'history'" id="pane-history" class="pane" role="tabpanel" aria-labelledby="tab-history">
      <p v-if="!history.length" class="empty mono">&gt; Sin consultas todavía.</p>
      <ol v-else class="hist">
        <li v-for="(h, i) in history" :key="i">
          <button type="button" class="hist-row" :title="`Repetir: ${h.query}`" @click="rerun(h.query)">
            <span class="mono t">{{ time(h.at) }}</span>
            <span class="q">{{ h.query }}</span>
            <span :class="['mono', 'st', h.ok ? 'ok' : 'err']">{{ h.ok ? 'OK' : 'ERR' }}</span>
          </button>
        </li>
      </ol>
    </div>

    <form class="composer" @submit.prevent="emit('submit')">
      <label class="sr-only" for="q">Pregunta para Nero</label>
      <span class="prompt mono" aria-hidden="true">&gt;</span>
      <input
        id="q"
        v-model="input"
        type="text"
        maxlength="1000"
        autocomplete="off"
        placeholder="Ej.: Nacimientos por departamento en 2024"
      />
      <BaseButton variant="gel" type="submit" icon="send" :disabled="loading || !input.trim()">Consultar</BaseButton>
    </form>

    <template #status>
      <span v-if="apiConnected === false" class="offline">SIN CONEXIÓN</span>
      <span>MSG: {{ messages.length }}</span>
      <span>MODO: SOLO TEXTO</span>
    </template>
  </AppWindow>
</template>

<style scoped>
.dock {
  display: grid; grid-template-columns: 84px 1fr; gap: 10px; align-items: center;
  padding: 2px 8px; background: var(--surface); box-shadow: var(--bevel-in);
}
.nero-av { margin: 4px 0 0; }
.dock-side { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.dock-hint { font-size: var(--fs-meta); color: var(--faint); }

.quick { position: relative; z-index: 5; }
.quick-btn {
  display: flex; align-items: center; gap: 6px; width: 100%; height: 26px; padding: 0 4px 0 8px;
  background: var(--surface); border: 0; box-shadow: var(--bevel-field); cursor: pointer;
  font-size: var(--fs-small); text-align: left; color: var(--ink);
}
.quick-btn span:first-of-type { flex: 1; }
.quick-btn .arrow {
  display: grid; place-items: center; width: 18px; height: 20px; font-size: 8px;
  background: var(--face); box-shadow: var(--bevel-out);
}
.quick-btn[aria-expanded="true"] .arrow { box-shadow: var(--bevel-in); }
.quick-btn:focus-visible { outline: 1px dotted var(--edge-black); outline-offset: -4px; }
.quick-menu {
  position: absolute; left: 0; right: 0; top: 100%; display: flex; flex-direction: column;
  background: var(--surface); border: 1px solid var(--edge-black); padding: 1px;
  box-shadow: 2px 2px 0 var(--edge-black);
}
.quick-menu button {
  border: 0; background: transparent; text-align: left; padding: 6px 8px; cursor: pointer;
  font-size: 13px; color: var(--ink);
}
.quick-menu button:hover, .quick-menu button:focus { background: var(--primary); color: var(--on-primary); outline: none; }

.tabs { display: flex; gap: 2px; margin-bottom: -10px; position: relative; z-index: 1; padding-left: 4px; }
.tabs button {
  display: inline-flex; align-items: center; gap: 5px; height: 26px; padding: 0 10px;
  border: 1px solid var(--edge-dark); border-bottom: 0; border-radius: var(--r1) var(--r1) 0 0;
  background: var(--face); color: var(--muted); font-size: var(--fs-small); font-weight: 600; cursor: pointer;
  box-shadow: inset 1px 1px 0 var(--edge-light);
}
.tabs button.on { background: var(--surface); color: var(--ink); height: 28px; margin-top: -2px; }
.count { font-size: var(--fs-meta); padding: 0 4px; border: 1px solid var(--edge-mid); background: var(--surface); }

.pane {
  flex: 1; min-height: 180px; overflow-y: auto; padding: 8px;
  background: var(--surface); box-shadow: var(--bevel-in);
}
.messages { display: flex; flex-direction: column; gap: 7px; }
.busy { margin: 0; font-size: var(--fs-small); color: var(--primary); }
.caret { animation: caret 1s steps(2) infinite; }
@keyframes caret { 50% { opacity: 0; } }
.empty { margin: 0; color: var(--faint); font-size: var(--fs-small); }

.hist { list-style: none; margin: 0; padding: 0; }
.hist-row {
  display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center; width: 100%;
  padding: 5px 4px; border: 0; border-bottom: 1px dotted var(--line); background: transparent; cursor: pointer; text-align: left;
  font-size: 13px;
}
.hist-row:hover { background: var(--primary-soft); }
.hist-row .t { font-size: var(--fs-meta); color: var(--faint); }
.hist-row .q { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.st { font-size: var(--fs-meta); padding: 1px 4px; border: 1px solid currentColor; }
.st.ok { color: var(--data-good); }
.st.err { color: var(--danger); }

.composer {
  display: flex; align-items: center; gap: 6px; padding: 4px 4px 4px 8px;
  background: var(--surface); box-shadow: var(--bevel-in);
}
.prompt { color: var(--primary); font-weight: 600; }
.composer input {
  flex: 1; min-width: 0; height: 32px; border: 0; background: transparent; outline: none;
  font-size: var(--fs-body); color: var(--ink);
}
.composer input::placeholder { color: var(--faint); }
.composer:focus-within { outline: 2px dotted var(--primary); outline-offset: 2px; }
.offline { color: var(--danger); font-weight: 700; }
</style>
