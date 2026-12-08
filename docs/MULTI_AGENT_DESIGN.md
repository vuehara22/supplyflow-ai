# Multi-agent design

The executable LangGraph StateGraph uses seven deterministic agent roles. The supervisor initializes and validates the run. The typed state has a single writer per computed field and reducers for trace, error, and message collections.

```mermaid
stateDiagram-v2
    [*] --> Initialize
    Initialize --> Forecast
    Initialize --> Sourcing
    Forecast --> CheckInputs
    Sourcing --> CheckInputs
    CheckInputs --> Inventory: inputs available
    CheckInputs --> Finalize: upstream error
    Inventory --> Risk: buffers calculated
    Inventory --> Finalize: error
    Risk --> Optimization: evidence collected
    Risk --> Finalize: error
    Optimization --> Planning: feasible
    Optimization --> Finalize: infeasible or failed
    Planning --> Finalize
    Finalize --> [*]
```

Forecasting and sourcing run in parallel. The join waits for their outputs before inventory and risk calculations. Planning runs on the feasible branch. The final supervisor validates consistency and preserves required reviews.

Timeout and connection errors can trigger up to three attempts. Other errors terminate the affected branch. Graph recursion is bounded. Completed and failed runs can be persisted at the API boundary. Per-node durable checkpointing and crash resume require a checkpointer and replay-safe node contracts. Each trace records measured timing, attempts, and routing with concise summaries of calculated service outcomes. The default workflow uses no LLM.
