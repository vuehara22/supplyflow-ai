"use client";

import { ArrowDownToLine, ArrowRight, Check, ChevronRight, CircleAlert, CircleCheck, Clock3, Database, GitBranch, ListChecks, Package, Play, ShieldCheck, Workflow as WorkflowIcon } from "lucide-react";
import { Area, AreaChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useState } from "react";
import { display, label, number, percent, usd, type Approval, type Scenario, type Trace, type Workflow } from "../lib/api";

export function Tag({ children, tone = "neutral" }: { children: React.ReactNode; tone?: "neutral" | "blue" | "green" | "amber" | "red" }) {
  return <span className={`tag tag-${tone}`}>{children}</span>;
}
export function Empty({ title, text, onClick }: { title: string; text: string; onClick?: () => void }) {
  return <div className="paper empty-state"><span className="icon-tile"><WorkflowIcon size={23} /></span><h3>{title}</h3><p>{text}</p>{onClick && <button className="button button-outline" onClick={onClick}>Open Supply Chain Analysis <ArrowRight size={15} /></button>}</div>;
}
export function PanelTitle({ title, description, action }: { title: string; description?: string; action?: React.ReactNode }) {
  return <div className="panel-header"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</div>;
}

export function DemandChart({ scenario, forecast }: { scenario?: Scenario; forecast?: Workflow["forecast"] }) {
  const history = forecast?.history ?? scenario?.demand_history ?? [];
  const historicalData = history.filter((_, index) => index % 7 === 0).map((point, index) => {
    const period = history.slice(index * 7, (index + 1) * 7);
    return { time: point.date, demand: Math.round(period.reduce((sum, day) => sum + day.quantity, 0) / period.length * 10) / 10 };
  });
  const bands = forecast?.forecasts ?? [];
  const lastDaily = history.slice(-28);
  const projected = forecast?.daily_projection?.slice(0, 30) ?? [];
  const asOf = scenario?.as_of;
  const forecastData = [
    ...lastDaily.map((point, index) => ({ time: point.date, demand: point.quantity, projected: index === lastDaily.length - 1 ? point.quantity : null })),
    ...projected.map((quantity, index) => {
      const time = asOf ? new Date(Date.parse(asOf) + index * 86_400_000).toISOString().slice(0, 10) : `+${index + 1}d`;
      return { time, demand: null, projected: quantity };
    }),
  ];
  function tick(date: string) {
    if (date.startsWith("+")) return date;
    const parsed = new Date(date.length === 7 ? date + "-02" : date);
    return Number.isNaN(parsed.valueOf()) ? date : new Intl.DateTimeFormat("en-US", { month: "short", timeZone: "UTC" }).format(parsed);
  }
  return (
    <section className="paper demand-panel">
      <PanelTitle title="Demand signal" description={scenario ? `${scenario.sku} · Daily demand, averaged by week` : "Historical demand for the selected material"} action={<Tag tone="blue"><span className="mini-dot" /> {forecast ? "Forecast available" : "Synthetic history"}</Tag>} />
      {historicalData.length ? <div className="chart-shell" role="img" aria-label="Historical demand chart showing average units per day for each week">
        <ResponsiveContainer width="100%" height="100%" minWidth={1}>
          <AreaChart data={historicalData} margin={{ left: -12, right: 16, top: 9, bottom: 0 }}>
            <defs><linearGradient id="demandFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#4879ed" stopOpacity={0.24} /><stop offset="100%" stopColor="#4879ed" stopOpacity={0.025} /></linearGradient></defs>
            <CartesianGrid vertical={false} strokeDasharray="4 4" stroke="#e5eaf2" />
            <XAxis dataKey="time" tickFormatter={tick} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#62728a" }} minTickGap={22} />
            <YAxis tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#62728a" }} width={50} />
            <Tooltip labelFormatter={(name) => display(name)} formatter={(value) => [display(value), "Average units / day"]} />
            <Area type="monotone" dataKey="demand" stroke="#3867db" strokeWidth={2.5} fill="url(#demandFill)" isAnimationActive={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div> : <div className="chart-placeholder">History will appear when the scenario loads.</div>}
      {forecast && <>
        <div className="forecast-stats">
          {bands.map((item) => <div key={item.days}><span>{item.days}-day forecast</span><strong>{number.format(item.quantity)} units</strong></div>)}
          <div><span>Backtest MAE</span><strong>{display(forecast.mae)} units</strong></div>
        </div>
        <div className="report-note">Forecast method <strong>{label(forecast.method)}</strong> · {forecast.backtest_count} backtest observations · WAPE {forecast.wape == null ? "unavailable" : percent(forecast.wape)}.</div>
        {projected.length > 0 && <><div className="chart-legend"><span><i /> Recent daily demand</span><span><i className="projected-key" /> Projected daily demand</span></div><div className="forecast-chart chart-shell" role="img" aria-label="Recent daily demand and forecast daily demand for thirty days">
          <ResponsiveContainer width="100%" height="100%" minWidth={1}>
            <LineChart data={forecastData} margin={{ left: -12, right: 16, top: 12, bottom: 0 }}>
              <CartesianGrid vertical={false} strokeDasharray="4 4" stroke="#e5eaf2" />
              <XAxis dataKey="time" tickFormatter={(date: string) => date.slice(5)} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#62728a" }} minTickGap={23} />
              <YAxis tickLine={false} axisLine={false} width={50} tick={{ fontSize: 11, fill: "#62728a" }} />
              <Tooltip formatter={(value, name) => [display(value), name === "projected" ? "Projected units" : "Historical units"]} />
              <Line dataKey="demand" stroke="#526783" strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line dataKey="projected" stroke="#3867db" strokeWidth={2.5} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div></>}
        {forecast.backtest && <details className="disclosure"><summary>Compare forecasting methods</summary><dl className="definition-grid compact-grid">{Object.entries(forecast.backtest).map(([method, errors]) => <div key={method}><dt>{method}</dt><dd>MAE {display(errors.mae)} · WAPE {errors.wape == null ? "unavailable" : percent(errors.wape)}</dd></div>)}</dl></details>}
        {forecast.assumptions && <details className="disclosure"><summary>Forecast assumptions</summary><p>{display(forecast.assumptions)}</p></details>}
      </>}
    </section>
  );
}

export function InventoryView({ inventory }: { inventory: NonNullable<Workflow["inventory"]> }) {
  return <section className="paper">
    <PanelTitle title="Inventory exposure" description="Projected availability and replenishment requirements" action={<Tag tone={inventory.production_shortage ? "red" : "green"}>{inventory.production_shortage ? "Production shortage" : "Stock available"}</Tag>} />
    <dl className="definition-grid">
      <div><dt>On hand</dt><dd>{number.format(inventory.on_hand)} units</dd></div>
      <div><dt>Inventory remaining</dt><dd>{inventory.days_remaining == null ? "—" : `${number.format(inventory.days_remaining)} days`}</dd></div>
      <div><dt>Projected stockout</dt><dd>{inventory.stockout_date || "None projected"}</dd></div>
      <div><dt>Reorder point</dt><dd>{number.format(inventory.reorder_point)} units</dd></div>
      <div><dt>Safety stock</dt><dd>{number.format(inventory.safety_stock)} units</dd></div>
      <div><dt>Required replenishment</dt><dd>{number.format(inventory.required_quantity)} units</dd></div>
      <div><dt>Excess inventory</dt><dd>{number.format(inventory.excess_units)} units</dd></div>
      <div><dt>Annual carrying cost</dt><dd>{usd.format(inventory.carrying_cost)}</dd></div>
      <div><dt>ABC class</dt><dd>{inventory.abc_class}</dd></div>
    </dl>
    {inventory.production_requirements?.length ? <details className="disclosure"><summary>Production requirements</summary><div className="table-scroll"><table><thead><tr><th>Work order</th><th>Product</th><th>Due date</th><th>Required</th><th>Shortage</th></tr></thead><tbody>
      {inventory.production_requirements.map((requirement) => <tr key={requirement.id}><td>{requirement.id}</td><td>{requirement.product}</td><td>{requirement.due_at}</td><td>{requirement.quantity}</td><td>{requirement.shortage}</td></tr>)}
    </tbody></table></div></details> : null}
    {inventory.assumptions?.length ? <details className="disclosure"><summary>Inventory assumptions</summary><ul>{inventory.assumptions.map((item) => <li key={item}>{item}</li>)}</ul></details> : null}
  </section>;
}

export function SuppliersView({ suppliers }: { suppliers: Workflow["suppliers"] }) {
  return <section className="paper">
    <PanelTitle title="Supplier comparison" description="Normalized scores, delivery performance, and eligibility" action={<Tag>{suppliers.length} evaluated</Tag>} />
    <div className="table-scroll"><table>
      <thead><tr><th>Supplier</th><th>Landed / unit</th><th>Lead time</th><th>On time</th><th>Quality</th><th>Capacity / MOQ</th><th>Score</th><th>Eligibility</th></tr></thead>
      <tbody>{suppliers.map((option) => <tr key={option.id}>
        <td><details className="table-disclosure"><summary><strong>{option.name}</strong></summary>
          <div className="supplier-evidence">Unit price {usd.format(option.unit_price)} · Freight {usd.format(option.transport_cost)} · Terms {option.payment_terms} · Concentration {percent(option.concentration)}{option.eligibility_reasons?.length ? ` · ${option.eligibility_reasons.join(" ")}` : ""}
            <dl>{Object.entries(option.breakdown).map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{number.format(value)}</dd></div>)}</dl>
          </div></details>
        </td>
        <td>{usd.format(option.landed_unit_cost)}</td><td>{option.lead_time} days</td><td>{percent(option.on_time)}</td><td>{percent(option.quality)}</td><td>{number.format(option.capacity)} / {option.moq}</td><td>{number.format(option.score)}</td>
        <td><Tag tone={option.eligible ? "green" : "amber"}>{option.eligible ? (option.emergency ? "Emergency" : "Eligible") : (option.approved ? "Restricted" : "Unapproved")}</Tag></td>
      </tr>)}</tbody>
    </table></div>
  </section>;
}

export function RisksView({ risks }: { risks: Workflow["risks"] }) {
  return <section className="paper">
    <PanelTitle title="Risk findings" description="Observed synthetic events and projected operating exposure" action={<Tag tone={risks.length ? "amber" : "green"}>{risks.length} findings</Tag>} />
    {risks.length ? <div className="risk-list">{risks.map((risk) => <details className="risk-row" key={risk.id} open={risk.severity.toLowerCase() === "critical"}>
      <summary><CircleAlert size={17} /><strong>{label(risk.category)}</strong><Tag tone={["critical", "high"].includes(risk.severity.toLowerCase()) ? "red" : "amber"}>{label(risk.severity)}</Tag><small>{label(risk.kind)} · {risk.sku}</small></summary>
      <div><p>{display(risk.evidence)}</p><p><strong>Mitigation</strong> {risk.mitigation}</p><p className="muted">{risk.facility} · {display(risk.assumptions)}{risk.exposure != null ? ` · Exposure ${display(risk.exposure)}` : ""}</p></div>
    </details>)}</div> : <p className="report-note">No risks met the configured detection thresholds.</p>}
  </section>;
}

export function OptimizationView({ optimization }: { optimization: NonNullable<Workflow["optimization"]> }) {
  const optimized = optimization.optimized;
  return <section className="paper">
    <PanelTitle title="Procurement optimization" description={optimization.message} action={<Tag tone={optimization.feasible ? "green" : "red"}>{label(optimization.status)}</Tag>} />
    <dl className="definition-grid">
      <div><dt>Required quantity</dt><dd>{number.format(optimization.required_quantity)} units</dd></div>
      <div><dt>Baseline plan</dt><dd>{optimization.baseline?.total_cost != null ? usd.format(optimization.baseline.total_cost) : "Unavailable"}</dd></div>
      <div><dt>Optimized plan</dt><dd>{optimized?.total_cost != null ? usd.format(optimized.total_cost) : "Unavailable"}</dd></div>
      <div><dt>Projected savings</dt><dd className={optimization.savings != null && optimization.savings > 0 ? "success-text" : undefined}>{optimization.savings != null ? usd.format(optimization.savings) : "—"}</dd></div>
    </dl>
    {optimization.violations.length > 0 && <ul className="validation-list">{optimization.violations.map((violation) => <li key={violation}><CircleAlert size={16} />{label(violation)}</li>)}</ul>}
    <details className="disclosure"><summary>Check constraints and baseline allocation</summary>
      {optimization.baseline?.objective_cost != null && optimized?.objective_cost != null && <p>Baseline objective {usd.format(optimization.baseline.objective_cost)} · Optimized objective {usd.format(optimized.objective_cost)}. Objective cost includes estimated holding.</p>}
      <dl className="definition-grid compact-grid">{Object.entries(optimization.verification).map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{display(value)}</dd></div>)}</dl>
      {optimization.baseline && <PurchaseLines lines={optimization.baseline.lines} />}
    </details>
  </section>;
}

function PurchaseLines({ lines }: { lines: NonNullable<Workflow["plan"]>["lines"] }) {
  if (!lines.length) return <p className="report-note">No purchase lines.</p>;
  return <div className="table-scroll"><table><thead><tr><th>Supplier / SKU</th><th>Quantity</th><th>Unit cost</th><th>Line cost</th><th>Delivery / destination</th></tr></thead><tbody>
    {lines.map((row) => <tr key={`${row.supplier_id}-${row.sku}`}><td><strong>{row.supplier}</strong><small>{row.sku} · {usd.format(row.landed_unit_cost)} landed per unit</small></td><td>{row.quantity}</td><td>{usd.format(row.unit_cost)}</td><td>{usd.format(row.total_cost)}</td><td>{row.delivery_date}<small>{row.warehouse}</small></td></tr>)}
  </tbody></table></div>;
}

export function PlanView({ plan, approval, pending, onDecision, onDownload }: {
  plan: NonNullable<Workflow["plan"]>;
  approval?: Approval;
  pending: boolean;
  onDecision: (decision: "approve" | "reject" | "escalate", reason: string) => void;
  onDownload: () => void;
}) {
  const [reason, setReason] = useState("");
  const [reasonRequired, setReasonRequired] = useState(false);
  const status = approval?.status ?? plan.status;
  const canReview = approval && plan.lines.length > 0 && ["draft", "pending_approval", "escalated"].includes(status);
  function decide(decision: "approve" | "reject" | "escalate") {
    if (decision !== "approve" && !reason.trim()) {
      setReasonRequired(true);
      return;
    }
    setReasonRequired(false);
    onDecision(decision, reason);
  }
  return <section className="paper">
    <PanelTitle title="Draft purchase order" description={plan.rationale} action={<Tag tone={status === "approved" ? "green" : status === "rejected" ? "red" : "amber"}>{label(status)}</Tag>} />
    <PurchaseLines lines={plan.lines} />
    <dl className="definition-grid">
      <div><dt>Plan cost</dt><dd>{usd.format(plan.total_cost)}</dd></div><div><dt>Suppliers</dt><dd>{plan.supplier_count}</dd></div>
      <div><dt>Procurement budget</dt><dd>{usd.format(plan.budget_impact.budget)}</dd></div><div><dt>Budget remaining</dt><dd>{usd.format(plan.budget_impact.remaining)}</dd></div>
    </dl>
    <div className="approval-box">
      <div><span className="icon-tile"><ShieldCheck size={20} /></span><div><h3>Human approval</h3><p>{plan.required_approvals.length ? plan.required_approvals.map(label).join(" · ") : "Review the recommendation and supporting evidence."}</p></div></div>
      {canReview && <>
        <label className="input-label" htmlFor={`decision-reason-${plan.id}`}>Decision notes <span className="muted">(required for rejection or escalation)</span></label>
        <textarea id={`decision-reason-${plan.id}`} className="control" value={reason} onChange={(event) => { setReason(event.target.value); setReasonRequired(false); }} maxLength={500} rows={2} />
        {reasonRequired && <p role="alert" className="error-text">Add a reason before rejecting or escalating the plan.</p>}
        <div className="button-group"><button className="button button-primary" disabled={pending} onClick={() => decide("approve")}><Check size={16} /> Approve plan</button><button className="button button-outline" disabled={pending} onClick={() => decide("reject")}>Reject</button>{status !== "escalated" && <button className="button button-outline" disabled={pending} onClick={() => decide("escalate")}>Escalate</button>}</div>
      </>}
      {status === "approved" && <button className="button button-primary" disabled={pending} onClick={onDownload}><ArrowDownToLine size={16} /> Download synthetic purchase order</button>}
      {approval && approval.history.length > 0 && <details className="disclosure"><summary>Decision history</summary><ol>{approval.history.map((item, index) => <li key={index}>{Object.values(item).map(display).join(" · ")}</li>)}</ol></details>}
    </div>
  </section>;
}

const flow = [
  { id: "initialize", name: "Supervisor", detail: "Initialize" },
  { id: "forecast", name: "Demand Forecast", detail: "Forecast" },
  { id: "sourcing", name: "Supplier Sourcing", detail: "Source" },
  { id: "inventory", name: "Inventory", detail: "Assess inventory" },
  { id: "risk", name: "Supply Chain Risk", detail: "Evaluate risk" },
  { id: "optimization", name: "Cost Optimization", detail: "Solve" },
  { id: "planning", name: "Procurement Planning", detail: "Draft plan" },
  { id: "finalize", name: "Supervisor", detail: "Validate" },
];

export function TraceView({ trace, runId, busy }: { trace: Trace[]; runId?: string; busy: boolean }) {
  function matchTrace(step: typeof flow[number]) {
    return trace.find((item) => item.node === step.id)
      ?? trace.find((item) => item.agent.toLowerCase().includes(step.name.toLowerCase())
        && (step.id !== "finalize" || /valid|final/.test(item.node))
        && (step.id !== "initialize" || !/valid|final/.test(item.node)));
  }
  return <section className="paper">
    <PanelTitle title="Agent execution" description={runId ? `Run ${runId}` : "Actual status and timing are recorded as the graph runs."}
      action={<Tag tone={busy ? "blue" : trace.length ? "green" : "neutral"}>{busy ? "Running" : trace.length ? `${trace.length} events` : "Ready"}</Tag>} />
    <div className="flow-nodes" aria-label="LangGraph execution stages">
      {flow.map((step) => {
        const event = matchTrace(step);
        const Icon = event?.status === "failed" ? CircleAlert : event ? CircleCheck : Clock3;
        return <div key={step.id} className={`flow-node ${event ? `flow-${event.status}` : ""}`}><Icon size={16} /><div><strong>{step.name}</strong><span>{step.detail}</span></div></div>;
      })}
    </div>
    {trace.length > 0 && <div className="trace-list">
      {trace.map((event, index) => <details className="trace-row" key={`${event.node}-${index}`}>
        <summary><span className={`trace-marker ${event.status === "failed" ? "trace-error" : ""}`} /><strong>{event.agent}</strong><code>{event.node}</code><span>{number.format(event.duration_ms)} ms</span><Tag tone={event.status === "failed" ? "red" : "green"}>{label(event.status)}</Tag><ChevronRight size={14} /></summary>
        <dl className="definition-grid compact-grid">
          <div><dt>Started</dt><dd>{event.started_at}</dd></div><div><dt>Retries</dt><dd>{event.retry_count}</dd></div><div><dt>Route</dt><dd>{event.route || "Default"}</dd></div>
          <div><dt>Input</dt><dd>{display(event.input_summary)}</dd></div><div><dt>Output</dt><dd>{display(event.output_summary)}</dd></div>
          {event.error && <div><dt>Error</dt><dd>{event.error}</dd></div>}
        </dl>
        {event.tools.length > 0 && <ul className="validation-list">{event.tools.map((tool, index) => <li key={index}><Database size={15} /> <strong>{tool.name}</strong> {label(tool.status)} · {number.format(tool.duration_ms)} ms · {display(tool.input_summary)} → {display(tool.output_summary)}</li>)}</ul>}
      </details>)}
    </div>}
  </section>;
}

export function ScenarioCard({ scenario, busy, onRun, onInspect }: { scenario?: Scenario; busy: boolean; onRun: () => void; onInspect: () => void }) {
  return <section className="paper scenario-card">
    <div className="scenario-cover">
      <div className="scenario-icon"><Package size={23} /></div>
      <Tag tone="amber"><span className="mini-dot" /> Guided scenario</Tag>
    </div>
    <div className="scenario-content">
      <h2>{scenario?.title || "Supplier Disruption"}</h2>
      <p>{scenario?.description || "A supplier delay and rising demand put a production component at risk."}</p>
      {scenario && <div className="scenario-datum"><span><Package size={15} /> {scenario.item_name || scenario.sku}</span><span><ListChecks size={15} /> {number.format(scenario.on_hand)} on hand</span></div>}
      <button className="button button-primary" disabled={busy || !scenario} onClick={onRun}><Play size={15} fill="currentColor" /> {busy ? "Running analysis…" : "Run Supply Chain Intelligence Analysis"}</button>
      <button className="text-link" onClick={onInspect}><GitBranch size={15} /> Inspect scenario inputs <ArrowRight size={14} /></button>
    </div>
  </section>;
}
