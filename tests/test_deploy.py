"""Deploy settings: CORS from ALLOWED_ORIGINS, and what the Docker image may contain."""

from pathlib import Path

from fastapi.testclient import TestClient

from api.main import DEFAULT_ORIGINS, app, parse_origins

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


def test_parse_origins_default():
    assert parse_origins(None) == DEFAULT_ORIGINS == ["http://localhost:5173"]
    assert parse_origins("") == DEFAULT_ORIGINS
    assert parse_origins(" , ") == DEFAULT_ORIGINS


def test_parse_origins_list():
    value = "https://dpdp.vercel.app/, http://localhost:5173"
    assert parse_origins(value) == ["https://dpdp.vercel.app", "http://localhost:5173"]


def test_cors_allows_default_origin_without_credentials():
    r = client.options(
        "/api/redact",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-credentials" not in r.headers


def test_cors_rejects_unknown_origin():
    r = client.options(
        "/api/redact",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in r.headers


def test_dockerignore_keeps_out_heldout_and_secrets():
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    for entry in ("data/test_heldout.jsonl", ".env", "ml/", "web/", "desktop/", "tests/"):
        assert entry in lines


def test_dockerfile_installs_only_runtime_requirements():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "requirements.txt" in dockerfile
    for other in ("requirements-ml", "requirements-dev", "requirements-eval", "desktop/"):
        assert other not in dockerfile
    assert "${PORT:-8000}" in dockerfile


def test_render_yaml_health_check():
    render = (ROOT / "render.yaml").read_text(encoding="utf-8")
    # /api/health wakes the GPU model on every call, so Render must probe /api/live instead.
    assert "healthCheckPath: /api/live" in render
    assert "plan: free" in render
