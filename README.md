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
