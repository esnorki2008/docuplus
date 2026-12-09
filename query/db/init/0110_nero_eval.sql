-- Resultados de la evaluación de modelos (eval/run_eval.py, corrida 20261209T061104Z-a894), para que el
-- tablero precargado «¿Por qué elegimos este modelo?» funcione en una base recién creada.
-- Generado desde eval/results/latest.json; al volver a correr la evaluación, run_eval.py agrega
-- una corrida nueva y la vista latest_summary pasa a mostrarla.
CREATE SCHEMA IF NOT EXISTS nero_eval;
CREATE TABLE IF NOT EXISTS nero_eval.model_summary (
    eval_id text, evaluated_at timestamptz, model text, label text, family text, runs int,
    success_rate numeric, tool_rate numeric, sql_valid_rate numeric, no_halluc_rate numeric,
    error_rate numeric, timeout_rate numeric, fallback_rate numeric,
    latency_p50_s numeric, latency_p95_s numeric, avg_rounds numeric, tokens_per_query numeric,
    cost_per_query_usd numeric, cost_month_1000_day_usd numeric, total_cost_usd numeric,
    PRIMARY KEY (eval_id, model));
CREATE TABLE IF NOT EXISTS nero_eval.case_results (
    eval_id text, model text, label text, case_id text, category text, rep int, outcome text,
    resolved boolean, tool_ok boolean, sql_valid numeric, no_halluc boolean, error boolean,
    latency_s numeric, rounds int, cost_usd numeric, charts text, tables text,
    PRIMARY KEY (eval_id, model, case_id, rep));
CREATE OR REPLACE VIEW nero_eval.latest_summary AS
    SELECT * FROM nero_eval.model_summary
    WHERE eval_id = (SELECT eval_id FROM nero_eval.model_summary ORDER BY evaluated_at DESC LIMIT 1);
GRANT USAGE ON SCHEMA nero_eval TO query_mcp;
GRANT SELECT ON ALL TABLES IN SCHEMA nero_eval TO query_mcp;

INSERT INTO nero_eval.model_summary (eval_id, evaluated_at, model, label, family, runs, success_rate, tool_rate, sql_valid_rate, no_halluc_rate, error_rate, timeout_rate, fallback_rate, latency_p50_s, latency_p95_s, avg_rounds, tokens_per_query, cost_per_query_usd, cost_month_1000_day_usd, total_cost_usd) VALUES
  ('20261209T061104Z-a894', '2026-12-09T06:19:08.902165+00:00', 'z-ai/glm-5.3-flash', 'glm', 'china', 34, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 9.99, 43.63, 3.56, 18845, 0.00154, 46.2, 0.05236),
  ('20261209T061104Z-a894', '2026-12-09T06:19:08.902165+00:00', 'tencent/hy4-flash', 'hy4', 'china', 34, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 5.75, 18.67, 3.59, 16615, 0.000465, 13.95, 0.015809),
  ('20261209T061104Z-a894', '2026-12-09T06:19:08.902165+00:00', 'qwen/qwen4-35b-a3b', 'qwen', 'china', 34, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 5.22, 22.36, 3.97, 17145, 0.000781, 23.42, 0.026543),
  ('20261209T061104Z-a894', '2026-12-09T06:19:08.902165+00:00', 'deepseek/deepseek-v4.1-flash', 'deepseek', 'china', 34, 0.9706, 1.0, 1.0, 0.9706, 0.0, 0.0, 0.0, 7.25, 21.5, 3.88, 21723, 0.001744, 52.31, 0.059284),
  ('20261209T061104Z-a894', '2026-12-09T06:19:08.902165+00:00', 'anthropic/claude-sonnet-5.5', 'sonnet', 'referencia', 17, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 7.96, 15.87, 3.06, 17412, 0.042036, 1261.07, 0.714606)
ON CONFLICT DO NOTHING;
