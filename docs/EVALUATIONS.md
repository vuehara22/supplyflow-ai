# Evaluations

Replay the seeded scenario suite from the backend directory.

```bash
../.venv/bin/python -m app.evaluate
../.venv/bin/python -m pytest -q
```

The evaluator returns a JSON report and a nonzero exit status if a scenario misses an expected risk, returns the wrong solver status, produces an inconsistent score, fails an independent constraint check, or releases an infeasible plan. Durations include graph and service execution. A correctly diagnosed infeasible scenario counts as a completed analysis. The MCP client/server protocol check and transient service recovery run in the backend test suite.

## Recorded scenario run

Fixture seed 731 produced 12 passing cases and 12 completed analyses. HiGHS proved optimal allocations in six cases. Four cases were infeasible and two required no purchase. Independent checks recorded zero violations across returned baseline and optimized plans. The workflow trace recorded 60 internal service attempts with zero failures. Mean elapsed time was 9.89 ms and median elapsed time was 7.36 ms in one local Cloud run. Those timings are implementation observations for this dataset and machine.

| Scenario | Expected finding | Solver | Baseline landed cost | Optimized landed cost |
| --- | --- | --- | ---: | ---: |
| Supplier Disruption | Delayed shipment, projected stockout, and production exposure | Optimal | $6,783 | $6,609 |
| Unexpected Demand Surge | Eligible capacity and budget lower bound conflict with demand | Infeasible | — | — |
| Procurement Budget Reduction | Landed cost lower bound exceeds the reduced budget | Infeasible | — | — |
| Critical Material Shortage | No qualified source can meet the one-day effective deadline | Infeasible | — | — |
| Excess Inventory | Stock covers modeled requirements and exceeds the excess threshold | No purchase required | $0 | $0 |
| Supplier Concentration | Incumbent historical share exceeds the policy threshold | Optimal | $7,200 | $7,138 |
| Supplier Price Increase | Higher incumbent quote receives an observed scenario flag | Optimal | $6,783 | $6,609 |
| Alternative Landed Cost | Lower landed-cost eligible supplier appears in the plan | Optimal | $6,657 | $6,471 |
| Low Price, Unreliable Delivery | Low bidder is screened out under the on-time policy | Optimal | $6,783 | $6,609 |
| Minimum Order Conflict | Eligible windows and minimum quantities conflict with the capacity cap | Infeasible | — | — |
| Production Material Shortage | Available stock cannot cover the work order | Optimal | $7,350 | $7,230 |
| Healthy Procurement | Stock covers the planning horizon and production allocation | No purchase required | $0 | $0 |

In the primary scenario, 106 units are on hand, and the modeled stockout is January 7, 2026. The recommended plan uses two suppliers for 303 units. Landed savings versus the feasible reliability-prioritized baseline were $174, or 2.57%. Including modeled holding cost, the objective decreased by $176.61. These differences compare synthetic scenarios under the same mandatory constraints and do not represent customer savings.

## Forecast backtest

All scenarios use the same 365-day historical series for the primary SKU. The method selection evaluates eight rolling seven-day windows, totaling 56 held-out daily observations per method. Scenarios share those observations. Each scenario applies its multiplier after fitting and testing.

| Candidate | Daily MAE | WAPE |
| --- | ---: | ---: |
| Moving average | 4.28 units | 34.00% |
| Exponential smoothing | 4.13 units | 32.81% |
| Seasonal naive | 3.00 units | 23.83% |

The selected seasonal naive model estimates 132 units over seven days, 577 over 30 days, and 1,693 over 90 days in the primary scenario. These are point projections with the scenario demand adjustment. The evaluation does not generalize to other SKUs, live disruptions, supplier markets, or customer ERP data. Workload limits, concurrency and end-to-end latency also need production validation with customer-specific data and deployment conditions.
