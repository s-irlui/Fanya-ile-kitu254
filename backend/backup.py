"""Consistent scheduled SQLite snapshots. Copy them to encrypted off-server storage."""
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import server as s

def snapshot(destination):
    target=Path(destination)
    s.require(not target.exists() and target.resolve()!=s.DB_PATH.resolve(),"Choose a new backup file.")
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    # Create privately before sqlite opens the file.
    descriptor=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(descriptor)
    try:
        with closing(sqlite3.connect(s.DB_PATH)) as source, closing(sqlite3.connect(target)) as result:
            source.backup(result,pages=256,sleep=.01)
            s.require(result.execute("PRAGMA integrity_check").fetchone()[0]=="ok","Backup integrity check failed.",500)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target

def scheduled():
    folder=os.getenv("BACKUP_DIRECTORY")
    if not folder:
        return None
    with s.database() as db:
        last=db.execute("SELECT value FROM metadata WHERE key='last_backup_at'").fetchone()
        lease=db.execute("SELECT value FROM metadata WHERE key='backup_lease'").fetchone()
        now=time.time()
        if (last and float(last[0])>now-86400) or (lease and float(lease[0])>now-900):
            return None
        db.execute("INSERT OR REPLACE INTO metadata VALUES('backup_lease',?)",(str(now),))
    name="app-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"-"+s.secrets.token_hex(4)+".sqlite3"
    target=snapshot(Path(folder)/name)
    with s.database() as db:
        db.execute("INSERT OR REPLACE INTO metadata VALUES('last_backup_at',?)",(str(time.time()),))
    return target
