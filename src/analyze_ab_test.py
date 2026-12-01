"""
A/B Experiment Statistical Testing & Funnel Analysis Runner.
Performs:
- SQLite Funnel SQL Queries
- Sample Ratio Mismatch (SRM) Chi-Square Test
- Two-Proportion Z-Test (Primary Metric: Session-to-Order CVR & Checkout Completion)
- 95% Confidence Intervals & Achieved Statistical Power
- Welch's t-test on Guardrail Metrics (AOV & Checkout Time)
- Publication-quality PNG charts & JSON/CSV exports
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
import seaborn as sns

from generate_ab_data import generate_ab_sessions


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "ab_checkout_sessions.csv"
SQL_PATH = ROOT / "sql" / "funnel_and_ab_metrics.sql"
OUT_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"


def two_proportion_z_test(x1: int, n1: int, x2: int, n2: int, alpha: float = 0.05) -> dict:
    """Two-sided two-proportion z-test (treatment=2 vs control=1)."""
    p1 = x1 / n1
    p2 = x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z_stat = (p2 - p1) / se_pool
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))

    # Unpooled SE for 95% CI of difference
    se_diff = math.sqrt((p1 * (1 - p1)) / n1 + (p2 * (1 - p2)) / n2)
    z_crit = float(stats.norm.ppf(1 - alpha / 2))
    diff = p2 - p1
    ci_low = diff - z_crit * se_diff
    ci_high = diff + z_crit * se_diff

    # Post-hoc statistical power
    ncp = abs(diff) / se_diff
    power = float(1 - stats.norm.cdf(z_crit - ncp) + stats.norm.cdf(-z_crit - ncp))

    return {
        "control_rate": round(p1, 6),
        "treatment_rate": round(p2, 6),
        "abs_diff_pp": round(diff * 100, 3),
        "rel_lift_pct": round((diff / p1) * 100, 2),
        "ci_95_abs_pp": [round(ci_low * 100, 3), round(ci_high * 100, 3)],
        "z_stat": round(z_stat, 4),
        "p_value": p_val,
        "significant_at_0_05": bool(p_val < alpha),
        "statistical_power": round(power, 4),
    }


def srm_chi_square(n_control: int, n_treatment: int) -> dict:
    """Verify 50/50 randomization split via Chi-Square Goodness-of-Fit."""
    total = n_control + n_treatment
    chi2, p_val = stats.chisquare([n_control, n_treatment], f_exp=[total / 2, total / 2])
    return {
        "control_n": int(n_control),
        "treatment_n": int(n_treatment),
        "control_share_pct": round(n_control * 100 / total, 2),
        "chi2_stat": round(float(chi2), 4),
        "p_value": round(float(p_val), 4),
        "srm_passed": bool(p_val > 0.01),
    }


def split_queries(sql_text: str) -> list[tuple[str, str]]:
    queries, name, lines = [], None, []
    for line in sql_text.splitlines():
        if line.strip().startswith("-- Q"):
            if name and lines:
                queries.append((name, "\n".join(lines).strip()))
            name = line.strip().lstrip("- ").split(":")[0].strip()
            lines = []
        elif name is not None:
            lines.append(line)
    if name and lines:
        queries.append((name, "\n".join(lines).strip()))
    return queries


def generate_charts(df: pd.DataFrame, sql_results: dict[str, pd.DataFrame], stats_summary: dict) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # 1. Funnel Drop-off Chart
    q1 = sql_results["Q1"].set_index("variant")
    stages = ["total_sessions", "product_views", "add_to_carts", "checkouts_initiated", "orders_completed"]
    labels = ["All Sessions", "Product View", "Add to Cart", "Checkout Start", "Order Completed"]

    ctrl_pct = [q1.loc["control", s] * 100 / q1.loc["control", "total_sessions"] for s in stages]
    trt_pct = [q1.loc["treatment", s] * 100 / q1.loc["treatment", "total_sessions"] for s in stages]

    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(10, 4.8))
    b1 = ax.bar(x - w / 2, ctrl_pct, width=w, color="#64748b", label="Control (Standard)")
    b2 = ax.bar(x + w / 2, trt_pct, width=w, color="#0d9488", label="Treatment (Express 1-Click + Fit Nudge)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("% of Total Sessions")
    ax.set_ylim(0, 115)
    ax.set_title("E-Commerce Conversion Funnel: Control vs. Treatment", fontweight="bold")
    ax.legend()
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "01_funnel_dropoff.png", dpi=180)
    plt.close()

    # 2. Primary Metric & 95% CI Lift
    ov = stats_summary["overall_cvr_test"]
    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    rates = [ov["control_rate"] * 100, ov["treatment_rate"] * 100]
    bars = ax.bar(["Control", "Treatment"], rates, width=0.45, color=["#64748b", "#0d9488"])
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 0.25, f"{h:.2f}%", ha="center", fontweight="bold", fontsize=11)
    ax.set_ylim(0, max(rates) * 1.35)
    ax.set_ylabel("Session-to-Order Conversion Rate (%)")
    ax.set_title(
        f"Overall Conversion Lift: +{ov['rel_lift_pct']}% Relative (+{ov['abs_diff_pp']} pp, p={ov['p_value']:.2e})",
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "02_ab_conversion_lift.png", dpi=180)
    plt.close()

    # 3. Device-Level Relative Lift
    q2 = sql_results["Q2"].sort_values("rel_lift_pct", ascending=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    bars = ax.barh(q2["device"], q2["rel_lift_pct"], color="#2563eb")
    for i, v in enumerate(q2["rel_lift_pct"]):
        ax.text(v + 0.4, i, f"+{v:.1f}%", va="center", fontweight="bold", fontsize=9.5)
    ax.set_xlim(0, q2["rel_lift_pct"].max() * 1.25)
    ax.set_xlabel("Relative Conversion Lift (%)")
    ax.set_title("Treatment Relative Lift by Device Platform", fontweight="bold")
    plt.tight_layout()
    plt.savefig(ASSETS_DIR / "03_device_lift_breakdown.png", dpi=180)
    plt.close()


def main() -> None:
    if not DATA_PATH.exists():
        generate_ab_sessions(DATA_PATH.parent)

    df = pd.read_csv(DATA_PATH)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Load into SQLite & run SQL suite
    conn = sqlite3.connect(":memory:")
    df.to_sql("ab_sessions", conn, index=False)
    sql_results: dict[str, pd.DataFrame] = {}
    for qid, stmt in split_queries(SQL_PATH.read_text(encoding="utf-8")):
        res = pd.read_sql_query(stmt, conn)
        sql_results[qid] = res
        res.to_csv(OUT_DIR / f"{qid.lower()}_results.csv", index=False)
    conn.close()

    ctrl = df[df["variant"] == "control"]
    trt = df[df["variant"] == "treatment"]

    srm = srm_chi_square(len(ctrl), len(trt))
    cvr_test = two_proportion_z_test(
        int(ctrl["completed_order"].sum()),
        len(ctrl),
        int(trt["completed_order"].sum()),
        len(trt),
    )
    chk_test = two_proportion_z_test(
        int(ctrl["completed_order"].sum()),
        int(ctrl["initiated_checkout"].sum()),
        int(trt["completed_order"].sum()),
        int(trt["initiated_checkout"].sum()),
    )

    # Guardrail: Welch t-test on AOV (only converters)
    ctrl_aov = ctrl.loc[ctrl["completed_order"] == 1, "order_value_inr"]
    trt_aov = trt.loc[trt["completed_order"] == 1, "order_value_inr"]
    aov_t, aov_p = stats.ttest_ind(trt_aov, ctrl_aov, equal_var=False)

    # Guardrail: Checkout duration reduction
    ctrl_dur = ctrl.loc[ctrl["initiated_checkout"] == 1, "checkout_duration_sec"]
    trt_dur = trt.loc[trt["initiated_checkout"] == 1, "checkout_duration_sec"]
    dur_t, dur_p = stats.ttest_ind(trt_dur, ctrl_dur, equal_var=False)

    summary = {
        "total_sessions": int(len(df)),
        "srm_check": srm,
        "overall_cvr_test": cvr_test,
        "checkout_completion_test": chk_test,
        "guardrail_aov": {
            "control_aov_inr": round(float(ctrl_aov.mean()), 2),
            "treatment_aov_inr": round(float(trt_aov.mean()), 2),
            "p_value": round(float(aov_p), 4),
            "no_aov_degradation": bool(aov_p > 0.05 or trt_aov.mean() >= ctrl_aov.mean()),
        },
        "checkout_duration": {
            "control_avg_sec": round(float(ctrl_dur.mean()), 1),
            "treatment_avg_sec": round(float(trt_dur.mean()), 1),
            "reduction_pct": round(float((ctrl_dur.mean() - trt_dur.mean()) * 100 / ctrl_dur.mean()), 1),
            "p_value": float(dur_p),
        },
    }
    (OUT_DIR / "ab_experiment_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    generate_charts(df, sql_results, summary)

    print("=== FUNNEL SUMMARY (Q1) ===")
    print(sql_results["Q1"].to_string(index=False))
    print("\n=== DEVICE LIFT (Q2) ===")
    print(sql_results["Q2"].to_string(index=False))
    print("\n=== STATISTICAL TEST SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
