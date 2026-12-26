from __future__ import annotations

import math
import uuid
from datetime import date
from typing import Any

import pandas as pd

from .db import log_activity, transaction


class ValidationError(ValueError):
    """Raised when a business rule or user input is invalid."""


def calculate_hhi(shares: list[float] | pd.Series) -> float:
    """Return HHI on the 0-10,000 scale from fractional or percentage shares."""
    values = [float(x) for x in shares if pd.notna(x) and float(x) >= 0]
    if not values:
        return 0.0
    total = sum(values)
    if total <= 0:
        return 0.0
    fractions = [x / total for x in values]
    return round(sum(x * x for x in fractions) * 10_000, 2)


def import_concentration(df: pd.DataFrame) -> pd.DataFrame:
    required = {"country", "import_value_inr"}
    if not required.issubset(df.columns):
        raise ValidationError("Import data must include country and import_value_inr columns.")
    grouped = df.groupby("country", dropna=False)["import_value_inr"].sum().reset_index()
    total = float(grouped["import_value_inr"].sum())
    grouped["share_pct"] = (grouped["import_value_inr"] / total * 100) if total else 0.0
    hhi = calculate_hhi(grouped["share_pct"].tolist())
    grouped["hhi"] = hhi
    grouped = grouped.sort_values("import_value_inr", ascending=False).reset_index(drop=True)
    return grouped


def inventory_position(on_hand: float, reserved: float, quarantined: float, inbound: float = 0.0) -> float:
    return max(0.0, float(on_hand) - float(reserved) - float(quarantined)) + max(0.0, float(inbound))


def days_of_cover(available_stock: float, average_daily_consumption: float) -> float | None:
    if average_daily_consumption <= 0:
        return None
    return round(max(0.0, available_stock) / average_daily_consumption, 1)


def stock_risk(days_cover: float | None, minimum_stock: float, available_stock: float) -> str:
    if available_stock <= 0:
        return "Critical"
    if available_stock <= minimum_stock:
        return "High"
    if days_cover is not None and days_cover <= 7:
        return "High"
    if days_cover is not None and days_cover <= 14:
        return "Medium"
    return "Low"


def record_inventory_transaction(
    api_id: int,
    transaction_type: str,
    quantity: float,
    direction: int,
    reference: str = "",
    notes: str = "",
) -> int:
    quantity = float(quantity)
    if quantity <= 0 or not math.isfinite(quantity):
        raise ValidationError("Quantity must be a positive finite number.")
    if direction not in (-1, 1):
        raise ValidationError("Invalid inventory transaction direction.")
    if transaction_type not in {"Opening Balance", "Receipt", "Issue", "Adjustment", "Quarantine Release", "Reservation Release"}:
        raise ValidationError("Unsupported transaction type.")
    tx_ref = f"TX-{uuid.uuid4().hex[:12].upper()}"
    with transaction() as conn:
        api = conn.execute("SELECT id, name FROM apis WHERE id=?", (api_id,)).fetchone()
        if api is None:
            raise ValidationError("Selected API/material does not exist.")
        inv = conn.execute("SELECT on_hand, reserved, quarantined FROM inventory WHERE api_id=?", (api_id,)).fetchone()
        if inv is None:
            conn.execute("INSERT INTO inventory(api_id, on_hand, reserved, quarantined) VALUES(?,0,0,0)", (api_id,))
            on_hand, reserved, quarantined = 0.0, 0.0, 0.0
        else:
            on_hand, reserved, quarantined = map(float, inv)
        updated = on_hand + quantity * direction
        if updated < -1e-9:
            raise ValidationError(f"Insufficient stock. Available physical stock: {on_hand:g}.")
        if updated + 1e-9 < reserved + quarantined:
            raise ValidationError("This transaction would reduce stock below reserved plus quarantined quantities.")
        conn.execute(
            "UPDATE inventory SET on_hand=?, updated_at=CURRENT_TIMESTAMP WHERE api_id=?",
            (max(0.0, updated), api_id),
        )
        cur = conn.execute(
            """INSERT INTO inventory_transactions
            (transaction_ref, api_id, transaction_type, quantity, direction, reference, notes)
            VALUES(?,?,?,?,?,?,?)""",
            (tx_ref, api_id, transaction_type, quantity, direction, reference.strip(), notes.strip()),
        )
        log_activity(conn, "Created", "Inventory transaction", int(cur.lastrowid), f"{transaction_type}: {quantity:g} units for {api['name']}.")
        return int(cur.lastrowid)


def receive_purchase_order_item(item_id: int, received_quantity: float, reference: str = "") -> None:
    received_quantity = float(received_quantity)
    if received_quantity <= 0 or not math.isfinite(received_quantity):
        raise ValidationError("Received quantity must be greater than zero.")
    with transaction() as conn:
        item = conn.execute(
            """SELECT i.id, i.api_id, i.ordered_qty, i.received_qty, p.id AS po_id,
                      p.po_number, p.status, a.name AS api_name
               FROM purchase_order_items i
               JOIN purchase_orders p ON p.id=i.purchase_order_id
               JOIN apis a ON a.id=i.api_id WHERE i.id=?""",
            (item_id,),
        ).fetchone()
        if item is None:
            raise ValidationError("Purchase order item not found.")
        if item["status"] not in ("Confirmed", "Partially Received"):
            raise ValidationError("Confirm the purchase order before recording a receipt.")
        remaining = float(item["ordered_qty"]) - float(item["received_qty"])
        if received_quantity > remaining + 1e-9:
            raise ValidationError(f"Received quantity exceeds open quantity ({remaining:g}).")
        inv = conn.execute("SELECT on_hand, reserved, quarantined FROM inventory WHERE api_id=?", (item["api_id"],)).fetchone()
        if inv is None:
            conn.execute("INSERT INTO inventory(api_id, on_hand, reserved, quarantined) VALUES(?,0,0,0)", (item["api_id"],))
        conn.execute("UPDATE inventory SET on_hand=on_hand+?, updated_at=CURRENT_TIMESTAMP WHERE api_id=?", (received_quantity, item["api_id"]))
        new_received = float(item["received_qty"]) + received_quantity
        conn.execute("UPDATE purchase_order_items SET received_qty=? WHERE id=?", (new_received, item_id))
        tx_ref = f"TX-{uuid.uuid4().hex[:12].upper()}"
        conn.execute(
            """INSERT INTO inventory_transactions
            (transaction_ref, api_id, transaction_type, quantity, direction, reference, notes)
            VALUES(?,?, 'Receipt', ?, 1, ?, ?)""",
            (tx_ref, item["api_id"], received_quantity, reference.strip() or item["po_number"], "Received against purchase order"),
        )
        all_items = conn.execute("SELECT ordered_qty, received_qty FROM purchase_order_items WHERE purchase_order_id=?", (item["po_id"],)).fetchall()
        fully_received = all(float(x["received_qty"]) >= float(x["ordered_qty"]) - 1e-9 for x in all_items)
        any_received = any(float(x["received_qty"]) > 0 for x in all_items)
        status = "Completed" if fully_received else ("Partially Received" if any_received else "Confirmed")
        conn.execute("UPDATE purchase_orders SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, item["po_id"]))
        log_activity(conn, "Received", "Purchase order", int(item["po_id"]), f"Received {received_quantity:g} units of {item['api_name']} against {item['po_number']}.")


def create_purchase_order(
    po_number: str,
    supplier_id: int,
    order_date: str,
    expected_delivery_date: str,
    api_id: int,
    quantity: float,
    unit_price: float,
    notes: str = "",
) -> int:
    po_number = po_number.strip().upper()
    if not po_number:
        raise ValidationError("Purchase order number is required.")
    try:
        order = date.fromisoformat(order_date)
        expected = date.fromisoformat(expected_delivery_date)
    except ValueError as exc:
        raise ValidationError("Enter valid order and expected delivery dates.") from exc
    if expected < order:
        raise ValidationError("Expected delivery date cannot be earlier than the order date.")
    quantity, unit_price = float(quantity), float(unit_price)
    if quantity <= 0 or unit_price < 0 or not math.isfinite(quantity + unit_price):
        raise ValidationError("Enter a positive quantity and a non-negative unit price.")
    with transaction() as conn:
        supplier = conn.execute("SELECT id, name, qualification_status FROM suppliers WHERE id=?", (supplier_id,)).fetchone()
        api = conn.execute("SELECT id, name, unit FROM apis WHERE id=?", (api_id,)).fetchone()
        if supplier is None or api is None:
            raise ValidationError("Select a valid supplier and API/material.")
        if supplier["qualification_status"] != "Approved":
            raise ValidationError("Purchase orders can only be created for suppliers marked Approved by the company's authorised quality process.")
        relationship = conn.execute("SELECT 1 FROM supplier_apis WHERE supplier_id=? AND api_id=?", (supplier_id, api_id)).fetchone()
        if relationship is None:
            raise ValidationError("This material is not associated with the selected supplier. Update the supplier-material mapping first.")
        cur = conn.execute(
            "INSERT INTO purchase_orders(po_number,supplier_id,order_date,expected_delivery_date,status,notes) VALUES(?,?,?,?, 'Pending',?)",
            (po_number, supplier_id, order_date, expected_delivery_date, notes.strip()),
        )
        po_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO purchase_order_items(purchase_order_id,api_id,ordered_qty,unit_price,unit) VALUES(?,?,?,?,?)",
            (po_id, api_id, quantity, unit_price, api["unit"]),
        )
        log_activity(conn, "Created", "Purchase order", po_id, f"Created {po_number} for {supplier['name']} ({quantity:g} {api['unit']} {api['name']}).")
        return po_id
