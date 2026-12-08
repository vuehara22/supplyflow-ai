import { expect, test } from "@playwright/test";

test("runs the supplier disruption analysis, approves the plan, and exports a synthetic order", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Launch Interactive Demo" }).click();
  await expect(page.getByRole("heading", { name: "Command Center", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /Total procurement spend/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /Critical stockout risks/i })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Active scenario" })).toHaveValue("supplier-disruption");

  await page.getByRole("button", { name: "Run Supply Chain Intelligence Analysis" }).click();
  await expect(page.getByRole("heading", { name: "Supply Chain Analysis", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Agent execution" })).toBeVisible();
  await expect(page.locator(".flow-completed")).toHaveCount(8);
  await expect(page.getByRole("heading", { name: "Inventory exposure" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Supplier comparison" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Procurement optimization" })).toBeVisible();
  await expect(page.getByText("Projected savings", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Draft purchase order" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Download synthetic purchase order" })).toHaveCount(0);

  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Add a reason" })).toBeVisible();
  await page.getByRole("button", { name: "Approve plan" }).click();
  await expect(page.getByText("Approved", { exact: true }).last()).toBeVisible();
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download synthetic purchase order" }).click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toMatch(/^supplyflow-purchase-order-.*\.csv$/);
  expect(await download.failure()).toBeNull();

  await page.getByRole("link", { name: "Execution Traces" }).click();
  await expect(page.getByRole("heading", { name: "Execution Traces", exact: true })).toBeVisible();
  await expect(page.locator(".trace-row")).toHaveCount(8);
  await page.getByRole("button", { name: "Reset demo", exact: true }).click();
  await page.getByRole("button", { name: "Reset demo session", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Command Center", exact: true })).toBeVisible();
  await expect(page.getByText("Run the guided scenario to record the first execution.")).toBeVisible();
});

test("switches scenarios and compares original and modified procurement inputs", async ({ page }) => {
  await page.goto("/demo?view=simulator");
  const select = page.getByRole("combobox", { name: "Active scenario" });
  await select.selectOption("demand-surge");
  await expect(page.getByText(/Change assumptions for Unexpected Demand Surge/)).toBeVisible();
  await page.getByLabel("Procurement budget (USD)").fill("100");
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page.getByRole("heading", { name: "Scenario comparison" })).toBeVisible();
  await expect(page.getByText("Infeasible", { exact: true }).first()).toBeVisible();
});

test("retrieves a cited policy and handles a failed dashboard request", async ({ page }) => {
  await page.goto("/demo?view=policies");
  await page.getByRole("button", { name: "When is CFO approval required?" }).click();
  await expect(page.getByText("P02-1")).toBeVisible();
  await expect(page.getByText(/configured high-value threshold/)).toBeVisible();

  await page.route("**/api/v1/dashboard", (route) => route.fulfill({ status: 503, json: { detail: "Dashboard temporarily unavailable." } }));
  await page.goto("/demo");
  await expect(page.getByRole("alert").filter({ hasText: "Dashboard temporarily unavailable." })).toBeVisible();
});


test("opens calculated stock and spend metrics at their underlying records", async ({ page }) => {
  await page.goto("/demo");
  await page.getByRole("button", { name: /Critical stockout risks/ }).click();
  await expect(page.getByRole("heading", { name: "Critical stock coverage" })).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(5);
  await page.getByRole("link", { name: "Command Center", exact: true }).click();
  await page.getByRole("button", { name: /Total procurement spend/ }).click();
  await expect(page.getByRole("heading", { name: "Synthetic purchase order ledger" })).toBeVisible();
  await expect(page.getByText("208 records")).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(20);
});
