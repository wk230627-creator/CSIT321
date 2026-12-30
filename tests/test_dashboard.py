import pytest
from starlette.testclient import TestClient
from dashboard import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        c.headers["x-review"] = "local"
        yield c


def act(client, plan, action, **kwargs):
    return client.post("/api/review", json={
        "action": action, "actor": "Reviewer", "id": plan["id"],
        "version": plan["version"], "status": plan["status"], **kwargs})


def test_recovery(client, tmp_path):
    s = client.get("/api/review").json()
    assert s["valid"] and s["status"] == "pending_approval"
    assert act(client,s,"disable",wagon="W002").status_code == 409
    for v, wagon in enumerate(["W002","W001"],2):
        approved = act(client,s,"approve").json()
        assert approved["status"] == "active"
        assert act(client,s,"approve").status_code == 409
        preview = act(client,approved,"preview",wagon=wagon).json()
        assert preview["event"]["affected_product_ids"]
        s = act(client,approved,"disable",wagon=wagon).json()
        assert s["status"] == "pending_approval" and s["version"] == v and s["valid"]
        assert not set(s["disabled"]).intersection(w["wagon_id"] for w in s["wagons"])
        assert sum(len(w["products"]) for w in s["wagons"]) == 20
    assert TestClient(create_app(tmp_path)).get("/api/review").json()["id"] == s["id"]


def test_return_and_new(client):
    s = client.get("/api/review").json()
    assert act(client,s,"return").status_code == 409
    rejected = act(client,s,"return",note="Revise").json()
    assert rejected["status"] == "rejected"
    assert act(client,rejected,"approve").status_code == 409
    assert act(client,rejected,"new",count=33).status_code == 409
    assert act(client,rejected,"new",count=12).json()["id"] != s["id"]


def test_origin(client):
    assert client.post("/api/review",headers={"Origin":"https://example.org"},json={}).status_code == 403
