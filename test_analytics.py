import unittest,tempfile,json,zipfile,sqlite3
from pathlib import Path
from analytics import analyze,canonical,terms,export_all,classify_concept

def cap(i,title,tags,queries): return {'product_id':str(i),'title':title,'tags':tags,'queries':queries,'current':10,'original':20,'discount_shown':50}
class AnalyticsTests(unittest.TestCase):
 def test_variants_normalize(self):
  self.assertEqual(canonical('xmas'),'christmas'); self.assertEqual(canonical('retro'),'vintage')
 def test_generic_clusters_are_labeled_and_never_opportunities(self):
  self.assertEqual(classify_concept('short'),'descriptive_attribute')
  self.assertEqual(classify_concept('adult'),'descriptive_attribute')
  self.assertEqual(classify_concept('snowman'),'specific_concept')
  data=[cap(1,'Adult short sleeve snowman shirt',['adult snowman','short sleeve'],['adult snowman short sleeve']),cap(2,'Snowman adult short sleeve tee',['snowman art','short sleeve'],['adult snowman'])]
  r=analyze(data)
  self.assertTrue(all(x['concept'] not in {'adult','short','sleeve','themed'} for x in r['opportunities']))
  self.assertTrue(all(x['semantic_type'] and x['interpretability'] for x in r['clusters']))
  self.assertTrue(all(x['confidence']=='low_observed_association' for x in r['opportunities']))
 def test_generic_terms_excluded_and_specific_cluster(self):
  data=[cap(1,'Snowman chalk art', ['chalk snowman','minimal snowman'],['chalk snowman shirt']),cap(2,'Snow man drawing',['snowman art','chalk drawing'],['snowman chalk art'])]
  r=analyze(data); concepts={x['concept'] for x in r['clusters']}
  self.assertNotIn('shirt',concepts); self.assertTrue(concepts & {'snowman','chalk','drawing'})
  self.assertTrue(all(x['listing_ids'] for x in r['clusters']))
 def test_insufficient_and_reproducible(self):
  d=[cap(1,'Unique lunar fox',['lunar fox'],['lunar fox tee'])]
  a=analyze(d); self.assertEqual(a,analyze(d)); self.assertEqual(a['opportunity_result'],'insufficient_evidence')
 def test_export_content_consistent(self):
  d=[cap(1,'Snowman chalk art',['chalk snowman'],['snowman chalk art']),cap(2,'Snow man drawing',['snowman art'],['snowman chalk art'])]
  r=analyze(d)
  with tempfile.TemporaryDirectory() as t:
   files=export_all(r,d,t); j=json.loads(Path(files[2]).read_text()); md=Path(files[0]).read_text()
   self.assertEqual(j['analysis']['clusters'],r['clusters']); self.assertEqual(j['analysis']['capture_count'],len(j['captures'])); self.assertIn('Limitations',md); self.assertTrue(Path(files[3]).stat().st_size>0); self.assertTrue(Path(files[4]).stat().st_size>0)
   from openpyxl import load_workbook
   w=load_workbook(files[3],read_only=True); self.assertEqual(w['Summary']['B2'].value,r['capture_count']); self.assertIn('Clusters',w.sheetnames); w.close()
   with zipfile.ZipFile(files[4]) as z: self.assertEqual(set(z.namelist()),{'analysis.json','analysis.md','consolidated-research.md','analysis.xlsx'}); self.assertTrue(z.testzip() is None)
 def test_empty_export_has_no_empty_result_sheets(self):
  r=analyze([])
  with tempfile.TemporaryDirectory() as t:
   f=export_all(r,[],t);from openpyxl import load_workbook
   w=load_workbook(f[3],read_only=True);self.assertEqual(w.sheetnames,['Summary']);w.close()
if __name__=='__main__':unittest.main()
