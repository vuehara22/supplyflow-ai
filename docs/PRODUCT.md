# Product brief

SupplyFlow AI is a procurement decision workspace for industrial operators. It combines demand, inventory, supplier performance, delivery commitments, and purchasing controls to recommend reviewable actions when material availability is at risk. The prototype uses reproducible synthetic data.

## Problem and customer profile

Mid-market and enterprise manufacturers often maintain stock, demand, and purchasing in different systems. A buyer may check an ERP report for open orders, reconcile consumption in a spreadsheet, call a planner about production urgency, and look for a supplier quote in an inbox. Decisions lose their context as they move between teams. A delayed part can change the feasible supplier set within hours.

Initial discovery should focus on US industrial manufacturers, automotive component suppliers, and industrial equipment businesses with two or more sites, recurring schedule changes, and alternate sources for at least some critical materials. Wholesale distribution, construction, food manufacturing, electronics, and process industries are adjacent hypotheses. Product qualification should account for the quality and traceability requirements of the industry.

| Persona | Job to be done | Purchasing trigger | Pilot measure |
| --- | --- | --- | --- |
| Chief Operating Officer | Protect the production schedule when a supplier slips | Repeated line interruptions and premium freight | Time to identify exposure and produce a reviewed action |
| Chief Procurement Officer | Apply sourcing and approval rules consistently | Expedited spend or supplier concentration exceeds tolerance | Approved-supplier and concentration policy compliance |
| Supply Chain Director | Align material replenishment to revised demand | Forecast errors rise after a schedule or product mix change | Forecast error and shortage detection against a lookback set |
| Procurement Manager | Compare delivered cost, timing, and order constraints | Quote comparisons rely on spreadsheets or informal knowledge | Time to compare offers and document a recommendation |
| Chief Financial Officer | Review budget impact and approval evidence | Rising emergency spend or inventory carrying cost | Landed cost versus the policy-compliant baseline |
| Chief Technology Officer | Integrate procurement signals with controlled access | ERP consolidation or new data governance requirements | Data freshness, source coverage, and integration exceptions |

## Workflow and positioning

In the current workflow, planners and buyers reconcile demand, inventory, and supplier commitments manually, then circulate a proposed order for review. SupplyFlow AI consolidates those signals into one scenario, generates a forecast and stockout projection, screens alternatives, calculates a constrained plan, and presents supporting evidence to a buyer or approver.

The hypothesis is that a dedicated decision layer can shorten the time from disruption signal to reviewable action while complementing the system of record. A second hypothesis is that constraint-based buying recommendations can outperform a policy-compliant priority baseline on landed cost when multiple eligible offers exist. The product combines these capabilities with a visible execution trace and human approval. Competitive differentiation and willingness to pay require customer discovery.

## MVP scope

- Synthetic material, purchasing, supplier, and production data.
- Deterministic analysis with LangGraph, forecasting, inventory exposure, supplier comparison, and constrained optimization.
- Scenario simulation, draft approval, synthetic order export, policy retrieval, and a trace for review.
- Read-side ERP boundaries and an MCP interface for supported synthetic tools.

Live ERP writes, automated supplier contact, autonomous purchasing, enterprise identity, and verified regulatory compliance are outside the MVP. The team trades richer uncertainty models for transparent backtesting, and models material scenarios independently so users can inspect the constraints directly. Cross-material budget allocation and site-wide network optimization are future additions.

## Discovery and pilot

Interview operations, sourcing, finance, and IT together. Ask for recent disruption timelines and exception examples with identifying information removed. Identify the first signal, the time to a decision, which records disagree, and how many alternatives are typically available. Determine which requirements are mandatory and who can authorize exceptions. Confirm ERP export availability, reliability measures, approval roles, and the minimum evidence required to adopt a recommendation.

Run a four-to-six-week shadow pilot using a jointly scoped, read-only dataset. Start with a small set of critical SKUs and one site. Replay historical disruptions before testing live read-only recommendations against business-as-usual decisions. Record rejected recommendations and their reason codes. The following targets are proposed acceptance criteria to agree with the buyer.

- Review every accepted recommendation for mandatory constraints, with zero unresolved violations.
- Compare forecasts with a naïve baseline on held-out demand using MAE and WAPE where applicable.
- Compare landed costs only when both baseline and alternative satisfy the same constraints.
- Demonstrate measurable improvement in median time to produce a reviewable action, with a target set after baseline measurement.
- Trace material recommendations to source dates, assumptions, solver status, and approval history.
- Walk through at least one infeasible scenario and confirm that it produces a diagnostic and withholds the order draft.

Production work would add enterprise identity, configured approval roles, read-only ERP ingestion, durable background execution, data-quality monitoring, and customer-specific policy configuration. Consider live write integration only after the decision workflow and control boundaries are independently accepted.
