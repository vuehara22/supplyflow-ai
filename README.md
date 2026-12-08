# SupplyFlow AI

**Predict disruptions. Optimize procurement. Keep operations moving.**

SupplyFlow AI is a functional portfolio prototype for industrial procurement. It turns synthetic inventory, demand, supplier, and production records into evidence-backed purchase recommendations with an auditable human review.

## Business problem

Delayed shipments and demand shifts can hit production before replenishment reports catch up. Teams need a single view of stock coverage, qualified alternatives, budget headroom, and purchasing constraints. The guided scenario models a delayed Cleveland bearing shipment and increased demand using fictional suppliers.

## Live demo and screenshots

The local demo is available at [http://localhost:3000/demo](http://localhost:3000/demo) after startup. Public hosting is pending owner approval.

![SupplyFlow AI Command Center with calculated metrics and the supplier disruption scenario](docs/screenshots/command-center.png)

[Commercial landing page](docs/screenshots/landing.png) · [Completed procurement workflow](docs/screenshots/procurement-workflow.png)

## Key capabilities

- Command center with calculated KPIs from 40 suppliers, 100 SKUs, three warehouses, two facilities, 241 orders, and 365 daily observations per SKU.
- Guided supplier disruption analysis with incremental agent events, alternatives, approval history, and sandbox CSV export.
- What-if simulation, ranked policy excerpts, a hypothetical ROI calculator, and an interactive architecture view.
- FastAPI, database-backed demo isolation, a normalized synthetic ERP snapshot, and an official MCP stdio server.

## Multi-agent architecture and LangGraph workflow

Seven deterministic agents run on a compiled LangGraph `StateGraph`. The supervisor initializes state and validates the result. Forecasting and sourcing run in parallel. Inventory depends on the forecast, risk waits for inventory and sourcing, and optimization feeds procurement planning. Conditional edges handle failures and infeasibility. Node traces expose timestamps, retries, tool results, and routing decisions. See [Multi-agent design](docs/MULTI_AGENT_DESIGN.md) and [Architecture](docs/ARCHITECTURE.md).

## MCP tools

The official SDK serves 11 structured inventory, supplier, planning, and sandbox approval tools through stdio. Graph nodes use the shared internal business services. The MCP client smoke test exercises the protocol with a subprocess. See [MCP integration](docs/MCP_INTEGRATION.md).

## Forecasting methodology

Moving average, exponential smoothing, and weekly seasonal naive compete on rolling seven-day forecast MAE. The selected method produces 7-, 30-, and 90-day forecasts. WAPE is omitted when observed demand sums to zero. Scenario uplift scales projected demand. See [Forecasting](docs/FORECASTING.md).

## Optimization methodology

SciPy/HiGHS solves a mixed-integer model on whole units and money in cents. It minimizes landed costs plus modeled holding costs while enforcing deadlines, minimum orders, capacities, supplier approval and qualification, concentration, and budget. The reliability-prioritized baseline uses the same hard constraints. See [Optimization](docs/OPTIMIZATION.md).

## Technology stack

Python 3.12, FastAPI, Pydantic, LangGraph, SQLAlchemy, SQLite, NumPy, Pandas, SciPy, MCP Python SDK, pytest and Ruff. Next.js App Router, React, strict TypeScript, Tailwind CSS, Lucide, Recharts, Zod and Playwright. No API credentials are needed for the demo.

## Getting started

Run these commands from the repository root in two PowerShell terminals.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8006
```

```powershell
Set-Location frontend
npm ci
npm run dev -- --port 3000
```

On Linux or macOS, create the virtual environment with `python3 -m venv .venv` and use `.venv/bin/python` from the root or `../.venv/bin/python` from `backend`. For containers, run `docker compose up --build` from the root.

## API documentation

- Frontend at [http://localhost:3000](http://localhost:3000).
- Interactive demo at [http://localhost:3000/demo](http://localhost:3000/demo).
- Backend health at [http://localhost:8006/health](http://localhost:8006/health).
- Interactive OpenAPI at [http://localhost:8006/docs](http://localhost:8006/docs).

Demo routes accept a UUID in `X-Demo-Session`. The standard workflow POST returns the stored result. The stream endpoint returns newline-delimited JSON trace events and a terminal result. Supply an optional UUID `Idempotency-Key` for workflow retries.

## Testing and evaluations

From `backend`, using the activated virtual environment:

```text
ruff check .
python -m pytest -q
python -m app.evaluate
python -m app.mcp_server
```

The standalone MCP smoke test is `python -m pytest -q tests/test_mcp_protocol.py`. From `frontend`, run `npm run lint`, `npm run typecheck`, and `npm run build`. With the API running, install the Playwright browser using `npx playwright install chromium` and run `npm test`.

See [Evaluations](docs/EVALUATIONS.md) for measured synthetic results and evaluation scope.

## Security model

All records and purchase actions are synthetic. The demo session UUID scopes mutable actions and acts as a bearer identifier. A sandbox approval is required before CSV export. The default runs deterministic processes with bounded solver calls and no third-party credentials. For production requirements, see [Security](docs/SECURITY.md) and [Data model](docs/DATA_MODEL.md).

## Known limitations

The demo uses a fixed analysis date and single-SKU sourcing per workflow. There is no production identity or authorization provider. SAP, Oracle NetSuite, and Microsoft Dynamics are design extension points. Stdio MCP operates within its own synthetic process scope. Forecast results describe the synthetic fixture and its backtest. They do not establish customer accuracy or financial returns.

## Deployment and roadmap

[Deployment](docs/DEPLOYMENT.md) covers Docker, Vercel, and a separately hosted FastAPI service. Configure the Vercel project's root as `frontend` and set `API_INTERNAL_URL` to the reachable Python backend. Set `NEXT_PUBLIC_SOURCE_URL` after the repository is published to enable the source code link. For a pilot, validate source mappings, add SSO and tenant authorization, introduce migrations and operational alerting, and establish a read-only reconciliation process.

After publication approval, review the files selected by Git and create the first commit before publishing:

```powershell
git status --short
git add .
git diff --cached --stat
git commit -m "Build SupplyFlow AI portfolio prototype"
gh repo create supplyflow-ai --public --source . --remote origin --push
```

See [Product](docs/PRODUCT.md) and [Business case](docs/BUSINESS_CASE.md) for pilot acceptance criteria and commercial positioning.

## Author

Valeria Uehara, AI Product Engineer. [Portfolio](https://valeriauehara.com/)
