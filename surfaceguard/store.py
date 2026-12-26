import json, os, sqlite3
from contextlib import closing

def connect():
    db = sqlite3.connect(os.getenv("SG_DB", "surfaceguard.db"))
    db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, result TEXT)")
    return db

def save(result):
    with closing(connect()) as db, db:
        return db.execute("INSERT INTO runs(result) VALUES (?)", (json.dumps(result),)).lastrowid

def load(run_id):
    with closing(connect()) as db:
        row = db.execute("SELECT result FROM runs WHERE id=?", (run_id,)).fetchone()
    return json.loads(row[0]) if row else None
