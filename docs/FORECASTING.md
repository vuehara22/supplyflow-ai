# Demand forecasting and inventory exposure

SupplyFlow AI forecasts daily material demand from a deterministic synthetic ledger. The demo analyzes bearing assembly SF-1047 at Cleveland Central as of January 1, 2026. Each of the 100 fixture SKUs has 365 daily observations. The seeded generator introduces day-of-week patterns, noise, and a gradual bearing demand rise. Scenario demand changes scale the prospective forecast only.

## Models and selection

| Candidate | Calculation |
| --- | --- |
| Moving average | Repeat the mean of the last 28 observations for each future day. Use fewer observations if 28 are unavailable. |
| Exponential smoothing | Initialize the level with the first observation. Update the level as 0.22 × current demand + 0.78 × previous level. Repeat the final level. |
| Seasonal naive | Repeat the last seven daily observations, preserving weekday alignment. Include the candidate once at least 28 observations are available. |

Use up to eight rolling, nonoverlapping seven-day holdouts. At each origin, each candidate's fitting window ends immediately before the holdout. Select the lowest mean absolute error (MAE). Weighted absolute percentage error (WAPE) divides total absolute error by total observed demand and remains undefined when the denominator is zero. With a history too short for a holdout, the service uses a moving average and leaves backtest errors unset.

The service sums point forecasts over 7, 30 and 90 calendar days, then rounds up to whole units. The trend is the proportional change between the last two 28-day means, when the older mean is positive. Backtest errors measure the fit of the candidate models before the scenario uplift. They describe historical replay on one synthetic series. Because the same holdouts inform model selection, they should not be treated as an out-of-sample estimate of the selected model's production performance. The service supplies point estimates and uses no probabilistic confidence bounds.

## Inventory rules

- Days of inventory equal on-hand units divided by the seven-day projected average daily usage. Zero forecast usage leaves days of inventory undefined.
- The stockout date is the first projected day when cumulative demand exceeds on-hand stock. From the work-order deadline forward, the calculation takes the greater of forecast usage and the production commitment. It treats the work order as represented in the usage forecast and does not add its full quantity again.
- The safety-stock heuristic is the greater of the configured floor and the rounded-up product of 1.645, the trailing 56-day sample standard deviation, and the square root of supplier lead time. It approximates a service buffer under stable variance and independent daily errors. Industrial demand may violate both assumptions.
- The reorder point rounds up the sum of average daily projected demand multiplied by lead time and safety stock.
- The buy requirement covers projected usage and safety stock through the later of the 20-day planning horizon and the requested deadline, after subtracting on-hand inventory. The solver models the buy quantity as arriving before the earlier of projected stockout and the requested deadline.
- Excess stock is the on-hand balance above 90 days of projected usage plus safety stock. In the all-SKU overview, the estimate uses 90 days of trailing average usage and omits scenario-specific buffers.
- Annual carrying cost equals on-hand units multiplied by inventory unit value and the 24% fixture policy rate. ABC tiers use the 80% and 95% cumulative estimated annual usage value cutoffs.

The demo does not net open receipts into available stock. This protects against counting the delayed shipment, while potentially understating coverage where a trusted receipt would arrive first.

## Reproduced primary scenario

The weekly seasonal naive method achieved MAE **3.00 units** and WAPE **23.83%** across **56 held-out daily observations**. The scenario's 32% uplift produces **132**, **577**, and **1,693** units for 7, 30, and 90 days. January 7, 2026 is the first projected breach without additional supply. The committed production requirement exceeds on-hand inventory by 44 units.

Run the unit tests from the backend directory with `python -m pytest -q tests/test_engine.py`.
