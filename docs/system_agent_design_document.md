# System & Agent Design Document: TeamFlow

## 1. Agent Role Definitions

To prevent context bloat and ensure clear accountability, the multi-agent system is divided into four specialist roles:

| Agent Role | Responsibility | Assigned Tools | Input Dependencies |
| :--- | :--- | :--- | :--- |
| **1. Order Analyst** | Validates the order, extracts line items, customer tier, purchase date, payment status, and inventory availability for replacements. | `get_order`, `get_payment_record`, `check_inventory` | `order_id`, `issue_description` |
| **2. Shipping Analyst** | Investigates carrier tracking, delivery confirmation, transit delays, or damaged-in-transit flags. | `get_shipment_status` | `order_id` (or `tracking_id` from Order Analyst) |
| **3. Policy Checker** | Evaluates return windows, item eligibility (e.g., final sale, electronics), and refund/replacement rules based on order metadata. | `check_return_policy` | `order_category`, `purchase_date`, `issue_type` |
| **4. Resolution Reviewer** | Synthesizes all specialist reports, identifies any unresolved conditions, and produces the final auditable recommendation. | *None (Reasoning only)* | Outputs from Order, Shipping, and Policy agents |

*(Note: The **Single-Agent Baseline** has access to all 5 tools and performs all 4 roles within a single prompt/loop.)*

---

## 2. Shared State & Structured Hand-off Schema

Agents communicate exclusively through a shared, strongly-typed `CaseState` object (implemented via Pydantic). This guarantees that `order_id` and raw tool evidence are never dropped or hallucinated during hand-offs.

```json
{
  "case_id": "CASE-2026-001",
  "order_id": "ORD-99421",
  "customer_issue": "Package marked delivered 3 days ago, but customer never received it. Requests replacement.",
  "order_findings": {
    "status": "completed",
    "order_valid": true,
    "payment_status": "PAID",
    "items": [{"sku": "ELEC-402", "qty": 1, "in_stock": true}],
    "raw_tool_outputs": ["..."]
  },
  "shipping_findings": {
    "status": "completed",
    "carrier": "FastShip",
    "delivery_status": "DELIVERED_NO_SIGNATURE",
    "transit_exception": false,
    "raw_tool_outputs": ["..."]
  },
  "policy_findings": {
    "status": "completed",
    "eligible_for_replacement": true,
    "requires_police_report": false,
    "policy_notes": "Items under $200 without signature confirmation qualify for 1-time courtesy replacement.",
    "raw_tool_outputs": ["..."]
  },
  "final_recommendation": {
    "action": "APPROVE_REPLACEMENT",
    "confidence": "HIGH",
    "summary": "Order is paid, item is in stock, and policy permits a courtesy replacement for unsigned deliveries under $200.",
    "supporting_evidence": [
      "Order ORD-99421 paid ($149.99)",
      "Shipment marked DELIVERED_NO_SIGNATURE",
      "SKU ELEC-402 has 12 units in stock"
    ],
    "unresolved_conditions": [
      "Customer must confirm shipping address before reshipment."
    ]
  },
  "execution_trace": []
}
```

---

## 3. Simulated Tool Specifications

All tools read from local mock datasets (`data/mock_db.json`) and return deterministic JSON payloads:

1. `get_order(order_id: str)` -> Returns order items, total amount, purchase date, customer tier, and tracking ID.
2. `get_payment_record(order_id: str)` -> Returns payment method, settlement status (`PAID`, `PENDING`, `DISPUTED`), and chargeback flags.
3. `check_inventory(sku: str)` -> Returns current stock count and warehouse availability.
4. `get_shipment_status(tracking_id: str)` -> Returns carrier status, timestamps, delivery proof (signature/photo), and delay flags.
5. `check_return_policy(category: str, days_since_purchase: int, issue_type: str)` -> Returns eligibility rules, restocking fees, and required conditions.

---

## 4. Workflow Dependency Analysis

Understanding which tasks can run in parallel vs. sequentially is central to **TeamFlow**:

* **Dependent (Sequential):**
  * Fetching base order metadata (`get_order`) *must* happen first if `tracking_id`, `sku`, and `category` are not present in the raw customer ticket.
  * The **Resolution Reviewer** *must* wait until all investigative agents have completed their checks.
* **Independent (Parallel):**
  * Once base order metadata is known, **Shipping Analysis**, **Policy Checking**, **Inventory Check**, and **Payment Verification** do not depend on each other and can safely execute concurrently.

### Hybrid Workflow (Advanced Functionality #1)
1. **Stage 1 (Sequential Intake):** `Order Analyst` fetches the order record to extract `tracking_id`, `sku`, `category`, and `purchase_date`.
2. **Stage 2 (Parallel Fan-Out):** Concurrently execute:
   * `Shipping Analyst` (checks carrier status)
   * `Policy Checker` (checks return/replacement rules)
   * `Order Analyst (Sub-task)` or dedicated checks for `get_payment_record` & `check_inventory`
3. **Stage 3 (Synchronization Barrier / Fan-In):** Wait for all Stage 2 branches to write their findings to `CaseState`.
4. **Stage 4 (Sequential Resolution):** `Resolution Reviewer` reads the complete `CaseState` and generates the final recommendation.