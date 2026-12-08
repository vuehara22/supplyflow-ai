# Procurement optimization

The solver builds a mixed-integer linear program with SciPy's HiGHS interface. Each eligible supplier has an integer order quantity `q` and a binary order switch `y`. All line and budget calculations use whole cents. Fractional-cent budget input is rounded down to keep the budget conservative.

## Eligibility and objective

An offer must be from an approved supplier and satisfy the minimum 80% on-time delivery and 96% quality rates. An offer also needs available capacity at least as large as its minimum order. Emergency offers only enter the model when the scenario explicitly enables them. The effective delivery deadline is the earlier of the requested deadline and the projected stockout day.

Each unit contributes its quoted unit price, transportation cost, and any emergency premium to landed cost. The objective minimizes landed cost plus estimated holding through the planning horizon. The holding coefficient equals landed cost multiplied by the annual carrying rate and calendar days from delivery to the planning horizon, divided by 365. This approximation does not model daily consumption or storage tiers.

A buyer can reweight supplier comparisons across cost, lead time, reliability, quality, capacity, payment terms, and historical concentration. The displayed score is separate from solver eligibility and the cost objective. A change in ranking cannot override a hard constraint.

## Hard constraints

| Constraint | Model |
| --- | --- |
| Required delivery | Total accepted units delivered by the effective deadline meet or exceed the calculated buy requirement. |
| Minimum order | Each supplier's quantity is at least its minimum quantity when its order switch is active. |
| Capacity | Each supplier's quantity cannot exceed available capacity and is zero when its order switch is inactive. |
| Budget | Total landed cents cannot exceed the scenario budget. The estimate for holding is reported separately. |
| Concentration | Each supplier's share of the recommended quantity cannot exceed 75%. Historical concentration is reported as a distinct risk. |
| Approval and service | Unapproved and below-policy suppliers are excluded. |

The reference plan uses the same restrictions and favors better on-time delivery. Cost comparisons therefore measure the modeled impact of buying preferences under identical procurement constraints. The purchase recommendation is independently checked for every constraint before the workflow can request human review. Any diagnostic solve that removes a constraint is used solely to explain infeasibility. The solver never returns the diagnostic allocation.

Each solve is limited to two seconds. A result can be proven optimal, feasible within the limit, proven infeasible, a solver limit without a verified allocation, a solver error, or a case where the available inventory makes purchases unnecessary.

## Primary scenario result

| Metric | Result |
| --- | ---: |
| Required quantity | 303 |
| Reference landed cost | $6,783.00 |
| Optimized landed cost | $6,609.00 |
| Landed cost savings | $174.00 |
| Optimized modeled holding cost | $67.32 |
| Budget | $7,200.00 |

HiGHS proved the optimum under the modeled objective. The recommended lines split 123 units to Atlas Creek Components and 180 units to Clearfork Industrial. Both suppliers meet the six-day effective delivery deadline. The workflow requires human review because the landed total exceeds the configured $5,000 threshold.

## Synthetic scenario expectations

| Scenario | Expected finding |
| --- | --- |
| Supplier Disruption | Delayed open order, projected stockout, and a verified split buy. |
| Unexpected Demand Surge | The 65% demand uplift produces a requirement above qualified capacity and budget. |
| Procurement Budget Reduction | The $2,500 budget is below the minimum landed-cost bound. |
| Critical Material Shortage | Four units on hand result in a projected day-one stockout before a qualified supplier can deliver. |
| Excess Inventory | Excess coverage is detected and no purchase is required. |
| Supplier Concentration | 82% historical reliance is observed and the planned allocation respects the 75% share cap. |
| Supplier Price Increase | The configured 40% increase is reflected in the incumbent quote and risk finding. |
| Alternative Landed Cost | Freight-inclusive optimization uses the cheaper qualified offer without ignoring delivery and capacity. |
| Low Price, Unreliable Delivery | The cheapest approved quote fails the quality and reliability controls. |
| Minimum Order Conflict | A 25-unit capacity limit places the regular qualifying suppliers below their MOQs. |
| Production Material Shortage | The work order exceeds on-hand stock and the optimized plan covers the shortage. |
| Healthy Procurement | No near-term risk finding and no purchase requirement. |

The optimizer covers one material and one destination per scenario. It does not plan a multi-SKU portfolio, consolidate lanes, transfer inventory between warehouses, or place an order.
