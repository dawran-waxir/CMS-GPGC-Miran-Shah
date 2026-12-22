"""Full JSON backup and restore (into an empty database only)."""
import json, sys
from datetime import date, datetime

from sqlalchemy import select, insert, func, text, Date, DateTime

from .models import Base, User
from .permissions import require, audit, Invalid

def dump(db):
    data = {t.name: [dict(r._mapping) for r in db.execute(select(t))] for t in Base.metadata.sorted_tables}
    return json.dumps({"format": "gpgc-cms-backup-1", "tables": data}, default=lambda v: v.isoformat())

def export_backup(db, actor_id):
    require(db, actor_id, "system.manage")
    audit(db, actor_id, "backup_exported")
    db.flush()
    return dump(db)

def restore(db, payload):
    doc = json.loads(payload)
    if doc.get("format") != "gpgc-cms-backup-1":
        raise Invalid("Not a GPGC CMS backup file.")
    if db.scalar(select(func.count()).select_from(User)):
        raise Invalid("Restore only into an empty database.")
    for table in Base.metadata.sorted_tables:
        rows = doc["tables"].get(table.name, [])
        for row in rows:
            for col in table.columns:
                v = row.get(col.name)
                if v and isinstance(col.type, DateTime):
                    row[col.name] = datetime.fromisoformat(v)
                elif v and isinstance(col.type, Date):
                    row[col.name] = date.fromisoformat(v)
        if rows:
            db.execute(insert(table), rows)
            if db.get_bind().dialect.name == "postgresql" and "id" in table.columns:
                db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table.name}','id'), (SELECT MAX(id) FROM {table.name}))"))

if __name__ == "__main__":
    # python -m cms.backup backup FILE | restore FILE   (uses DATABASE_URL)
    from .db import init_db, session_scope
    if len(sys.argv) != 3 or sys.argv[1] not in ("backup", "restore"):
        raise SystemExit("usage: python -m cms.backup backup|restore FILE")
    init_db()
    with session_scope() as db:
        if sys.argv[1] == "backup":
            with open(sys.argv[2], "w", encoding="utf-8") as f:
                f.write(dump(db))
        else:
            with open(sys.argv[2], encoding="utf-8") as f:
                restore(db, f.read())
    print("done")
