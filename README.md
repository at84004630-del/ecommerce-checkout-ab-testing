# E-Commerce Checkout Funnel & A/B Experimentation Analytics

**Tech Stack:** Python (Pandas, NumPy, SciPy, Matplotlib, Seaborn) • SQL (CTEs & Funnel Aggregations) • Hypothesis Testing (Two-Proportion Z-Test, Chi-Square SRM, Welch's t-test)

A **50,000-session A/B test & funnel analysis** comparing a faster **1-Click UPI Checkout + Size-Guide Popup** (`treatment`) against the standard 4-step checkout (`control`) to answer:
1. **Where do shoppers drop off most in the purchase funnel?**
2. **Does the new checkout increase completed orders without lowering average order value?**
3. **Should the product team roll out the feature to 100% of users?**

---

## Experiment Scorecard & Statistical Validation

| Metric | Control (`n = 24,959`) | Treatment (`n = 25,041`) | Lift / Delta | Statistical Significance |
| :--- | :---: | :---: | :---: | :--- |
| **Traffic Split (SRM Check)** | 49.92% | 50.08% | — | **Passed** ($\chi^2 = 0.1345$, $p = 0.7138$) |
| **Overall Session CVR** | **9.09%** | **11.24%** | **+23.61% rel (+2.15 pp)** | **$z = 7.94$, $p = 2.00 \times 10^{-15}$** (95% CI: `[1.62, 2.68] pp`) |
| **Checkout Completion Rate** | **63.03%** | **69.16%** | **+9.72% rel (+6.13 pp)** | **$z = 5.67$, $p = 1.46 \times 10^{-8}$** (Power = `0.9999`) |
| **Avg Checkout Duration** | 93.9 sec | **56.3 sec** | **-40.1% faster** | **$p < 0.0001$** |
| **Guardrail: AOV (INR)** | ₹1,853.59 | ₹1,869.74 | +₹16.15 | **$p = 0.43$** (No degradation) |

---

## Visual Insights

### 1. Full-Funnel Drop-off Comparison
![Funnel Dropoff](assets/01_funnel_dropoff.png)
- Size-confidence badges increased **View-to-Cart rate** from **34.04% -> 36.16%**, while 1-Click UPI Checkout raised **Checkout Completion** from **63.03% -> 69.16%**.

### 2. Primary Conversion Lift & Confidence Interval
![Conversion Lift](assets/02_ab_conversion_lift.png)

### 3. Platform & Segment Breakdown
![Device Lift Breakdown](assets/03_device_lift_breakdown.png)
- **Returning Users** saw a **+25.76% relative lift** (`8.93% -> 11.23%`), **New Users** gained **+24.19%** (`7.44% -> 9.24%`), and **Insider Members** gained **+20.59%** (`11.95% -> 14.41%`).
- Across platforms, **Android App** (`+24.32%`), **Mobile Web** (`+22.13%`), **iOS App** (`+15.49%`), and **Desktop** (`+42.96%`) all demonstrated positive lift.

### Ship Recommendation
**SHIP TO 100% PRODUCTION.** SRM passed, primary conversion lift (+23.61% relative) is statistically significant at $p < 0.001$ with ~100% achieved power, checkout latency dropped by 40.1%, and Average Order Value remained intact.

---

## Repository Structure

```text
├── assets/                        # Funnel & A/B test lift visualizations (PNG)
├── data/ab_checkout_sessions.csv  # 50,000 deterministic clickstream sessions
├── outputs/
│   ├── ab_experiment_summary.json # SRM, Z-test, CI, power & guardrail statistics
│   └── q1..q4_results.csv         # SQL funnel & segment exports
├── sql/funnel_and_ab_metrics.sql  # Funnel, device lift, user segment & daily stability SQL
├── src/
│   ├── generate_ab_data.py        # 50,000-session A/B data generator (seed=108)
│   └── analyze_ab_test.py         # SQLite funnel runner + SciPy statistical testing
└── tests/test_ab_suite.py         # Funnel monotonicity, SRM & Z-test verification
```

## How to Run Locally

```bash
pip install -r requirements.txt
python src/analyze_ab_test.py
pytest -v
```
