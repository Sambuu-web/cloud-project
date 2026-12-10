import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import app as appmod  # noqa: E402


def client():
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def test_create_task_validation():
    assert client().post("/tasks", json={"title": ""}).status_code == 400


def test_metrics_endpoint():
    r = client().get("/metrics")
    assert r.status_code == 200
    assert b"api_requests_total" in r.data


def test_list_tasks_uses_cache():
    fake = MagicMock(get=lambda k: '[{"id":1,"title":"x","done":false}]')
    with patch.object(appmod, "cache", fake):
        r = client().get("/tasks")
    assert r.get_json()["source"] == "cache"
