# Overnight progress

Unattended run, started 2026-12-11. Resume from the first unticked item.
Each phase's hash is written here after its commit, so this file is committed with the
*next* phase (and finally with Phase 8).

Tests: `.venv/Scripts/python -m pytest tests --ignore=tests/test_adaption_offline.py`
Baseline before Phase 1: 330 passed.

- [x] Phase 1: desktop headless core (desktop/core.py, tests/test_desktop_core.py) — 06322e8, pushed. 30 new tests, 360 total pass.
- [ ] Phase 2: desktop tray app (desktop/app.py, desktop/requirements.txt, .gitignore)
- [ ] Phase 3: desktop docs and build (desktop/README.md, desktop/build.ps1)
- [ ] Phase 4: model client in the engine (shield/model.py, shield/engine.py, tests/test_model_client.py)
- [ ] Phase 5: OpenAI-compatible gateway (api/gateway.py, api/main.py, tests/test_gateway.py)
- [ ] Phase 6: deploy files (Dockerfile, .dockerignore, render.yaml, deploy/)
- [ ] Phase 7: baselines and eval harness (ml/eval.py, ml/baselines.py, requirements-eval.txt, data/results.json)
- [ ] Phase 8: wrap-up (docs/overnight-desktop-log.md)

## Decisions and notes

- Python: the repo's `.venv` (3.11.18); system Python is 3.14 and is not used.
