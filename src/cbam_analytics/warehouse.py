from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_csv_tables(database_path: str | Path, tables: dict[str, str | Path]) -> None:
    """Load CSV inputs into DuckDB tables; replace tables on each reproducible run."""
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError("DuckDB is required. Install requirements.txt first.") from exc
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(str(database_path))
    try:
        for table, path in tables.items():
            frame = pd.read_csv(
                path, dtype={"cn_code": "string", "partner_code": "string", "flow_code": "string"}
            )
            db.register("_incoming", frame)
            db.execute(f'CREATE OR REPLACE TABLE "{table}" AS SELECT * FROM _incoming')
            db.unregister("_incoming")
    finally:
        db.close()


def export_table(database_path: str | Path, table: str, output_path: str | Path) -> None:
    import duckdb

    db = duckdb.connect(str(database_path), read_only=True)
    try:
        frame = db.execute(f'SELECT * FROM "{table}"').df()
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(output_path, index=False)
    finally:
        db.close()
