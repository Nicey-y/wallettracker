import os
import time
from datetime import datetime, timezone

import database

BACKUP_DIR = os.getenv("BACKUP_DIR", "backups")
BACKUP_INTERVAL_DAYS = 32
KEEP_BACKUPS = 3


def _list_backups() -> list[str]:
    if not os.path.isdir(BACKUP_DIR):
        return []
    files = [
        os.path.join(BACKUP_DIR, f)
        for f in os.listdir(BACKUP_DIR)
        if f.startswith("wallettracker_") and f.endswith(".db")
    ]
    return sorted(files, key=os.path.getmtime)  # oldest first


async def create_backup(conn=None) -> str:
    if conn is None:
        conn = await database.get_conn()
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(BACKUP_DIR, f"wallettracker_{stamp}.db")

    await conn.commit() # -> VACUUM can't run mid-transaction
    await conn.execute("VACUUM INTO ?", (path,)) # consistent snapshot, safe while the bot runs

    for old in _list_backups()[:-KEEP_BACKUPS]: # keep newest 3
        os.remove(old)
    return path


async def backup_if_due(conn=None):
    files = _list_backups()
    if files:
        age_days = (time.time() - os.path.getmtime(files[-1])) / 86400
        if age_days < BACKUP_INTERVAL_DAYS:
            return None
    return await create_backup(conn)