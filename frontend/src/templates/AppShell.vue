<script setup lang="ts">
import Icon from '@/atoms/Icon.vue';

interface Props { apiConnected: boolean | null }
defineProps<Props>();
</script>

<template>
  <div class="app">
    <!-- Barra de aplicación tipo escritorio 2000 -->
    <header class="appbar">
      <span class="logo" aria-hidden="true"><Icon name="paw" /></span>
      <h1>NERO <span class="sub">Asistente de Datos de Guatemala</span></h1>
      <nav class="menu" aria-label="Ventanas"><slot name="menu" /></nav>
      <!-- Solo se avisa cuando algo falla: "en línea" no aporta nada al usuario. -->
      <span v-if="apiConnected === false" class="sys mono" role="alert">
        <span class="led err" aria-hidden="true"></span> SIN CONEXIÓN CON EL SERVIDOR
      </span>
    </header>

    <main class="split">
      <div class="left"><slot name="left" /></div>
      <div class="right"><slot name="right" /></div>
    </main>

    <slot name="dialogs" />

  </div>
</template>

<style scoped>
/* Escritorio a altura de pantalla: cada ventana hace scroll por dentro (no crece sin fin). */
.app { max-width: 1440px; margin: 0 auto; padding: 12px 14px; height: 100vh; display: flex; flex-direction: column; }

.appbar {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 6px 10px; margin-bottom: 12px; flex: none;
  background: var(--face); border: 0; border-radius: 0;
  box-shadow: var(--bevel-out);
}
.logo {
  display: grid; place-items: center; width: 28px; height: 28px;
  background: var(--titlebar); color: #ffffff; border: 1px solid var(--edge-black);
}
h1 { font-family: var(--font-title); font-size: 18px; font-weight: 700; letter-spacing: .08em; }
.sub { font-weight: 500; font-size: 13px; letter-spacing: .01em; color: var(--muted); margin-left: 6px; }
.sys {
  margin-left: auto; display: inline-flex; align-items: center; gap: 6px;
  font-size: var(--fs-meta); padding: 3px 8px; background: var(--surface);
  box-shadow: var(--bevel-in);
}
.led { width: 8px; height: 8px; border: 1px solid var(--edge-black); }
.led.ok { background: var(--data-good-fill); }
.led.err { background: var(--danger); }
.led.wait { background: #ffff00; }

/* Split-view: conversación 32% · visor 68% */
.split { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(320px, 32fr) 68fr; gap: 12px; }
.left, .right { min-width: 0; min-height: 0; display: flex; flex-direction: column; }
.left > :deep(.win), .right > :deep(.win) { flex: 1; min-height: 0; }
.left > :deep(.win > .body), .right > :deep(.win > .body) { min-height: 0; overflow-y: auto; }
.menu { display: flex; gap: 4px; margin-left: 12px; padding-left: 12px; border-left: 1px solid var(--edge-mid); box-shadow: 1px 0 0 var(--edge-light) inset; }

@media (max-width: 980px) {
  .app { height: auto; }
  .split { grid-template-columns: 1fr; }
  .left > :deep(.win > .body) { overflow: visible; }
}

</style>
