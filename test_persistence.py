import unittest,tempfile,sqlite3
from pathlib import Path
from persistence import migrate,run_analysis,latest_analysis,compare
from test_analytics import cap
import json
class PersistenceTests(unittest.TestCase):
 def test_save_reload_idempotent_reprocess_integrity(self):
  with tempfile.TemporaryDirectory() as td:
   db=Path(td)/'x.db';migrate(db); c=sqlite3.connect(db);c.execute("insert into investigations(name,created_at) values('synthetic','now')"); iid=c.execute('select id from investigations').fetchone()[0]
   for n in range(2): c.execute('insert into captures(investigation_id,raw_id,listing_id,payload) values(?,?,?,?)',(iid,1,None,json.dumps(cap(n,'Snowman drawing',['snowman art'],['snowman drawing']))))
   # establish required FK parent for test captures
   c.execute("insert into raw_imports(investigation_id,raw_text,sha256,imported_at) values(?,?,?,?)",(iid,'raw','hash','now'));c.execute('update captures set raw_id=1');c.commit();c.close()
   first=run_analysis(db,iid);second=run_analysis(db,iid)
   self.assertEqual(first['id'],second['id']);self.assertEqual(latest_analysis(db,iid)['payload'],first['payload'])
   c=sqlite3.connect(db);self.assertEqual(c.execute('select count(*) from analysis_runs').fetchone()[0],1);self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok');self.assertEqual(c.execute('pragma foreign_key_check').fetchall(),[]);c.close()
 def test_compare_evidence(self):
  a=cap(1,'Snowman shirt',['snowman art'],['winter snowman']);b=cap(2,'Snowman drawing',['winter art'],['snowman']);r=compare(a,b);self.assertIn('snowman',r['title']['normalized_shared']);self.assertEqual(r['evidence']['left_listing'],'1')
if __name__=='__main__':unittest.main()
