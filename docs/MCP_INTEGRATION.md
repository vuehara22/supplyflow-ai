# Model Context Protocol integration

The official Python SDK runs an MCP server over stdio. Start the process with the backend directory as the working directory.

```bash
cd backend
../.venv/bin/python -m app.mcp_server
../.venv/bin/python -m pytest tests/test_mcp_protocol.py -q
```

On Windows use the Python interpreter in the virtual environment Scripts directory. An MCP host can use the absolute Python path as the command and the arguments shown above.

| Tool | Contract |
| --- | --- |
| get_inventory_levels | Optional SKU and warehouse filters with a bounded row count |
| get_demand_history | Required SKU and bounded demand observations |
| get_supplier_catalog | Optional SKU and supplier filters |
| get_supplier_performance | Optional supplier filter |
| get_open_purchase_orders | Optional SKU filter with an open status predicate |
| get_production_requirements | Optional SKU and facility filters |
| calculate_stockout_risk | Scenario identifier and optional validated overrides |
| compare_suppliers | Scenario identifier and optional validated overrides |
| optimize_procurement_plan | Solver results for a validated synthetic scenario |
| create_draft_purchase_order | Feasible nonempty plan staged as a synthetic draft |
| request_human_approval | Idempotent transition of a staged MCP draft to pending review |

MCP reads use the synthetic ERP adapter. Calculations invoke the same services as the graph, which calls them in-process. MCP drafts are process-local, bounded, separate from REST approvals, and cleared on restart. The server provides tools to request review and keeps purchasing execution outside its capabilities.

```mermaid
sequenceDiagram
    participant Host as MCP host
    participant Server as FastMCP
    participant Services as Synthetic adapter and calculation services
    Host->>Server: Initialize and list tools via stdio
    Host->>Server: Call tool with validated fields
    Server->>Services: Read fixtures or compute results
    Services-->>Server: Structured result
    Server-->>Host: Structured content or validation error
```

Keep stdio inside a trusted host boundary. Production MCP requires per-tool permission checks, caller identity, tenant scoping, and audit storage.
