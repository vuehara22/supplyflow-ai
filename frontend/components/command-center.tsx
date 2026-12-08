"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import {
  Activity, ArrowRight, AudioLines, Banknote, BookOpen, Box, Boxes, ChartNoAxesCombined,
  ChevronDown, ChevronRight, CircleAlert, ClipboardCheck, ClipboardList, Coins, Database, Factory,
  GitBranch, LayoutDashboard, Menu, Network, Package, PanelsTopLeft, RotateCcw, ScanLine,
  ShieldAlert, SlidersHorizontal, Sparkles, Truck, Warehouse, Workflow as WorkflowIcon, X,
} from "lucide-react";
import { z } from "zod";
import {
  approvalSchema, dashboardSchema, display, downloadPurchaseOrder, label, number, query, rowsSchema, runAnalysis,
  scenarioDetail, scenariosSchema, usd, whole, workflowSchema, type Approval, type Dashboard, type Row,
  type Scenario, type ScenarioMeta, type Trace, type Workflow,
} from "../lib/api";
import { DataTable, ImpactCalculator, PolicySearch, Simulator } from "./analysis-tools";
import { Brand } from "./brand";
import { DemandChart, Empty, InventoryView, OptimizationView, PanelTitle, PlanView, RisksView, ScenarioCard, SuppliersView, Tag, TraceView } from "./workflow-views";

const groups = [
  { label: "Overview", views: [
    { id: "command", title: "Command Center", icon: LayoutDashboard, subtitle: "Monitor procurement performance, inventory exposure, and active decisions." },
    { id: "agents", title: "AI Agents", icon: Network, subtitle: "Inspect the deterministic agents that coordinate the analysis." },
    { id: "analysis", title: "Supply Chain Analysis", icon: ScanLine, subtitle: "Run the workflow to forecast demand, evaluate risk, and recommend a purchase plan." },
  ] },
  { label: "Intelligence", views: [
    { id: "forecasting", title: "Demand Forecasting", icon: ChartNoAxesCombined, subtitle: "Review historical demand, forecast horizons, and backtest error." },
    { id: "inventory", title: "Inventory Intelligence", icon: Box, subtitle: "Inspect synthetic stock levels and projected production exposure." },
    { id: "suppliers", title: "Supplier Network", icon: Truck, subtitle: "Evaluate suppliers using landed costs, lead times, reliability, and quality." },
    { id: "risk", title: "Risk Center", icon: ShieldAlert, subtitle: "Investigate observed events and forecast operational risks." },
  ] },
  { label: "Procurement", views: [
    { id: "optimizer", title: "Procurement Optimizer", icon: SlidersHorizontal, subtitle: "Evaluate procurement costs and mandatory constraints." },
    { id: "simulator", title: "Scenario Simulator", icon: GitBranch, subtitle: "Compare the original scenario with a modified operating environment." },
    { id: "plans", title: "Purchase Plans", icon: ClipboardList, subtitle: "Review synthetic purchasing recommendations and draft order lines." },
    { id: "approvals", title: "Approvals", icon: ClipboardCheck, subtitle: "Review proposed orders before downloading synthetic purchase orders." },
  ] },
  { label: "Governance", views: [
    { id: "traces", title: "Execution Traces", icon: Activity, subtitle: "Review recorded execution, routing, and tool outcomes." },
    { id: "policies", title: "Policy Intelligence", icon: BookOpen, subtitle: "Retrieve evidence from the synthetic procurement policy library." },
    { id: "impact", title: "Business Impact", icon: Coins, subtitle: "Estimate annual benefits, operating costs, and implementation payback." },
    { id: "architecture", title: "Architecture", icon: PanelsTopLeft, subtitle: "Explore how SupplyFlow AI is built." },
  ] },
];
const views = groups.flatMap((group) => group.views);
const currentRunKey = "supplyflow-latest-run";
const mainScenario = "supplier-disruption";

function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "The operation could not be completed.";
}

export function CommandCenter() {
  const router = useRouter();
  const params = useSearchParams();
  const active = views.find((view) => view.id === params.get("view")) ?? views[0];
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [scenarios, setScenarios] = useState<ScenarioMeta[]>([]);
  const [scenarioId, setScenarioId] = useState(mainScenario);
  const [scenario, setScenario] = useState<Scenario>();
  const [inventoryRows, setInventoryRows] = useState<Row[]>();
  const [supplierRows, setSupplierRows] = useState<Row[]>();
  const [orderRows, setOrderRows] = useState<Row[]>();
  const [runs, setRuns] = useState<Workflow>();
  const [trace, setTrace] = useState<Trace[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [busy, setBusy] = useState(false);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const resetDialog = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    const [metrics, approvalsList] = await Promise.all([
      query("/dashboard", dashboardSchema),
      query("/approvals", z.array(approvalSchema)),
    ]);
    setDashboard(metrics);
    setApprovals(approvalsList);
  }, []);

  useEffect(() => {
    let ignore = false;
    async function initialize() {
      try {
        const [options] = await Promise.all([query("/scenarios", scenariosSchema), refresh()]);
        if (ignore) return;
        setScenarios(options);
        const id = sessionStorage.getItem(currentRunKey);
        if (id) {
          const workflow = await query(`/workflows/${encodeURIComponent(id)}`, workflowSchema).catch(() => null);
          if (ignore) return;
          if (workflow) {
            setScenarioId(workflow.scenario.id);
            setRuns(workflow);
            setTrace(workflow.trace);
          } else sessionStorage.removeItem(currentRunKey);
        }
      } catch (exception) {
        if (!ignore) setError(errorMessage(exception));
      } finally {
        if (!ignore) setLoading(false);
      }
    }
    void initialize();
    return () => { ignore = true; };
  }, [refresh]);

  useEffect(() => {
    let ignore = false;
    query(`/scenarios/${encodeURIComponent(scenarioId)}`, scenarioDetail)
      .then((data) => { if (!ignore) setScenario(data); })
      .catch((exception) => { if (!ignore) setError(errorMessage(exception)); });
    return () => { ignore = true; };
  }, [scenarioId]);

  useEffect(() => {
    let ignore = false;
    if (["inventory", "risk"].includes(active.id) && !inventoryRows) {
      query("/inventory", rowsSchema).then((data) => { if (!ignore) setInventoryRows(data); }).catch((exception) => { if (!ignore) setError(errorMessage(exception)); });
    }
    if (active.id === "suppliers" && !supplierRows) {
      query("/suppliers", rowsSchema).then((data) => { if (!ignore) setSupplierRows(data); }).catch((exception) => { if (!ignore) setError(errorMessage(exception)); });
    }
    if (active.id === "plans" && !orderRows) {
      query("/purchase-orders", rowsSchema).then((data) => { if (!ignore) setOrderRows(data); }).catch((exception) => { if (!ignore) setError(errorMessage(exception)); });
    }
    return () => { ignore = true; };
  }, [active.id, inventoryRows, supplierRows, orderRows]);

  function openView(view: string, metric?: string) {
    setMobileOpen(false);
    const viewParams = new URLSearchParams({ view });
    if (metric) viewParams.set("metric", metric);
    router.push(view === "command" ? "/demo" : `/demo?${viewParams}`);
  }

  async function startAnalysis() {
    setBusy(true);
    setError("");
    setRuns(undefined);
    setTrace([]);
    openView("analysis");
    try {
      const result = await runAnalysis({ scenario_id: scenarioId }, (event) => setTrace((existing) => [...existing, event]));
      setRuns(result);
      setTrace(result.trace);
      sessionStorage.setItem(currentRunKey, result.id);
      await refresh();
    } catch (exception) {
      setError(errorMessage(exception));
    } finally {
      setBusy(false);
    }
  }

  async function decide(id: string, decision: "approve" | "reject" | "escalate", reason: string) {
    setDecisionBusy(true);
    setError("");
    try {
      const record = await query(`/approvals/${encodeURIComponent(id)}/decision`, approvalSchema, { decision, reason: reason.trim() || undefined });
      setApprovals((existing) => [...existing.filter((item) => item.id !== record.id), record]);
      await refresh();
    } catch (exception) {
      setError(errorMessage(exception));
    } finally {
      setDecisionBusy(false);
    }
  }

  async function download(id: string) {
    setDecisionBusy(true);
    try {
      await downloadPurchaseOrder(id);
    } catch (exception) {
      setError(errorMessage(exception));
    } finally {
      setDecisionBusy(false);
    }
  }

  async function reset() {
    setBusy(true);
    setError("");
    try {
      await query("/demo/reset", z.unknown(), {});
      sessionStorage.removeItem(currentRunKey);
      setRuns(undefined);
      setTrace([]);
      setScenarioId(mainScenario);
      resetDialog.current?.close();
      openView("command");
      await refresh();
    } catch (exception) {
      setError(errorMessage(exception));
    } finally {
      setBusy(false);
    }
  }

  async function openRun(id: string) {
    setBusy(true);
    setError("");
    try {
      const workflow = await query(`/workflows/${encodeURIComponent(id)}`, workflowSchema);
      setScenarioId(workflow.scenario.id);
      setRuns(workflow);
      setTrace(workflow.trace);
      sessionStorage.setItem(currentRunKey, id);
      openView("traces");
    } catch (exception) {
      setError(errorMessage(exception));
    } finally {
      setBusy(false);
    }
  }

  const selectedScenario = scenario?.id === scenarioId ? scenario : undefined;
  const description = selectedScenario?.description;
  const run = runs?.scenario.id === scenarioId ? runs : undefined;
  const shownTrace = busy ? trace : run?.trace ?? trace;
  const metricSource = params.get("metric");
  const displayedOrders = orderRows?.filter((row) => {
    const status = String(row.status).toLowerCase();
    if (metricSource === "open_orders") return ["open", "delayed"].includes(status);
    if (metricSource === "spend") return status === "received";
    if (metricSource === "emergency") return status === "received" && row.emergency === true;
    return true;
  });
  const approval = approvals.find((item) => item.id === run?.id || item.id === run?.plan?.id);
  const analysisEmpty = <Empty title="No analysis results yet" text="Run the selected scenario to generate forecasts, risks, and a procurement recommendation." onClick={() => openView("analysis")} />;

  return <div className="dashboard-shell">
    {mobileOpen && <button className="nav-scrim" onClick={() => setMobileOpen(false)} aria-label="Close navigation" />}
    <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
      <div className="sidebar-brand"><Brand stacked /></div>
      <div className="workspace-chip"><span className="workspace-avatar"><Factory size={16} /></span><div><strong>Demo workspace</strong><small>Industrial operations</small></div></div>
      <nav aria-label="Workspace navigation">
        {groups.map((group) => <div className="nav-group" key={group.label}>
          <div className="nav-label">{group.label}</div>
          {group.views.map(({ id, title, icon: Icon }) => <Link href={id === "architecture" ? "/architecture" : id === "command" ? "/demo" : `/demo?view=${id}`} key={id} onClick={() => setMobileOpen(false)} aria-current={active.id === id ? "page" : undefined} className={active.id === id ? "nav-link is-active" : "nav-link"}><Icon size={16} strokeWidth={1.85} /><span>{title}</span>{active.id === id && <span className="nav-active-dot" />}</Link>)}
        </div>)}
      </nav>
      <div className="sidebar-footer"><span className="status-dot" /><div><strong>Synthetic environment</strong><small>SupplyFlow AI portfolio prototype</small></div></div>
    </aside>
    <div className="workspace-main">
      <header className="workspace-header">
        <div className="breadcrumbs"><button className="button-icon mobile-toggle" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Menu size={20} /></button><span>Workspace</span><ChevronRight size={14} /><strong>{active.title}</strong></div>
        <div className="workspace-actions"><Tag tone="green"><span className="mini-dot" /> Demo mode</Tag><button className="button button-outline reset-button" disabled={busy || decisionBusy} onClick={() => resetDialog.current?.showModal()}><RotateCcw size={14} /> <span>Reset demo</span></button></div>
      </header>
      <main className="workspace-content">
        <div className="workspace-title">
          <div><p className="eyebrow"><AudioLines size={15} /> {active.id === "command" ? "OPERATIONS OVERVIEW" : "SUPPLYFLOW WORKSPACE"}</p><h1>{active.title}</h1><p>{active.subtitle}</p></div>
          <label className="scenario-select"><span>Active scenario</span><span className="select-wrap"><GitBranch size={16} /><select aria-label="Active scenario" value={scenarioId} disabled={busy} onChange={(event) => { setScenarioId(event.target.value); setTrace([]); setError(""); }}>
            {scenarios.length ? scenarios.map((option) => <option key={option.id} value={option.id}>{option.title}</option>) : <option value={mainScenario}>Supplier Disruption</option>}
          </select><ChevronDown size={15} /></span></label>
        </div>
        {error && <div className="alert alert-error" role="alert"><CircleAlert size={18} /><span>{error}</span><button className="button-icon" onClick={() => setError("")} aria-label="Dismiss error"><X size={16} /></button></div>}
        {active.id === "command" && <>
          <div className="environment-banner"><span className="banner-icon"><Database size={17} /></span><div><strong>Industrial manufacturing sandbox</strong><span>{dashboard ? `${dashboard.counts.inventory} inventory records · ${dashboard.counts.suppliers} suppliers · ${dashboard.counts.warehouses} warehouses · ${dashboard.counts.facilities} facilities` : "Synthetic inventory, procurement, and demand data"}</span></div><Tag tone="blue">Seeded dataset</Tag></div>
          {dashboard ? <DashboardMetrics dashboard={dashboard} onNavigate={openView} /> : loading ? <div className="metric-grid" role="status" aria-label="Loading calculated dashboard metrics">{Array.from({ length: 4 }, (_, index) => <div key={index} className="paper metric-skeleton" />)}</div> : null}
          <div className="dashboard-pair"><DemandChart scenario={selectedScenario} forecast={run?.forecast} /><ScenarioCard scenario={selectedScenario} busy={busy} onRun={() => void startAnalysis()} onInspect={() => openView("analysis")} /></div>
          <div className="dashboard-pair">
            <section className="paper"><PanelTitle title="Recent agent activity" description="Workflow runs in this demo session" action={<button className="text-link" onClick={() => openView("traces")}>Execution traces <ArrowRight size={14} /></button>} />
              {dashboard?.activity.length ? <div className="activity-list">{dashboard.activity.map((item) => <button key={item.id} disabled={busy} onClick={() => void openRun(item.id)}><span className="icon-tile"><WorkflowIcon size={17} /></span><span><strong>{label(item.scenario)}</strong><small>{item.id.slice(0, 12)}</small></span><Tag tone={item.status === "completed" ? "green" : "amber"}>{label(item.status)}</Tag><ChevronRight size={15} /></button>)}</div> : <p className="report-note">Run the guided scenario to record the first execution.</p>}
            </section>
            <section className="paper"><PanelTitle title="Purchase approvals" description="Pending synthetic orders" action={<button className="text-link" onClick={() => openView("approvals")}>Review queue <ArrowRight size={14} /></button>} />
              <div className="approval-summary"><span className="icon-tile"><ClipboardCheck size={20} /></span><strong>{approvals.filter((item) => item.status === "pending_approval").length}</strong><span>Pending review</span></div>
            </section>
          </div>
        </>}
        {active.id === "analysis" && <>
          <section className="paper"><PanelTitle title={selectedScenario?.title || "Scenario inputs"} description={description} action={<Tag tone="blue">Synthetic scenario</Tag>} />
            {selectedScenario && <dl className="definition-grid">
              <div><dt>Material</dt><dd>{selectedScenario.sku}</dd></div><div><dt>Warehouse</dt><dd>{selectedScenario.warehouse}</dd></div><div><dt>Current inventory</dt><dd>{selectedScenario.on_hand} units</dd></div><div><dt>Primary lead time</dt><dd>{selectedScenario.lead_time} days</dd></div><div><dt>Delivery deadline</dt><dd>{selectedScenario.deadline} days</dd></div><div><dt>Budget</dt><dd>{usd.format(selectedScenario.budget)}</dd></div>
            </dl>}
            <div className="analysis-action"><button className="button button-primary" disabled={busy || !selectedScenario} onClick={() => void startAnalysis()}><Sparkles size={16} /> {busy ? "Running analysis…" : "Run Supply Chain Intelligence Analysis"}</button>
            <button className="button button-outline" onClick={() => openView("simulator")}><SlidersHorizontal size={15} /> What-if analysis</button></div>
          </section>
          <TraceView trace={shownTrace} runId={run?.id} busy={busy} />
          {run?.status === "failed" && <div role="alert" className="alert alert-error"><CircleAlert size={18} />Workflow failed. {display(run.errors)}</div>}
          <DemandChart scenario={selectedScenario} forecast={run?.forecast} />
          {run?.inventory && <InventoryView inventory={run.inventory} />}
          {run?.suppliers.length ? <SuppliersView suppliers={run.suppliers} /> : null}
          {run && <RisksView risks={run.risks} />}
          {run?.optimization && <OptimizationView optimization={run.optimization} />}
          {run?.plan && <PlanView key={run.id} plan={run.plan} approval={approval} pending={decisionBusy} onDecision={(decision, reason) => void decide(approval?.id ?? run.id, decision, reason)} onDownload={() => void download(run.id)} />}
        </>}
        {active.id === "agents" && <><TraceView trace={shownTrace} runId={run?.id} busy={busy} /><section className="paper"><PanelTitle title="Determine what to buy and why" description="LangGraph coordinates the forecasting, inventory, sourcing, risk, optimization, and planning agents." action={<Link className="text-link" href="/architecture">View architecture <ArrowRight size={14} /></Link>} /></section></>}
        {active.id === "forecasting" && <DemandChart scenario={selectedScenario} forecast={run?.forecast} />}
        {active.id === "inventory" && <>{run?.inventory && <InventoryView inventory={run.inventory} />}{inventoryRows ? <DataTable title="Warehouse inventory" description="Synthetic inventory by warehouse and material" rows={metricSource === "excess" ? inventoryRows.filter((row) => Number(row.excess_units) > 0) : inventoryRows} /> : <p role="status" className="muted">Loading inventory…</p>}</>}
        {active.id === "suppliers" && <>{run?.suppliers.length ? <SuppliersView suppliers={run.suppliers} /> : null}{supplierRows ? <DataTable title="Supplier directory" description="Fictional suppliers in the normalized synthetic ERP dataset" rows={supplierRows} /> : <p role="status" className="muted">Loading suppliers…</p>}</>}
        {active.id === "risk" && <>
          {run && <RisksView risks={run.risks} />}
          {inventoryRows ? <DataTable title="Critical stock coverage" description="Materials with less than seven days of trailing demand coverage in the seeded inventory." rows={inventoryRows.filter((row) => row.critical === true)} /> : <p role="status" className="muted">Loading inventory exposure…</p>}
          {!run && analysisEmpty}
        </>}
        {active.id === "optimizer" && (run?.optimization ? <OptimizationView optimization={run.optimization} /> : analysisEmpty)}
        {active.id === "simulator" && (selectedScenario ? <Simulator key={selectedScenario.id} scenario={selectedScenario} /> : <p role="status" className="muted">Loading scenario…</p>)}
        {(active.id === "plans" || active.id === "approvals") && (approvals.length ? approvals.map((item) => <PlanView key={item.id} plan={item.plan} approval={item} pending={decisionBusy} onDecision={(decision, reason) => void decide(item.id, decision, reason)} onDownload={() => void download(item.id)} />) : analysisEmpty)}
        {active.id === "plans" && displayedOrders && <DataTable title="Synthetic purchase order ledger"
          description={metricSource === "open_orders" ? "Open and delayed orders" : metricSource === "emergency" ? "Received orders marked for emergency purchasing" : metricSource === "spend" ? "Received order records used to calculate procurement spend" : "Open, delayed, and received orders"}
          rows={displayedOrders} />}
        {active.id === "traces" && <TraceView trace={shownTrace} runId={run?.id} busy={busy} />}
        {active.id === "policies" && <PolicySearch />}
        {active.id === "impact" && <ImpactCalculator />}
      </main>
      <footer className="workspace-footer"><span>SupplyFlow AI · Portfolio prototype</span><Link href="/architecture">System architecture <ArrowRight size={13} /></Link></footer>
    </div>
    <dialog className="paper dialog" aria-labelledby="reset-title" ref={resetDialog}><span className="icon-tile"><RotateCcw size={21} /></span><h2 id="reset-title">Reset demo session?</h2><p>This clears the analysis runs and approval history for this workspace session.</p><div className="button-group"><button className="button button-outline" autoFocus onClick={() => resetDialog.current?.close()}>Cancel</button><button className="button button-primary" disabled={busy} onClick={() => void reset()}>Reset demo session</button></div></dialog>
  </div>;
}

const metricRules = [
  { test: /total.*spend|procurement_spend|^spend/, view: "plans", icon: Banknote, tone: "blue" },
  { test: /stockout/, view: "risk", icon: ShieldAlert, tone: "red" },
  { test: /on_time|on-time|reliability/, view: "suppliers", icon: Truck, tone: "green" },
  { test: /pending|approval/, view: "approvals", icon: ClipboardCheck, tone: "amber" },
  { test: /potential|saving|reduction/, view: "optimizer", icon: ChartNoAxesCombined, tone: "green" },
  { test: /carrying|excess/, view: "inventory", icon: Warehouse, tone: "blue" },
  { test: /emergency|open/, view: "plans", icon: Package, tone: "amber" },
];

function DashboardMetrics({ dashboard, onNavigate }: { dashboard: Dashboard; onNavigate: (view: string, metric?: string) => void }) {
  const order = [/procurement.*spend|total.*spend/, /stockout/, /on_time|on-time/, /pending|approval/, /potential|saving|reduction/, /open/];
  const sorted = [...dashboard.metrics].sort((left, right) => {
    const priority = (metric: Dashboard["metrics"][number]) => { const index = order.findIndex((pattern) => pattern.test((metric.id + metric.label).toLowerCase())); return index === -1 ? order.length : index; };
    return priority(left) - priority(right);
  });
  function amount(metric: Dashboard["metrics"][number]) {
    if (metric.value == null) return "—";
    if (/usd|dollar|currency/i.test(metric.unit)) return usd.format(metric.value);
    if (/percent|%|pct/i.test(metric.unit)) return `${number.format(metric.value)}%`;
    return Number.isInteger(metric.value) ? whole.format(metric.value) : number.format(metric.value);
  }
  function metricCard(metric: Dashboard["metrics"][number]) {
    const match = metricRules.find((rule) => rule.test.test(`${metric.id} ${metric.label.toLowerCase()}`));
    const Icon = match?.icon ?? Boxes;
    return <button className="paper metric-card" type="button" key={metric.id} onClick={() => onNavigate(match?.view ?? "analysis", metric.id)}>
      <div className="metric-heading"><span className={`metric-icon tone-${match?.tone ?? "blue"}`}><Icon size={18} /></span><ArrowRight size={16} className="metric-arrow" /></div>
      <div className="metric-label">{metric.label}</div><strong>{amount(metric)}</strong><span className="metric-description">{metric.description}</span>
    </button>;
  }
  return <>
    <div className="metric-grid" aria-label="Key operational metrics">{sorted.slice(0, 4).map(metricCard)}</div>
    {sorted.length > 4 && <details className="paper metric-details"><summary><Activity size={17} /> More operational metrics <span>{sorted.length - 4}</span><ChevronDown size={15} /></summary><div className="metric-grid">{sorted.slice(4).map(metricCard)}</div></details>}
  </>;
}
