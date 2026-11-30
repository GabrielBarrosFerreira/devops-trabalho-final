# syntax=docker/dockerfile:1

# ---------- Estágio 1: instala as dependências num virtualenv ----------
FROM python:3.13-slim AS deps
WORKDIR /build
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---------- Estágio 2: imagem final, só com o que precisa para rodar ----------
FROM python:3.13-slim
ARG APP_VERSION=dev
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION}
# Usuário sem privilégios, com UID numérico (o Kubernetes confere o runAsNonRoot pelo número)
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=deps /venv /venv
COPY app/ ./app/
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]
# Forma exec: o uvicorn vira o PID 1 e recebe o SIGTERM (docker stop rápido)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
