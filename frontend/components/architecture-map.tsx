"use client";

import { useState } from "react";
import { ArrowDown, ArrowRight, AudioLines, BarChart3, Boxes, Database, Factory, GitBranch, LayoutDashboard, Network, ShieldCheck, SlidersHorizontal, Truck, Waypoints } from "lucide-react";
import { Tag } from "./workflow-views";

const components = [
  { id: "frontend", title: "Next.js frontend", icon: LayoutDashboard, layer: "Experience", summary: "Runs the guided synthetic demo and streams LangGraph events from FastAPI. Users see actual forecasts, costs, risk evidence, and order approvals.", exchanges: "REST requests, NDJSON execution events, CSV downloads." },
  { id: "api", title: "FastAPI gateway", icon: Network, layer: "Application", summary: "Validates scenario inputs and scopes demo workflows to an isolated session. Returns typed responses and exposes OpenAPI documentation.", exchanges: "Synthetic ERP data, workflow requests, review decisions." },
  { id: "supervisor", title: "LangGraph supervisor", icon: Waypoints, layer: "Orchestration", summary: "Initializes the shared typed state. Demand forecast and supplier sourcing can run in parallel. A final supervisor verifies outcomes and routes plans to review.", exchanges: "Shared graph state, conditional routes, bounded retries, run events." },
  { id: "forecast", title: "Demand Forecast", icon: BarChart3, layer: "Decision agents", summary: "Backtests candidate methods against historical usage, then estimates demand at 7, 30, and 90 days.", exchanges: "Demand history, selected model and backtest error, horizon estimates." },
  { id: "sourcing", title: "Supplier Sourcing", icon: Truck, layer: "Decision agents", summary: "Scores supplier options based on landed cost, timeliness, quality, and commercial terms. Eligibility applies policy and timing constraints.", exchanges: "Catalog entries, performance data, weights, ranked suppliers." },
  { id: "inventory", title: "Inventory Agent", icon: Boxes, layer: "Decision agents", summary: "Uses forecast demand and warehouse stock to estimate days of coverage, safety stock, reorder levels, and production material shortages.", exchanges: "Forecast results, inventory snapshot, BOM requirements." },
  { id: "risk", title: "Supply Chain Risk", icon: ShieldCheck, layer: "Decision agents", summary: "Combines inventory and sourcing findings. Separates supplier delays and other observed synthetic events from predicted risks such as stockout.", exchanges: "Inventory exposure, supplier alternatives, evidence and mitigations." },
  { id: "optimization", title: "Cost Optimization", icon: SlidersHorizontal, layer: "Decision agents", summary: "A mixed-integer solver selects quantities while respecting deadlines, budget, supplier approval, capacity, order minimums, and concentration limits.", exchanges: "Feasible offers, purchasing constraints, baseline and optimized plan." },
  { id: "planning", title: "Procurement Planning", icon: GitBranch, layer: "Decision agents", summary: "Packages feasible orders with line items and budget impact, documents approval requirements, and records an internal synthetic draft.", exchanges: "Plan rationale, expected delivery, supporting risks, draft order." },
  { id: "mcp", title: "MCP tool server", icon: AudioLines, layer: "Integration and governance", summary: "The official Python MCP SDK exposes typed tools for operational data, supplier comparisons, optimization, and sandbox purchase drafts.", exchanges: "MCP requests and structured results over standard I/O." },
  { id: "erp", title: "Synthetic ERP adapter", icon: Factory, layer: "Integration and governance", summary: "Provides normalized, reproducible supply chain records. The provider contract defines integration boundaries for future ERP adapters.", exchanges: "Inventory, supplier catalog, purchase orders, production requirements." },
  { id: "data", title: "Relational database", icon: Database, layer: "Integration and governance", summary: "SQLite supports the demo's local persistence. Review history and workflow records are scoped to the demo session.", exchanges: "Persisted sessions, runs, approvals, and audit records." },
  { id: "review", title: "Human approval gateway", icon: ShieldCheck, layer: "Integration and governance", summary: "Validates approval decisions, records reasons for rejection and escalation, and allows approved synthetic purchase orders to be exported.", exchanges: "Decision transitions, audit history, approved order export." },
  { id: "telemetry", title: "Execution observability", icon: AudioLines, layer: "Integration and governance", summary: "Records node outcome, start time, duration, retries, routing, and observable tool results. The UI streams completed stages as they occur.", exchanges: "Run identifiers and structured runtime events." },
];
const backbone = ["frontend", "api", "supervisor"];
const agentRows = [["forecast", "sourcing"], ["inventory"], ["risk"], ["optimization"], ["planning"]];
const services = ["mcp", "erp", "data", "review", "telemetry"];

export function ArchitectureMap() {
  const [selected, setSelected] = useState("supervisor");
  const node = components.find((item) => item.id === selected) ?? components[0];

  function button(id: string) {
    const item = components.find((candidate) => candidate.id === id);
    if (!item) return null;
    const Icon = item.icon;
    return <button key={id} aria-pressed={selected === id} className={`arch-node ${selected === id ? "arch-node-active" : ""}`} onClick={() => setSelected(id)}><Icon size={18} /><span>{item.title}</span></button>;
  }

  return <div className="architecture-grid">
    <section className="paper map-panel" aria-label="Interactive architecture diagram">
      <div className="map-chain">{backbone.map((id) => <div key={id}>{button(id)}<ArrowDown size={17} /></div>)}</div>
      <div className="map-agents">
        <p className="eyebrow">LANGGRAPH SHARED STATE</p>
        {agentRows.map((row, index) => <div key={row[0]} className="map-agent-group"><div>{row.map(button)}</div>{index < agentRows.length - 1 && <ArrowDown size={16} />}</div>)}
        <p>Forecast and sourcing run independently before risk is evaluated. Final validation returns the run to the supervisor.</p>
      </div>
      <div className="map-services"><p className="eyebrow">INTEGRATION AND GOVERNANCE</p><div>{services.map(button)}</div></div>
    </section>
    <div className="architecture-evidence">
      <article className="paper architecture-detail" aria-live="polite"><span className="icon-tile"><node.icon size={24} /></span><Tag tone="green">Implemented</Tag><span className="eyebrow">{node.layer}</span><h2>{node.title}</h2><p>{node.summary}</p><h3>Data exchanged</h3><p>{node.exchanges}</p></article>
      <article className="paper architecture-detail"><Tag>Production considerations</Tag><h3>Enterprise deployment</h3><p>ERP authentication, role-based approval, queue-backed execution, PostgreSQL, OpenTelemetry, and tenant isolation are production extension points.</p><a className="text-link" href="https://valeriauehara.com/">Discuss integration requirements <ArrowRight size={15} /></a></article>
    </div>
  </div>;
}
