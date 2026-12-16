# obscura-india on Render's free Docker web service: the API + rules engine, plus the web
# playground (web/, built in the first stage) served at / by api/main.py, so one URL is the whole
# demo. The fine-tuned model runs on Modal (deploy/modal_app.py), so this image needs no ML or
# desktop dependency.

# ---- web stage: build the playground (React + Vite) into /web/dist ----
FROM node:24-slim AS web
WORKDIR /web
# Dependencies first, so this layer stays cached until package-lock.json changes.
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
# The in-browser engine is the same Python as the server's: the build copies shield/ into the page.
COPY shield/ /shield/
# VITE_API_URL is left unset on purpose: the page then calls /api/... on the server it came from.
RUN npm run build

# ---- build stage: install the pinned runtime dependencies into /install ----
FROM python:3.11-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt /tmp/requirements.txt
RUN pip install --prefix=/install -r /tmp/requirements.txt

# ---- runtime stage ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app
COPY --from=build /install /usr/local
WORKDIR /app

COPY shield/ shield/
COPY api/ api/
COPY shared/ shared/
# .dockerignore lets only the files the API serves through (samples, results, precomputed
# comparisons). The frozen test set and the name lists never enter the image.
COPY data/ data/
# The built playground; api/main.py serves it at / because this folder exists.
COPY --from=web /web/dist web/dist/

RUN useradd --create-home --uid 10001 shield && chown -R shield /app
USER shield

# Render sets PORT; 8000 locally. Shell form so ${PORT} is expanded at start-up.
EXPOSE 8000
CMD uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}
