# Security and governance

API and MCP schemas bound numerical inputs, query lengths, and result sizes. The optimizer enforces mandatory business constraints and has a solver time limit. The API limits concurrent workflows. Normal website access uses a same-origin server proxy. Use CORS_ORIGINS to allow specific direct browser origins. Store hosted credentials in the platform's secret manager.

Generated operational records and demo decisions are synthetic. Demo session ownership scopes runs, approvals, CSV exports, and resets. Session possession is sufficient for this demonstration. Production needs authenticated identity, tenant scoping, role-based approval controls, scoped read and write privileges, retention, and tamper-evident auditing.

Treat ERP records, policy text, and MCP output as untrusted content. If a model is added, use scoped data and an allowlisted read-only toolset. Retrieved text remains evidence and cannot authorize actions or change solver constraints. Enforce request size and caller quotas at the public ingress. Review browser and backend traces for sensitive fields before expanding the demo beyond synthetic data.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval: feasible plan enters review
    PendingApproval --> Approved: human approves
    PendingApproval --> Rejected: reason required
    PendingApproval --> Escalated: reason required
    PendingApproval --> Expired: deadline elapsed
    Escalated --> Approved: human approves
    Escalated --> Rejected: reason required
    Escalated --> Expired: deadline elapsed
```

Write requests to the Python gateway are capped at 16 KiB. Analysis tasks share a four-slot admission limit per process. A hosted pilot also needs ingress and per-caller quotas, session expiration, and a retention policy.
