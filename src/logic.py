from __future__ import annotations

import math
import sqlite3
import uuid
from datetime import date
from typing import Any

import pandas as pd

from .db import log_activity, query_df, transaction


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
        conn.execute("UPDATE purchase_orders SET status=?, completed_at=CASE WHEN ?='Completed' THEN CURRENT_TIMESTAMP ELSE completed_at END, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status,status,item["po_id"]) )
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


def create_purchase_order_multi(po_number: str, supplier_id: int, order_date: str, expected_delivery_date: str,
                                items: list[dict[str, Any]], notes: str = "") -> int:
    """Create a multi-line PO atomically with supplier and material mapping validation."""
    po_number=str(po_number).strip().upper()
    if not po_number or not items: raise ValidationError("PO number and at least one material line are required.")
    try: order=date.fromisoformat(str(order_date)); expected=date.fromisoformat(str(expected_delivery_date))
    except ValueError as exc: raise ValidationError("Enter valid order and delivery dates.") from exc
    if expected<order: raise ValidationError("Expected delivery cannot be earlier than order date.")
    clean=[];seen=set()
    for item in items:
        try: api_id=int(item["api_id"]);qty=float(item["quantity"]);price=float(item.get("unit_price",0))
        except (KeyError,TypeError,ValueError) as exc: raise ValidationError("Each PO line needs a material, quantity and price.") from exc
        if api_id in seen: raise ValidationError("Duplicate materials are not allowed in one PO.")
        if qty<=0 or price<0 or not math.isfinite(qty) or not math.isfinite(price): raise ValidationError("Quantity must be positive and price non-negative.")
        seen.add(api_id);clean.append((api_id,qty,price))
    with transaction() as conn:
        supplier=conn.execute("SELECT id,name,qualification_status FROM suppliers WHERE id=?",(int(supplier_id),)).fetchone()
        if not supplier: raise ValidationError("Supplier does not exist.")
        if supplier["qualification_status"]!="Approved": raise ValidationError("Only authorised Approved suppliers can receive POs.")
        final=[]
        for api_id,qty,price in clean:
            api=conn.execute("SELECT id,name,unit FROM apis WHERE id=?",(api_id,)).fetchone()
            if not api: raise ValidationError("A selected material no longer exists.")
            mapped=conn.execute("SELECT 1 FROM supplier_apis WHERE supplier_id=? AND api_id=?",(int(supplier_id),api_id)).fetchone()
            if not mapped: raise ValidationError(f"{api['name']} is not mapped to this supplier.")
            final.append((api_id,qty,price,api["unit"],api["name"]))
        cur=conn.execute("INSERT INTO purchase_orders(po_number,supplier_id,order_date,expected_delivery_date,status,notes) VALUES(?,?,?,?, 'Pending',?)",
                         (po_number,int(supplier_id),str(order),str(expected),str(notes).strip()))
        po_id=int(cur.lastrowid)
        conn.executemany("INSERT INTO purchase_order_items(purchase_order_id,api_id,ordered_qty,unit_price,unit) VALUES(?,?,?,?,?)",
                         [(po_id,x[0],x[1],x[2],x[3]) for x in final])
        desc="; ".join(f"{x[1]:g} {x[3]} {x[4]}" for x in final)
        log_activity(conn,"Created","Purchase order",po_id,f"Created {po_number} for {supplier['name']}: {desc}.")
        return po_id


def allocate_material_batch(api_id: int, supplier_id: int, warehouse_id: int, batch_number: str,
                            received_quantity: float, manufacture_date: str, expiry_date: str,
                            retest_date: str | None = None, po_item_id: int | None = None,
                            coa_reference: str = "", notes: str = "") -> int:
    """Allocate already-received, unbatched on-hand stock to a quarantined batch."""
    batch_number=str(batch_number).strip().upper();qty=float(received_quantity)
    if not batch_number: raise ValidationError("Batch / lot number is required.")
    if qty<=0 or not math.isfinite(qty): raise ValidationError("Batch quantity must be positive and finite.")
    try:
        mfg=date.fromisoformat(str(manufacture_date));expiry=date.fromisoformat(str(expiry_date))
        retest=date.fromisoformat(str(retest_date)) if retest_date else None
    except ValueError as exc: raise ValidationError("Enter valid batch dates.") from exc
    if expiry<=mfg: raise ValidationError("Expiry must be later than manufacture date.")
    if retest and not (mfg<=retest<=expiry): raise ValidationError("Retest must be between manufacture and expiry.")
    with transaction() as conn:
        api=conn.execute("SELECT id,name FROM apis WHERE id=?",(int(api_id),)).fetchone()
        supplier=conn.execute("SELECT id,name FROM suppliers WHERE id=?",(int(supplier_id),)).fetchone()
        warehouse=conn.execute("SELECT id,name FROM warehouses WHERE id=? AND is_active=1",(int(warehouse_id),)).fetchone()
        if not api or not supplier or not warehouse: raise ValidationError("Select a valid material, supplier and active warehouse.")
        if not conn.execute("SELECT 1 FROM supplier_apis WHERE supplier_id=? AND api_id=?",(supplier_id,api_id)).fetchone():
            raise ValidationError("Supplier is not mapped to this material.")
        if po_item_id:
            item=conn.execute("""SELECT i.api_id,i.received_qty,p.supplier_id FROM purchase_order_items i
                JOIN purchase_orders p ON p.id=i.purchase_order_id WHERE i.id=?""",(int(po_item_id),)).fetchone()
            if not item or int(item["api_id"])!=int(api_id) or int(item["supplier_id"])!=int(supplier_id):
                raise ValidationError("Batch material and supplier must match the linked PO line.")
            allocated=conn.execute("SELECT COALESCE(SUM(received_qty),0) AS q FROM material_batches WHERE po_item_id=?",(int(po_item_id),)).fetchone()
            remaining=float(item["received_qty"])-float(allocated["q"])
            if qty>remaining+1e-9: raise ValidationError(f"Batch exceeds unallocated PO receipt quantity ({remaining:g}).")
        inv=conn.execute("SELECT on_hand,reserved,quarantined FROM inventory WHERE api_id=?",(int(api_id),)).fetchone()
        if not inv: raise ValidationError("Record a receipt before allocating this material to a batch.")
        released=conn.execute("SELECT COALESCE(SUM(current_qty),0) AS q FROM material_batches WHERE api_id=? AND quality_status='Released'",(int(api_id),)).fetchone()
        untagged=float(inv["on_hand"])-float(inv["reserved"])-float(inv["quarantined"])-float(released["q"])
        if qty>untagged+1e-9: raise ValidationError(f"Only {max(0,untagged):g} units are available for new batch allocation.")
        try:
            cur=conn.execute("""INSERT INTO material_batches(batch_number,api_id,supplier_id,po_item_id,warehouse_id,
                manufacture_date,expiry_date,retest_date,received_date,received_qty,current_qty,quality_status,coa_reference,notes)
                VALUES(?,?,?,?,?,?,?,?,date('now'),?,?,'Quarantined',?,?)""",
                (batch_number,int(api_id),int(supplier_id),int(po_item_id) if po_item_id else None,int(warehouse_id),
                 mfg.isoformat(),expiry.isoformat(),retest.isoformat() if retest else None,qty,qty,str(coa_reference).strip(),str(notes).strip()))
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" in str(exc).upper(): raise ValidationError("Batch number already exists for this material.") from exc
            raise
        bid=int(cur.lastrowid)
        conn.execute("UPDATE inventory SET quarantined=quarantined+?,updated_at=CURRENT_TIMESTAMP WHERE api_id=?",(qty,int(api_id)))
        conn.execute("INSERT INTO batch_movements(batch_id,action,quantity,to_status,reference,notes) VALUES(?,?,?,?,?,?)",
                     (bid,"Allocated to quarantine",qty,"Quarantined",str(coa_reference).strip(),"Awaiting QA disposition."))
        log_activity(conn,"Created","Material batch",bid,f"Allocated batch {batch_number} ({qty:g}) to {warehouse['name']} for {api['name']}.")
        return bid


def set_batch_quality_status(batch_id: int, new_status: str, notes: str = "", reference: str = "") -> None:
    if new_status not in {"Quarantined","Released","Rejected","On Hold"}: raise ValidationError("Unsupported batch status.")
    with transaction() as conn:
        batch=conn.execute("SELECT id,batch_number,api_id,current_qty,quality_status,expiry_date,retest_date FROM material_batches WHERE id=?",(int(batch_id),)).fetchone()
        if not batch: raise ValidationError("Batch does not exist.")
        old=str(batch["quality_status"])
        if old==new_status: raise ValidationError("Batch already has this status.")
        if old=="Rejected": raise ValidationError("Rejected batches are locked; follow authorised disposition.")
        if new_status=="Released":
            today=date.today()
            if batch["expiry_date"] and date.fromisoformat(str(batch["expiry_date"])) < today:
                raise ValidationError("Expired batches cannot be released.")
            if batch["retest_date"] and date.fromisoformat(str(batch["retest_date"])) < today:
                raise ValidationError("Retest-overdue batches cannot be released.")
        qty=float(batch["current_qty"]);old_q=old in {"Quarantined","Rejected","On Hold"};new_q=new_status in {"Quarantined","Rejected","On Hold"}
        delta=(int(new_q)-int(old_q))*qty
        if delta:
            inv=conn.execute("SELECT quarantined FROM inventory WHERE api_id=?",(int(batch["api_id"]),)).fetchone()
            if not inv or float(inv["quarantined"])+delta < -1e-9: raise ValidationError("Quarantine balance inconsistent; reconcile inventory first.")
            conn.execute("UPDATE inventory SET quarantined=MAX(0,quarantined+?),updated_at=CURRENT_TIMESTAMP WHERE api_id=?",(delta,int(batch["api_id"])))
        conn.execute("UPDATE material_batches SET quality_status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(new_status,int(batch_id)))
        conn.execute("INSERT INTO batch_movements(batch_id,action,quantity,from_status,to_status,reference,notes) VALUES(?,?,?,?,?,?,?)",
                     (int(batch_id),"Quality disposition",qty,old,new_status,str(reference).strip(),str(notes).strip()))
        log_activity(conn,"Updated","Batch quality",int(batch_id),f"Batch {batch['batch_number']} changed from {old} to {new_status}: {str(notes).strip()}")


def issue_from_batch(batch_id: int, quantity: float, reference: str = "", notes: str = "") -> int:
    qty=float(quantity)
    if qty<=0 or not math.isfinite(qty): raise ValidationError("Issue quantity must be positive and finite.")
    tx_ref=f"TX-{uuid.uuid4().hex[:12].upper()}"
    with transaction() as conn:
        b=conn.execute("""SELECT b.id,b.batch_number,b.api_id,b.current_qty,b.quality_status,b.expiry_date,b.retest_date,a.name AS material
                          FROM material_batches b JOIN apis a ON a.id=b.api_id WHERE b.id=?""",(int(batch_id),)).fetchone()
        if not b: raise ValidationError("Batch does not exist.")
        if b["quality_status"]!="Released": raise ValidationError("Only Released batches can be issued.")
        today=date.today()
        if b["expiry_date"] and date.fromisoformat(str(b["expiry_date"])) < today:
            raise ValidationError("Expired batches cannot be issued.")
        if b["retest_date"] and date.fromisoformat(str(b["retest_date"])) < today:
            raise ValidationError("Retest-overdue batches cannot be issued.")
        if qty>float(b["current_qty"])+1e-9: raise ValidationError("Issue exceeds batch balance.")
        inv=conn.execute("SELECT on_hand,reserved,quarantined FROM inventory WHERE api_id=?",(int(b["api_id"]),)).fetchone()
        if not inv or float(inv["on_hand"])-qty < float(inv["reserved"])+float(inv["quarantined"])-1e-9:
            raise ValidationError("Issue would consume reserved or quarantined stock.")
        conn.execute("UPDATE material_batches SET current_qty=current_qty-?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(qty,int(batch_id)))
        conn.execute("UPDATE inventory SET on_hand=on_hand-?,updated_at=CURRENT_TIMESTAMP WHERE api_id=?",(qty,int(b["api_id"])))
        cur=conn.execute("""INSERT INTO inventory_transactions(transaction_ref,api_id,transaction_type,quantity,direction,reference,notes)
                            VALUES(?,?,'Issue',?,-1,?,?)""",(tx_ref,int(b["api_id"]),qty,str(reference).strip() or b["batch_number"],str(notes).strip()))
        conn.execute("INSERT INTO batch_movements(batch_id,action,quantity,reference,notes) VALUES(?,?,?,?,?)",(int(batch_id),"Issued",qty,str(reference).strip(),str(notes).strip()))
        log_activity(conn,"Issued","Material batch",int(batch_id),f"Issued {qty:g} {b['material']} from batch {b['batch_number']}.")
        return int(cur.lastrowid)


def save_supplier_document(supplier_id: int, document_type: str, filename: str, content_type: str,
                           content: bytes, document_number: str = "", issued_on: str | None = None,
                           expires_on: str | None = None, batch_id: int | None = None, notes: str = "") -> int:
    from pathlib import PurePath
    name=PurePath(str(filename)).name
    if PurePath(name).suffix.lower() not in {".pdf",".png",".jpg",".jpeg",".csv",".xlsx",".docx"}:
        raise ValidationError("Allowed formats: PDF, PNG, JPG, CSV, XLSX and DOCX.")
    if not content or len(content)>10*1024*1024: raise ValidationError("File must be non-empty and at most 10 MB.")
    try:
        issued=date.fromisoformat(str(issued_on)) if issued_on else None
        expires=date.fromisoformat(str(expires_on)) if expires_on else None
    except ValueError as exc: raise ValidationError("Document dates are invalid.") from exc
    if issued and expires and expires<issued: raise ValidationError("Expiry cannot be before issue date.")
    with transaction() as conn:
        if not conn.execute("SELECT 1 FROM suppliers WHERE id=?",(int(supplier_id),)).fetchone(): raise ValidationError("Supplier does not exist.")
        if batch_id:
            b=conn.execute("SELECT supplier_id FROM material_batches WHERE id=?",(int(batch_id),)).fetchone()
            if not b or int(b["supplier_id"])!=int(supplier_id): raise ValidationError("Batch and document supplier must match.")
        cur=conn.execute("""INSERT INTO supplier_documents(supplier_id,batch_id,document_type,document_number,issued_on,expires_on,
                            filename,content_type,content,notes) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                         (int(supplier_id),int(batch_id) if batch_id else None,str(document_type).strip(),str(document_number).strip(),
                          issued.isoformat() if issued else None,expires.isoformat() if expires else None,name,str(content_type),
                          sqlite3.Binary(content),str(notes).strip()))
        did=int(cur.lastrowid);log_activity(conn,"Uploaded","Supplier document",did,f"Uploaded {document_type}: {name}.");return did


def read_supplier_document(document_id: int) -> tuple[dict[str, Any], bytes]:
    from .db import get_connection
    conn=get_connection()
    try:
        row=conn.execute("SELECT id,filename,content_type,content FROM supplier_documents WHERE id=?",(int(document_id),)).fetchone()
        if not row: raise ValidationError("Document not found.")
        return {"id":int(row["id"]),"filename":row["filename"],"content_type":row["content_type"]},bytes(row["content"])
    finally: conn.close()


def reorder_recommendations() -> pd.DataFrame:
    """Transparent 90-day issue-based estimate; never auto-creates a purchase order."""
    df=query_df("""SELECT a.id,a.material_code,a.name,a.unit,a.minimum_stock,COALESCE(v.on_hand,0) AS on_hand,
        COALESCE(v.reserved,0) AS reserved,COALESCE(v.quarantined,0) AS quarantined,
        COALESCE((SELECT SUM(t.quantity) FROM inventory_transactions t WHERE t.api_id=a.id AND t.transaction_type='Issue'
            AND t.direction=-1 AND t.created_at>=datetime('now','-90 day')),0) AS issued_90d,
        COALESCE((SELECT SUM(i.ordered_qty-i.received_qty) FROM purchase_order_items i JOIN purchase_orders p ON p.id=i.purchase_order_id
            WHERE i.api_id=a.id AND p.status IN ('Pending','Confirmed','Partially Received')),0) AS inbound,
        COALESCE((SELECT MIN(s.typical_lead_time_days) FROM suppliers s JOIN supplier_apis sa ON sa.supplier_id=s.id
            WHERE sa.api_id=a.id AND s.qualification_status='Approved'),30) AS lead_time
        FROM apis a LEFT JOIN inventory v ON v.api_id=a.id ORDER BY a.name""")
    rows=[]
    for r in df.itertuples():
        avail=max(0.0,float(r.on_hand)-float(r.reserved)-float(r.quarantined));daily=max(0.0,float(r.issued_90d))/90.0
        lead=max(1,int(r.lead_time or 30));inbound=max(0.0,float(r.inbound))
        target=max(float(r.minimum_stock)*2,daily*(lead+30)) if daily>0 else float(r.minimum_stock)*2
        rows.append({"material_code":r.material_code,"material":r.name,"unit":r.unit,"available":round(avail,2),
          "inbound":round(inbound,2),"daily_issue":round(daily,3),"days_cover":round(avail/daily,1) if daily else None,
          "lead_time_days":lead,"suggested_qty":round(max(0,target-avail-inbound),2),
          "basis":"90-day issue history + approved lead time" if daily else "No issue history; minimum-stock estimate"})
    return pd.DataFrame(rows,columns=["material_code","material","unit","available","inbound","daily_issue","days_cover","lead_time_days","suggested_qty","basis"])


def supplier_performance() -> pd.DataFrame:
    """Only calculate on-time delivery for POs with actual completion timestamps."""
    df=query_df("""SELECT s.id AS supplier_id,s.supplier_code,s.name,s.country,s.qualification_status,s.typical_lead_time_days,
        COUNT(p.id) AS total_pos,SUM(CASE WHEN p.status='Completed' THEN 1 ELSE 0 END) AS completed_pos,
        SUM(CASE WHEN p.status='Completed' AND p.completed_at IS NOT NULL AND date(p.completed_at)<=p.expected_delivery_date THEN 1 ELSE 0 END) AS on_time_pos,
        AVG(CASE WHEN p.status='Completed' AND p.completed_at IS NOT NULL THEN julianday(date(p.completed_at))-julianday(p.order_date) END) AS avg_actual_lead_days
        FROM suppliers s LEFT JOIN purchase_orders p ON p.supplier_id=s.id GROUP BY s.id ORDER BY s.name""")
    if df.empty:return df
    df["total_pos"]=df["total_pos"].fillna(0).astype(int);df["completed_pos"]=df["completed_pos"].fillna(0).astype(int);df["on_time_pos"]=df["on_time_pos"].fillna(0).astype(int)
    df["on_time_pct"]=[round(a/b*100,1) if b else None for a,b in zip(df.on_time_pos,df.completed_pos)]
    df["performance_basis"]=["Completed PO timestamps" if n else "Insufficient completed-order history" for n in df.completed_pos]
    return df
