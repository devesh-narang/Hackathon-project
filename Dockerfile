# DPDP-Shield API + rules engine, for Render's free Docker web service.
# The web UI is deployed separately (Vercel) and the fine-tuned model runs on Modal
# (deploy/modal_app.py); this image needs neither, nor any ML or desktop dependency.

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

RUN useradd --create-home --uid 10001 shield && chown -R shield /app
USER shield

# Render sets PORT; 8000 locally. Shell form so ${PORT} is expanded at start-up.
EXPOSE 8000
CMD uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}
