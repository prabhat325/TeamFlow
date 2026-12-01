# Technical Architecture & File Structure: TeamFlow

## 1. Recommended Tech Stack
* **Language:** Python 3.11+
* **Orchestration:** `asyncio` + LangGraph (or lightweight custom async DAG runner for full transparency and low overhead)
* **Data Validation & Schemas:** Pydantic v2
* **LLM Provider:** OpenAI API / Google Gemini API (configurable via `.env`)
* **API & Demo Interface:** FastAPI (optional backend), lightweight HTML/CSS/JS frontend, and CLI via `main.py`
* **Testing & Benchmarking:** `pytest` + custom benchmark runner exporting JSON/CSV/Markdown reports.

---

## 2. Execution Topologies

### A. Single-Agent Baseline
```mermaid
graph LR
    Input[Exception Case] --> SA[Single Generalist Agent]
    SA <--> Tools[(5 Simulated Tools)]
    SA --> Output[Final Recommendation]
```

### B. Multi-Agent Sequential
```mermaid
graph LR
    Input[Exception Case] --> OA[Order Analyst]
    OA --> SA[Shipping Analyst]
    SA --> PC[Policy Checker]
    PC --> RR[Resolution Reviewer]
    RR --> Output[Final Recommendation]
```

### C. Multi-Agent Hybrid (Advanced #1 - Fan-Out / Fan-In)
```mermaid
graph TD
    Input[Exception Case] --> Intake[Stage 1: Order Intake]
    Intake --> OA_Sub[Payment & Inventory Check]
    Intake --> SA[Shipping Analyst]
    Intake --> PC[Policy Checker]
    OA_Sub --> Barrier((Sync Barrier))
    SA --> Barrier
    PC --> Barrier
    Barrier --> RR[Stage 3: Resolution Reviewer]
    RR --> Output[Final Recommendation]
```

---

## 3. Complete Project File Structure

```text
teamflow/
├── docs/
│   ├── prd.md                        # Product requirements & scope (Basic + Hybrid workflow)
│   ├── design.md                     # Agent roles, hand-off schemas & demo UX/CLI design
│   ├── architecture.md               # System architecture, dependency graph & execution modes
│   ├── task.md                       # Phased implementation roadmap & checklist
│   ├── benchmark_report.md           # Single-agent vs. multi-agent trade-offs, latency & cost report
│   └── diagrams/
│       └── workflow_diagram.mmd      # Mermaid diagrams for single, sequential, parallel & hybrid flows
│
├── data/
│   ├── mock_db.json                  # Simulated orders, shipments, inventory, payments & return policies
│   └── test_cases.json               # Order-exception scenarios (straightforward, multi-check, edge cases)
│
├── src/
│   ├── __init__.py
│   ├── config.py                     # Model config, API keys, timeouts & token pricing constants
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── state.py                  # Shared state / structured hand-off format preserving order IDs & evidence
│   │   ├── tool_outputs.py           # Pydantic models for simulated tool responses
│   │   └── resolution.py             # Final recommendation schema (decision, evidence, unresolved_conditions)
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── mock_store.py             # Read-only loader for mock_db.json (no real refunds/account mutations)
│   │   ├── order_tools.py            # get_order_details(), get_payment_record()
│   │   ├── shipping_tools.py         # get_shipment_status(), get_delivery_proof()
│   │   ├── inventory_tools.py        # check_inventory_availability()
│   │   └── policy_tools.py           # get_return_policy(), check_eligibility_rules()
│   │
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── prompts.py                # System prompts for the baseline agent & all specialist roles
│   │   ├── single_agent.py           # Baseline: 1 agent handling the full workflow with all tools
│   │   ├── order_analyst.py          # Specialist: order & payment verification
│   │   ├── shipping_analyst.py       # Specialist: shipment tracking & delivery status
│   │   ├── policy_checker.py         # Specialist: return policy & inventory eligibility checks
│   │   └── resolution_reviewer.py    # Specialist: final synthesis, evidence mapping & unresolved flags
│   │
│   ├── workflows/
│   │   ├── __init__.py
│   │   ├── single_workflow.py        # Baseline single-agent execution
│   │   ├── sequential_workflow.py    # Multi-agent sequential chain for dependent steps
│   │   ├── parallel_workflow.py      # Multi-agent concurrent execution for independent checks
│   │   └── hybrid_workflow.py        # Advanced #1: parallel fan-out -> barrier wait -> final resolution
│   │
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── metrics.py                # Tracks latency, token usage, tool call count & estimated cost
│   │   ├── evaluator.py              # Scores accuracy, completeness & hand-off integrity
│   │   └── benchmark_runner.py       # Runs test_cases.json across all 4 workflows & exports metrics
│   │
│   └── api/                          # Optional FastAPI backend for interactive demo
│       ├── __init__.py
│       ├── main.py                   # FastAPI entrypoint
│       └── routes.py                 # Endpoints: /run, /compare, /traces
│
├── frontend/                         # Optional lightweight UI to compare architectures & inspect traces
│   ├── index.html
│   ├── styles.css
│   └── app.js
│
├── tests/
│   ├── test_tools.py                 # Unit tests for simulated tools & mock data lookups
│   ├── test_schemas.py               # Validation tests for shared state & hand-off contracts
│   ├── test_workflows.py             # End-to-end tests across single, sequential, parallel & hybrid modes
│   └── test_hybrid_sync.py           # Verifies hybrid barrier waits for all required parallel outputs
│
├── outputs/
│   ├── traces/                       # Saved JSON execution traces per case & workflow mode
│   └── benchmark_results.json        # Raw comparison data feeding docs/benchmark_report.md
│
├── main.py                           # CLI entrypoint to run single cases or side-by-side comparisons
├── requirements.txt                  # Dependencies (langgraph, langchain, pydantic, fastapi, pytest)
├── .env.example                      # Environment variable template (API keys, model names)
├── .gitignore
└── README.md                         # Setup guide, demo commands & architecture overview
```

### Key Directory Responsibilities
* **`docs/`**: Holds the four planning docs (`prd.md`, `design.md`, `architecture.md`, `task.md`), workflow diagrams, and the final benchmark report required for submission.
* **`data/` & `src/tools/`**: Houses the read-only mock dataset and simulated tools covering orders, shipments, return policies, inventory, and payment records without executing real account changes.
* **`src/schemas/`**: Enforces structured hand-offs so `order_id`, tool evidence, and `unresolved_conditions` are never dropped between specialist agents.
* **`src/agents/` & `src/workflows/`**: Separates agent role logic from orchestration so the same specialist agents can be tested cleanly across sequential, parallel, and hybrid execution graphs against the single-agent baseline.
* **`src/evaluation/` & `outputs/`**: Automates apples-to-apples benchmarking (task success, latency, token usage, tool calls) and saves auditable execution traces.