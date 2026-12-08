"""HTTP gateway for the synthetic procurement demo."""
import csv
import hashlib
import io
import json
import logging
import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from queue import Empty, Queue
from threading import BoundedSemaphore
from typing import Annotated, Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from . import engine as supply
from . import policy, store
from .catalog import seed_snapshot
from .dashboard import dashboard_metrics
from .records import index_evidence
from .request_limits import RequestBodyLimit
from .workflow import run_workflow

log = logging.getLogger("uvicorn.error.supplyflow")
workers = ThreadPoolExecutor(max_workers=4, thread_name_prefix="supplyflow")
slots = BoundedSemaphore(4)


class ScenarioInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario_id: str = Field(default="supplier-disruption", min_length=1, max_length=80)
    demand_increase: float | None = Field(None, ge=-95, le=300)
    lead_time: int | None = Field(None, ge=1, le=365)
    price_increase: float | None = Field(None, ge=-90, le=300)
    budget: float | None = Field(None, ge=0, le=10_000_000)
    deadline: int | None = Field(None, ge=1, le=365)
    safety_stock: int | None = Field(None, ge=0, le=100_000)
    capacity: int | None = Field(None, ge=0, le=100_000)
    emergency: bool | None = None
    weights: dict[str, Annotated[float, Field(ge=0, le=100)]] | None = Field(None, max_length=12)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approve", "reject", "escalate"]
    reason: str | None = Field(None, max_length=500)


class PolicyQuery(BaseModel):
    query: str = Field(min_length=2, max_length=300)


class RunResult(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    status: Literal["completed", "infeasible", "failed"]
    scenario: dict
    forecast: dict | None = None
    inventory: dict | None = None
    suppliers: list[dict] | None = None
    risks: list[dict] | None = None
    optimization: dict | None = None
    plan: dict | None = None
    approval_requirements: list[str]
    trace: list[dict]
    errors: list[dict | str] = Field(default_factory=list)


class Metric(BaseModel):
    id: str
    label: str
    value: int | float | None
    unit: Literal["USD", "count", "%"]
    description: str


class Activity(BaseModel):
    id: str
    status: Literal["completed", "infeasible", "failed"]
    scenario: str
    scenario_id: str
    created_at: str


class DashboardResult(BaseModel):
    metrics: list[Metric]
    activity: list[Activity]
    counts: dict[str, int]


class ScenarioSummary(BaseModel):
    id: str
    title: str
    description: str


class PolicyExcerpt(BaseModel):
    reference: str
    source: str
    excerpt: str
    score: float


class PolicyResults(BaseModel):
    results: list[PolicyExcerpt]
    answer: str
    abstained: bool


class ApprovalResult(BaseModel):
    id: str
    status: str
    history: list[dict]
    requirements: list[str]
    plan: dict
    expires_at: str


@asynccontextmanager
async def lifespan(_app):
    with store.engine.begin() as connection:
        store.Base.metadata.create_all(connection)
        seed_snapshot(connection, policy.policy_library())
    yield


app = FastAPI(title="SupplyFlow AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(RequestBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Demo-Session", "Idempotency-Key"],
)
api = APIRouter(prefix="/api/v1")


def now() -> str:
    return datetime.now(UTC).isoformat()


def identifier(request: Request, response: Response | None = None) -> str:
    supplied = request.headers.get("x-demo-session") or request.cookies.get("supplyflow_session")
    if supplied:
        try:
            return str(UUID(supplied))
        except ValueError as exc:
            raise HTTPException(400, "The demo session must be a UUID.") from exc
    value = str(uuid4())
    if response is not None:
        response.set_cookie("supplyflow_session", value, httponly=True, samesite="lax")
    return value


def configuration(body: ScenarioInput, include_overrides: bool = True) -> dict:
    if body.scenario_id not in supply.SCENARIOS:
        raise HTTPException(404, "Scenario not found.")
    overrides = body.model_dump(exclude_none=True, exclude={"scenario_id"}) if include_overrides else {}
    try:
        return supply.scenario(body.scenario_id, overrides)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def generation_for(owner: str) -> int:
    with store.Session.begin() as db:
        row = db.get(store.DemoSession, owner)
        if row is not None:
            return row.generation
        db.add(store.DemoSession(id=owner, generation=0))
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            with store.Session() as reader:
                return reader.get(store.DemoSession, owner).generation
        return 0


def run_identity(owner: str, generation: int, s: dict, key: str | None) -> tuple[str, str]:
    fingerprint = hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()
    if key:
        try:
            namespace = UUID(key)
        except ValueError as exc:
            raise HTTPException(400, "The idempotency key must be a UUID.") from exc
        return str(uuid5(namespace, f"{owner}:{generation}")), fingerprint
    return str(uuid4()), fingerprint


def store_run(
    owner: str, generation: int, s: dict, run_id: str, fingerprint: str,
    key: str | None, on_event=None,
) -> dict:
    with store.Session() as db:
        prior = db.get(store.WorkflowRun, run_id)
        if prior:
            if prior.fingerprint != fingerprint:
                raise HTTPException(409, "This idempotency key already belongs to another request.")
            return prior.result

    result = run_workflow(s, run_id, on_event=on_event)
    log.info(json.dumps({
        "event": "workflow_finished",
        "run_id": run_id,
        "status": result["status"],
        "completed_stages": len(result.get("trace", [])),
    }))
    with store.Session.begin() as db:
        # Updating the session row serializes publication against reset.
        session = db.execute(
            update(store.DemoSession)
            .where(store.DemoSession.id == owner, store.DemoSession.generation == generation)
            .values(generation=generation)
        )
        if not session.rowcount:
            raise HTTPException(409, "The demo was reset while the workflow was running.")
        prior = db.get(store.WorkflowRun, run_id)
        if prior:
            if prior.fingerprint != fingerprint:
                raise HTTPException(409, "This idempotency key already belongs to another request.")
            return prior.result

        timestamp = now()
        db.add(store.WorkflowRun(
            id=run_id, owner=owner, status=result["status"], result=result, created_at=timestamp,
            request_key=key, fingerprint=fingerprint,
        ))
        db.flush()
        index_evidence(db, run_id, result)
        if result["status"] == "completed" and (result.get("plan") or {}).get("lines"):
            expires = (datetime.now(UTC) + timedelta(hours=24)).isoformat()
            db.add(store.Approval(id=run_id, status="pending_approval", expires_at=expires))
            db.flush()
            db.add(store.AuditEvent(approval_id=run_id, timestamp=timestamp, action="submitted"))
    return result


def acquire() -> None:
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "All analysis workers are busy. Try again shortly.")


def owned_run(db, owner: str, run_id: UUID) -> store.WorkflowRun:
    row = db.get(store.WorkflowRun, str(run_id))
    if row is None or row.owner != owner:
        raise HTTPException(404, "Workflow not found.")
    return row


def approval_view(db, approval: store.Approval, result: dict) -> dict:
    history = db.scalars(
        select(store.AuditEvent)
        .where(store.AuditEvent.approval_id == approval.id)
        .order_by(store.AuditEvent.id)
    )
    status = approval.status
    if status in {"draft", "pending_approval", "escalated"} and now() >= approval.expires_at:
        status = "expired"
    return {
        "id": approval.id,
        "status": status,
        "expires_at": approval.expires_at,
        "plan": {**result["plan"], "status": status},
        "requirements": result["approval_requirements"],
        "history": [
            {"action": item.action, "reason": item.reason, "timestamp": item.timestamp}
            for item in history
        ],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mode": "synthetic"}


@api.get("/inventory")
def inventory_list() -> list[dict]:
    return supply.inventory_directory()


@api.get("/suppliers")
def supplier_list() -> list[dict]:
    return supply.DATA["suppliers"]


@api.get("/purchase-orders")
def purchase_history(
    status: Literal["received", "open", "delayed"] | None = None,
    emergency: bool | None = None,
) -> list[dict]:
    return [
        {**row, "order_value": round(row["quantity"] * row["unit_cost"], 2)}
        for row in supply.DATA["purchase_orders"]
        if (status is None or row["status"].lower() == status)
        and (emergency is None or row["emergency"] == emergency)
    ]


@api.get("/scenarios", response_model=list[ScenarioSummary])
def scenarios() -> list[dict]:
    return list(supply.SCENARIOS.values())


@api.get("/scenarios/{scenario_id}")
def scenario_details(scenario_id: str) -> dict:
    return configuration(ScenarioInput(scenario_id=scenario_id))


@api.post("/forecasts/run")
def forecasts(body: ScenarioInput) -> dict:
    return supply.forecast(configuration(body))


@api.post("/optimization/run")
def optimization(body: ScenarioInput) -> dict:
    s = configuration(body)
    acquire()
    try:
        return supply.optimize(s, supply.inventory(s, supply.forecast(s)), supply.suppliers(s))
    finally:
        slots.release()


@api.post("/workflows/run", response_model=RunResult)
def execute(
    body: ScenarioInput, request: Request, response: Response,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> dict:
    s = configuration(body)
    owner = identifier(request, response)
    generation = generation_for(owner)
    run_id, fingerprint = run_identity(owner, generation, s, idempotency_key)
    acquire()
    try:
        return store_run(owner, generation, s, run_id, fingerprint, idempotency_key)
    finally:
        slots.release()


@api.post("/workflows/stream")
def execute_stream(
    body: ScenarioInput, request: Request, response: Response,
    idempotency_key: Annotated[str | None, Header()] = None,
):
    s = configuration(body)
    owner = identifier(request, response)
    generation = generation_for(owner)
    run_id, fingerprint = run_identity(owner, generation, s, idempotency_key)
    events: Queue = Queue()
    acquire()

    def execute_in_worker() -> None:
        try:
            result = store_run(
                owner, generation, s, run_id, fingerprint, idempotency_key,
                lambda record: events.put({"type": "trace", "event": record}),
            )
            events.put({"type": "result", "result": result})
        except HTTPException as exc:
            events.put({"type": "error", "message": exc.detail})
        except Exception:
            log.exception("workflow stream failed id=%s", run_id)
            events.put({"type": "error", "message": "Analysis failed. Retry the scenario."})
        finally:
            slots.release()

    workers.submit(execute_in_worker)

    def stream() -> Iterator[str]:
        while True:
            try:
                event = events.get(timeout=25)
            except Empty:
                yield '{"type":"heartbeat"}\n'
                continue
            yield json.dumps(event, allow_nan=False) + "\n"
            if event["type"] in {"result", "error"}:
                return

    return StreamingResponse(
        stream(), media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no", **response.headers},
    )


@api.get("/workflows/{id}", response_model=RunResult)
def workflow(id: UUID, request: Request) -> dict:
    with store.Session() as db:
        return owned_run(db, identifier(request), id).result


@api.get("/traces/{id}")
def trace(id: UUID, request: Request) -> list[dict]:
    return workflow(id, request)["trace"]


@api.get("/risks/{id}")
def risk_findings(id: UUID, request: Request) -> list[dict]:
    return workflow(id, request)["risks"] or []


@api.post("/scenarios/simulate")
def simulate(body: ScenarioInput) -> dict:
    original_scenario = configuration(body, include_overrides=False)
    modified_scenario = configuration(body)
    acquire()
    try:
        original = run_workflow(original_scenario, str(uuid4()))
        modified = run_workflow(modified_scenario, str(uuid4()))
    finally:
        slots.release()
    original_plan, modified_plan = original.get("plan"), modified.get("plan")
    original_days = (original.get("inventory") or {}).get("days_remaining")
    modified_days = (modified.get("inventory") or {}).get("days_remaining")
    return {
        "original": original,
        "modified": modified,
        "comparison": {
            "cost_difference": (
                round(modified_plan["total_cost"] - original_plan["total_cost"], 2)
                if original_plan and modified_plan else None
            ),
            "stockout_difference_days": (
                round(modified_days - original_days, 2)
                if modified_days is not None and original_days is not None else None
            ),
            "feasible": modified["status"] == "completed",
        },
    }


@api.get("/approvals", response_model=list[ApprovalResult])
def approvals(request: Request, response: Response) -> list[dict]:
    owner = identifier(request, response)
    with store.Session() as db:
        pairs = db.execute(
            select(store.Approval, store.WorkflowRun)
            .join(store.WorkflowRun, store.Approval.id == store.WorkflowRun.id)
            .where(store.WorkflowRun.owner == owner)
            .order_by(store.WorkflowRun.created_at.desc())
        ).all()
        return [approval_view(db, item, run.result) for item, run in pairs]


@api.post("/approvals/{id}/decision", response_model=ApprovalResult)
def approval_decision(id: UUID, body: Decision, request: Request) -> dict:
    if body.decision in {"reject", "escalate"} and not body.reason:
        raise HTTPException(422, "A reason is required for rejection or escalation.")
    target = {"approve": "approved", "reject": "rejected", "escalate": "escalated"}[body.decision]
    allowed = ["pending_approval"] if body.decision == "escalate" else ["pending_approval", "escalated"]
    with store.Session.begin() as db:
        run = owned_run(db, identifier(request), id)
        approval = db.get(store.Approval, run.id)
        if approval is None:
            raise HTTPException(404, "Approval not found.")
        timestamp = now()
        change = db.execute(
            update(store.Approval)
            .where(
                store.Approval.id == run.id, store.Approval.status.in_(allowed),
                store.Approval.expires_at > timestamp,
            )
            .values(status=target)
        )
        if not change.rowcount:
            raise HTTPException(409, "The approval does not allow this transition.")
        db.add(store.AuditEvent(
            approval_id=run.id, timestamp=timestamp, action=target, reason=body.reason,
        ))
        db.flush()
        log.info(json.dumps({
            "event": "approval_decided", "run_id": run.id, "status": target,
        }))
        return approval_view(db, approval, run.result)


@api.get("/procurement/plans")
def purchase_plans(request: Request, response: Response) -> list[dict]:
    return [item["plan"] for item in approvals(request, response)]


@api.get("/procurement/plans/{id}/csv")
def purchase_csv(id: UUID, request: Request) -> Response:
    with store.Session() as db:
        run = owned_run(db, identifier(request), id)
        approval = db.get(store.Approval, run.id)
        if approval is None or approval.status != "approved":
            raise HTTPException(409, "A sandbox approval is required before export.")
        output = io.StringIO()
        columns = [
            "supplier", "sku", "quantity", "unit_cost", "landed_unit_cost", "total_cost",
            "delivery_date", "warehouse", "classification",
        ]
        writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for line in run.result["plan"]["lines"]:
            writer.writerow({**line, "classification": "SYNTHETIC SANDBOX ORDER"})
    return Response(
        output.getvalue(), media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="synthetic-po-{id}.csv"',
            "Cache-Control": "no-store",
        },
    )


@api.post("/policies/search", response_model=PolicyResults)
def policy_search(body: PolicyQuery) -> dict:
    return policy.search(body.query)


@api.post("/demo/reset")
def reset(request: Request, response: Response) -> dict:
    owner = identifier(request, response)
    generation_for(owner)
    with store.Session.begin() as db:
        db.execute(
            update(store.DemoSession).where(store.DemoSession.id == owner)
            .values(generation=store.DemoSession.generation + 1)
        )
        db.execute(delete(store.WorkflowRun).where(store.WorkflowRun.owner == owner))
    return {"status": "reset"}


@api.get("/dashboard", response_model=DashboardResult)
def dashboard(request: Request, response: Response) -> dict:
    owner = identifier(request, response)
    with store.Session() as db:
        recent = list(db.scalars(
            select(store.WorkflowRun)
            .where(store.WorkflowRun.owner == owner)
            .order_by(store.WorkflowRun.created_at.desc()).limit(12)
        ))
        active = db.execute(
            select(store.Approval, store.WorkflowRun)
            .join(store.WorkflowRun, store.Approval.id == store.WorkflowRun.id)
            .where(
                store.WorkflowRun.owner == owner,
                store.Approval.status.in_(["pending_approval", "escalated"]),
                store.Approval.expires_at > now(),
            )
        ).all()
        return dashboard_metrics(recent, len(active))


app.include_router(api)
