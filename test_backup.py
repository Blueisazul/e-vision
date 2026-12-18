import unittest,tempfile,sqlite3
from pathlib import Path
from database_backup import backup_database,restore_database
from persistence import migrate

class BackupTests(unittest.TestCase):
 def test_backup_restore_into_new_path_and_no_overwrite(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);db=root/'active.db';migrate(db);c=sqlite3.connect(db);c.execute("insert into investigations(name,created_at) values('sample','now')");c.commit();c.close()
   backup=root/'backup.db';meta=backup_database(db,backup);restored=root/'restored.db';restore_database(backup,restored)
   c=sqlite3.connect(restored);self.assertEqual(c.execute('select name from investigations').fetchone()[0],'sample');self.assertEqual(c.execute('pragma integrity_check').fetchone()[0],'ok');c.close()
   with self.assertRaises(FileExistsError):restore_database(backup,restored)
   self.assertEqual(meta['integrity'],'ok')
if __name__=='__main__':unittest.main()
