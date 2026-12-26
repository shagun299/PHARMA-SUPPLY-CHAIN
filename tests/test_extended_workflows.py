import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import db
from src.logic import (ValidationError,allocate_material_batch,create_purchase_order_multi,issue_from_batch,record_inventory_transaction,set_batch_quality_status,reorder_recommendations,supplier_performance)
class ExtendedWorkflowTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"test.db";self.patch=patch.object(db,"DB_PATH",self.path);self.patch.start()
  db.init_db();db._query_df_cached.clear();db._query_one_cached.clear()
  with db.transaction() as conn:
   conn.execute("INSERT INTO apis(material_code,name,unit,minimum_stock) VALUES('API-X','API X','kg',10)")
   conn.execute("INSERT INTO suppliers(supplier_code,name,country,qualification_status) VALUES('SUP-X','Supplier X','India','Approved')")
   conn.execute("INSERT INTO supplier_apis(supplier_id,api_id) VALUES(1,1)")
   conn.execute("INSERT INTO warehouses(code,name,is_default) VALUES('WH-X','Warehouse X',0)")
 def tearDown(self):self.patch.stop();self.tmp.cleanup()
 def add_stock(self,q=100):record_inventory_transaction(1,"Receipt",q,1,"GRN-X")
 def test_batch_release_issue_syncs_stock(self):
  self.add_stock();bid=allocate_material_batch(1,1,1,"LOT-X",40,"2026-01-01","2027-01-01")
  self.assertEqual(float(db.query_one("SELECT quarantined FROM inventory WHERE api_id=1")["quarantined"]),40)
  set_batch_quality_status(bid,"Released","QA verified");issue_from_batch(bid,10,"ISS-X")
  self.assertEqual(float(db.query_one("SELECT on_hand FROM inventory WHERE api_id=1")["on_hand"]),90)
  self.assertEqual(float(db.query_one("SELECT current_qty FROM material_batches WHERE id=?",(bid,))["current_qty"]),30)
 def test_batch_allocation_cannot_exceed_stock(self):
  self.add_stock(20)
  with self.assertRaises(ValidationError):allocate_material_batch(1,1,1,"LOT-X",21,"2026-01-01","2027-01-01")
 def test_rejected_batch_cannot_be_released(self):
  self.add_stock(20);bid=allocate_material_batch(1,1,1,"LOT-R",10,"2026-01-01","2027-01-01");set_batch_quality_status(bid,"Rejected","Failed test")
  with self.assertRaises(ValidationError):set_batch_quality_status(bid,"Released","retry")
 def test_multiline_po(self):
  with db.transaction() as conn:
   conn.execute("INSERT INTO apis(material_code,name,unit) VALUES('API-Y','API Y','kg')");conn.execute("INSERT INTO supplier_apis(supplier_id,api_id) VALUES(1,2)")
  po=create_purchase_order_multi("PO-MULTI",1,"2026-12-01","2026-12-20",[{"api_id":1,"quantity":10,"unit_price":100},{"api_id":2,"quantity":20,"unit_price":200}])
  self.assertEqual(int(db.query_one("SELECT COUNT(*) AS n FROM purchase_order_items WHERE purchase_order_id=?",(po,))["n"]),2)
 def test_duplicate_lines_rejected(self):
  with self.assertRaises(ValidationError):create_purchase_order_multi("PO-DUP",1,"2026-12-01","2026-12-20",[{"api_id":1,"quantity":10},{"api_id":1,"quantity":20}])
 def test_expired_batch_cannot_be_released_or_issued(self):
  from datetime import date,timedelta
  self.add_stock(20)
  expired=(date.today()-timedelta(days=1)).isoformat()
  mfg=(date.today()-timedelta(days=365)).isoformat()
  bid=allocate_material_batch(1,1,1,"LOT-EXPIRED",10,mfg,expired)
  with self.assertRaises(ValidationError):set_batch_quality_status(bid,"Released","QA check")
  with db.transaction() as conn:
   conn.execute("UPDATE inventory SET quarantined=quarantined-10 WHERE api_id=1")
   conn.execute("UPDATE material_batches SET quality_status='Released' WHERE id=?",(bid,))
  with self.assertRaises(ValidationError):issue_from_batch(bid,1,"ISS-EXPIRED")

 def test_supplier_and_reorder_read_models(self):
  self.add_stock(100)
  recommendations=reorder_recommendations()
  self.assertEqual(len(recommendations),1)
  self.assertEqual(recommendations.iloc[0]["material_code"],"API-X")
  scorecard=supplier_performance()
  self.assertEqual(len(scorecard),1)
  self.assertEqual(int(scorecard.iloc[0]["total_pos"]),0)
  self.assertIsNone(scorecard.iloc[0]["on_time_pct"])

if __name__=="__main__":unittest.main()
