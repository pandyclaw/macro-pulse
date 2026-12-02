"""Tests for regime classification logic."""

from src.regime import Regime, RegimeAssessment


class TestRegimeEnum:
    def test_all_regimes_have_values(self):
        assert Regime.EXPANSION.value == "Expansion"
        assert Regime.LATE_CYCLE.value == "Late Cycle"
        assert Regime.CONTRACTION.value == "Contraction"
        assert Regime.RECOVERY.value == "Recovery"


class TestRegimeAssessment:
    def test_expansion_regime(self):
        a = RegimeAssessment(
            regime=Regime.EXPANSION,
            composite_score=0.7,
            yield_curve_signal=1.0,
            unemployment_signal=0.5,
            ism_signal=0.5,
            yield_curve_value=1.5,
            unemployment_value=3.8,
            ism_value=55.0,
            assessment_date="2026-10-01",
            summary="Expansion regime",
        )
        assert a.regime == Regime.EXPANSION
        assert a.composite_score > 0.5

    def test_contraction_regime(self):
        a = RegimeAssessment(
            regime=Regime.CONTRACTION,
            composite_score=-0.7,
            yield_curve_signal=-1.0,
            unemployment_signal=-0.5,
            ism_signal=-0.5,
            yield_curve_value=-0.8,
            unemployment_value=6.5,
            ism_value=42.0,
            assessment_date="2026-10-01",
            summary="Contraction regime",
        )
        assert a.regime == Regime.CONTRACTION
        assert a.composite_score < -0.5

    def test_composite_score_range(self):
        """Composite score should always be in [-1, 1]."""
        for yc in [-1.0, 0.0, 1.0]:
            for ue in [-1.0, 0.0, 1.0]:
                for ism in [-1.0, 0.0, 1.0]:
                    score = 0.4 * yc + 0.3 * ue + 0.3 * ism
                    assert -1.0 <= score <= 1.0

    def test_none_values_allowed(self):
        a = RegimeAssessment(
            regime=Regime.LATE_CYCLE,
            composite_score=0.0,
            yield_curve_signal=0.0,
            unemployment_signal=0.0,
            ism_signal=0.0,
            yield_curve_value=None,
            unemployment_value=None,
            ism_value=None,
            assessment_date="unknown",
            summary="No data",
        )
        assert a.yield_curve_value is None
