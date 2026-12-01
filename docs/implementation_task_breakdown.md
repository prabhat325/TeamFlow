# Implementation Roadmap & Task Breakdown: TeamFlow

## Phase 1: Project Setup & Simulated Data Layer
- [ ] **1.1 Repository Initialization:** Set up Python virtual environment, `requirements.txt`, `.env.example`, and folder structure per `architecture.md`.
- [ ] **1.2 Mock Database (`data/mock_db.json`):** Create 5–8 realistic order-exception scenarios (e.g., lost package, damaged item, expired return window, out-of-stock replacement, disputed payment).
- [ ] **1.3 Ground-Truth Test Cases (`data/test_cases.json`):** Define expected decisions and required evidence for each scenario to enable automated accuracy scoring.
- [ ] **1.4 Simulated Tools (`src/tools/`):** Implement `get_order`, `get_payment_record`, `check_inventory`, `get_shipment_status`, and `check_return_policy` with deterministic JSON returns and call-logging wrappers.

## Phase 2: Shared State, Schemas & Single-Agent Baseline
- [ ] **2.1 State & Output Schemas (`src/schemas/`):** Define `CaseState`, specialist finding models, `FinalRecommendation`, and `ExecutionMetrics` using Pydantic.
- [ ] **2.2 Base Agent & Telemetry (`src/agents/base_agent.py`, `src/utils/`):** Build a reusable LLM wrapper that automatically records latency, prompt/completion tokens, and tool call counts.
- [ ] **2.3 Single-Agent Baseline (`src/agents/single_agent.py`, `src/workflows/single_workflow.py`):** Implement the generalist agent with access to all 5 tools and verify it produces valid `FinalRecommendation` outputs.

## Phase 3: Multi-Agent Specialists (Sequential & Parallel)
- [ ] **3.1 Specialist Agents (`src/agents/`):** Implement `order_analyst.py`, `shipping_analyst.py`, `policy_checker.py`, and `resolution_reviewer.py` with focused system prompts and scoped tools.
- [ ] **3.2 Sequential Workflow (`src/workflows/sequential_workflow.py`):** Chain the 4 specialists sequentially, passing and updating `CaseState` at each step.
- [ ] **3.3 Parallel Workflow (`src/workflows/parallel_workflow.py`):** Implement `asyncio.gather()` to run independent investigative agents concurrently before handing off to the Resolution Reviewer.

## Phase 4: Hybrid Workflow (Advanced Functionality #1)
- [ ] **4.1 Hybrid Orchestrator (`src/workflows/hybrid_workflow.py`):**
  - Stage 1: Run Order Intake sequentially to extract `tracking_id`, `sku`, and `category`.
  - Stage 2: Fan-out `Shipping Analyst`, `Policy Checker`, and `Payment/Inventory` checks concurrently.
  - Stage 3: Implement synchronization barrier waiting for all Stage 2 tasks to populate `CaseState`.
  - Stage 4: Invoke `Resolution Reviewer` to produce the final recommendation with supporting evidence and unresolved conditions.
- [ ] **4.2 Traceability Verification:** Confirm that `order_id` and raw tool outputs are preserved cleanly across all hand-offs.

## Phase 5: Benchmarking, Testing & Submission Prep
- [ ] **5.1 Unit & Integration Tests (`tests/`):** Write tests for tools, Pydantic state hand-offs, and all 4 workflows.
- [ ] **5.2 Benchmark Runner (`benchmarks/run_benchmarks.py`):** Run all test cases across Single-Agent, Sequential, Parallel, and Hybrid workflows.
- [ ] **5.3 Benchmark Report (`benchmarks/report_generator.py`):** Generate a comparison report detailing task accuracy, latency, token usage, tool calls, and architecture trade-offs.
- [ ] **5.4 Interactive Demo (`main.py` & `README.md`):** Create a clean CLI demo showing side-by-side execution traces and finalize documentation.