# Product Requirements Document (PRD): TeamFlow

## 1. Executive Summary
**Project Name:** TeamFlow: When One Agent Is Not Enough  
**Domain:** E-Commerce Order-Exception Decision Support  
**Objective:** Build and evaluate an order-exception decision-support system that compares a **single-agent baseline** against a **multi-agent architecture** (supporting sequential, parallel, and hybrid execution). The system uses simulated tools to investigate complex order exceptions and produce auditable, evidence-backed resolution recommendations without executing real financial or account mutations.

---

## 2. Problem Statement
Online retailers frequently encounter complex order-exception cases (e.g., lost shipments, partial returns, out-of-stock replacements, payment discrepancies). Resolving a single case requires inspecting multiple data sources:
1. Order details
2. Shipment status
3. Return & refund policies
4. Inventory availability
5. Payment records

While a single LLM agent can attempt all steps sequentially, its context window grows bloated and its reasoning accuracy can degrade. Conversely, a multi-agent system divides responsibilities among specialists, but introduces coordination overhead, latency, and token costs. **TeamFlow** provides a controlled environment to measure whether multi-agent orchestration—specifically a **Hybrid Workflow**—justifies its overhead.

---

## 3. Scope of Implementation
This build implements **all Basic Functionalities** plus the **1st Advanced Functionality**:

### In-Scope
* **Single-Agent Baseline:** One generalist agent equipped with all simulated tools to handle the end-to-end workflow.
* **Multi-Agent System:** Four specialist roles (*Order Analyst*, *Shipping Analyst*, *Policy Checker*, and *Resolution Reviewer*).
* **Execution Modes:**
  * *Sequential Execution:* Dependent tasks run one after another.
  * *Parallel Execution:* Independent checks run concurrently.
  * *Hybrid Execution (Advanced #1):* Runs independent investigative checks concurrently (fan-out) and waits for all required outputs (fan-in/barrier) before invoking the final resolution step.
* **Shared State & Structured Hand-offs:** Typed schemas ensuring order IDs, tool outputs, and evidence are preserved across agents.
* **Final Recommendation Engine:** Structured output containing the recommended action, supporting tool evidence, and any unresolved conditions.
* **Simulated Toolset:** Mocked APIs/databases for Order, Shipping, Policy, Inventory, and Payment data (read-only/simulated; no real refunds).
* **Benchmarking & Evaluation:** Comparative metrics across Single-Agent, Sequential, Parallel, and Hybrid runs (latency, token usage, tool calls, and recommendation accuracy).

### Out-of-Scope (Future Iterations)
* Verifier/Critic agent loop (Advanced #2).
* Automated conflict resolution & retry/timeout fallback engines (Advanced #3).
* Real payment gateway or ERP integrations.

---

## 4. Functional Requirements

| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| **FR-01** | **Simulated Tool Suite** | Provide deterministic mock tools for `get_order`, `get_shipment_status`, `check_return_policy`, `check_inventory`, and `get_payment_record`. | P0 |
| **FR-02** | **Single-Agent Baseline** | A single agent that receives an exception ticket, calls necessary tools, and outputs a structured resolution. | P0 |
| **FR-03** | **Specialist Agents** | Implement 4 distinct agents with isolated prompts and scoped tool access: Order Analyst, Shipping Analyst, Policy Checker, and Resolution Reviewer. | P0 |
| **FR-04** | **Shared State / Hand-off** | Maintain a central typed state object (`CaseState`) that stores `order_id`, customer issue, individual agent findings, and raw tool outputs. | P0 |
| **FR-05** | **Sequential Orchestration** | Execute dependent steps in strict order (e.g., fetch order details before checking item-specific inventory or policy). | P0 |
| **FR-06** | **Parallel Orchestration** | Execute independent investigative agents concurrently using async execution. | P0 |
| **FR-07** | **Hybrid Workflow (Adv #1)** | Execute initial order intake sequentially, fan-out independent checks (Shipping, Policy, Inventory/Payment) in parallel, synchronize at a barrier, and run the Resolution Reviewer. | P0 |
| **FR-08** | **Structured Final Output** | Output a final recommendation including: `decision`, `justification`, `supporting_evidence`, and `unresolved_conditions`. | P0 |
| **FR-09** | **Execution Trace & Metrics** | Log execution time, token counts, tool calls, and agent hand-offs for every run to support benchmarking. | P1 |

---

## 5. Non-Functional Requirements
* **Determinism & Safety:** Simulated tools must never perform real-world mutations. Test cases must be reproducible.
* **Traceability:** Every recommendation must trace back to specific tool outputs stored in the shared state.
* **Modularity:** Agents, tools, and orchestration graphs must be decoupled so the same test cases can be run across all 4 architectures (Single, Sequential, Parallel, Hybrid) fairly.

---

## 6. Success Metrics (Aligned with Evaluation Focus)
1. **Task Success (25%):** Accuracy and completeness of recommendations against ground-truth test cases.
2. **Orchestration Design (20%):** Clear separation of roles and accurate dependency handling (parallel vs. sequential).
3. **Architecture Comparison (20%):** Fair, side-by-side benchmark data comparing Single-Agent, Sequential, Parallel, and Hybrid modes.
4. **Reliability (20%):** Consistent schema adherence and zero loss of order identifiers or evidence during hand-offs.
5. **Efficiency & Traceability (15%):** Clear measurement of latency, token usage, and auditable execution logs.