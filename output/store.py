import sqlite3
import json
from config import DB_PATH

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            created_at TEXT,
            doc_list TEXT,
            consolidated TEXT,
            individual TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_run(report: dict):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT OR REPLACE INTO runs VALUES (?, ?, ?, ?, ?)
    """, (
        report["run_id"],
        report["generated_at"],
        report["documents_analyzed"],
        report["consolidated_register"],
        json.dumps(report["individual_findings"])
    ))
    conn.commit()
    conn.close()

def get_run(run_id: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "run_id": row[0],
        "created_at": row[1],
        "doc_list": row[2],
        "consolidated": row[3],
        "individual": json.loads(row[4])
    }