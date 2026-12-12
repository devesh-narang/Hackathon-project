"""Deploy settings: CORS from ALLOWED_ORIGINS, what the Docker image may contain, and the
playground served at /."""

from pathlib import Path

from fastapi.testclient import TestClient

from api import main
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
    for entry in ("data/test_heldout.jsonl", ".env", "ml/", "desktop/", "tests/"):
        assert entry in lines
    # web/'s source goes in (the image builds it), but never its local install, build or env.
    assert "web/" not in lines
    for entry in ("web/node_modules/", "web/dist/", "web/.env*"):
        assert entry in lines


def test_dockerfile_builds_and_ships_the_playground():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "npm ci" in dockerfile and "npm run build" in dockerfile
    assert "COPY --from=web /web/dist web/dist/" in dockerfile
    # The page must call the API on its own server, so no API URL is baked in.
    assert "ENV VITE_API_URL" not in dockerfile and "ARG VITE_API_URL" not in dockerfile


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


def _fake_build(folder: Path) -> None:
    (folder / "assets").mkdir()
    page = "<!doctype html><title>playground test page</title>"
    (folder / "index.html").write_text(page, encoding="utf-8")
    (folder / "assets" / "app.js").write_text("console.log('ok')", encoding="utf-8")


def test_playground_is_served_at_root_and_api_routes_still_win(tmp_path):
    _fake_build(tmp_path)
    routes = list(main.app.router.routes)
    # A local checkout may already have web/dist mounted; test against this fake build alone.
    main.app.router.routes[:] = [r for r in routes if getattr(r, "name", None) != "web"]
    try:
        assert main.mount_web(main.app, tmp_path)
        c = TestClient(main.app)
        r = c.get("/")
        assert r.status_code == 200 and "playground test page" in r.text
        assert c.get("/assets/app.js").status_code == 200
        assert c.get("/api/live").json() == {"status": "ok"}
        assert "swagger" in c.get("/docs").text.lower()
        # Unknown API paths stay JSON 404s, also for POST (plain static files would say 405).
        for method, path in (("get", "/api/nope"), ("post", "/api/nope"), ("post", "/v1/nope")):
            r = getattr(c, method)(path)
            assert r.status_code == 404, (method, path)
            assert r.json()["error"]["code"] == "not_found"
        # A missing page file is a JSON 404 too, not the index page.
        assert c.get("/missing.png").status_code == 404
    finally:
        main.app.router.routes[:] = routes


def test_nothing_is_mounted_without_a_build(tmp_path):
    before = len(main.app.router.routes)
    assert main.mount_web(main.app, tmp_path) is False
    assert len(main.app.router.routes) == before
