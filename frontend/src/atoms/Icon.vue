<script setup lang="ts">
import type { IconName } from '@/shared/types';

/** Íconos técnicos 16×16 de trazo fino (sin emojis). */
interface Props { name: IconName; size?: number }
withDefaults(defineProps<Props>(), { size: 16 });

const PATHS: Record<IconName, string> = {
  line: 'M1.5 13.5h13M2.5 11l3.5-4 3 2.5 4.5-6',
  bar: 'M1.5 14.5h13M3.5 14V8.5h2.5V14M7 14V4.5h2.5V14M10.5 14V10h2.5v4',
  donut: 'M8 1.5a6.5 6.5 0 1 1-6.5 6.5M8 1.5V5a3 3 0 1 1-3 3H1.5',
  table: 'M1.5 2.5h13v11h-13zM1.5 6h13M1.5 9.5h13M6 2.5v11',
  code: 'M5.5 4 2 8l3.5 4M10.5 4 14 8l-3.5 4M9 2.5 7 13.5',
  copy: 'M5.5 5.5h8v8h-8zM10.5 5.5V2.5h-8v8h3',
  download: 'M8 1.5v8.5M4.5 6.5 8 10l3.5-3.5M2 12v2.5h12V12',
  source: 'M3 1.5h7l3 3v10H3zM10 1.5v3h3M5.5 8h5M5.5 10.5h5M5.5 13h3',
  send: 'M1.5 8 14.5 2 11 14.5 7.5 9.5zM7.5 9.5 14.5 2',
  history: 'M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2v3h3M8 5v3.5l2.5 1.5',
  chat: 'M1.5 2.5h13v8.5H7l-3.5 3v-3h-2z',
  check: 'M2.5 8.5 6 12l7.5-8',
  alert: 'M8 1.5 15 14H1zM8 6v4M8 11.5v1',
  database: 'M2.5 3.5c0-1.1 2.5-2 5.5-2s5.5.9 5.5 2v9c0 1.1-2.5 2-5.5 2s-5.5-.9-5.5-2zM2.5 3.5c0 1.1 2.5 2 5.5 2s5.5-.9 5.5-2M2.5 8c0 1.1 2.5 2 5.5 2s5.5-.9 5.5-2',
  bolt: 'M9.5 1.5 3 9h4.5l-1 5.5L13 7H8.5z',
  kpi: 'M1.5 2.5h13v11h-13zM4 10.5V8M7 10.5V5.5M10 10.5V7M4 4.5h3',
  scatter: 'M1.5 14.5h13M1.5 1.5v13M4 10h1.5v1.5H4zM7 6h1.5v1.5H7zM9.5 9h1.5v1.5H9.5zM12 3.5h1.5V5H12z',
  board: 'M1.5 1.5h6v6h-6zM8.5 1.5h6v3h-6zM8.5 6h6v8.5h-6zM1.5 9h6v5.5h-6z',
  paw: 'M5.5 10h5v4h-5zM2.5 6.5h2v2.5h-2zM5.5 2.5h2v3h-2zM8.5 2.5h2v3h-2zM11.5 6.5h2v2.5h-2z',
};
</script>

<template>
  <svg
    class="icon"
    :width="size"
    :height="size"
    viewBox="0 0 16 16"
    fill="none"
    stroke="currentColor"
    stroke-width="1.5"
    stroke-linecap="square"
    stroke-linejoin="miter"
    aria-hidden="true"
    focusable="false"
  >
    <path :d="PATHS[name]" />
  </svg>
</template>

<style scoped>
.icon { flex: none; display: inline-block; vertical-align: -3px; }
</style>
