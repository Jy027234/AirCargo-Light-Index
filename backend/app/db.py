import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "aircargo_light.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS raw_input (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT NOT NULL,
            source_type TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS normalized_fact (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            raw_input_id INTEGER,
            fact_type TEXT NOT NULL,
            flight_no TEXT,
            flight_date TEXT,
            origin TEXT,
            dest TEXT,
            route TEXT,
            awb_no TEXT,
            uld_id TEXT,
            position TEXT,
            cargo_type TEXT,
            pieces INTEGER,
            weight_kg REAL,
            chargeable_weight REAL,
            price_100kg REAL,
            price_4t REAL,
            price_5t REAL,
            metadata_json TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS formula_config (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            formula TEXT NOT NULL,
            weight REAL DEFAULT 1.0,
            enabled INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS index_result (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            scope TEXT NOT NULL,
            route TEXT,
            value REAL NOT NULL,
            unit TEXT,
            explanation TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.commit()
    conn.close()
