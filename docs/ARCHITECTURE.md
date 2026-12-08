# Architecture

The Next.js interface uses a same-origin proxy to call FastAPI. FastAPI runs a deterministic LangGraph workflow and persists session-scoped results. A local MCP host can start a separate stdio process using the same Python domain services.

```mermaid
flowchart LR
    Analyst[Procurement analyst] --> Web[Next.js interface]
    Web --> Proxy[Next.js server API proxy]
    Proxy --> API[FastAPI]
    API --> Graph[LangGraph supervisor and typed state]
    Graph --> Agents[Forecast, inventory, sourcing, risk, planning]
    Graph --> Solver[SciPy mixed-integer solver]
    API --> Review[Synthetic approval and export]
    Review --> DB[(SQLAlchemy store)]
    API --> DB
    Host[MCP host] -->|stdio| MCP[FastMCP server]
    MCP --> Agents
    MCP --> Solver
    MCP --> Adapter[Synthetic ERP adapter]
    Adapter --> Fixtures[Seeded fixtures]
    Agents --> Fixtures
    Graph --> Trace[Node events and structured log fields]
    Trace --> API
```

The solver enforces business constraints independently of supplier ranking and UI controls. Traces include observed service calls and calculated outcomes. The prototype runs locally or through Docker Compose with SQLite. Hosted PostgreSQL requires a database driver, migrations, and integration verification. SAP, Oracle NetSuite, and Microsoft Dynamics are proposed adapter implementations.

```mermaid
flowchart LR
    Buyer[Procurement buyer] --> Demo[SupplyFlow AI demo]
    Reviewer[Demo reviewer] --> Demo
    Demo --> Dataset[Generated fictional operational records]
    Demo --> Artifact[Synthetic purchase plan CSV]
    MCPHost[Local MCP host] --> Demo
    Demo -. future read integration .-> ERP[Enterprise ERP]
```
