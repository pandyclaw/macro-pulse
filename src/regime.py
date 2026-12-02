"""Market regime classification using macro indicators.

Classifies the current macro environment into one of four regimes:
- EXPANSION: Economy growing, favorable conditions
- LATE_CYCLE: Growth slowing, overheating signals
- CONTRACTION: Recession or near-recession conditions
- RECOVERY: Transitioning from contraction to expansion

Uses a rules-based approach with three primary signals:
1. Yield curve (10Y-2Y spread): inversion = recession warning
2. Unemployment trend: rising = deterioration
3. ISM Manufacturing: below 50 = contraction

Each signal is scored -1 (bearish) to +1 (bullish). The composite
score maps to a regime classification.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import duckdb

from src.ingest import DB_PATH


class Regime(Enum):
    EXPANSION = "Expansion"
    LATE_CYCLE = "Late Cycle"
    CONTRACTION = "Contraction"
    RECOVERY = "Recovery"


@dataclass
class RegimeAssessment:
    """Full regime classification with supporting signals."""

    regime: Regime
    composite_score: float  # -1 (bearish) to +1 (bullish)
    yield_curve_signal: float
    unemployment_signal: float
    ism_signal: float
    yield_curve_value: float | None
    unemployment_value: float | None
    ism_value: float | None
    assessment_date: str
    summary: str


def _get_recent_values(conn: duckdb.DuckDBPyConnection, series_id: str, n: int = 6) -> list[float]:
    """Get the most recent n values for a series."""
    rows = conn.execute(
        """
        SELECT value FROM series
        WHERE series_id = ? AND value IS NOT NULL
        ORDER BY date DESC
        LIMIT ?
        """,
        [series_id, n],
    ).fetchall()
    return [r[0] for r in rows]


def classify_regime() -> RegimeAssessment:
    """Classify the current macro regime from stored FRED data.

    Returns
    -------
    RegimeAssessment with regime, signals, and narrative summary
    """
    conn = duckdb.connect(str(DB_PATH), read_only=True)

    # 1. Yield curve signal
    spread_values = _get_recent_values(conn, "T10Y2Y", 3)
    yc_value = spread_values[0] if spread_values else None
    if yc_value is not None:
        if yc_value < -0.5:
            yc_signal = -1.0  # Deeply inverted
        elif yc_value < 0:
            yc_signal = -0.5  # Mildly inverted
        elif yc_value < 0.5:
            yc_signal = 0.25  # Flat
        else:
            yc_signal = 1.0  # Normal steepness
    else:
        yc_signal = 0.0

    # 2. Unemployment signal (trend-based)
    unemp_values = _get_recent_values(conn, "UNRATE", 6)
    unemp_value = unemp_values[0] if unemp_values else None
    if len(unemp_values) >= 3:
        recent_avg = sum(unemp_values[:3]) / 3
        older_avg = sum(unemp_values[3:]) / max(len(unemp_values[3:]), 1)
        delta = recent_avg - older_avg
        if delta > 0.5:
            unemp_signal = -1.0  # Rising fast
        elif delta > 0.1:
            unemp_signal = -0.5  # Rising
        elif delta < -0.3:
            unemp_signal = 1.0  # Falling
        else:
            unemp_signal = 0.25  # Stable/low
    else:
        unemp_signal = 0.0

    # 3. Manufacturing employment signal (proxy for ISM)
    mfg_values = _get_recent_values(conn, "MANEMP", 6)
    ism_value = mfg_values[0] if mfg_values else None
    if len(mfg_values) >= 3:
        recent = sum(mfg_values[:3]) / 3
        older = sum(mfg_values[3:]) / max(len(mfg_values[3:]), 1)
        mfg_delta = (recent - older) / older * 100 if older != 0 else 0
        if mfg_delta > 1:
            ism_signal = 1.0  # Growing
        elif mfg_delta > 0:
            ism_signal = 0.5  # Stable
        elif mfg_delta > -1:
            ism_signal = -0.5  # Declining
        else:
            ism_signal = -1.0  # Contracting
    else:
        ism_signal = 0.0

    conn.close()

    # Composite score (weighted average)
    composite = 0.4 * yc_signal + 0.3 * unemp_signal + 0.3 * ism_signal

    # Map to regime
    if composite >= 0.5:
        regime = Regime.EXPANSION
    elif composite >= 0.0:
        regime = Regime.LATE_CYCLE
    elif composite >= -0.5:
        regime = Regime.RECOVERY
    else:
        regime = Regime.CONTRACTION

    # Latest date
    try:
        conn2 = duckdb.connect(str(DB_PATH), read_only=True)
        date_row = conn2.execute("SELECT MAX(date) FROM series").fetchone()
        assessment_date = str(date_row[0]) if date_row else "unknown"
        conn2.close()
    except Exception:
        assessment_date = "unknown"

    # Build summary
    parts = []
    if yc_value is not None:
        parts.append(f"Yield curve: {yc_value:+.2f}% ({'inverted' if yc_value < 0 else 'normal'})")
    if unemp_value is not None:
        parts.append(f"Unemployment: {unemp_value:.1f}%")
    if ism_value is not None:
        parts.append(f"ISM: {ism_value:.1f} ({'expansion' if ism_value >= 50 else 'contraction'})")
    summary = f"{regime.value} regime (score: {composite:+.2f}). {'. '.join(parts)}."

    return RegimeAssessment(
        regime=regime,
        composite_score=composite,
        yield_curve_signal=yc_signal,
        unemployment_signal=unemp_signal,
        ism_signal=ism_signal,
        yield_curve_value=yc_value,
        unemployment_value=unemp_value,
        ism_value=ism_value,
        assessment_date=assessment_date,
        summary=summary,
    )
