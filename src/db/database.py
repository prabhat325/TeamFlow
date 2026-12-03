"""SQLite persistence layer for TeamFlow."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from src.config import (
    DEFAULT_MOCK_DB_PATH,
    DEFAULT_SQLITE_DB_PATH,
    DEFAULT_TEST_CASES_PATH,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt_val = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_val.encode("utf-8"),
        100_000,
    ).hex()
    return f"{salt_val}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    if not stored_hash or "$" not in stored_hash:
        return False
    salt_val, _ = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt_val)
    return hmac.compare_digest(candidate, stored_hash)


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    email TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    password_hash TEXT,
    picture TEXT NOT NULL DEFAULT '',
    provider TEXT NOT NULL DEFAULT 'email',
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    customer_tier TEXT NOT NULL,
    order_date TEXT NOT NULL,
    status TEXT NOT NULL,
    total_amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD'
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    sku TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
    method TEXT NOT NULL,
    status TEXT NOT NULL,
    amount REAL NOT NULL,
    refunded_amount REAL NOT NULL DEFAULT 0.0,
    chargeback_open INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS shipments (
    shipment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
    carrier TEXT NOT NULL,
    tracking_number TEXT NOT NULL,
    status TEXT NOT NULL,
    shipped_date TEXT,
    estimated_delivery TEXT,
    delivered_date TEXT,
    last_location TEXT,
    delay_reason TEXT
);

CREATE TABLE IF NOT EXISTS delivery_proofs (
    shipment_id TEXT PRIMARY KEY REFERENCES shipments(shipment_id) ON DELETE CASCADE,
    signed_by TEXT,
    photo_verified INTEGER NOT NULL DEFAULT 0,
    delivery_location TEXT,
    timestamp TEXT,
    damage_noted INTEGER NOT NULL DEFAULT 0,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS inventory (
    sku TEXT PRIMARY KEY,
    in_stock INTEGER NOT NULL DEFAULT 0,
    available_quantity INTEGER NOT NULL DEFAULT 0,
    warehouse TEXT,
    restock_date TEXT
);

CREATE TABLE IF NOT EXISTS return_policies (
    category TEXT PRIMARY KEY,
    return_window_days INTEGER NOT NULL,
    restocking_fee_percent REAL NOT NULL DEFAULT 0.0,
    final_sale INTEGER NOT NULL DEFAULT 0,
    requires_unopened INTEGER NOT NULL DEFAULT 0,
    damaged_item_override INTEGER NOT NULL DEFAULT 0,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    claim_reason TEXT NOT NULL DEFAULT 'general_exception',
    case_description TEXT NOT NULL,
    expected_action TEXT,
    must_flag_unresolved INTEGER NOT NULL DEFAULT 0,
    is_custom INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    workflow_type TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    confidence REAL NOT NULL,
    summary TEXT NOT NULL,
    rationale TEXT NOT NULL,
    supporting_tool_outputs_json TEXT NOT NULL,
    unresolved_conditions_json TEXT NOT NULL,
    customer_response_draft TEXT NOT NULL DEFAULT '',
    metrics_json TEXT,
    simulated INTEGER NOT NULL DEFAULT 0,
    trace_file TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS benchmark_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    summary_json TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    case_description TEXT NOT NULL,
    claim_reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ticket_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id) ON DELETE CASCADE,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_traces_order_id_id ON traces(order_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_cases_order_id ON cases(order_id);
"""


class TeamFlowDB:
    """Thread-safe SQLite database manager and repository for TeamFlow."""

    def __init__(
        self,
        db_path: Optional[Path] = None,
        mock_db_path: Optional[Path] = None,
        test_cases_path: Optional[Path] = None,
    ) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_SQLITE_DB_PATH
        self.mock_db_path = Path(mock_db_path) if mock_db_path else DEFAULT_MOCK_DB_PATH
        self.test_cases_path = Path(test_cases_path) if test_cases_path else DEFAULT_TEST_CASES_PATH
        self._init_lock = threading.Lock()
        self._initialized = False

    def _raw_connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
        except sqlite3.OperationalError:
            pass
        return conn

    def initialize(self, force_reseed: bool = False) -> None:
        """Create SQLite schema and seed initial data if not yet seeded."""
        with self._init_lock:
            if self._initialized and not force_reseed and self.db_path.exists():
                return

            with self._raw_connect() as conn:
                conn.executescript(_SCHEMA_SQL)
                self._seed_default_user(conn)

                if force_reseed or not self._meta_flag(conn, "mock_db_seeded"):
                    self._seed_mock_db(conn, overwrite=force_reseed)
                    self._set_meta_flag(conn, "mock_db_seeded", "1")

                if force_reseed or not self._meta_flag(conn, "test_cases_seeded"):
                    self._seed_test_cases(conn, overwrite=force_reseed)
                    self._set_meta_flag(conn, "test_cases_seeded", "1")

                conn.commit()
            self._initialized = True

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield an initialized SQLite connection wrapped in a transaction."""
        self.initialize()
        conn = self._raw_connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _meta_flag(conn: sqlite3.Connection, key: str) -> Optional[str]:
        row = conn.execute("SELECT value FROM schema_meta WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else None

    @staticmethod
    def _set_meta_flag(conn: sqlite3.Connection, key: str, value: str) -> None:
        conn.execute(
            "INSERT INTO schema_meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    @staticmethod
    def _seed_default_user(conn: sqlite3.Connection) -> None:
        existing = conn.execute(
            "SELECT email FROM users WHERE email = ?", ("architect@teamflow.dev",)
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO users (email, name, password_hash, picture, provider, created_at)
                VALUES (?, ?, ?, '', 'email', ?)
                """,
                (
                    "architect@teamflow.dev",
                    "TeamFlow Architect",
                    hash_password("demo-password-2026"),
                    _utc_now_iso(),
                ),
            )

    def _seed_mock_db(self, conn: sqlite3.Connection, overwrite: bool = False) -> None:
        if not self.mock_db_path.exists():
            return
        data = json.loads(self.mock_db_path.read_text(encoding="utf-8"))

        if overwrite:
            for tbl in (
                "ticket_runs",
                "tickets",
                "delivery_proofs",
                "shipments",
                "payments",
                "order_items",
                "orders",
                "inventory",
                "return_policies",
            ):
                conn.execute(f"DELETE FROM {tbl}")

        for order in data.get("orders", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO orders (
                    order_id, customer_id, customer_tier, order_date, status, total_amount, currency
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order["order_id"],
                    order["customer_id"],
                    order["customer_tier"],
                    order["order_date"],
                    order["status"],
                    float(order["total_amount"]),
                    order.get("currency", "USD"),
                ),
            )
            has_items = conn.execute(
                "SELECT 1 FROM order_items WHERE order_id = ? LIMIT 1",
                (order["order_id"],),
            ).fetchone()
            if has_items is None:
                for item in order.get("items", []):
                    conn.execute(
                        """
                        INSERT INTO order_items (order_id, sku, name, category, quantity, unit_price)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            order["order_id"],
                            item["sku"],
                            item["name"],
                            item["category"],
                            int(item["quantity"]),
                            float(item["unit_price"]),
                        ),
                    )

        for payment in data.get("payments", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO payments (
                    payment_id, order_id, method, status, amount, refunded_amount, chargeback_open
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payment["payment_id"],
                    payment["order_id"],
                    payment["method"],
                    payment["status"],
                    float(payment["amount"]),
                    float(payment.get("refunded_amount", 0.0)),
                    1 if payment.get("chargeback_open") else 0,
                ),
            )

        for shipment in data.get("shipments", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO shipments (
                    shipment_id, order_id, carrier, tracking_number, status,
                    shipped_date, estimated_delivery, delivered_date, last_location, delay_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    shipment["shipment_id"],
                    shipment["order_id"],
                    shipment["carrier"],
                    shipment["tracking_number"],
                    shipment["status"],
                    shipment.get("shipped_date"),
                    shipment.get("estimated_delivery"),
                    shipment.get("delivered_date"),
                    shipment.get("last_location"),
                    shipment.get("delay_reason"),
                ),
            )

        for proof in data.get("delivery_proofs", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO delivery_proofs (
                    shipment_id, signed_by, photo_verified, delivery_location,
                    timestamp, damage_noted, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proof["shipment_id"],
                    proof.get("signed_by"),
                    1 if proof.get("photo_verified") else 0,
                    proof.get("delivery_location"),
                    proof.get("timestamp"),
                    1 if proof.get("damage_noted") else 0,
                    proof.get("notes"),
                ),
            )

        for inv in data.get("inventory", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO inventory (
                    sku, in_stock, available_quantity, warehouse, restock_date
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    inv["sku"],
                    1 if inv.get("in_stock") else 0,
                    int(inv.get("available_quantity", 0)),
                    inv.get("warehouse"),
                    inv.get("restock_date"),
                ),
            )

        for policy in data.get("return_policies", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO return_policies (
                    category, return_window_days, restocking_fee_percent,
                    final_sale, requires_unopened, damaged_item_override, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    policy["category"],
                    int(policy["return_window_days"]),
                    float(policy.get("restocking_fee_percent", 0.0)),
                    1 if policy.get("final_sale") else 0,
                    1 if policy.get("requires_unopened") else 0,
                    1 if policy.get("damaged_item_override") else 0,
                    policy.get("notes"),
                ),
            )

        for ticket in data.get("tickets", {}).values():
            conn.execute(
                """
                INSERT OR IGNORE INTO tickets (
                    ticket_id, user_id, order_id, case_description, claim_reason, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket["ticket_id"],
                    ticket["user_id"],
                    ticket["order_id"],
                    ticket["case_description"],
                    ticket["claim_reason"],
                    ticket.get("status", "open"),
                    ticket.get("created_at", _utc_now_iso()),
                ),
            )

    def _seed_test_cases(self, conn: sqlite3.Connection, overwrite: bool = False) -> None:
        if not self.test_cases_path.exists():
            return
        cases = json.loads(self.test_cases_path.read_text(encoding="utf-8"))
        if overwrite:
            conn.execute("DELETE FROM cases WHERE is_custom = 0")
        for case in cases:
            conn.execute(
                """
                INSERT OR IGNORE INTO cases (
                    case_id, order_id, claim_reason, case_description,
                    expected_action, must_flag_unresolved, is_custom, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    case["case_id"],
                    case["order_id"],
                    case.get("claim_reason", "general_exception"),
                    case["case_description"],
                    case.get("expected_action"),
                    1 if case.get("must_flag_unresolved") else 0,
                    _utc_now_iso(),
                ),
            )

    # ------------------------------------------------------------------
    # Domain record access (MockStore-compatible)
    # ------------------------------------------------------------------
    def get_record(self, table: str, key: str) -> Optional[Dict[str, Any]]:
        """Fetch a single domain record by primary lookup key."""
        with self.connect() as conn:
            if table == "orders":
                row = conn.execute(
                    "SELECT * FROM orders WHERE order_id = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                items_rows = conn.execute(
                    "SELECT sku, name, category, quantity, unit_price FROM order_items WHERE order_id = ? ORDER BY id ASC",
                    (key,),
                ).fetchall()
                rec = dict(row)
                rec["items"] = [dict(ir) for ir in items_rows]
                return rec

            if table == "payments":
                row = conn.execute(
                    "SELECT * FROM payments WHERE order_id = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                rec = dict(row)
                rec["chargeback_open"] = bool(rec["chargeback_open"])
                return rec

            if table == "shipments":
                row = conn.execute(
                    "SELECT * FROM shipments WHERE order_id = ?", (key,)
                ).fetchone()
                return dict(row) if row is not None else None

            if table == "delivery_proofs":
                row = conn.execute(
                    "SELECT * FROM delivery_proofs WHERE shipment_id = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                rec = dict(row)
                rec["photo_verified"] = bool(rec["photo_verified"])
                rec["damage_noted"] = bool(rec["damage_noted"])
                return rec

            if table == "inventory":
                row = conn.execute(
                    "SELECT * FROM inventory WHERE sku = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                rec = dict(row)
                rec["in_stock"] = bool(rec["in_stock"])
                return rec

            if table == "return_policies":
                row = conn.execute(
                    "SELECT * FROM return_policies WHERE category = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                rec = dict(row)
                rec["final_sale"] = bool(rec["final_sale"])
                rec["requires_unopened"] = bool(rec["requires_unopened"])
                rec["damaged_item_override"] = bool(rec["damaged_item_override"])
                return rec

            if table == "tickets":
                row = conn.execute(
                    "SELECT * FROM tickets WHERE ticket_id = ?", (key,)
                ).fetchone()
                return dict(row) if row is not None else None

        return None

    # ------------------------------------------------------------------
    # Users (Authentication)
    # ------------------------------------------------------------------
    def get_user(self, email: str) -> Optional[Dict[str, Any]]:
        normalized = email.strip().lower()
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (normalized,)
            ).fetchone()
            return dict(row) if row is not None else None

    def create_user(
        self,
        email: str,
        name: str,
        password_hash: Optional[str] = None,
        picture: str = "",
        provider: str = "email",
    ) -> Dict[str, Any]:
        normalized = email.strip().lower()
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO users (email, name, password_hash, picture, provider, created_at, last_login_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (normalized, name, password_hash, picture, provider, now, now),
            )
            row = conn.execute("SELECT * FROM users WHERE email = ?", (normalized,)).fetchone()
            return dict(row)

    def upsert_google_user(self, email: str, name: str, picture: str = "") -> Dict[str, Any]:
        normalized = email.strip().lower()
        now = _utc_now_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO users (email, name, password_hash, picture, provider, created_at, last_login_at)
                VALUES (?, ?, NULL, ?, 'google', ?, ?)
                ON CONFLICT(email) DO UPDATE SET
                    name = excluded.name,
                    picture = CASE WHEN excluded.picture != '' THEN excluded.picture ELSE users.picture END,
                    provider = 'google',
                    last_login_at = excluded.last_login_at
                """,
                (normalized, name, picture, now, now),
            )
            row = conn.execute("SELECT * FROM users WHERE email = ?", (normalized,)).fetchone()
            return dict(row)

    def update_last_login(self, email: str) -> None:
        normalized = email.strip().lower()
        with self.connect() as conn:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE email = ?",
                (_utc_now_iso(), normalized),
            )

    # ------------------------------------------------------------------
    # Cases
    # ------------------------------------------------------------------
    @staticmethod
    def _row_to_case(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "case_id": row["case_id"],
            "order_id": row["order_id"],
            "claim_reason": row["claim_reason"],
            "case_description": row["case_description"],
            "expected_action": row["expected_action"],
            "must_flag_unresolved": bool(row["must_flag_unresolved"]),
            "custom": bool(row["is_custom"]),
        }

    def list_cases(self, custom_only: bool = False) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if custom_only:
                rows = conn.execute(
                    "SELECT * FROM cases WHERE is_custom = 1 ORDER BY rowid DESC"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM cases
                    ORDER BY is_custom ASC,
                             CASE WHEN is_custom = 0 THEN rowid ELSE -rowid END ASC
                    """
                ).fetchall()
            return [self._row_to_case(r) for r in rows]

    def get_case(self, case_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id.strip(),)
            ).fetchone()
            return self._row_to_case(row) if row is not None else None

    def get_case_by_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM cases WHERE order_id = ? ORDER BY is_custom ASC, rowid ASC LIMIT 1",
                (order_id.strip(),),
            ).fetchone()
            return self._row_to_case(row) if row is not None else None

    def create_case(
        self,
        case_id: str,
        order_id: str,
        case_description: str,
        claim_reason: str = "general_exception",
        expected_action: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_case_id = case_id.strip()
        clean_order_id = order_id.strip()
        clean_desc = case_description.strip()
        if not clean_case_id or not clean_order_id or not clean_desc:
            raise ValueError("case_id, order_id, and case_description are required.")

        with self.connect() as conn:
            existing = conn.execute(
                "SELECT case_id FROM cases WHERE case_id = ?", (clean_case_id,)
            ).fetchone()
            if existing is not None:
                raise ValueError(f"Case '{clean_case_id}' already exists.")

            conn.execute(
                """
                INSERT INTO cases (
                    case_id, order_id, claim_reason, case_description,
                    expected_action, must_flag_unresolved, is_custom, created_at
                ) VALUES (?, ?, ?, ?, ?, 0, 1, ?)
                """,
                (
                    clean_case_id,
                    clean_order_id,
                    claim_reason.strip() or "general_exception",
                    clean_desc,
                    expected_action,
                    _utc_now_iso(),
                ),
            )
            row = conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (clean_case_id,)
            ).fetchone()
            return self._row_to_case(row)

    # ------------------------------------------------------------------
    # Execution Traces
    # ------------------------------------------------------------------
    def save_trace(self, resolution_dict: Dict[str, Any]) -> str:
        """Persist an execution trace in SQLite and return its trace identifier."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        order_id = str(resolution_dict.get("order_id", "unknown"))
        wf_type = str(resolution_dict.get("workflow_type", "unknown"))
        trace_file = f"{order_id}_{wf_type}_{ts}.json"
        created_at = _utc_now_iso()

        raw_action = resolution_dict.get("recommended_action", "")
        if isinstance(raw_action, Enum):
            recommended_action = str(raw_action.value)
        else:
            recommended_action = str(raw_action or "")
        customer_draft = resolution_dict.get("customer_response_draft")

        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO traces (
                    order_id, workflow_type, recommended_action, confidence,
                    summary, rationale, supporting_tool_outputs_json,
                    unresolved_conditions_json, customer_response_draft,
                    metrics_json, simulated, trace_file, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    wf_type,
                    recommended_action,
                    float(resolution_dict.get("confidence", 0.0)),
                    str(resolution_dict.get("summary", "")),
                    str(resolution_dict.get("rationale", "")),
                    json.dumps(resolution_dict.get("supporting_tool_outputs", [])),
                    json.dumps(resolution_dict.get("unresolved_conditions", [])),
                    str(customer_draft) if customer_draft is not None else "",
                    json.dumps(resolution_dict.get("metrics"))
                    if resolution_dict.get("metrics") is not None
                    else None,
                    1 if resolution_dict.get("simulated") else 0,
                    trace_file,
                    created_at,
                ),
            )
        return trace_file

    @staticmethod
    def _row_to_trace(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "order_id": row["order_id"],
            "workflow_type": row["workflow_type"],
            "recommended_action": row["recommended_action"],
            "confidence": row["confidence"],
            "summary": row["summary"],
            "rationale": row["rationale"],
            "supporting_tool_outputs": json.loads(row["supporting_tool_outputs_json"]),
            "unresolved_conditions": json.loads(row["unresolved_conditions_json"]),
            "customer_response_draft": row["customer_response_draft"],
            "metrics": json.loads(row["metrics_json"]) if row["metrics_json"] else None,
            "simulated": bool(row["simulated"]),
            "_trace_file": row["trace_file"],
            "created_at": row["created_at"],
        }

    def list_traces(self, order_id: Optional[str] = None, limit: int = 30) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            if order_id:
                rows = conn.execute(
                    "SELECT * FROM traces WHERE order_id = ? ORDER BY id DESC LIMIT ?",
                    (order_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM traces ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [self._row_to_trace(r) for r in rows]

    # ------------------------------------------------------------------
    # Benchmark Runs
    # ------------------------------------------------------------------
    def save_benchmark(self, summary: Dict[str, Any], details: Dict[str, Any]) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO benchmark_runs (summary_json, details_json, created_at)
                VALUES (?, ?, ?)
                """,
                (json.dumps(summary), json.dumps(details), _utc_now_iso()),
            )
            return int(cur.lastrowid)

    def get_latest_benchmark(self) -> Optional[Dict[str, Any]]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM benchmark_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            return {
                "id": row["id"],
                "summary": json.loads(row["summary_json"]),
                "details": json.loads(row["details_json"]),
                "created_at": row["created_at"],
            }


_db_lock = threading.Lock()
_db_instance: Optional[TeamFlowDB] = None


def get_db() -> TeamFlowDB:
    """Return the active TeamFlowDB singleton, initializing lazily."""
    global _db_instance
    with _db_lock:
        if _db_instance is None:
            _db_instance = TeamFlowDB()
        return _db_instance


def set_db(instance: Optional[TeamFlowDB]) -> None:
    """Override the active TeamFlowDB singleton (primarily for testing)."""
    global _db_instance
    with _db_lock:
        _db_instance = instance
