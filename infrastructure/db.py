import os, sqlite3
from pathlib import Path
from contextlib import contextmanager
from dotenv import load_dotenv
load_dotenv()
@contextmanager
def banco():
    c=sqlite3.connect(os.getenv('DB_PATH','raizes.db'),timeout=10)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        c.execute('BEGIN IMMEDIATE')
        yield c
        c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()
def migrar():
    with banco() as c:
        c.executescript(Path(__file__).with_name('001.sql').read_text(encoding='utf-8'))
