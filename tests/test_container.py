from pathlib import Path

import yaml


def test_compose_runs_api_with_durable_usage_and_healthcheck():
    root = Path(__file__).resolve().parents[1]
    config = yaml.safe_load((root / "docker-compose.yml").read_text())
    api = config["services"]["api"]
    assert api["build"] == "."
    assert "127.0.0.1:8000:8000" in api["ports"]
    assert api["environment"]["TOKENWISE_USAGE_DB"] == "/data/usage.db"
    assert "usage:/data" in api["volumes"] and "usage" in config["volumes"]
    assert "/health" in " ".join(api["healthcheck"]["test"])
    dockerfile = (root / "Dockerfile").read_text()
    assert "uv sync --locked --no-dev" in dockerfile
    assert "tokenwise.api:app" in dockerfile
