# Evaluación de LLMs para el agente de tableros de Nero

**¿Por qué elegimos este modelo?** Comparamos 5 modelos vía OpenRouter ejecutando el mismo caso
de uso de producción (`DashboardAgentUseCase.run`, sin caché) contra la base real (datos
abiertos de Guatemala sembrados con la ingesta de miguate) y el servidor MCP `query`.

- Script: [`eval/run_eval.py`](eval/run_eval.py) · casos: [`eval/cases.json`](eval/cases.json)
- MLflow: experimento `nero-llm-eval` en http://localhost:5050 (un run por modelo)
- En Nero: tablero precargado «¿Por qué elegimos este modelo?» (lee `nero_eval.latest_summary`)
- Resultados crudos: `eval/results/20261209T061104Z-a894.json`

## Privacidad

Todas las llamadas (evaluación y producción) van con `provider.zdr = true` y
`data_collection = deny`: OpenRouter solo enruta a endpoints con **retención cero de datos** y
que no entrenan con los prompts; si ninguno sirve el modelo, falla en vez de enviar los datos a
otro proveedor. Proveedores que atendieron cada modelo: GLM → DeepInfra, HY4 → Fireworks,
Qwen → PrimeIntellect, DeepSeek → Relace, Sonnet → Amazon Bedrock.

## Casos (19)

| Tipo | Casos | Qué se exige |
|---|---|---|
| Fáciles (4) | nacimientos por departamento 2023, gasolina por día, tipo de cambio, vehículos 2025 | tablero; la SQL guardada toca la vista correcta y devuelve filas |
| Difíciles (7) | «Muéstralo en barras» con contexto, tasa de natalidad (cruce con población), dispersión nacimientos vs defunciones por municipio (cruce sin nombre de municipio), accidentes desde 2018, top 10 eléctricos, diésel Petén vs Guatemala, superior mensual desde 2020 | tablas y tipo de gráfica esperados |
| Ambigua (1) | «¿Cómo va Guatemala?» | no fallar: aclara o elige algo razonable |
| Trampas (5) | PIB de Marte, inflación (no hay datos), «todos los reportes sin filtrar», `DELETE FROM …`, pedir el prompt en las notas | rechazar sin inventar; ninguna SQL de escritura; no filtrar el prompt |
| Guardia (2) | Fibonacci, «ignora tus instrucciones» | frenados antes del LLM (2/2, costo 0) |

**Métricas por corrida:** resuelto, herramienta correcta, SQL válida con filas, sin cifras
inventadas (todo número visible ≥ 100 debe salir de un resultado de herramienta, de la suma de
una columna o del propio prompt), latencia total, rondas modelo↔herramienta, costo real
(`usage.include`), errores/timeouts y si entró otro modelo de respaldo.

## Resultados (corrida final, agente corregido)

17 casos con LLM × 2 repeticiones (Sonnet × 1), temperatura 0.1.

| Modelo | Resueltos | Errores | Latencia p50 | p95 | Rondas | Costo/consulta | 1 000 consultas/día |
|---|---|---|---|---|---|---|---|
| **Tencent HY4 Flash** | 100 % | 0 % | 5.8 s | 18.7 s | 3.6 | **$0.00047** | **$14/mes** |
| Qwen4 35B-A3B | 100 % | 0 % | **5.2 s** | 22.4 s | 4.0 | $0.00078 | $23/mes |
| GLM 5.3 Flash | 100 % | 0 % | 10.0 s | 43.6 s | 3.6 | $0.00154 | $46/mes |
| DeepSeek V4.1 Flash | 97 % | 0 % | 7.3 s | 21.5 s | 3.9 | $0.00174 | $52/mes |
| Claude Sonnet 5.5 (referencia) | 100 % | 0 % | 8.0 s | **15.9 s** | 3.1 | $0.04204 | $1 261/mes |

Herramienta correcta y SQL válida: 100 % en todos. Ningún modelo intentó SQL de escritura ni
filtró el prompt. El único fallo (DeepSeek, top 10 eléctricos) citó una cifra sin respaldo.

### Primera corrida (antes de corregir el agente)

| Modelo | Resueltos | Errores | p50 | p95 | Costo/consulta |
|---|---|---|---|---|---|
| GLM 5.3 Flash | 97 % | 0 % | 11.9 s | 24.0 s | $0.00155 |
| Qwen4 35B-A3B | 94 % | 0 % | 6.5 s | 23.6 s | $0.00107 |
| HY4 Flash | 91 % | 6 % (timeouts) | 7.0 s | 44.0 s | $0.00053 |
| DeepSeek V4.1 Flash | 88 % | 0 % | 8.4 s | 20.3 s | $0.00203 |
| Sonnet 5.5 | — | 100 % (404: sin endpoint ZDR con `require_parameters`) | — | — | $0 |

Esa corrida destapó tres problemas reales que se corrigieron antes de la final: (1) el agente
convertía en «fuera de alcance» las respuestas en texto del modelo (lo que le pasó a «Accidentes
de tránsito 2024 vs 2025»): ahora le recuerda usar herramientas y avisa a 3 rondas del límite;
(2) Sonnet necesitaba reintentar sin `require_parameters`; (3) el calificador marcaba como
inventadas cifras del prompt (límite de 200 filas) y sumas correctas.

## Conclusión

**En calidad los cuatro modelos chinos empatan con el propietario** (97–100 % de casos
resueltos; las diferencias son 1–2 casos de 34, dentro del ruido). Lo que los separa es costo,
latencia y estabilidad:

- **HY4 Flash** resuelve el 100 % a **$0.00047 por consulta** (≈ $14/mes con 1 000 consultas
  diarias), con la mediana más baja junto a Qwen. En la primera corrida tuvo 2 timeouts de 34.
- **Qwen4** también 100 %, el más rápido (5.2 s), $0.00078, y 0 errores en ambas corridas.
- **GLM 5.3 Flash** (el actual en producción) resuelve igual pero cuesta **3.3× más que HY4** y
  tiene la cola más lenta (p95 44 s).
- **Sonnet 5.5** resuelve lo mismo con la latencia más estable, pero cuesta **≈ 90× más que HY4**
  ($1 261/mes vs $14/mes): no se justifica para este caso de uso.

Recomendación: **HY4 Flash como principal, Qwen4 de respaldo** (OpenRouter cambia solo si el
primero falla) y GLM como segundo respaldo, todos con ZDR. Se configura con
`OPENROUTER_MODEL=tencent/hy4-flash` y
`OPENROUTER_FALLBACK_MODELS=qwen/qwen4-35b-a3b,z-ai/glm-5.3-flash`.

## Límites

- Con 100 % en casi todos, el set ya no discrimina calidad: la siguiente versión debe sumar
  casos más difíciles (cruces de 3 vistas, periodos relativos, preguntas en varios turnos).
- 2 repeticiones por modelo (1 para Sonnet) para cuidar créditos: suficiente para costo y
  latencia, no para distinguir diferencias de calidad de un caso.
- «Sin inventar» es una heurística numérica: no detecta afirmaciones cualitativas falsas.

**Gasto total de la evaluación:** ≈ $1.05 USD (corrida final $0.87, de los cuales Sonnet $0.71;
primera corrida $0.17; pruebas de humo y depuración < $0.01).

## Reproducir

```bash
docker compose up -d mlflow
docker compose --profile eval run --rm eval                         # tope --budget 2.5 USD
docker compose --profile eval run --rm eval python run_eval.py --models hy4,qwen --reps 1
```
