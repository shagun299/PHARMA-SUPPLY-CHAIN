from __future__ import annotations

from .db import log_activity, transaction


def seed_demo_data() -> bool:
    """Load clearly labelled illustrative records once; returns True if loaded."""
    with transaction() as conn:
        count = conn.execute("SELECT COUNT(*) FROM apis").fetchone()[0]
        if count:
            return False

        api_records = [
            ("API-MET-001", "Metformin Hydrochloride", "API", "29252990", "kg", "Store as per approved label and specification", "High", 250),
            ("API-PAR-002", "Paracetamol", "API", "29242990", "kg", "Store as per approved label and specification", "High", 300),
            ("API-ATO-003", "Atorvastatin Calcium", "API", "29242990", "kg", "Protect from light and moisture as per approved label", "Critical", 60),
            ("KSM-CEF-004", "Cefixime Intermediate (Illustrative)", "Intermediate", "29419090", "kg", "As per material specification", "Medium", 100),
            ("EXC-MCC-005", "Microcrystalline Cellulose", "Excipient", "39129090", "kg", "Store in a dry area", "Low", 200),
        ]
        api_ids: dict[str, int] = {}
        for record in api_records:
            cur = conn.execute(
                """INSERT INTO apis(material_code,name,category,hs_code,unit,storage_requirements,criticality,minimum_stock)
                   VALUES(?,?,?,?,?,?,?,?)""", record
            )
            api_ids[record[0]] = int(cur.lastrowid)

        supplier_records = [
            ("SUP-IN-001", "Northstar Pharma Ingredients", "Manufacturer", "India", "Procurement Desk", "procurement@example.test", "+91-00000-00001", "Approved", 12, "Illustrative demo supplier; not a real vendor."),
            ("SUP-IN-002", "Deccan API Works", "Manufacturer", "India", "Quality Desk", "quality@example.test", "+91-00000-00002", "Under Evaluation", 18, "Illustrative demo supplier; qualification pending."),
            ("SUP-CN-003", "Eastbridge Chemical Trading", "Trader", "China", "Sales Desk", "sales@example.test", "+86-000-000-000", "Approved", 28, "Illustrative demo supplier; not a real vendor."),
            ("SUP-DE-004", "Rheinland Life Science Materials", "Distributor", "Germany", "Supply Desk", "supply@example.test", "+49-000-0000", "Suspended", 35, "Illustrative demo supplier; currently suspended in demo data."),
        ]
        supplier_ids: dict[str, int] = {}
        for record in supplier_records:
            cur = conn.execute(
                """INSERT INTO suppliers(supplier_code,name,supplier_type,country,contact_person,email,phone,
                   qualification_status,typical_lead_time_days,notes) VALUES(?,?,?,?,?,?,?,?,?,?)""", record
            )
            supplier_ids[record[0]] = int(cur.lastrowid)

        relationships = [
            ("SUP-IN-001", "API-MET-001"), ("SUP-IN-001", "API-PAR-002"),
            ("SUP-IN-002", "API-MET-001"), ("SUP-CN-003", "API-PAR-002"),
            ("SUP-CN-003", "API-ATO-003"), ("SUP-DE-004", "API-ATO-003"),
        ]
        conn.executemany(
            "INSERT INTO supplier_apis(supplier_id,api_id) VALUES(?,?)",
            [(supplier_ids[s], api_ids[a]) for s, a in relationships],
        )

        inventory_records = [
            ("API-MET-001", 720, 80, 0), ("API-PAR-002", 410, 0, 20),
            ("API-ATO-003", 48, 5, 0), ("KSM-CEF-004", 260, 0, 0),
            ("EXC-MCC-005", 980, 100, 0),
        ]
        for code, on_hand, reserved, quarantined in inventory_records:
            api_id = api_ids[code]
            conn.execute(
                "INSERT INTO inventory(api_id,on_hand,reserved,quarantined) VALUES(?,?,?,?)",
                (api_id, on_hand, reserved, quarantined),
            )
            opening_balance = on_hand - (120 if code == "API-PAR-002" else 0)
            if opening_balance > 0:
                conn.execute(
                    """INSERT INTO inventory_transactions(transaction_ref,api_id,transaction_type,quantity,direction,reference,notes)
                       VALUES(?,?,'Opening Balance',?,1,'DEMO-SEED','Simulated opening balance')""",
                    (f"DEMO-OPEN-{code}", api_id, opening_balance),
                )
            if code == "API-PAR-002":
                conn.execute(
                    """INSERT INTO inventory_transactions(transaction_ref,api_id,transaction_type,quantity,direction,reference,notes)
                       VALUES(?,?,'Receipt',?,1,'PO-DEMO-1002','Simulated receipt against partially received demo order')""",
                    (f"DEMO-RECEIPT-{code}", api_id, 120),
                )

        po1 = conn.execute(
            "INSERT INTO purchase_orders(po_number,supplier_id,order_date,expected_delivery_date,status,notes) VALUES(?,?,?,?,?,?)",
            ("PO-DEMO-1001", supplier_ids["SUP-IN-001"], "2026-12-12", "2027-01-05", "Confirmed", "Simulated demo purchase order."),
        ).lastrowid
        conn.execute(
            "INSERT INTO purchase_order_items(purchase_order_id,api_id,ordered_qty,received_qty,unit_price,unit) VALUES(?,?,?,?,?,?)",
            (po1, api_ids["API-MET-001"], 500, 0, 820, "kg"),
        )
        po2 = conn.execute(
            "INSERT INTO purchase_orders(po_number,supplier_id,order_date,expected_delivery_date,status,notes) VALUES(?,?,?,?,?,?)",
            ("PO-DEMO-1002", supplier_ids["SUP-CN-003"], "2026-12-01", "2026-12-20", "Partially Received", "Simulated demo purchase order."),
        ).lastrowid
        conn.execute(
            "INSERT INTO purchase_order_items(purchase_order_id,api_id,ordered_qty,received_qty,unit_price,unit) VALUES(?,?,?,?,?,?)",
            (po2, api_ids["API-PAR-002"], 300, 120, 690, "kg"),
        )

        imports = [
            ("2025-01", "29242990", "Paracetamol-related tariff category (demo mapping)", "India", 12000000, 18000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-01", "29242990", "Paracetamol-related tariff category (demo mapping)", "China", 26000000, 39000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-01", "29242990", "Paracetamol-related tariff category (demo mapping)", "Germany", 5000000, 6000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-02", "29242990", "Paracetamol-related tariff category (demo mapping)", "India", 13500000, 19500, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-02", "29242990", "Paracetamol-related tariff category (demo mapping)", "China", 24000000, 36000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-02", "29242990", "Paracetamol-related tariff category (demo mapping)", "Germany", 5500000, 6500, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-03", "29242990", "Paracetamol-related tariff category (demo mapping)", "India", 14000000, 20000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-03", "29242990", "Paracetamol-related tariff category (demo mapping)", "China", 29000000, 42000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-03", "29242990", "Paracetamol-related tariff category (demo mapping)", "Germany", 4500000, 5500, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-01", "29252990", "Metformin tariff classification (demo mapping)", "China", 18000000, 27000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-01", "29252990", "Metformin tariff classification (demo mapping)", "India", 9000000, 14000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-02", "29252990", "Metformin tariff classification (demo mapping)", "China", 21000000, 30000, "kg", "SIMULATED DEMO DATA", 1),
            ("2025-02", "29252990", "Metformin tariff classification (demo mapping)", "India", 9500000, 14500, "kg", "SIMULATED DEMO DATA", 1),
        ]
        conn.executemany(
            """INSERT INTO import_statistics(period,hs_code,product_description,country,import_value_inr,
               import_quantity,quantity_unit,data_source,is_simulated) VALUES(?,?,?,?,?,?,?,?,?)""",
            imports,
        )
        log_activity(conn, "Loaded", "Demo data", None, "Illustrative demo dataset loaded. All demo procurement and trade figures are simulated.")
        return True
