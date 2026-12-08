import { z } from "zod";

const idObject = z.object({ id: z.string() });
const scenarioMeta = idObject.extend({ title: z.string(), description: z.string() });
const demandPoint = z.object({ date: z.string(), quantity: z.number() });
export const scenarioDetail = scenarioMeta.extend({
  sku: z.string(),
  item_name: z.string().optional(),
  facility: z.string(),
  warehouse: z.string(),
  as_of: z.string(),
  on_hand: z.number(),
  demand_history: z.array(demandPoint),
  demand_increase: z.number(),
  lead_time: z.number(),
  price_increase: z.number(),
  budget: z.number(),
  deadline: z.number(),
  safety_stock: z.number(),
  capacity: z.number(),
  emergency: z.boolean(),
  weights: z.record(z.string(), z.number()).optional(),
});
export const forecastSchema = z.object({
  method: z.string(),
  history: z.array(demandPoint),
  forecasts: z.array(z.object({ days: z.number(), quantity: z.number() })),
  daily_demand: z.number(),
  mae: z.number().nullable(),
  wape: z.number().nullable(),
  backtest_count: z.number(),
  trend: z.union([z.string(), z.number()]).nullish(),
  daily_projection: z.array(z.number()).optional(),
  backtest: z.record(z.string(), z.object({ mae: z.number(), wape: z.number().nullable() })).optional(),
  assumptions: z.union([z.string(), z.array(z.string()), z.record(z.string(), z.unknown())]).optional(),
});
const inventory = z.object({
  on_hand: z.number(),
  days_remaining: z.number().nullable(),
  reorder_point: z.number(),
  safety_stock: z.number(),
  stockout_date: z.string().nullable(),
  excess_units: z.number(),
  carrying_cost: z.number(),
  abc_class: z.string(),
  production_shortage: z.union([z.number(), z.boolean()]),
  required_quantity: z.number(),
  production_requirements: z.array(z.object({ id: z.string(), product: z.string(), due_at: z.string(), quantity: z.number(), shortage: z.number() })).optional(),
  assumptions: z.array(z.string()).optional(),
});
export const supplier = z.object({
  id: z.string(),
  name: z.string(),
  unit_price: z.number(),
  landed_unit_cost: z.number(),
  transport_cost: z.number(),
  lead_time: z.number(),
  on_time: z.number(),
  quality: z.number(),
  capacity: z.number(),
  moq: z.number(),
  payment_terms: z.union([z.number(), z.string()]),
  concentration: z.number(),
  approved: z.boolean(),
  score: z.number(),
  breakdown: z.record(z.string(), z.number()),
  eligible: z.boolean(),
  eligibility_reasons: z.array(z.string()).optional(),
  emergency: z.boolean(),
});
const risk = idObject.extend({
  category: z.string(),
  severity: z.string(),
  sku: z.string(),
  facility: z.string(),
  evidence: z.union([z.string(), z.array(z.string()), z.record(z.string(), z.unknown())]),
  exposure: z.unknown().optional(),
  mitigation: z.string(),
  assumptions: z.union([z.string(), z.array(z.string()), z.record(z.string(), z.unknown())]),
  kind: z.string(),
});
const line = z.object({
  supplier_id: z.string(),
  supplier: z.string(),
  sku: z.string(),
  quantity: z.number(),
  unit_cost: z.number(),
  landed_unit_cost: z.number(),
  total_cost: z.number(),
  delivery_date: z.string(),
  warehouse: z.string(),
  emergency: z.boolean(),
});
const purchase = z.object({ total_cost: z.number().nullable(), objective_cost: z.number().optional(), holding_cost: z.number().optional(), lines: z.array(line), feasible: z.boolean() });
export const planSchema = z.object({
  id: z.string(),
  status: z.string(),
  supplier_count: z.number(),
  total_cost: z.number(),
  lines: z.array(line),
  budget_impact: z.object({ budget: z.number(), total_cost: z.number(), remaining: z.number(), utilization: z.number() }),
  rationale: z.string(),
  related_risks: z.array(z.string()),
  alternative: purchase.nullish(),
  required_approvals: z.array(z.string()),
});
const optimization = z.object({
  status: z.string(),
  feasible: z.boolean(),
  required_quantity: z.number(),
  baseline: purchase.nullable(),
  optimized: purchase.nullable(),
  savings: z.number().nullable(),
  violations: z.array(z.string()),
  verification: z.record(z.string(), z.unknown()),
  message: z.string(),
});
export const traceSchema = z.object({
  node: z.string(),
  agent: z.string(),
  status: z.string(),
  started_at: z.string(),
  duration_ms: z.number(),
  input_summary: z.unknown(),
  output_summary: z.unknown(),
  tools: z.array(z.object({ name: z.string(), status: z.string(), duration_ms: z.number(), input_summary: z.unknown(), output_summary: z.unknown() })),
  retry_count: z.number(),
  route: z.string().nullish(),
  error: z.string().nullish(),
});
function emptyObjectToNull(data: unknown) {
  if (data && typeof data === "object" && !Array.isArray(data) && Object.keys(data).length === 0) return null;
  return data;
}

export const workflowSchema = idObject.extend({
  status: z.string(),
  scenario: scenarioDetail,
  forecast: z.preprocess(emptyObjectToNull, forecastSchema.nullish()),
  inventory: z.preprocess(emptyObjectToNull, inventory.nullish()),
  suppliers: z.array(supplier).nullish().transform((data) => data ?? []),
  risks: z.array(risk).nullish().transform((data) => data ?? []),
  optimization: z.preprocess(emptyObjectToNull, optimization.nullish()),
  plan: planSchema.nullish(),
  approval_requirements: z.array(z.string()).default([]),
  trace: z.array(traceSchema),
  errors: z.array(z.unknown()).default([]),
});
export const scenariosSchema = z.array(scenarioMeta);
export const dashboardSchema = z.object({
  metrics: z.array(z.object({ id: z.string(), label: z.string(), value: z.number().nullable(), unit: z.string(), description: z.string() })),
  activity: z.array(idObject.extend({ status: z.string(), scenario: z.string() })),
  counts: z.object({ inventory: z.number(), suppliers: z.number(), purchase_orders: z.number(), warehouses: z.number(), facilities: z.number() }),
});
export const approvalSchema = idObject.extend({
  status: z.string(),
  history: z.array(z.record(z.string(), z.unknown())),
  requirements: z.array(z.string()),
  plan: planSchema,
});
export const simulationSchema = z.object({
  original: workflowSchema,
  modified: workflowSchema,
  comparison: z.object({ cost_difference: z.number().nullable(), stockout_difference_days: z.number().nullable(), feasible: z.boolean() }),
});
export const rowsSchema = z.array(z.record(z.string(), z.unknown()));
export const policySchema = z.object({
  results: z.array(z.object({ reference: z.string(), source: z.string(), excerpt: z.string(), score: z.number() })),
  answer: z.string(),
  abstained: z.boolean(),
});
export type Dashboard = z.infer<typeof dashboardSchema>;
export type Scenario = z.infer<typeof scenarioDetail>;
export type ScenarioMeta = z.infer<typeof scenarioMeta>;
export type Workflow = z.infer<typeof workflowSchema>;
export type Trace = z.infer<typeof traceSchema>;
export type Approval = z.infer<typeof approvalSchema>;
export type Simulation = z.infer<typeof simulationSchema>;
export type Row = z.infer<typeof rowsSchema>[number];

function headers() {
  const key = "supplyflow-demo-session";
  const existing = sessionStorage.getItem(key);
  const session = existing || crypto.randomUUID();
  if (!existing) sessionStorage.setItem(key, session);
  return { "Content-Type": "application/json", "X-Demo-Session": session };
}

const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "") + "/api/v1";

async function request(path: string, body?: unknown) {
  const response = await fetch(API + path, {
    method: body === undefined ? "GET" : "POST",
    headers: headers(),
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const detail = error?.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((item) => item.msg).join(" · ") : `Request failed (${response.status}).`);
  }
  return response;
}

export async function query<T>(path: string, schema: z.ZodType<T>, body?: unknown): Promise<T> {
  const data = await (await request(path, body)).json();
  const result = schema.safeParse(data);
  if (!result.success) {
    console.error("Unexpected data", path, result.error.issues);
    throw new Error("The analysis service returned an unexpected response.");
  }
  return result.data;
}

const streamEvent = z.discriminatedUnion("type", [
  z.object({ type: z.literal("heartbeat") }),
  z.object({ type: z.literal("trace"), event: traceSchema }),
  z.object({ type: z.literal("result"), result: workflowSchema }),
  z.object({ type: z.literal("error"), message: z.string() }),
]);

export async function runAnalysis(body: Record<string, unknown>, track: (event: Trace) => void): Promise<Workflow> {
  const response = await request("/workflows/stream", body);
  if (!response.body) throw new Error("The workflow returned an empty response.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let result: Workflow | undefined;
  function processLine(line: string) {
    if (!line.trim()) return;
    const event = streamEvent.parse(JSON.parse(line));
    if (event.type === "trace") track(event.event);
    if (event.type === "result") result = event.result;
    if (event.type === "error") throw new Error(event.message);
  }
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += value;
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      lines.forEach(processLine);
    }
    processLine(buffer);
  } finally {
    reader.releaseLock();
  }
  if (!result) throw new Error("The workflow ended before returning a result.");
  return result;
}

export async function downloadPurchaseOrder(id: string) {
  const response = await request(`/procurement/plans/${encodeURIComponent(id)}/csv`);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `supplyflow-purchase-order-${id.slice(0, 8)}.csv`;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}

export const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 2 });
export const number = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
export const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
export function label(value: string) {
  return value.replace(/[_-]/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}
export function display(value: unknown): string {
  if (value == null) return "—";
  if (typeof value === "number") return number.format(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(display).join(" · ");
  return JSON.stringify(value);
}
export function percent(value: number) {
  return `${number.format(Math.abs(value) <= 1 ? value * 100 : value)}%`;
}
