# Deployment

The local container build uses Node 22 and Python 3.12. Compose mounts a named volume for SQLite and listens on loopback. The frontend connects to the API by service name. Set SUPPLYFLOW_APPROVAL_THRESHOLD before starting the API to change the high-value review threshold in USD. Health and API documentation are available at http://localhost:8006/health and http://localhost:8006/docs. Open the frontend at http://localhost:3000.

```bash
docker compose up --build
curl http://localhost:8006/health
```

## Proposed hosted deployment

```mermaid
flowchart LR
    Browser --> Vercel[Next.js on Vercel]
    Vercel -->|HTTPS API proxy| Python[Python container host]
    Python --> DB[(PostgreSQL)]
    Python -. future .-> Queue[Shared worker queue]
    Queue -. future .-> Worker[Solver workers]
    Python -. future .-> Telemetry[OpenTelemetry collector]
```

Vercel lists a 500 MB uncompressed limit for Python functions and documents runtime-specific duration and streaming constraints. The Python runtime can run FastAPI. A split deployment keeps native scientific dependencies, solver and worker limits, and durable state in a separately sized Python container. A single Vercel deployment would require a proof of concept measuring bundle size and streaming duration, plus a stateless process backed by an external database. [Vercel function limits](https://vercel.com/docs/functions/limitations) · [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python)

1. Select an approved HTTPS container platform. Measure memory and cold-start behavior with representative scenarios. Build the backend image with a PostgreSQL driver such as psycopg[binary], or start with a durable single-instance SQLite disk.
2. Set DATABASE_URL with the postgresql+psycopg:// SQLAlchemy dialect for PostgreSQL. Add schema migrations and verify backups and restoration. Configure ingress quotas and timeouts, then test health, OpenAPI, and streamed runs.
3. Set API_INTERNAL_URL to the backend HTTPS base URL in Vercel. For Git integration, select the repository and set its Root Directory to frontend. For a project linked from the frontend directory using the CLI, keep the Vercel Root Directory at the default (.). Direct browser access can use a build-time NEXT_PUBLIC_API_URL with explicit CORS_ORIGINS on the API.
4. Run the guided scenario under two session IDs. Check isolation, reset one session, and confirm the second retains its run. Verify CSV downloads.

After authorization, link and deploy from frontend to a CLI-managed project whose Vercel Root Directory is the default (.). Use the Vercel Git integration described above for repository-level deployment.

```bash
cd frontend
npx vercel link
npx vercel env add API_INTERNAL_URL production
npx vercel --prod
```

Build the Python container locally before releasing it to a selected platform.

```bash
docker build -t supplyflow-ai-api ./backend
docker run --rm -p 127.0.0.1:8006:8006 -v supplyflow-data:/data supplyflow-ai-api
```

## Vercel Services demo

Link a Vercel project with its Root Directory set to the repository root. The root configuration deploys Next.js and FastAPI as separate services under the same project. A private service binding supplies the deployment-specific API URL to Next.js. Browser traffic keeps using the same-origin proxy.

The default Vercel demo stores synthetic workflow state in the backend instance's temporary SQLite file. A cold instance or another backend instance can lose previously displayed runs and approvals. Run the scenario again if a draft is unavailable. Set a pooled PostgreSQL DATABASE_URL for shared storage across instances. Use an independently scoped database for previews and verify schema setup before relying on durable approvals.

```bash
vercel link
vercel deploy --prod
```
