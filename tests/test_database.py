import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import db
from src.logic import ValidationError, create_purchase_order, receive_purchase_order_item, record_inventory_transaction


class DatabaseWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.patcher = patch.object(db, "DB_PATH", self.db_path)
        self.patcher.start()
        db.init_db()
        with db.transaction() as conn:
            conn.execute("INSERT INTO apis(material_code,name,unit,minimum_stock) VALUES('API-TEST-1','Test API','kg',10)")
            conn.execute("INSERT INTO suppliers(supplier_code,name,country,qualification_status) VALUES('SUP-TEST-1','Test Supplier','India','Approved')")
            conn.execute("INSERT INTO supplier_apis(supplier_id,api_id) VALUES(1,1)")

    def tearDown(self):
        self.patcher.stop()
        self.temp_dir.cleanup()

    def test_inventory_receipt_and_issue(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        record_inventory_transaction(api_id, "Receipt", 100, 1)
        record_inventory_transaction(api_id, "Issue", 25, -1)
        stock = db.query_one("SELECT on_hand FROM inventory WHERE api_id=?", (api_id,))
        self.assertEqual(float(stock["on_hand"]), 75.0)

    def test_prevent_negative_inventory(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        with self.assertRaises(ValidationError):
            record_inventory_transaction(api_id, "Issue", 1, -1)

    def test_po_receipt_updates_inventory_and_status(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        supplier_id = int(db.query_one("SELECT id FROM suppliers WHERE supplier_code='SUP-TEST-1'")["id"])
        po_id = create_purchase_order("PO-TEST-1", supplier_id, "2026-12-01", "2026-12-20", api_id, 50, 120)
        item_id = int(db.query_one("SELECT id FROM purchase_order_items WHERE purchase_order_id=?", (po_id,))["id"])
        with db.transaction() as conn:
            conn.execute("UPDATE purchase_orders SET status='Confirmed' WHERE id=?", (po_id,))
        receive_purchase_order_item(item_id, 20, "GRN-TEST-1")
        stock = db.query_one("SELECT on_hand FROM inventory WHERE api_id=?", (api_id,))
        po = db.query_one("SELECT status FROM purchase_orders WHERE id=?", (po_id,))
        item = db.query_one("SELECT received_qty FROM purchase_order_items WHERE id=?", (item_id,))
        self.assertEqual(float(stock["on_hand"]), 20.0)
        self.assertEqual(float(item["received_qty"]), 20.0)
        self.assertEqual(po["status"], "Partially Received")

    def test_prevent_over_receipt(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        supplier_id = int(db.query_one("SELECT id FROM suppliers WHERE supplier_code='SUP-TEST-1'")["id"])
        po_id = create_purchase_order("PO-TEST-2", supplier_id, "2026-12-01", "2026-12-20", api_id, 10, 120)
        item_id = int(db.query_one("SELECT id FROM purchase_order_items WHERE purchase_order_id=?", (po_id,))["id"])
        with db.transaction() as conn:
            conn.execute("UPDATE purchase_orders SET status='Confirmed' WHERE id=?", (po_id,))
        with self.assertRaises(ValidationError):
            receive_purchase_order_item(item_id, 11)

    def test_demo_seed_is_idempotent_and_marked_simulated(self):
        from src.seed import seed_demo_data

        with db.transaction() as conn:
            conn.execute("DELETE FROM suppliers")
            conn.execute("DELETE FROM apis")
        self.assertTrue(seed_demo_data())
        self.assertFalse(seed_demo_data())
        self.assertEqual(int(db.query_one("SELECT COUNT(*) AS n FROM apis")["n"]), 5)
        self.assertEqual(int(db.query_one("SELECT COUNT(*) AS n FROM suppliers")["n"]), 4)
        self.assertEqual(int(db.query_one("SELECT COUNT(*) AS n FROM import_statistics WHERE is_simulated=1")["n"]), 13)

    def test_purchase_order_requires_approved_supplier(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        supplier_id = int(db.query_one("SELECT id FROM suppliers WHERE supplier_code='SUP-TEST-1'")["id"])
        with db.transaction() as conn:
            conn.execute("UPDATE suppliers SET qualification_status='Under Evaluation' WHERE id=?", (supplier_id,))
        with self.assertRaises(ValidationError):
            create_purchase_order("PO-TEST-UNAPPROVED", supplier_id, "2026-12-01", "2026-12-20", api_id, 10, 100)

    def test_pending_purchase_order_cannot_be_received(self):
        api_id = int(db.query_one("SELECT id FROM apis WHERE material_code='API-TEST-1'")["id"])
        supplier_id = int(db.query_one("SELECT id FROM suppliers WHERE supplier_code='SUP-TEST-1'")["id"])
        po_id = create_purchase_order("PO-TEST-PENDING", supplier_id, "2026-12-01", "2026-12-20", api_id, 10, 100)
        item_id = int(db.query_one("SELECT id FROM purchase_order_items WHERE purchase_order_id=?", (po_id,))["id"])
        with self.assertRaises(ValidationError):
            receive_purchase_order_item(item_id, 1)


if __name__ == "__main__":
    unittest.main()
