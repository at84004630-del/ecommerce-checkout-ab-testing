"""Tests for Checkout Funnel & A/B Experimentation statistical suite."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from generate_ab_data import generate_ab_sessions
from analyze_ab_test import srm_chi_square, two_proportion_z_test
import pandas as pd


def test_ab_pipeline_and_math(tmp_path: Path):
    csv_path = generate_ab_sessions(tmp_path, n_sessions=4000, seed=99)
    df = pd.read_csv(csv_path)
    assert len(df) == 4000

    # Funnel monotonicity invariant: order <= checkout <= cart <= view
    assert (df["completed_order"] <= df["initiated_checkout"]).all()
    assert (df["initiated_checkout"] <= df["added_to_cart"]).all()
    assert (df["added_to_cart"] <= df["viewed_product"]).all()

    srm = srm_chi_square(2005, 1995)
    assert srm["srm_passed"] is True

    zres = two_proportion_z_test(200, 2000, 260, 2000)
    assert zres["significant_at_0_05"] is True
    assert zres["rel_lift_pct"] == 30.0
