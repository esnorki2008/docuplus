<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import neutralImg from '@/assets/nero/neutral.webp';
import neutralTail from '@/assets/nero/neutral-tail.webp';
import happyImg from '@/assets/nero/happy.webp';
import happyTail from '@/assets/nero/happy-tail.webp';
import happyPaw from '@/assets/nero/happy-paw.webp';
import sadImg from '@/assets/nero/sad.webp';
import sadTail from '@/assets/nero/sad-tail.webp';
import curiousImg from '@/assets/nero/curious.webp';
import curiousTail from '@/assets/nero/curious-tail.webp';
import type { NeroMood, NeroReaction } from '@/shared/types';

/**
 * Nero, el schnauzer: las 4 poses del arte original recortadas en capas
 * (cuerpo, cola y patita) + una capa SVG de efectos en el mismo sistema de
 * coordenadas del lienzo (640×800). Cada capa se anima por CSS según el ánimo.
 */
interface Props {
  mood: NeroMood;
  reaction?: NeroReaction | null;
  size?: number;
  /** Mira hacia el puntero del mouse. */
  followCursor?: boolean;
}
const props = withDefaults(defineProps<Props>(), { reaction: null, size: 240, followCursor: true });
const emit = defineEmits<{ pet: [] }>();

type Pose = 'neutral' | 'happy' | 'sad' | 'curious';
interface PoseLayer { id: Pose; img: string; tail: string; tailOrigin: string }

const POSES: readonly PoseLayer[] = [
  { id: 'neutral', img: neutralImg, tail: neutralTail, tailOrigin: '71.25% 86.25%' },
  { id: 'happy', img: happyImg, tail: happyTail, tailOrigin: '77.8% 82.75%' },
  { id: 'sad', img: sadImg, tail: sadTail, tailOrigin: '75.9% 83%' },
  { id: 'curious', img: curiousImg, tail: curiousTail, tailOrigin: '76.6% 82.75%' },
];

const POSE_BY_MOOD: Record<NeroMood, Pose> = {
  idle: 'neutral', attentive: 'neutral', sleepy: 'neutral',
  happy: 'happy', love: 'happy',
  thinking: 'curious', concerned: 'curious', drawing: 'curious',
  sad: 'sad',
};
const pose = computed<Pose>(() => POSE_BY_MOOD[props.mood]);

// Párpados (coordenadas del lienzo) para parpadear o dormir.
const EYES: Partial<Record<Pose, Array<{ cx: number; cy: number; rx: number; ry: number; fur: string }>>> = {
  neutral: [
    { cx: 228.5, cy: 244, rx: 25, ry: 30, fur: '#96979b' },
    { cx: 412.5, cy: 244, rx: 25, ry: 30, fur: '#96979b' },
  ],
  curious: [
    { cx: 242.5, cy: 253, rx: 23, ry: 29, fur: '#98999b' },
    { cx: 420, cy: 246, rx: 23, ry: 28, fur: '#98999b' },
  ],
};

// --- gestos puntuales: reinicia la animación CSS en cada reacción ---
const reactEl = ref<HTMLElement | null>(null);
const gestureClass = ref('');
watch(() => props.reaction?.id, () => {
  const g = props.reaction?.gesture;
  const el = reactEl.value;
  if (!g || !el) return;
  gestureClass.value = '';
  void el.offsetWidth; // fuerza reflow para reiniciar la animación
  gestureClass.value = `g-${g}`;
});

// "Pop" al cambiar de pose para que el cambio de dibujo se sienta elástico.
const popping = ref(false);
let popTimer: number | undefined;
watch(pose, () => {
  popping.value = false;
  window.requestAnimationFrame(() => {
    popping.value = true;
    window.clearTimeout(popTimer);
    popTimer = window.setTimeout(() => { popping.value = false; }, 420);
  });
});

// --- mirar hacia el cursor ---
const root = ref<HTMLElement | null>(null);
const lean = ref(0);
let raf = 0;
function onMove(e: PointerEvent): void {
  if (!props.followCursor || !root.value) return;
  cancelAnimationFrame(raf);
  raf = requestAnimationFrame(() => {
    if (!root.value) return;
    const r = root.value.getBoundingClientRect();
    const dx = e.clientX - (r.left + r.width / 2);
    lean.value = Math.max(-1, Math.min(1, dx / 420));
  });
}
onMounted(() => window.addEventListener('pointermove', onMove, { passive: true }));
onUnmounted(() => {
  window.removeEventListener('pointermove', onMove);
  cancelAnimationFrame(raf);
  window.clearTimeout(popTimer);
});

const leanStyle = computed(() => {
  // Atento: se inclina hacia el chat (a su derecha); dormido: no sigue nada.
  const l = props.mood === 'attentive' ? 0.9 : props.mood === 'sleepy' ? 0 : lean.value;
  return { transform: `translateX(${l * 5}px) rotate(${l * 3.2}deg)` };
});

const CONFETTI = [
  { x: 120, y: 120, c: 'var(--y2k-gold)', r: -30 }, { x: 520, y: 90, c: 'var(--y2k-cyan)', r: 20 },
  { x: 80, y: 260, c: 'var(--y2k-led)', r: 40 }, { x: 570, y: 230, c: 'var(--y2k-night-400)', r: -50 },
  { x: 200, y: 40, c: 'var(--y2k-lime)', r: 10 }, { x: 450, y: 30, c: 'var(--y2k-red-light)', r: -15 },
  { x: 40, y: 160, c: 'var(--y2k-cyan-bright)', r: 60 }, { x: 610, y: 150, c: 'var(--y2k-gold)', r: -70 },
];
const HEARTS = [{ x: 150, d: 0 }, { x: 480, d: 0.5 }, { x: 320, d: 1 }, { x: 560, d: 1.5 }];
</script>

<template>
  <div
    ref="root"
    class="nero"
    :class="[`mood-${mood}`, `pose-${pose}`]"
    :style="{ '--nero-w': `${size}px` }"
    role="img"
    :aria-label="`Nero, tu schnauzer asistente (${mood})`"
    @click="emit('pet')"
  >
    <div class="ground" aria-hidden="true" />
    <div class="float">
      <div ref="reactEl" class="react" :class="gestureClass">
        <div class="lean" :style="leanStyle">
          <div class="popper" :class="{ pop: popping }">
          <div class="body">
            <div v-for="p in POSES" :key="p.id" class="pose" :class="{ on: pose === p.id }">
              <img class="tail" :src="p.tail" :style="{ transformOrigin: p.tailOrigin }" alt="" draggable="false" />
              <img class="base" :src="p.img" alt="" draggable="false" />
              <img v-if="p.id === 'happy'" class="paw" :src="happyPaw" alt="" draggable="false" />
              <svg v-if="EYES[p.id]" class="face" viewBox="0 0 640 800" aria-hidden="true">
                <g v-for="(e, i) in EYES[p.id] ?? []" :key="i">
                  <ellipse class="lid" :cx="e.cx" :cy="e.cy" :rx="e.rx" :ry="e.ry" :fill="e.fur" />
                  <path
                    class="sleep-line"
                    :d="`M${e.cx - 19} ${e.cy + 2} Q${e.cx} ${e.cy + 15} ${e.cx + 19} ${e.cy + 2}`"
                  />
                </g>
              </svg>
            </div>
          </div>
          </div>
        </div>

        <!-- efectos en coordenadas del lienzo -->
        <svg class="fx" viewBox="0 0 640 800" aria-hidden="true">
          <g v-if="mood === 'happy'" class="confetti">
            <rect
              v-for="(c, i) in CONFETTI"
              :key="i"
              class="bit"
              :x="c.x" :y="c.y" width="26" height="9" rx="4.5"
              :style="{ fill: c.c, '--r': `${c.r}deg`, '--dx': `${(c.x - 320) * 0.18}px`, '--dy': `${(c.y - 200) * 0.18}px`, animationDelay: `${i * 0.08}s` }"
            />
          </g>
          <g v-if="mood === 'thinking'" class="think">
            <circle style="fill: var(--y2k-cyan)" class="dot" cx="268" cy="44" r="15" />
            <circle style="fill: var(--y2k-led)" class="dot d2" cx="322" cy="18" r="19" />
            <circle style="fill: var(--y2k-gold)" class="dot d3" cx="378" cy="44" r="13" />
          </g>
          <!-- dibujando: libreta Win95 con barras que crecen, línea que se traza y lápiz -->
          <g v-if="mood === 'drawing'" class="drawing">
            <g class="board">
              <rect x="408" y="500" width="224" height="196" fill="#c0c0c0" stroke="#000" stroke-width="4" />
              <rect x="408" y="500" width="224" height="26" fill="#000080" />
              <rect x="424" y="538" width="192" height="144" fill="#fff" stroke="#808080" stroke-width="3" />
              <rect class="sk-bar b1" x="440" y="600" width="28" height="70" fill="#000080" />
              <rect class="sk-bar b2" x="482" y="580" width="28" height="90" fill="#008080" />
              <rect class="sk-bar b3" x="524" y="620" width="28" height="50" fill="#800000" />
              <rect class="sk-bar b4" x="566" y="560" width="28" height="110" fill="#000080" />
              <polyline class="sk-line" points="440,592 482,572 524,610 566,552 600,548" fill="none" stroke="#000" stroke-width="5" />
            </g>
            <g class="pencil">
              <path d="M0 0 l14 -6 l60 -60 l-8 -8 l-60 60 Z" fill="#ffd400" stroke="#000" stroke-width="3" />
              <path d="M0 0 l14 -6 l-8 -8 Z" fill="#000" />
              <path d="M74 -66 l-8 -8 l8 -8 l8 8 Z" fill="#ff8080" stroke="#000" stroke-width="3" />
            </g>
          </g>
          <g v-if="mood === 'concerned'" class="sweat">
            <path style="fill: var(--y2k-cyan-bright); stroke: var(--y2k-info)" d="M548 150 q16 26 0 38 q-16 -12 0 -38 Z" stroke-width="3" />
          </g>
          <g v-if="mood === 'sad'" class="tears">
            <path style="fill: var(--y2k-cyan-bright)" class="tear" d="M200 282 q12 20 0 30 q-12 -10 0 -30 Z" />
            <path style="fill: var(--y2k-cyan-bright)" class="tear t2" d="M440 282 q12 20 0 30 q-12 -10 0 -30 Z" />
          </g>
          <g v-if="mood === 'sleepy'" class="zzz" style="fill: var(--y2k-night-600)" font-family="DM Sans, system-ui, sans-serif" font-weight="700">
            <text class="z" x="470" y="150" font-size="42">z</text>
            <text class="z z2" x="510" y="110" font-size="54">z</text>
            <text class="z z3" x="556" y="62" font-size="66">Z</text>
          </g>
          <g v-if="mood === 'love'" class="hearts">
            <path
              v-for="(h, i) in HEARTS"
              :key="i"
              class="heart"
              :style="{ fill: 'var(--y2k-red-light)', animationDelay: `${h.d}s` }"
              :transform="`translate(${h.x} 200)`"
              d="M0 12 C-18 -6 -36 10 -18 28 L0 44 L18 28 C36 10 18 -6 0 12 Z"
            />
          </g>
          <g v-if="mood === 'attentive'" class="perk-lines" style="stroke: var(--y2k-led)" stroke-width="8" stroke-linecap="round">
            <path d="M92 40 l-22 -26" /><path d="M128 22 l-6 -32" />
            <path d="M548 40 l22 -26" /><path d="M512 22 l6 -32" />
          </g>
        </svg>
      </div>
    </div>
  </div>
</template>

<style scoped>
.nero {
  --nero-w: 240px;
  position: relative;
  width: var(--nero-w);
  aspect-ratio: 640 / 800;
  cursor: pointer;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
}
.float, .react, .lean, .popper, .body, .pose { position: absolute; inset: 0; }
.pose img, .face, .fx { position: absolute; inset: 0; width: 100%; height: 100%; }
.fx, .face { overflow: visible; pointer-events: none; }

/* ---------- sombra en el suelo: se encoge cuando el perrito sube ---------- */
.ground {
  position: absolute; left: 22%; right: 22%; bottom: 0.5%; height: 5%;
  border-radius: 50%; background: #000000; opacity: .22;
  animation: ground 3.4s ease-in-out infinite;
}
@keyframes ground {
  0%, 100% { transform: scaleX(1); opacity: .22; }
  50% { transform: scaleX(.78); opacity: .14; }
}

/* ---------- flotar (siempre) ---------- */
.float { animation: float 3.4s ease-in-out infinite; }
@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-4.5%); }
}
.lean { transition: transform .5s cubic-bezier(.3, 1.4, .5, 1); transform-origin: 50% 95%; }

/* ---------- poses: fundido cruzado + pop elástico ---------- */
.pose { opacity: 0; transition: opacity .16s ease; }
.pose.on { opacity: 1; }
.body, .popper { transform-origin: 50% 97%; }
.popper.pop { animation: pop .42s cubic-bezier(.3, 1.6, .5, 1); }
@keyframes pop {
  0% { transform: scale(1.06, .9); }
  55% { transform: scale(.96, 1.05); }
  100% { transform: scale(1, 1); }
}

/* ---------- cola (detrás del cuerpo) ---------- */
.tail { animation: wag var(--wag-speed, 1.3s) ease-in-out infinite; }
@keyframes wag {
  0%, 100% { transform: rotate(calc(var(--wag-amp, 7deg) * -1)); }
  50% { transform: rotate(var(--wag-amp, 7deg)); }
}
.mood-attentive { --wag-speed: .7s; }
.mood-happy, .mood-love { --wag-speed: .32s; --wag-amp: 10deg; }
.mood-thinking, .mood-concerned { --wag-speed: 2s; --wag-amp: 4deg; }
.mood-sad .tail { animation: none; transform: rotate(14deg); transition: transform .6s; }
.mood-sleepy .tail { animation: none; }

/* ---------- patita saludando (pose feliz) ---------- */
.paw { transform-origin: 75.6% 66.75%; animation: wave .5s ease-in-out infinite alternate; }
@keyframes wave {
  from { transform: rotate(-7deg); }
  to { transform: rotate(7deg); }
}
.mood-love .paw { animation-duration: .8s; }

/* ---------- párpados: parpadeo y sueño ---------- */
.lid { transform-box: fill-box; transform-origin: 50% 0; transform: scaleY(0); animation: blink 5.2s infinite; }
@keyframes blink {
  0%, 93%, 100% { transform: scaleY(0); }
  95.5% { transform: scaleY(1); }
}
.mood-attentive .lid { animation-duration: 3.1s; }
.sleep-line { fill: none; stroke: #3a2e2a; stroke-width: 6; stroke-linecap: round; opacity: 0; }
.mood-sleepy .lid { animation: none; transform: scaleY(1); transition: transform .5s; }
.mood-sleepy .sleep-line { opacity: 1; transition: opacity .3s .3s; }

/* ---------- movimiento del cuerpo por ánimo ---------- */
.mood-idle .body { animation: breathe 3.2s ease-in-out infinite; }
.mood-sleepy .body { animation: breathe 4.6s ease-in-out infinite; --breath: 1.035; }
@keyframes breathe {
  0%, 100% { transform: scale(1, 1); }
  50% { transform: scale(calc(2 - var(--breath, 1.016)), var(--breath, 1.016)); }
}
.mood-thinking .body, .mood-concerned .body { animation: tilt 2.6s ease-in-out infinite; }
.mood-drawing .body { animation: tilt 1.6s ease-in-out infinite; }
.mood-drawing { --wag-speed: .5s; }
/* lápiz que recorre la libreta; barras que crecen por pasos (como un trazado a mano) */
.drawing .board { animation: board-in .25s steps(3) both; transform-origin: 520px 700px; }
@keyframes board-in { from { transform: scale(.4); opacity: 0; } to { transform: scale(1); opacity: 1; } }
.sk-bar { transform-box: fill-box; transform-origin: bottom; animation: grow 2.4s steps(6) infinite; }
.sk-bar.b2 { animation-delay: .3s; } .sk-bar.b3 { animation-delay: .6s; } .sk-bar.b4 { animation-delay: .9s; }
@keyframes grow { 0% { transform: scaleY(0); } 40%, 100% { transform: scaleY(1); } }
.sk-line { stroke-dasharray: 220; animation: trace 2.4s steps(10) infinite; }
@keyframes trace { 0% { stroke-dashoffset: 220; } 60%, 100% { stroke-dashoffset: 0; } }
.pencil { animation: scribble 2.4s ease-in-out infinite; }
@keyframes scribble {
  0% { transform: translate(440px, 600px); } 20% { transform: translate(484px, 576px); }
  40% { transform: translate(526px, 612px); } 60% { transform: translate(568px, 554px); }
  80% { transform: translate(600px, 548px); } 100% { transform: translate(440px, 600px); }
}
@media (prefers-reduced-motion: reduce) { .sk-bar, .sk-line, .pencil { animation: none; } }
@keyframes tilt {
  0%, 100% { transform: rotate(-3.5deg); }
  50% { transform: rotate(3.5deg); }
}
.mood-happy .body { animation: bounce .62s cubic-bezier(.3, .6, .5, 1) 3; }
@keyframes bounce {
  0%, 100% { transform: translateY(0) scale(1, 1); }
  15% { transform: translateY(0) scale(1.05, .93); }
  50% { transform: translateY(-9%) scale(.97, 1.04); }
  85% { transform: translateY(0) scale(1.04, .95); }
}
.mood-love .body { animation: sway .7s ease-in-out infinite alternate; }
@keyframes sway {
  from { transform: rotate(-4deg); }
  to { transform: rotate(4deg); }
}
.mood-sad .body { animation: slump 4s ease-in-out infinite; }
@keyframes slump {
  0%, 100% { transform: translateY(2%) scale(1.01, .97); }
  50% { transform: translateY(2.6%) scale(1.015, .96); }
}
.mood-sad .float { animation-duration: 5.5s; }
.mood-sleepy .float { animation-duration: 6s; }
.mood-happy .float, .mood-love .float { animation-duration: 1.8s; }

/* ---------- gestos puntuales ---------- */
.react { transform-origin: 50% 97%; }
.g-hop { animation: hop .55s cubic-bezier(.3, .7, .4, 1); }
@keyframes hop {
  0% { transform: translateY(0) scale(1, 1); }
  20% { transform: translateY(0) scale(1.08, .9); }
  55% { transform: translateY(-14%) scale(.95, 1.06); }
  85% { transform: translateY(0) scale(1.05, .95); }
  100% { transform: translateY(0) scale(1, 1); }
}
.g-shake { animation: shake .5s ease-in-out; }
@keyframes shake {
  0%, 100% { transform: translateX(0); }
  20%, 60% { transform: translateX(-4%) rotate(-2deg); }
  40%, 80% { transform: translateX(4%) rotate(2deg); }
}
.g-perk { animation: perk .26s ease-out; }
@keyframes perk {
  0%, 100% { transform: scale(1, 1); }
  45% { transform: scale(.98, 1.035) translateY(-1%); }
}
.g-nod { animation: nodonce .5s ease-in-out; }
@keyframes nodonce {
  0%, 100% { transform: rotate(0); }
  35% { transform: rotate(3deg) translateY(1.5%); }
  70% { transform: rotate(-1.5deg); }
}
.g-wiggle { animation: wiggle .6s ease-in-out; }
@keyframes wiggle {
  0%, 100% { transform: rotate(0); }
  20% { transform: rotate(-6deg) scale(1.03); }
  40% { transform: rotate(6deg) scale(1.03); }
  60% { transform: rotate(-4deg); }
  80% { transform: rotate(3deg); }
}

/* ---------- efectos ---------- */
.bit {
  transform-box: fill-box; transform-origin: 50% 50%;
  animation: burst 1.5s ease-out infinite;
}
@keyframes burst {
  0% { transform: translate(0, 12px) rotate(0) scale(.2); opacity: 0; }
  20% { opacity: 1; }
  70% { transform: translate(var(--dx), var(--dy)) rotate(var(--r)) scale(1); opacity: 1; }
  100% { transform: translate(var(--dx), calc(var(--dy) + 30px)) rotate(calc(var(--r) * 2)) scale(.9); opacity: 0; }
}
.dot { animation: thinkdot 1.2s ease-in-out infinite; }
.dot.d2 { animation-delay: .18s; }
.dot.d3 { animation-delay: .36s; }
@keyframes thinkdot {
  0%, 100% { transform: translateY(0); opacity: .55; }
  40% { transform: translateY(-16px); opacity: 1; }
}
.sweat { animation: sweat 1.6s ease-in infinite; }
@keyframes sweat {
  0% { transform: translateY(-6px); opacity: 0; }
  30% { opacity: 1; }
  100% { transform: translateY(22px); opacity: 0; }
}
.tear { animation: tear 1.5s ease-in infinite; }
.tear.t2 { animation-delay: .75s; }
@keyframes tear {
  0% { transform: translateY(-4px) scale(.6); opacity: 0; }
  20% { opacity: 1; }
  100% { transform: translateY(70px) scale(1); opacity: 0; }
}
.z { animation: zfloat 3s ease-in-out infinite; opacity: 0; }
.z2 { animation-delay: 1s; }
.z3 { animation-delay: 2s; }
@keyframes zfloat {
  0% { transform: translate(0, 10px); opacity: 0; }
  30% { opacity: 1; }
  100% { transform: translate(24px, -30px); opacity: 0; }
}
.heart { transform-box: fill-box; animation: heart 2s ease-out infinite; opacity: 0; }
@keyframes heart {
  0% { translate: 0 30px; scale: .4; opacity: 0; }
  25% { opacity: 1; scale: 1.1; }
  100% { translate: 0 -170px; scale: .9; opacity: 0; }
}
.perk-lines { animation: arc .9s ease-in-out infinite; }
@keyframes arc {
  0%, 100% { opacity: .2; }
  50% { opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  .nero *, .nero *::before, .nero *::after { animation: none !important; transition: none !important; }
}
</style>
