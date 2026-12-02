# macro-pulse

![CI](https://github.com/pandyclaw/macro-pulse/actions/workflows/ci.yml/badge.svg)

Macro regime monitor that ingests FRED economic data into DuckDB, classifies the current market regime (Expansion / Late Cycle / Contraction / Recovery), and surfaces it through a CLI dashboard.

```
$ macro-pulse regime

╭──────────── Macro Regime ────────────╮
│ EXPANSION                            │
│                                      │
│ Composite score: +0.55               │
│ Assessment date: 2026-11-01          │
│                                      │
│ Yield curve: +1.20% (normal).        │
│ Unemployment: 4.1%. ISM: 52.3       │
│ (expansion).                         │
╰──────────────────────────────────────╯
┏━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━┳━━━━━━━━┓
┃ Signal                  ┃ Value ┃ Score ┃ Weight ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━╇━━━━━━━━┩
│ Yield Curve (10Y-2Y)    │  1.20 │ +1.00 │   40%  │
│ Unemployment Trend      │  4.10 │ +0.25 │   30%  │
│ ISM Manufacturing       │ 52.30 │ +0.50 │   30%  │
└─────────────────────────┴───────┴───────┴────────┘
```

## Why this exists

Macro context matters for every investment decision. This tool automates the process of pulling the key indicators, computing regime signals, and presenting a clear assessment — the same workflow an analyst would do manually with FRED and a spreadsheet, but reproducible and queryable with SQL.

## Install

```bash
git clone https://github.com/pandyclaw/macro-pulse.git
cd macro-pulse
pip install -e .
```

Requires Python 3.11+. No API keys — uses FRED's public CSV endpoint.

## Usage

```bash
# Fetch all 14 FRED series (GDP, CPI, unemployment, yield curve, etc.)
macro-pulse ingest

# Classify current macro regime
macro-pulse regime

# Show all latest values + regime
macro-pulse dashboard
```

## Regime Classification

Three signals, rules-based:

| Signal | Source | Bullish | Bearish |
|--------|--------|---------|---------|
| Yield Curve | 10Y-2Y spread | >0.5% (normal) | <0 (inverted) |
| Unemployment | UNRATE trend | Falling | Rising >0.5pp |
| ISM Manufacturing | NAPMNI | >55 | <45 |

Composite score = 40% yield curve + 30% unemployment + 30% ISM. Maps to four regimes:

| Score | Regime |
|-------|--------|
| >0.5 | Expansion |
| 0 to 0.5 | Late Cycle |
| -0.5 to 0 | Recovery |
| <-0.5 | Contraction |

## Data

14 FRED series stored in a local DuckDB database:

| Series | Description |
|--------|-------------|
| GDP | Real GDP |
| CPIAUCSL | CPI (All Urban) |
| PCEPILFE | Core PCE |
| UNRATE | Unemployment Rate |
| FEDFUNDS | Fed Funds Rate |
| T10Y2Y | 10Y-2Y Treasury Spread |
| T10Y3M | 10Y-3M Treasury Spread |
| NAPMNI | ISM Manufacturing |
| HOUST | Housing Starts |
| RSAFS | Retail Sales |
| UMCSENT | Consumer Sentiment |
| VIXCLS | VIX |
| SP500 | S&P 500 |
| BAMLH0A0HYM2 | High Yield Spread |

All data is queryable via SQL:

```sql
-- Connect to data/macro.duckdb
SELECT series_id, date, value
FROM series
WHERE series_id = 'T10Y2Y'
  AND date >= '2024-01-01'
ORDER BY date;
```

## Architecture

```
src/
  ingest.py    # FRED API → DuckDB pipeline (14 series, public CSV endpoint)
  regime.py    # Rules-based regime classification (3 signals, 4 regimes)
  cli.py       # Click CLI with Rich terminal output
```

## License

MIT
