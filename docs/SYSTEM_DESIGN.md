# System design

FastAPI validates scenario overrides before invoking LangGraph. The streaming endpoint issues newline-delimited JSON with observed graph events and a final stored result. API consumers can also run the workflow synchronously.

```mermaid
sequenceDiagram
    actor Analyst
    participant Web as Next.js
    participant API as FastAPI
    participant Graph as LangGraph
    participant Services as Supply chain services
    participant DB as SQLAlchemy store
    Analyst->>Web: Start scenario
    Web->>API: POST workflows/stream
    API->>Graph: Run validated scenario
    loop Executed nodes
        Graph->>Services: Process typed state
        Services-->>Graph: Results and evidence
        Graph-->>API: Observed node event
        API-->>Web: NDJSON progress event
    end
    API->>DB: Commit run and approval record
    API-->>Web: Final workflow result
    Analyst->>Web: Submit review
    Web->>API: Record approval decision
    API->>DB: Validate transition and write audit event
```

## Consistency and backpressure

SQLite uses foreign keys and bounded busy waits. Workflow persistence and approval decisions use explicit transactions. Reset advances the session generation, preventing a run started before reset from restoring discarded results. Workflow requests can pass an idempotency key scoped to session and request content. Worker admission is bounded per process and the solver has its own time limit.

A production queue would use durable deduplication keys and an outbox for committed events. Multi-instance deployment needs shared limits and quotas, pooled PostgreSQL, authenticated tenants, separate worker sizing, and rehearsed backup restoration. Use OpenTelemetry spans for HTTP, graph runs, nodes, solver calls, MCP operations, and database writes. Keep run IDs in logs and spans rather than metric labels. If a model is introduced for explanations, cap tokens and retries, cache appropriately scoped results, and keep approvals and mandatory constraints in deterministic services.

## ERP synchronization

The synthetic adapter wraps generated inventory, demand, supplier, purchase order, and production records. Connectors for SAP, NetSuite, and Dynamics should store stable provider, tenant, resource, and external identifiers. Incremental synchronization needs watermarks, source timestamps, and row or event versions. Replays should upsert by stable identity and ignore stale updates. Use retry-after and capped jittered backoff for rate limits and reconciliation queues for bad records.

Forecasting and optimization should consume internally consistent snapshots. A future production write interface needs signed approval, role and amount checks, stable idempotency tokens, an outbox, and read-back reconciliation. The prototype stages and exports synthetic drafts.
