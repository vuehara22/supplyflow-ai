"""Exercise the same workflow and approval routes used by the guided demo."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import store
from app.main import app

BASE = "/api/v1"
PRIMARY = {"scenario_id": "supplier-disruption"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    database = tmp_path_factory.mktemp("api") / "test.sqlite"
    test_engine = create_engine(f"sqlite:///{database}")
    from sqlalchemy import event

    event.listen(test_engine, "connect", store.configure_sqlite)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(store, "engine", test_engine)
        patch.setattr(store, "Session", sessionmaker(test_engine, expire_on_commit=False))
        with TestClient(app) as application:
            yield application
    test_engine.dispose()


def session_headers():
    return {"X-Demo-Session": str(uuid4())}


def execute(client, headers, payload=None):
    reply = client.post(f"{BASE}/workflows/run", json=payload or PRIMARY, headers=headers)
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_data_and_input_validation(client):
    headers = session_headers()
    assert client.get("/health").json()["status"] == "ok"
    dashboard = client.get(f"{BASE}/dashboard", headers=headers).json()
    assert dashboard["counts"] == {
        "inventory": 100, "suppliers": 40, "purchase_orders": 241, "warehouses": 3, "facilities": 2,
    }
    spend = next(metric for metric in dashboard["metrics"] if metric["id"] == "spend")
    received = client.get(f"{BASE}/purchase-orders?status=received", headers=headers).json()
    assert spend["value"] == pytest.approx(sum(row["order_value"] for row in received))
    assert client.get(f"{BASE}/purchase-orders?status=delayed", headers=headers).json()[0]["id"] == "PO-10241"
    malformed = client.post(f"{BASE}/workflows/run", json={"deadline": 999999}, headers=headers)
    assert malformed.status_code == 422
    unknown = client.post(f"{BASE}/workflows/run", json={"scenario_id": "fake"}, headers=headers)
    assert unknown.status_code == 404


def test_approval_csv_and_session_reset(client):
    analyst = session_headers()
    other = session_headers()
    result = execute(client, analyst)
    assert result["status"] == "completed", result
    assert result["optimization"]["feasible"]
    assert len(result["trace"]) == 8
    approvals = client.get(f"{BASE}/approvals", headers=analyst).json()
    assert len(approvals) == 1
    assert approvals[0]["status"] == "pending_approval"
    approval_url = f"{BASE}/approvals/{result['id']}/decision"
    csv_url = f"{BASE}/procurement/plans/{result['id']}/csv"
    assert client.get(csv_url, headers=analyst).status_code == 409
    assert client.post(approval_url, json={"decision": "approve"}, headers=other).status_code == 404
    assert client.post(approval_url, json={"decision": "escalate"}, headers=analyst).status_code == 422
    reply = client.post(
        approval_url, json={"decision": "escalate", "reason": "Operations review"},
        headers=analyst,
    )
    assert reply.json()["status"] == "escalated"
    reply = client.post(approval_url, json={"decision": "approve"}, headers=analyst)
    assert reply.json()["status"] == "approved"
    assert [event["action"] for event in reply.json()["history"]] == [
        "submitted", "escalated", "approved",
    ]
    assert client.post(approval_url, json={"decision": "approve"}, headers=analyst).status_code == 409
    export = client.get(csv_url, headers=analyst)
    assert export.status_code == 200
    assert "SYNTHETIC SANDBOX ORDER" in export.text
    other_run = execute(client, other)
    assert client.post(f"{BASE}/demo/reset", headers=analyst).status_code == 200
    assert client.get(f"{BASE}/workflows/{result['id']}", headers=analyst).status_code == 404
    assert client.get(f"{BASE}/workflows/{other_run['id']}", headers=other).status_code == 200


def test_infeasible_scenario_and_policy_abstention(client):
    headers = session_headers()
    result = execute(client, headers, {"scenario_id": "budget-reduction", "budget": 0})
    assert result["status"] == "infeasible"
    assert result["plan"] is None
    assert client.get(f"{BASE}/approvals", headers=headers).json() == []
    relevant = client.post(f"{BASE}/policies/search", json={"query": "When is CFO approval required?"})
    assert relevant.json()["results"][0]["reference"] == "P02-1"
    unrelated = client.post(f"{BASE}/policies/search", json={"query": "What is photosynthesis?"})
    assert unrelated.json()["abstained"]


def test_workflow_idempotency(client):
    headers = {**session_headers(), "Idempotency-Key": str(uuid4())}
    first = execute(client, headers)
    second = execute(client, headers)
    assert first == second
    duplicate = client.post(
        f"{BASE}/workflows/run", json={"scenario_id": "healthy"}, headers=headers,
    )
    assert duplicate.status_code == 409



def test_stream_returns_executed_stages(client):
    response = client.post(f"{BASE}/workflows/stream", json=PRIMARY, headers=session_headers())
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.iter_lines() if line]
    result = events[-1]["result"]
    assert result["status"] == "completed"
    observed = {event["event"]["node"] for event in events[:-1] if event["type"] == "trace"}
    assert observed == {event["node"] for event in result["trace"]}



def test_request_size_limit(client):
    response = client.post(f"{BASE}/policies/search", json={"query": "x" * 17000})
    assert response.status_code == 413


def test_rejected_and_expired_plans_cannot_export(client):
    headers = session_headers()
    rejected = execute(client, headers)
    reject_url = f"{BASE}/approvals/{rejected['id']}/decision"
    refusal = client.post(
        reject_url, json={"decision": "reject", "reason": "Review the sourcing assumptions"},
        headers=headers,
    )
    assert refusal.status_code == 200
    assert refusal.json()["status"] == "rejected"
    assert client.post(reject_url, json={"decision": "approve"}, headers=headers).status_code == 409

    expired = execute(client, headers)
    with store.Session.begin() as database:
        database.get(store.Approval, expired["id"]).expires_at = "2000-01-01T00:00:00+00:00"
    records = client.get(f"{BASE}/approvals", headers=headers).json()
    assert {item["status"] for item in records} == {"expired", "rejected"}
    expired_url = f"{BASE}/approvals/{expired['id']}/decision"
    assert client.post(expired_url, json={"decision": "approve"}, headers=headers).status_code == 409

    for run in (rejected, expired):
        assert client.get(f"{BASE}/procurement/plans/{run['id']}/csv", headers=headers).status_code == 409
