from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "api_sentinel.db"

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS apis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'API',
    hs_code TEXT,
    unit TEXT NOT NULL DEFAULT 'kg',
    storage_requirements TEXT,
    criticality TEXT NOT NULL DEFAULT 'Medium' CHECK(criticality IN ('Low','Medium','High','Critical')),
    minimum_stock REAL NOT NULL DEFAULT 0 CHECK(minimum_stock >= 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    supplier_type TEXT NOT NULL DEFAULT 'Manufacturer' CHECK(supplier_type IN ('Manufacturer','Trader','Distributor')),
    country TEXT NOT NULL,
    contact_person TEXT,
    email TEXT,
    phone TEXT,
    qualification_status TEXT NOT NULL DEFAULT 'Under Evaluation' CHECK(qualification_status IN ('Approved','Under Evaluation','Suspended','Not Qualified')),
    typical_lead_time_days INTEGER NOT NULL DEFAULT 30 CHECK(typical_lead_time_days >= 0),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS supplier_apis (
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE CASCADE,
    api_id INTEGER NOT NULL REFERENCES apis(id) ON DELETE CASCADE,
    PRIMARY KEY (supplier_id, api_id)
);
CREATE TABLE IF NOT EXISTS inventory (
    api_id INTEGER PRIMARY KEY REFERENCES apis(id) ON DELETE RESTRICT,
    on_hand REAL NOT NULL DEFAULT 0 CHECK(on_hand >= 0),
    reserved REAL NOT NULL DEFAULT 0 CHECK(reserved >= 0),
    quarantined REAL NOT NULL DEFAULT 0 CHECK(quarantined >= 0),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(reserved + quarantined <= on_hand)
);
CREATE TABLE IF NOT EXISTS inventory_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_ref TEXT NOT NULL UNIQUE,
    api_id INTEGER NOT NULL REFERENCES apis(id) ON DELETE RESTRICT,
    transaction_type TEXT NOT NULL CHECK(transaction_type IN ('Opening Balance','Receipt','Issue','Adjustment','Quarantine Release','Reservation Release')),
    quantity REAL NOT NULL CHECK(quantity > 0),
    direction INTEGER NOT NULL CHECK(direction IN (-1,1)),
    reference TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS purchase_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    po_number TEXT NOT NULL UNIQUE,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
    order_date TEXT NOT NULL,
    expected_delivery_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Confirmed','Partially Received','Completed','Cancelled')),
    completed_at TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS purchase_order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_order_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
    api_id INTEGER NOT NULL REFERENCES apis(id) ON DELETE RESTRICT,
    ordered_qty REAL NOT NULL CHECK(ordered_qty > 0),
    received_qty REAL NOT NULL DEFAULT 0 CHECK(received_qty >= 0),
    unit_price REAL NOT NULL DEFAULT 0 CHECK(unit_price >= 0),
    unit TEXT NOT NULL DEFAULT 'kg',
    UNIQUE(purchase_order_id, api_id),
    CHECK(received_qty <= ordered_qty)
);
CREATE TABLE IF NOT EXISTS import_statistics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    period TEXT NOT NULL,
    hs_code TEXT NOT NULL,
    product_description TEXT NOT NULL,
    country TEXT NOT NULL,
    import_value_inr REAL NOT NULL CHECK(import_value_inr >= 0),
    import_quantity REAL NOT NULL CHECK(import_quantity >= 0),
    quantity_unit TEXT NOT NULL DEFAULT 'kg',
    data_source TEXT NOT NULL DEFAULT 'User uploaded',
    is_simulated INTEGER NOT NULL DEFAULT 0 CHECK(is_simulated IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(period, hs_code, country, data_source)
);
CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_po_status ON purchase_orders(status);
CREATE INDEX IF NOT EXISTS idx_po_delivery ON purchase_orders(expected_delivery_date);
CREATE INDEX IF NOT EXISTS idx_tx_api_date ON inventory_transactions(api_id, created_at);
CREATE INDEX IF NOT EXISTS idx_import_period ON import_statistics(period, hs_code);

CREATE TABLE IF NOT EXISTS warehouses (
 id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL, city TEXT,
 is_default INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0,1)),
 is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0,1)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS material_batches (
 id INTEGER PRIMARY KEY AUTOINCREMENT, batch_number TEXT NOT NULL,
 api_id INTEGER NOT NULL REFERENCES apis(id) ON DELETE RESTRICT,
 supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
 po_item_id INTEGER REFERENCES purchase_order_items(id) ON DELETE RESTRICT,
 warehouse_id INTEGER NOT NULL REFERENCES warehouses(id) ON DELETE RESTRICT,
 manufacture_date TEXT NOT NULL, expiry_date TEXT NOT NULL, retest_date TEXT,
 received_date TEXT NOT NULL, received_qty REAL NOT NULL CHECK(received_qty>0),
 current_qty REAL NOT NULL CHECK(current_qty>=0),
 quality_status TEXT NOT NULL DEFAULT 'Quarantined' CHECK(quality_status IN ('Quarantined','Released','Rejected','On Hold')),
 coa_reference TEXT, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(api_id,batch_number)
);
CREATE TABLE IF NOT EXISTS batch_movements (
 id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id INTEGER NOT NULL REFERENCES material_batches(id) ON DELETE RESTRICT,
 action TEXT NOT NULL, quantity REAL NOT NULL DEFAULT 0 CHECK(quantity>=0), from_status TEXT, to_status TEXT,
 reference TEXT, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS supplier_documents (
 id INTEGER PRIMARY KEY AUTOINCREMENT, supplier_id INTEGER NOT NULL REFERENCES suppliers(id) ON DELETE RESTRICT,
 batch_id INTEGER REFERENCES material_batches(id) ON DELETE RESTRICT, document_type TEXT NOT NULL,
 document_number TEXT, issued_on TEXT, expires_on TEXT, filename TEXT NOT NULL,
 content_type TEXT NOT NULL, content BLOB NOT NULL, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_batches_api_status ON material_batches(api_id,quality_status);
CREATE INDEX IF NOT EXISTS idx_batches_expiry ON material_batches(expiry_date);
CREATE INDEX IF NOT EXISTS idx_batch_movement_batch ON batch_movements(batch_id,created_at);
CREATE INDEX IF NOT EXISTS idx_supplier_document_expiry ON supplier_documents(expires_on);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=20, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
        # Invalidate read caches only after a successful write transaction.
        st.cache_data.clear()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@st.cache_resource(show_spinner=False)
def _init_db_for_path(database_path: str) -> None:
    """Initialise each database path once; also supports isolated test databases."""
    conn = sqlite3.connect(database_path, timeout=20, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.executescript(SCHEMA)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(purchase_orders)")}
        if "completed_at" not in columns:
            conn.execute("ALTER TABLE purchase_orders ADD COLUMN completed_at TEXT")
        conn.execute("INSERT OR IGNORE INTO warehouses(code,name,city,is_default,is_active) VALUES('MAIN','Main Warehouse','',1,1)")
        conn.commit()
    finally:
        conn.close()

def init_db() -> None:
    _init_db_for_path(str(DB_PATH))


@st.cache_data(ttl=60, max_entries=256, show_spinner=False)
def _query_df_cached(sql: str, params: tuple[Any, ...]) -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def query_df(sql: str, params: Iterable[Any] = ()) -> pd.DataFrame:
    """Cached read query. All app writes invalidate this cache on commit."""
    return _query_df_cached(sql, tuple(params))


@st.cache_data(ttl=60, max_entries=256, show_spinner=False)
def _query_one_cached(sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    """Cached single-row read, returned as a serialisable mapping."""
    return _query_one_cached(sql, tuple(params))


def execute(sql: str, params: Iterable[Any] = ()) -> int:
    with transaction() as conn:
        cur = conn.execute(sql, tuple(params))
        return int(cur.lastrowid or 0)


def log_activity(conn: sqlite3.Connection, action: str, entity_type: str, entity_id: int | None, description: str) -> None:
    conn.execute(
        "INSERT INTO activity_logs(action, entity_type, entity_id, description) VALUES(?,?,?,?)",
        (action, entity_type, entity_id, description),
    )
