<script setup lang="ts">
import { computed, ref } from 'vue';
import BaseButton from '@/atoms/BaseButton.vue';
import CatalogDialog from '@/organisms/CatalogDialog.vue';
import ConsultPanel from '@/organisms/ConsultPanel.vue';
import DashboardViewer from '@/organisms/DashboardViewer.vue';
import PresetsDialog from '@/organisms/PresetsDialog.vue';
import AppShell from '@/templates/AppShell.vue';
import { useDashboardAgent } from '@/shared/composables/useDashboardAgent';
import { MOOD_TEXT, useNeroReactions } from '@/shared/composables/useNeroReactions';

// Solo texto: sin voz ni micrófono.
const {
  agentState, messages, input, loading, steps, pending, dashboard, error, history,
  presets, catalog, apiConnected, llmEnabled, presetLoading, suggestions,
  send, cancel, openPreset, dismissError,
} = useDashboardAgent();

const { mood, reaction, pet } = useNeroReactions({ agentState, input, messages });

const statusText = computed<string>(() => {
  if (mood.value === 'drawing' && pending.value.length) return `Dibujando panel ${pending.value.length}...`;
  if (mood.value === 'sad' && error.value?.kind === 'refusal') return 'Eso no lo hago: solo tableros de datos de Guatemala.';
  return MOOD_TEXT[mood.value];
});
// Ventanas emergentes de la barra superior.
const showPresets = ref(false);
const showCatalog = ref(false);
async function openPresetFromDialog(id: string): Promise<void> {
  await openPreset(id);
  showPresets.value = false;
}

const loadingText = computed(() => {
  const last = steps.value[steps.value.length - 1];
  return last ? `> ${last.text}...` : '> Conectando con el agente...';
});
</script>

<template>
  <AppShell :api-connected="apiConnected">
    <template #menu>
      <BaseButton icon="board" :active="showPresets" aria-haspopup="dialog" @click="showPresets = true">Tableros precargados</BaseButton>
      <BaseButton icon="database" :active="showCatalog" aria-haspopup="dialog" @click="showCatalog = true">Catálogo de datos</BaseButton>
    </template>

    <template #left>
      <ConsultPanel
        v-model="input"
        :mood="mood"
        :reaction="reaction"
        :status-text="statusText"
        :messages="messages"
        :history="history"
        :loading="loading"
        :loading-text="loadingText"
        :suggestions="suggestions"
        :api-connected="apiConnected"
        @submit="() => void send()"
        @ask="(t: string) => void send(t)"
        @pet="pet"
      />
    </template>

    <template #right>
      <DashboardViewer
        :dashboard="dashboard"
        :error="error"
        :loading="loading"
        :steps="steps"
        :pending="pending"
        :presets="presets"
        :suggestions="suggestions"
        :llm-enabled="llmEnabled"
        @ask="(t: string) => void send(t)"
        @preset="(id: string) => void openPreset(id)"
        @dismiss-error="dismissError"
        @cancel="cancel"
      />
    </template>

    <template #dialogs>
      <PresetsDialog
        :open="showPresets" :presets="presets" :loading-id="presetLoading"
        @open="(id: string) => void openPresetFromDialog(id)" @close="showPresets = false"
      />
      <CatalogDialog :open="showCatalog" :tables="catalog" @close="showCatalog = false" />
    </template>
  </AppShell>
</template>
