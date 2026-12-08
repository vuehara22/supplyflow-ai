# Data model

The default fixture uses seed 731 and January 1, 2026 as the scenario reference date. It creates 40 fictional suppliers, 100 SKUs, three warehouses, two facilities, 241 purchase orders including the injected delay, and 365 daily observations per SKU. Product offers include unit price, transportation, minimum order, lead time, capacity, concentration, and emergency eligibility. The fixture also generates product bills of material, plant requirements, and warehouse movements.

```mermaid
erDiagram
    DEMO_SESSION ||--o{ WORKFLOW_RUN : owns
    WORKFLOW_RUN ||--o| APPROVAL_REQUEST : stages
    APPROVAL_REQUEST ||--o{ AUDIT_EVENT : records
    WORKFLOW_RUN ||--o{ FORECAST : retains
    WORKFLOW_RUN ||--o{ RISK_FINDING : retains
    WORKFLOW_RUN ||--o{ OPTIMIZATION_RUN : retains
    WORKFLOW_RUN ||--o{ PROCUREMENT_PLAN : retains
    WORKFLOW_RUN ||--o{ AGENT_EXECUTION : retains
    WORKFLOW_RUN ||--o{ TOOL_EXECUTION : retains
    FACILITY ||--o{ WAREHOUSE : contains
    SUPPLIER ||--o{ SUPPLIER_PRODUCT : quotes
    SUPPLIER ||--o{ SUPPLIER_PERFORMANCE : measures
    WAREHOUSE ||--o{ INVENTORY_ITEM : stores
    INVENTORY_ITEM ||--o{ DEMAND_HISTORY : observes
    INVENTORY_ITEM ||--o{ INVENTORY_MOVEMENT : tracks
    INVENTORY_ITEM ||--o{ PRODUCTION_REQUIREMENT : allocates
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_ITEM : contains
```

Session UUIDs and run UUIDs form the ownership boundary. Review records share the run identifier and decision history refers to the review record. The gateway seeds a normalized read-only operational snapshot at startup. Graph computations and MCP reads use identical in-memory fixtures from the same generator. Policy excerpts are also stored with source identifiers. Indexed evidence tables use the run ID and sequence as a composite key and retain analytical details as JSON payloads. The stored analytical outcome also retains the evidence together for efficient replay. The gateway commits completed runs and associated review records in one transaction. Approval decisions write the status and audit event together. Demo reset removes only the identified session's results and advances its generation.

SQLite is appropriate for the prototype. PostgreSQL deployment requires a supported driver, versioned migrations, a pool appropriate for worker count, restore validation, and load tests on transaction isolation and concurrency.
