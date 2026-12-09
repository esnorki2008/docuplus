# Evaluador de LLMs de Nero: mismas dependencias del backend + cliente de MLflow y psycopg.
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt /tmp/backend-requirements.txt
RUN pip install --no-cache-dir -r /tmp/backend-requirements.txt \
      "mlflow-skinny==3.18.0" "psycopg[binary]>=3.2,<4"
CMD ["python", "run_eval.py"]
