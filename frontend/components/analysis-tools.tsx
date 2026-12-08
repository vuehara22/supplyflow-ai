"use client";

import { useState } from "react";
import { ArrowRight, Calculator, Search, SlidersHorizontal } from "lucide-react";
import { display, label, number, policySchema, query, simulationSchema, usd, type Row, type Scenario, type Simulation } from "../lib/api";
import { PanelTitle, Tag } from "./workflow-views";

const scenarioFields = [
  { id: "demand_increase", title: "Demand increase (%)", min: -95, max: 300, step: 1 },
  { id: "lead_time", title: "Supplier lead time (days)", min: 1, max: 365, step: 1 },
  { id: "price_increase", title: "Supplier price increase (%)", min: -90, max: 300, step: 1 },
  { id: "budget", title: "Procurement budget (USD)", min: 0, max: 10000000, step: 1 },
  { id: "deadline", title: "Required delivery within (days)", min: 1, max: 365, step: 1 },
  { id: "safety_stock", title: "Minimum safety stock (units)", min: 0, max: 100000, step: 1 },
  { id: "capacity", title: "Supplier capacity (units)", min: 0, max: 100000, step: 1 },
] as const;

export function Simulator({ scenario }: { scenario: Scenario }) {
  const [scenarioEdits, setScenarioEdits] = useState<Record<string, unknown>>({});
  const [result, setResult] = useState<Simulation>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(await query("/scenarios/simulate", simulationSchema, { scenario_id: scenario.id, ...scenarioEdits }));
    } catch (exception) {
      setError(exception instanceof Error ? exception.message : "The simulation could not be completed.");
    } finally {
      setBusy(false);
    }
  }
  return <>
    <section className="paper">
      <PanelTitle title="What-if analysis" description={`Change assumptions for ${scenario.title} and compare both solver runs.`} action={<Tag tone="blue"><SlidersHorizontal size={14} /> Scenario inputs</Tag>} />
      <form className="panel-form" onSubmit={submit}>
        <div className="form-grid">
          {scenarioFields.map((field) => <label className="input-label" key={field.id}>{field.title}<input className="control" required type="number" min={field.min} max={field.max} step={field.step} value={String(scenarioEdits[field.id] ?? scenario[field.id])} onChange={(event) => setScenarioEdits((edits) => ({ ...edits, [field.id]: event.target.value === "" ? "" : Number(event.target.value) }))} /></label>)}
          <label className="input-label checkbox-label"><input type="checkbox" checked={Boolean(scenarioEdits.emergency ?? scenario.emergency)} onChange={(event) => setScenarioEdits((edits) => ({ ...edits, emergency: event.target.checked }))} /> Allow emergency purchasing</label>
        </div>
        <details className="disclosure"><summary>Supplier scoring weights</summary>
          <div className="form-grid">
            {Object.entries(scenario.weights ?? {}).map(([key, value]) => {
              const edits = (scenarioEdits.weights ?? {}) as Record<string, number>;
              return <label className="input-label" key={key}>{label(key)}<input type="number" className="control" required min="0" max="100" step="any" value={edits[key] ?? value} onChange={(event) => setScenarioEdits({ ...scenarioEdits, weights: { ...scenario.weights, ...edits, [key]: Number(event.target.value) } })} /></label>;
            })}
          </div>
        </details>
        {error && <div role="alert" className="alert alert-error">{error}</div>}
        <div className="button-group"><button className="button button-primary" type="submit" disabled={busy}>{busy ? "Running comparison…" : "Run simulation"} <ArrowRight size={16} /></button><button type="button" className="button button-outline" onClick={() => { setScenarioEdits({}); setResult(undefined); setError(""); }} disabled={busy}>Reset inputs</button></div>
      </form>
    </section>
    {result && <section className="paper">
      <PanelTitle title="Scenario comparison" description="Calculated using the same forecasting, risk, and optimization workflow." action={<Tag tone={result.comparison.feasible ? "green" : "red"}>{result.comparison.feasible ? "Feasible" : "Infeasible"}</Tag>} />
      <div className="table-scroll"><table><thead><tr><th>Measure</th><th>Original</th><th>Modified</th></tr></thead>
        <tbody>
          <tr><td>Stockout</td><td>{display(result.original.inventory?.stockout_date)}</td><td>{display(result.modified.inventory?.stockout_date)}</td></tr>
          <tr><td>Risk findings</td><td>{result.original.risks.length}</td><td>{result.modified.risks.length}</td></tr>
          <tr><td>Solver status</td><td>{label(result.original.optimization?.status || result.original.status)}</td><td>{label(result.modified.optimization?.status || result.modified.status)}</td></tr>
          <tr><td>Recommended purchase cost</td><td>{result.original.plan ? usd.format(result.original.plan.total_cost) : "—"}</td><td>{result.modified.plan ? usd.format(result.modified.plan.total_cost) : "—"}</td></tr>
          <tr><td>Recommended suppliers</td><td>{result.original.plan?.lines.map((line) => `${line.supplier} (${line.quantity})`).join(", ") || "—"}</td><td>{result.modified.plan?.lines.map((line) => `${line.supplier} (${line.quantity})`).join(", ") || "—"}</td></tr>
        </tbody>
      </table></div>
      <p className="report-note">Estimated cost difference <strong>{result.comparison.cost_difference == null ? "Unavailable" : usd.format(result.comparison.cost_difference)}</strong>. Difference in inventory coverage <strong>{display(result.comparison.stockout_difference_days)} days</strong>.</p>
      {result.modified.optimization?.violations.length ? <p className="report-note">{result.modified.optimization.violations.map(label).join(" · ")}</p> : null}
    </section>}
  </>;
}

const suggestedQueries = ["When is CFO approval required?", "Can we purchase from an unapproved supplier?", "What is the maximum supplier concentration?", "When is emergency procurement permitted?"];

export function PolicySearch() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<Awaited<ReturnType<typeof search>>>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  function search(value: string) {
    return query("/policies/search", policySchema, { query: value });
  }
  async function find(value: string) {
    setQuestion(value);
    setBusy(true);
    setError("");
    try {
      setResult(await search(value));
    } catch (exception) {
      setError(exception instanceof Error ? exception.message : "The policy search failed.");
    } finally {
      setBusy(false);
    }
  }
  const excerpts = result?.results ?? [];
  return <section className="paper">
    <PanelTitle title="Procurement policy search" description="Find applicable language in the synthetic policy library." />
    <div className="panel-form">
      <form className="search-form" onSubmit={(event) => { event.preventDefault(); void find(question); }}>
        <label className="sr-only" htmlFor="policy-query">Policy question</label>
        <input className="control" id="policy-query" maxLength={300} value={question} placeholder="Ask about supplier concentration, approval limits, and more" onChange={(event) => setQuestion(event.target.value)} required />
        <button className="button button-primary" disabled={busy || !question.trim()}><Search size={16} /> Search policies</button>
      </form>
      <div className="suggestions">{suggestedQueries.map((sample) => <button key={sample} disabled={busy} className="button button-outline" onClick={() => void find(sample)}>{sample}</button>)}</div>
      {busy && <p role="status" className="muted">Searching policy excerpts…</p>}
      {error && <div role="alert" className="alert alert-error">{error}</div>}
      {result && <div className="policy-results">
        <h3>{excerpts.length ? "Policy excerpts" : "No supporting excerpt found"}</h3>
        {result.abstained && <p>{result.answer}</p>}
        {excerpts.map((item) => <article key={item.reference} className="policy-excerpt"><strong>{item.source}</strong><blockquote>{item.excerpt}</blockquote><small>{item.reference}</small></article>)}
      </div>}
    </div>
  </section>;
}

const roiFields = [
  { id: "spend", title: "Annual procurement spend (USD)", value: 5_000_000, percentage: false },
  { id: "addressable", title: "Addressable spend excluding emergency premiums (USD)", value: 1_500_000, percentage: false },
  { id: "reduction", title: "Expected purchasing cost reduction (%)", value: 3, percentage: true },
  { id: "emergency", title: "Annual emergency purchase premiums (USD)", value: 100_000, percentage: false },
  { id: "emergencyReduction", title: "Expected emergency premium reduction (%)", value: 15, percentage: true },
  { id: "inventory", title: "Average inventory value (USD)", value: 2_000_000, percentage: false },
  { id: "carryingRate", title: "Annual carrying cost rate (%)", value: 20, percentage: true },
  { id: "inventoryReduction", title: "Expected inventory reduction (%)", value: 8, percentage: true },
  { id: "hours", title: "Annual procurement team hours", value: 2_000, percentage: false },
  { id: "hourlyRate", title: "Hourly labor cost (USD)", value: 55, percentage: false },
  { id: "timeReduction", title: "Expected time reduction (%)", value: 20, percentage: true },
  { id: "investment", title: "Implementation investment (USD)", value: 30_000, percentage: false },
  { id: "monthlyOps", title: "Monthly operating cost (USD)", value: 1_500, percentage: false },
] as const;
type RoiField = typeof roiFields[number]["id"];
const defaultRoi = Object.fromEntries(roiFields.map((field) => [field.id, field.value])) as Record<RoiField, number>;

export function ImpactCalculator() {
  const [inputs, setInputs] = useState(defaultRoi);
  const effectiveAddressable = Math.min(inputs.addressable, Math.max(0, inputs.spend - inputs.emergency));
  const procurement = effectiveAddressable * inputs.reduction / 100;
  const emergency = Math.min(inputs.emergency, inputs.spend) * inputs.emergencyReduction / 100;
  const carrying = inputs.inventory * inputs.carryingRate / 100 * inputs.inventoryReduction / 100;
  const hours = inputs.hours * inputs.timeReduction / 100;
  const operations = inputs.monthlyOps * 12;
  const net = procurement + emergency + carrying - operations;
  const payback = net > 0 ? inputs.investment / net * 12 : null;
  const figures = [
    ["Procurement savings", usd.format(procurement), "Eligible addressable spend × purchasing cost reduction"],
    ["Emergency premium savings", usd.format(emergency), "Emergency premiums × expected premium reduction"],
    ["Inventory carrying cost savings", usd.format(carrying), "Inventory × carrying cost rate × inventory reduction"],
    ["Annual operating cost", usd.format(operations), "Monthly operating cost × 12"],
    ["Annual net cash benefit", usd.format(net), "Purchasing + premiums + carrying cost − annual operating cost"],
    ["Illustrative payback", payback === null ? "No payback" : `${number.format(payback)} months`, "Implementation investment ÷ positive annual net benefit × 12"],
    ["Annual labor capacity recovered", `${number.format(hours)} hours`, `${usd.format(hours * inputs.hourlyRate)} equivalent labor capacity, excluded from cash savings`],
  ];
  return <div className="impact-layout">
    <section className="paper"><PanelTitle title="Operating assumptions" description="Adjust each input to estimate your own hypothetical outcomes." />
      <div className="form-grid panel-form">{roiFields.map((field) => <label className="input-label" key={field.id}>{field.title}<input type="number" className="control" min={0} max={field.percentage ? 100 : undefined} step="any" value={inputs[field.id]} onChange={(event) => setInputs((current) => ({ ...current, [field.id]: Math.min(field.percentage ? 100 : Number.MAX_SAFE_INTEGER, Math.max(0, Number(event.target.value))) }))} /></label>)}</div>
    </section>
    <section className="paper"><PanelTitle title="Illustrative annual impact" action={<Tag tone="blue"><Calculator size={14} /> Hypothetical</Tag>} />
      <dl className="impact-results">{figures.map(([name, value, formula]) => <div key={name}><dt>{name}</dt><dd>{value}</dd><small>{formula}</small></div>)}</dl>
      <p className="report-note">Annual spend includes emergency premiums. Addressable purchasing spend is capped at spend after premiums to prevent overlap.</p>
    </section>
  </div>;
}

export function DataTable({ title, rows, description }: { title: string; rows: Row[]; description: string }) {
  const [search, setSearch] = useState("");
  const [limit, setLimit] = useState(20);
  const allKeys = Object.keys(rows[0] || {});
  const primaryKeys = ["sku", "id", "name", "description", "supplier_id", "warehouse", "on_hand", "days_remaining", "excess_units", "carrying_cost", "status", "order_value", "category", "facility", "approved", "unit_cost", "lead_time", "on_time"];
  const keys = [...primaryKeys.filter((key) => allKeys.includes(key)), ...allKeys.filter((key) => !primaryKeys.includes(key))].slice(0, 8);
  const filtered = rows.filter((row) => Object.values(row).some((value) => display(value).toLowerCase().includes(search.toLowerCase())));
  return <section className="paper">
    <PanelTitle title={title} description={description} action={<Tag>{rows.length} records</Tag>} />
    <div className="table-tools"><label className="sr-only" htmlFor="dataset-filter">Filter {title}</label><input className="control" id="dataset-filter" placeholder="Search records…" value={search} onChange={(event) => { setSearch(event.target.value); setLimit(20); }} /></div>
    {filtered.length ? <div className="table-scroll"><table><thead><tr>{keys.map((key) => <th key={key}>{label(key)}</th>)}</tr></thead><tbody>{filtered.slice(0, limit).map((row, index) => <tr key={index}>{keys.map((key) => <td key={key}>{["carrying_cost", "order_value", "unit_cost"].includes(key) && typeof row[key] === "number" ? usd.format(row[key]) : display(row[key])}</td>)}</tr>)}</tbody></table></div> : <p className="report-note">No matching records.</p>}
    {filtered.length > limit && <div className="table-tools"><button type="button" className="button button-outline" onClick={() => setLimit((current) => current + 20)}>Show more records</button></div>}
  </section>;
}
