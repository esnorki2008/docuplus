import { computed, onMounted, onUnmounted, ref, watch, type Ref } from 'vue';
import type {
  NeroGesture,
  NeroMood,
  NeroReaction,
  AgentState,
  ChatMessage,
} from '@/shared/types';

interface Sources {
  agentState: Ref<AgentState>;
  input: Ref<string>;
  messages: Ref<ChatMessage[]>;
}

const TYPING_WINDOW_MS = 1800;
const SLEEP_AFTER_MS = 40_000;
const PERK_THROTTLE_MS = 380;

const KIND_WORDS = /\b(gracias|genial|excelente|incre[ií]ble|buen perr[oi]|lind[oa]|te quiero|bonito|crack|perfecto)\b/i;

/**
 * Traduce lo que pasa en el chat a un "ánimo" de Nero y a gestos sueltos.
 * Prioridad: error > pensar > preocupado > cariño > feliz > atento > dormido > reposo.
 */
export function useNeroReactions(src: Sources) {
  const reaction: Ref<NeroReaction | null> = ref(null);
  const typing = ref(false);
  const sleepy = ref(false);
  const love = ref(false);
  const concerned = ref(false);

  let gestureId = 0;
  let lastPerk = 0;
  let typingTimer: number | undefined;
  let sleepTimer: number | undefined;
  let loveTimer: number | undefined;
  let concernTimer: number | undefined;

  function gesture(g: NeroGesture): void {
    reaction.value = { gesture: g, id: ++gestureId };
  }

  function armSleep(): void {
    window.clearTimeout(sleepTimer);
    sleepTimer = window.setTimeout(() => {
      if (src.agentState.value === 'idle') sleepy.value = true;
      else armSleep();
    }, SLEEP_AFTER_MS);
  }

  function activity(): void {
    if (sleepy.value) {
      sleepy.value = false;
      gesture('hop'); // ¡se despierta de un salto!
    }
    armSleep();
  }

  function showLove(ms = 2600): void {
    love.value = true;
    gesture('wiggle');
    window.clearTimeout(loveTimer);
    loveTimer = window.setTimeout(() => { love.value = false; }, ms);
  }

  /** Caricia: clic sobre Nero. */
  function pet(): void {
    activity();
    showLove(2000);
  }

  // Escribir: se pone atento y "para las orejas" con cada tecla (con freno).
  watch(src.input, (val, old) => {
    activity();
    if (!val.trim()) { typing.value = false; return; }
    typing.value = true;
    const now = Date.now();
    if (val.length > (old ?? '').length && now - lastPerk > PERK_THROTTLE_MS) {
      lastPerk = now;
      gesture('perk');
    }
    window.clearTimeout(typingTimer);
    typingTimer = window.setTimeout(() => { typing.value = false; }, TYPING_WINDOW_MS);
  });

  // Mensajes nuevos: salto al recibir la pregunta; cariño si le agradecen.
  watch(() => src.messages.value.length, (len, oldLen) => {
    if (len <= (oldLen ?? 0)) return;
    const last = src.messages.value[len - 1];
    if (!last || last.role !== 'user') return;
    typing.value = false;
    activity();
    if (KIND_WORDS.test(last.text)) showLove();
    else gesture('hop');
  });

  // Errores: sacudida; respuestas: asiente.
  watch(src.agentState, (state, prev) => {
    if (state !== 'idle') activity();
    if (state === 'sad') gesture('shake');
    if (state === 'happy' && (prev === 'thinking' || prev === 'drawing')) gesture('nod');
  });

  const mood = computed<NeroMood>(() => {
    const s = src.agentState.value;
    if (s === 'sad') return 'sad';
    if (s === 'thinking') return 'thinking';
    if (s === 'drawing') return 'drawing';
    if (concerned.value) return 'concerned';
    if (love.value) return 'love';
    if (s === 'happy') return 'happy';
    if (typing.value) return 'attentive';
    if (sleepy.value) return 'sleepy';
    return 'idle';
  });

  const onPointer = (): void => activity();
  onMounted(() => {
    armSleep();
    window.addEventListener('pointerdown', onPointer, { passive: true });
    window.addEventListener('keydown', onPointer, { passive: true });
  });
  onUnmounted(() => {
    [typingTimer, sleepTimer, loveTimer, concernTimer].forEach((t) => window.clearTimeout(t));
    window.removeEventListener('pointerdown', onPointer);
    window.removeEventListener('keydown', onPointer);
  });

  return { mood, reaction, pet, gesture };
}

/** Textos del globo de Nero: cortos, sin emojis decorativos. */
export const MOOD_TEXT: Record<NeroMood, string> = {
  idle: 'Hola, soy Nero. Pídeme un tablero de datos de Guatemala.',
  attentive: 'Te leo...',
  thinking: 'Revisando la base de datos...',
  drawing: 'Dibujando tu tablero...',
  concerned: 'Ojo: esta cifra empeoró en el periodo.',
  happy: 'Listo. El tablero está en el visor.',
  love: '¡Gracias! Guau.',
  sad: 'No pude armar ese tablero. Mira las alternativas.',
  sleepy: 'Zzz... escribe algo para despertarme.',
};
