import json,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from analytics import analyze

ENGINE_VERSION='vision-analytics-0.2'
def connect(path):
 c=sqlite3.connect(path); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def migrate(path):
 c=connect(path)
 c.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY,applied_at TEXT NOT NULL)')
 c.executescript('''CREATE TABLE IF NOT EXISTS investigations(id INTEGER PRIMARY KEY,name TEXT NOT NULL,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS raw_imports(id INTEGER PRIMARY KEY,investigation_id INTEGER NOT NULL REFERENCES investigations(id),raw_text TEXT NOT NULL,sha256 TEXT NOT NULL,imported_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS listings(id INTEGER PRIMARY KEY,product_id TEXT UNIQUE,url TEXT);
 CREATE TABLE IF NOT EXISTS captures(id INTEGER PRIMARY KEY,investigation_id INTEGER NOT NULL REFERENCES investigations(id),raw_id INTEGER NOT NULL REFERENCES raw_imports(id),listing_id INTEGER REFERENCES listings(id),payload TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS analysis_runs(id INTEGER PRIMARY KEY,investigation_id INTEGER NOT NULL REFERENCES investigations(id),engine_version TEXT NOT NULL,created_at TEXT NOT NULL,payload TEXT NOT NULL,source_hash TEXT NOT NULL, UNIQUE(investigation_id,engine_version,source_hash));''')
 c.execute('INSERT OR IGNORE INTO schema_migrations(version,applied_at) VALUES(1,?)',(datetime.now(timezone.utc).isoformat(),)); c.commit(); c.close()
def run_analysis(path,iid):
 migrate(path); c=connect(path)
 rows=c.execute('SELECT payload FROM captures WHERE investigation_id=? ORDER BY id',(iid,)).fetchall()
 if not rows: raise ValueError('Investigation has no captures')
 records=[json.loads(r['payload']) for r in rows]; source_hash=__import__('hashlib').sha256(''.join(r['payload'] for r in rows).encode()).hexdigest()
 cached=c.execute('SELECT * FROM analysis_runs WHERE investigation_id=? AND engine_version=? AND source_hash=?',(iid,ENGINE_VERSION,source_hash)).fetchone()
 if cached:
  c.close(); return dict(cached)|{'payload':json.loads(cached['payload'])}
 payload=json.dumps(analyze(records),ensure_ascii=False)
 with c:
  c.execute('INSERT OR IGNORE INTO analysis_runs(investigation_id,engine_version,created_at,payload,source_hash) VALUES(?,?,?,?,?)',(iid,ENGINE_VERSION,datetime.now(timezone.utc).isoformat(),payload,source_hash))
  run=c.execute('SELECT * FROM analysis_runs WHERE investigation_id=? AND engine_version=? AND source_hash=?',(iid,ENGINE_VERSION,source_hash)).fetchone()
 c.close(); return dict(run)|{'payload':json.loads(run['payload'])}
def latest_analysis(path,iid):
 c=connect(path); row=c.execute('SELECT * FROM analysis_runs WHERE investigation_id=? ORDER BY id DESC LIMIT 1',(iid,)).fetchone();c.close()
 return None if row is None else dict(row)|{'payload':json.loads(row['payload'])}
def compare(a,b):
 from analytics import terms
 A={'title':a['title'],'tags':a['tags'],'queries':a['queries']}; B={'title':b['title'],'tags':b['tags'],'queries':b['queries']}; out={}
 for field in A:
  left=set(terms(' '.join(A[field]) if isinstance(A[field],list) else A[field]));right=set(terms(' '.join(B[field]) if isinstance(B[field],list) else B[field]))
  out[field]={'exact_shared':sorted(set(x.casefold() for x in (A[field] if isinstance(A[field],list) else [A[field]]))&set(x.casefold() for x in (B[field] if isinstance(B[field],list) else [B[field]]))),'normalized_shared':sorted(left&right),'only_left':sorted(left-right),'only_right':sorted(right-left)}
 out['prices']={'left_current':a.get('current'),'right_current':b.get('current'),'left_discount':a.get('discount_calculated'),'right_discount':b.get('discount_calculated'),'basis':'observed values only'}
 out['evidence']={'left_listing':a.get('product_id'),'right_listing':b.get('product_id'),'semantic_interpretation':'normalized token overlap; not demand or competitive advantage'}
 return out
