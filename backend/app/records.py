"""Relational indexes for workflow evidence retained with its parent run."""
from sqlalchemy import JSON, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .store import Base


class RunRecord:
    run_id: Mapped[str] = mapped_column(
        ForeignKey("workflow_runs.id", ondelete="CASCADE"), primary_key=True
    )
    sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)


class DemandForecast(RunRecord, Base):
    __tablename__ = "forecasts"


class RiskFinding(RunRecord, Base):
    __tablename__ = "risk_findings"


class OptimizationRun(RunRecord, Base):
    __tablename__ = "optimization_runs"


class ProcurementPlan(RunRecord, Base):
    __tablename__ = "procurement_plans"


class AgentExecution(RunRecord, Base):
    __tablename__ = "agent_executions"
    node: Mapped[str] = mapped_column(String(40), index=True)


class ToolExecution(RunRecord, Base):
    __tablename__ = "tool_executions"


def index_evidence(db, run_id: str, result: dict) -> None:
    trace = result.get("trace") or []
    sections = (
        (DemandForecast, [result["forecast"]] if result.get("forecast") else []),
        (RiskFinding, result.get("risks") or []),
        (OptimizationRun, [result["optimization"]] if result.get("optimization") else []),
        (ProcurementPlan, [result["plan"]] if result.get("plan") else []),
        (ToolExecution, [tool for event in trace for tool in event.get("tools", [])]),
    )
    for model, payloads in sections:
        db.add_all(
            model(run_id=run_id, sequence=index, payload=payload)
            for index, payload in enumerate(payloads)
        )
    db.add_all(
        AgentExecution(run_id=run_id, sequence=index, node=event["node"], payload=event)
        for index, event in enumerate(trace)
    )
