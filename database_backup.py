"""Consistent SQLite backup/restore helpers for local operator use."""
import hashlib,json,sqlite3
from datetime import datetime,timezone
from pathlib import Path

def backup_database(source, backup_file):
 source=Path(source); backup_file=Path(backup_file); backup_file.parent.mkdir(parents=True,exist_ok=True)
 src=sqlite3.connect(source.resolve().as_uri()+'?mode=ro',uri=True); dst=sqlite3.connect(backup_file)
 try:
  src.backup(dst); dst.commit()
  integrity=dst.execute('PRAGMA integrity_check').fetchone()[0]
  fk=dst.execute('PRAGMA foreign_key_check').fetchall()
  if integrity!='ok' or fk: raise sqlite3.DatabaseError(f'Backup verification failed: {integrity}; foreign_keys={fk}')
 finally: dst.close();src.close()
 digest=hashlib.sha256(backup_file.read_bytes()).hexdigest()
 manifest={'created_at':datetime.now(timezone.utc).isoformat(),'source_name':source.name,'backup_name':backup_file.name,'sha256':digest,'integrity':'ok'}
 backup_file.with_suffix(backup_file.suffix+'.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 return manifest

def restore_database(backup_file,target_file):
 """Restore only to a new, non-existing target path; never overwrite a database."""
 backup_file=Path(backup_file);target_file=Path(target_file)
 if target_file.exists(): raise FileExistsError(f'Restore target already exists: {target_file}')
 manifest_path=backup_file.with_suffix(backup_file.suffix+'.json')
 manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
 if hashlib.sha256(backup_file.read_bytes()).hexdigest()!=manifest['sha256']: raise ValueError('Backup hash does not match manifest')
 source=sqlite3.connect(backup_file.resolve().as_uri()+'?mode=ro',uri=True);target_file.parent.mkdir(parents=True,exist_ok=True);target=sqlite3.connect(target_file)
 try:
  source.backup(target);target.commit()
  if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or target.execute('PRAGMA foreign_key_check').fetchall(): raise sqlite3.DatabaseError('Restored database failed integrity checks')
 finally:target.close();source.close()
 return target_file
