"""FRED API data ingestion into DuckDB.

Fetches key macroeconomic series from the FRED API (free, no auth required
for the public JSON endpoint) and stores them in a local DuckDB database.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb
import httpx
import pandas as pd

FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv"
DB_PATH = Path("data/macro.duckdb")

# Key macro series: ID → human-readable name
SERIES = {
    "GDP": "Real GDP",
    "CPIAUCSL": "CPI (All Urban)",
    "PCEPILFE": "Core PCE",
    "UNRATE": "Unemployment Rate",
    "FEDFUNDS": "Fed Funds Rate",
    "T10Y2Y": "10Y-2Y Spread",
    "T10Y3M": "10Y-3M Spread",
    "MANEMP": "Manufacturing Employment",
    "HOUST": "Housing Starts",
    "RSAFS": "Retail Sales",
    "UMCSENT": "Consumer Sentiment",
    "VIXCLS": "VIX",
    "SP500": "S&P 500",
    "BAMLH0A0HYM2": "High Yield Spread",
}


def get_connection() -> duckdb.DuckDBPyConnection:
    """Get a DuckDB connection, creating schema if needed."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS series (
            series_id VARCHAR NOT NULL,
            series_name VARCHAR,
            date DATE NOT NULL,
            value DOUBLE,
            fetched_at TIMESTAMP DEFAULT current_timestamp,
            PRIMARY KEY (series_id, date)
        )
    """)
    return conn


def fetch_series(series_id: str, start: str = "2000-01-01") -> pd.DataFrame:
    """Fetch a FRED series as a DataFrame.

    Uses the public CSV endpoint which doesn't require an API key.

    Parameters
    ----------
    series_id : FRED series ID (e.g., "GDP", "UNRATE")
    start : Start date (YYYY-MM-DD)

    Returns
    -------
    DataFrame with columns [date, value]
    """
    params = f"id={series_id}&cosd={start}&fscale=lin&fq=Monthly&fam=avg&nd={start}"
    url = f"{FRED_BASE}?{params}"
    resp = httpx.get(url, timeout=30, follow_redirects=True)
    resp.raise_for_status()

    lines = resp.text.strip().split("\n")
    if len(lines) < 2:
        return pd.DataFrame(columns=["date", "value"])

    rows = []
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) >= 2:
            try:
                date = datetime.strptime(parts[0].strip(), "%Y-%m-%d").date()
                val = float(parts[1].strip()) if parts[1].strip() != "." else None
                if val is not None:
                    rows.append({"date": date, "value": val})
            except (ValueError, IndexError):
                continue

    return pd.DataFrame(rows)


def ingest_all(start: str = "2000-01-01") -> dict[str, int]:
    """Fetch and store all series. Returns dict of series_id → row count."""
    conn = get_connection()
    results = {}

    for series_id, name in SERIES.items():
        try:
            df = fetch_series(series_id, start=start)
            if df.empty:
                results[series_id] = 0
                continue

            for _, row in df.iterrows():
                conn.execute(
                    """
                    INSERT OR REPLACE INTO series (series_id, series_name, date, value)
                    VALUES (?, ?, ?, ?)
                    """,
                    [series_id, name, row["date"], row["value"]],
                )

            results[series_id] = len(df)
        except Exception as e:
            results[series_id] = -1
            print(f"  Error fetching {series_id}: {e}")

    conn.close()
    return results


def query_latest() -> list[dict]:
    """Get the most recent value for each series."""
    conn = get_connection()
    rows = conn.execute("""
        WITH latest AS (
            SELECT series_id, series_name, MAX(date) as max_date
            FROM series
            GROUP BY series_id, series_name
        )
        SELECT l.series_id, l.series_name, l.max_date, s.value
        FROM latest l
        JOIN series s ON l.series_id = s.series_id AND l.max_date = s.date
        ORDER BY l.series_id
    """).fetchall()
    conn.close()

    return [{"series_id": r[0], "name": r[1], "date": str(r[2]), "value": r[3]} for r in rows]
