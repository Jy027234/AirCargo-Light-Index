-- AirCargo Light Index Demo schema
-- 核心设计：少表、宽表、公式配置化、LLM归一化。

CREATE TABLE raw_input (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE normalized_fact (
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
