TeamFlow 🤖

When One Agent Is Not Enough

An AI-powered Multi-Agent Order Exception Decision-Support System

TeamFlow is an intelligent order-exception decision-support system designed to investigate complex e-commerce order issues using AI agents.

The project explores whether multiple specialized AI agents can solve complex order-exception cases more effectively than a single general-purpose agent.

It implements and compares four execution architectures:

- Single-Agent Workflow
- Sequential Multi-Agent Workflow
- Parallel Multi-Agent Workflow
- Hybrid Multi-Agent Workflow

The system uses simulated e-commerce data and tools to investigate order details, payment records, shipment status, inventory availability, and return policies before generating an evidence-based resolution recommendation.

---

🎯 Problem Statement

An online retailer receives complex order-exception cases that may require checking multiple sources of information before reaching a resolution.

For example:

- A customer reports that their order has not arrived.
- The shipment status indicates a delivery delay.
- The product may be unavailable in inventory.
- The customer requests a refund or replacement.

A single agent can attempt to handle the entire workflow, but its context and responsibilities increase with every task.

TeamFlow addresses this challenge by introducing specialized agents and comparing their performance against a single-agent baseline.

Core Objective: Determine when a single agent is sufficient, when multiple agents are beneficial, and whether hybrid orchestration improves overall performance enough to justify its coordination overhead.

---

✨ Key Features

1. Single-Agent Baseline

- One agent handles the complete order-exception workflow.
- Has access to all simulated tools.
- Collects evidence and generates a final recommendation.
- Acts as the baseline for performance comparison.

2. Multi-Agent Architecture

The system divides responsibilities among specialized agents.

Agent| Responsibility
Order Analyst| Verifies order details and payment records
Shipping Analyst| Checks shipment tracking and delivery proof
Policy Checker| Evaluates return policies and eligibility rules
Resolution Reviewer| Combines findings and generates the final recommendation

3. Multiple Execution Strategies

Sequential Execution

- Agents execute one after another.
- Used when later tasks depend on earlier findings.

Parallel Execution

- Independent agents execute concurrently.
- Reduces unnecessary waiting time.

Hybrid Execution

- Independent checks run concurrently.
- A synchronization barrier waits for all required outputs.
- The resolution reviewer processes the collected evidence.
- Final recommendations are generated after the required checks are complete.

4. Structured Shared State

- Maintains order identifiers throughout execution.
- Preserves agent findings and tool outputs.
- Supports structured hand-offs between agents.
- Tracks evidence and unresolved conditions.

5. Reliability and Verification

- Identifies missing information.
- Handles conflicting agent conclusions.
- Validates the final recommendation.
- Maintains traceable execution records.

6. Benchmarking and Evaluation

Compares all four workflows using:

- Task success rate
- Recommendation accuracy
- Execution latency
- Token consumption
- Tool call count
- Estimated API cost
- Hand-off integrity
- Coordination overhead

---

🏗️ System Architecture

flowchart TD
    A[User / Order Input] --> B[Main Entry Point]
    B --> C{Workflow Selection}

    C --> D[Single-Agent Workflow]
    C --> E[Sequential Workflow]
    C --> F[Parallel Workflow]
    C --> G[Hybrid Workflow]

    D --> H[Single Agent]

    E --> I[Order Analyst]
    I --> J[Shipping Analyst]
    J --> K[Policy Checker]
    K --> L[Resolution Reviewer]

    F --> M[Order Analyst]
    F --> N[Shipping Analyst]
    F --> O[Policy Checker]

    M --> P[Shared State]
    N --> P
    O --> P

    G --> Q[Parallel Fan-Out]
    Q --> R[Order Analyst]
    Q --> S[Shipping Analyst]
    Q --> T[Policy Checker]

    R --> U[Barrier Synchronization]
    S --> U
    T --> U

    U --> V[Resolution Reviewer]

    H --> W[Final Recommendation]
    L --> W
    P --> W
    V --> W

    W --> X[Evaluation and Benchmarking]
    X --> Y[Results and Execution Traces]

---

📂 Project Structure

teamflow/
│
├── docs/
│   ├── prd.md
│   ├── design.md
│   ├── architecture.md
│   ├── task.md
│   ├── benchmark_report.md
│   └── diagrams/
│       └── workflow_diagram.mmd
│
├── data/
│   ├── mock_db.json
│   └── test_cases.json
│
├── src/
│   ├── __init__.py
│   ├── config.py
│   │
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── state.py
│   │   ├── tool_outputs.py
│   │   └── resolution.py
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── mock_store.py
│   │   ├── order_tools.py
│   │   ├── shipping_tools.py
│   │   ├── inventory_tools.py
│   │   └── policy_tools.py
│   │
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── prompts.py
│   │   ├── single_agent.py
│   │   ├── order_analyst.py
│   │   ├── shipping_analyst.py
│   │   ├── policy_checker.py
│   │   └── resolution_reviewer.py
│   │
│   ├── workflows/
│   │   ├── __init__.py
│   │   ├── single_workflow.py
│   │   ├── sequential_workflow.py
│   │   ├── parallel_workflow.py
│   │   └── hybrid_workflow.py
│   │
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── metrics.py
│   │   ├── evaluator.py
│   │   └── benchmark_runner.py
│   │
│   └── api/
│       ├── __init__.py
│       ├── main.py
│       ├── routers/
│       │   └── workflows.py
│       └── services/
│           └── agent_service.py
│
├── frontend/
│   ├── landing.html
│   ├── userdashboard.html
│   ├── ticketandagentrunner.html
│   ├── comparisonmetrics.html
│   └── app.js
│
├── tests/
│   ├── test_tools.py
│   ├── test_schemas.py
│   ├── test_workflows.py
│   └── test_hybrid_sync.py
│
├── outputs/
│   ├── traces/
│   └── benchmark_results.json
│
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md

---

🔄 Workflow Execution

Single-Agent Workflow

One general-purpose agent performs all required checks using available tools and produces the final recommendation.

Sequential Multi-Agent Workflow

Agents execute in a dependent sequence, passing their findings to the next agent.

Parallel Multi-Agent Workflow

Independent agents perform their respective checks simultaneously, and their findings are collected for final resolution.

Hybrid Multi-Agent Workflow

The hybrid architecture combines parallel and sequential execution.

1. Receive the order-exception request.
2. Start independent investigations concurrently.
3. Wait for all required investigations using a synchronization barrier.
4. Pass the collected findings to the Resolution Reviewer.
5. Generate the final recommendation.

---

🛠️ Simulated Tools

TeamFlow uses simulated tools backed by "data/mock_db.json".

Tool| Function
Order Tools| Retrieve order details and payment records
Shipping Tools| Retrieve shipment status and delivery proof
Inventory Tools| Check product availability
Policy Tools| Retrieve return policies and evaluate eligibility

All tools are read-only and operate on simulated data.

No real refunds, account changes, or order modifications are performed.

---

📊 Performance Benchmarking

One of the primary objectives of TeamFlow is to measure whether multi-agent collaboration provides actual benefits.

The benchmark runner executes the same test scenarios across all four architectures.

Metric| Description
Task Success Rate| Percentage of successfully resolved cases
Accuracy| Correctness of the final recommendation
Latency| Total workflow execution time
Token Usage| Total tokens consumed
Tool Calls| Number of simulated tool invocations
Estimated Cost| Estimated LLM API cost
Hand-off Integrity| Correctness of information passed between agents
Coordination Overhead| Additional cost of multi-agent orchestration

The benchmark results are exported to "outputs/benchmark_results.json" and documented in "docs/benchmark_report.md".

---

🧪 Test Scenarios

The project includes different types of order-exception cases.

Straightforward Cases

- Normal order with successful delivery.
- Delayed shipment with an available product.

Multi-Check Cases

- Delayed delivery with a replacement request.
- Refund request requiring shipment and policy verification.
- Payment and delivery information requiring cross-verification.

Edge Cases

- Missing shipment information.
- Conflicting tool outputs.
- Product unavailable for replacement.
- Refund request outside the return period.
- Tool timeout or simulated failure.

These cases help evaluate the reliability and limitations of each architecture.

---

🛠️ Technology Stack

Component| Technology
Programming Language| Python
Agent Framework| LangChain
Workflow Orchestration| LangGraph
Data Validation| Pydantic
Backend API| FastAPI
Frontend| HTML, CSS, JavaScript
Data Storage| JSON-based simulated database
Testing| Pytest
Benchmarking| Python
Version Control| Git and GitHub

---

🚀 Getting Started

1. Clone the Repository

git clone <repository-url>
cd teamflow

2. Create a Virtual Environment

python -m venv venv

Activate it:

Windows

venv\Scripts\activate

Linux / macOS

source venv/bin/activate

3. Install Dependencies

pip install -r requirements.txt

4. Configure Environment Variables

Create a ".env" file using ".env.example".

Add the required API credentials and model configuration.

5. Run the Project

Start the CLI entry point:

python main.py --order-id ORD-1001 --description "Headphones box arrived crushed." --mode hybrid

Start the FastAPI backend + Web UI (served at http://127.0.0.1:8000):

uvicorn src.api.main:app --reload

Run the tests:

python -m pytest -v

---

📈 Expected Outcomes

- Working single-agent baseline.
- Working sequential, parallel, and hybrid multi-agent workflows.
- Reliable structured communication between agents.
- Evidence-based final recommendations.
- Handling of conflicting outputs and simulated tool failures.
- Comparative benchmark report.
- Traceable execution history.
- Interactive frontend for demonstrating and comparing architectures.

---

🔮 Future Scope

- More specialized agents for complex order investigations.
- Improved agent coordination and conflict resolution.
- Advanced workflow visualization.
- Better failure recovery and timeout handling.
- Support for additional simulated business scenarios.
- Optimization of token usage and execution latency.

---

📜 Safety and Limitations

TeamFlow is an experimental AI decision-support prototype.

- Uses simulated e-commerce data.
- Uses read-only simulated tools.
- Does not execute real refunds.
- Does not modify customer accounts.
- Does not perform real order operations.

All recommendations are generated for demonstration and evaluation purposes.

---

💡 Core Idea

One agent can handle a task. Multiple agents can divide the responsibility. But collaboration is only worthwhile when the improvement in reliability, accuracy, or efficiency justifies the additional coordination cost.

TeamFlow aims to demonstrate exactly when and why that trade-off matters.
