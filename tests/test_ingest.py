"""Tests for FRED data ingestion."""

from src.ingest import SERIES


class TestSeriesConfig:
    def test_all_series_have_names(self):
        for series_id, name in SERIES.items():
            assert isinstance(series_id, str)
            assert isinstance(name, str)
            assert len(name) > 0

    def test_key_series_present(self):
        assert "GDP" in SERIES
        assert "UNRATE" in SERIES
        assert "FEDFUNDS" in SERIES
        assert "T10Y2Y" in SERIES
        assert "CPIAUCSL" in SERIES

    def test_series_count(self):
        assert len(SERIES) >= 10
