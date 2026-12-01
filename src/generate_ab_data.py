"""
Deterministic E-Commerce Clickstream & A/B Experiment Data Generator.
Simulates 50,000 user sessions testing an Express 1-Click UPI Checkout &
Size-Confidence Nudge (treatment) vs. Standard Checkout (control).
"""

from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
import numpy as np


def generate_ab_sessions(
    output_dir: Path,
    n_sessions: int = 50000,
    seed: int = 108,
) -> Path:
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    devices = ["Android App", "iOS App", "Mobile Web", "Desktop"]
    device_probs = [0.54, 0.20, 0.16, 0.10]

    user_types = ["New", "Returning", "Insider"]
    user_probs = [0.34, 0.44, 0.22]

    categories = ["Apparel", "Footwear", "Accessories & Beauty"]
    cat_probs = [0.58, 0.24, 0.18]

    start_dt = date(2026, 2, 1)  # 28-day controlled experiment

    chosen_variants = rng.choice(["control", "treatment"], size=n_sessions, p=[0.50, 0.50])
    chosen_devices = rng.choice(devices, size=n_sessions, p=device_probs)
    chosen_users = rng.choice(user_types, size=n_sessions, p=user_probs)
    chosen_cats = rng.choice(categories, size=n_sessions, p=cat_probs)
    chosen_days = rng.integers(0, 28, size=n_sessions)

    out_path = output_dir / "ab_checkout_sessions.csv"
    fieldnames = [
        "session_id",
        "session_date",
        "user_id",
        "variant",
        "device",
        "user_type",
        "primary_category",
        "viewed_product",
        "added_to_cart",
        "initiated_checkout",
        "completed_order",
        "order_value_inr",
        "checkout_duration_sec",
    ]

    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for i in range(n_sessions):
            variant = str(chosen_variants[i])
            device = str(chosen_devices[i])
            utype = str(chosen_users[i])
            cat = str(chosen_cats[i])
            dt = (start_dt + timedelta(days=int(chosen_days[i]))).isoformat()

            # Stage 1 -> 2: Product View (~72-78%)
            p_view = 0.72 + (0.05 if utype == "Insider" else (0.02 if utype == "Returning" else 0.0))
            if device in ("Android App", "iOS App"):
                p_view += 0.03
            viewed = int(rng.random() < p_view)

            # Stage 2 -> 3: Add to Cart (depends on product view + treatment size-confidence nudge)
            atc = 0
            if viewed:
                p_atc = 0.34 if cat != "Footwear" else 0.31
                if utype == "Insider":
                    p_atc += 0.05
                if variant == "treatment":
                    p_atc += 0.018  # size-confidence badge reduces sizing hesitation
                atc = int(rng.random() < p_atc)

            # Stage 3 -> 4: Initiate Checkout
            chk = 0
            if atc:
                p_chk = 0.58 if device in ("Android App", "iOS App") else 0.49
                if variant == "treatment":
                    p_chk += 0.025
                chk = int(rng.random() < p_chk)

            # Stage 4 -> 5: Complete Order (Express 1-Click UPI Checkout lift)
            order = 0
            order_val = 0.0
            chk_sec = 0.0
            if chk:
                base_comp = 0.56 if utype == "New" else (0.64 if utype == "Returning" else 0.71)
                if device == "Mobile Web":
                    base_comp -= 0.07
                if variant == "treatment":
                    # Strongest lift on Mobile App / Web where UPI 1-click removes friction
                    base_comp += 0.068 if device != "Desktop" else 0.032

                order = int(rng.random() < min(base_comp, 0.92))
                mean_sec = 94.0 if variant == "control" else 56.0
                chk_sec = round(float(max(14.0, rng.normal(mean_sec, 18.0))), 1)

                if order:
                    base_aov = 1799.0 if cat == "Apparel" else (2399.0 if cat == "Footwear" else 999.0)
                    if utype == "Insider":
                        base_aov *= 1.12
                    order_val = round(float(max(399.0, rng.normal(base_aov, base_aov * 0.28))), 2)

            writer.writerow(
                {
                    "session_id": f"SESS_{i + 1:06d}",
                    "session_date": dt,
                    "user_id": f"USR_{int(rng.integers(1, 32000)):06d}",
                    "variant": variant,
                    "device": device,
                    "user_type": utype,
                    "primary_category": cat,
                    "viewed_product": viewed,
                    "added_to_cart": atc,
                    "initiated_checkout": chk,
                    "completed_order": order,
                    "order_value_inr": order_val,
                    "checkout_duration_sec": chk_sec,
                }
            )

    return out_path


if __name__ == "__main__":
    out = generate_ab_sessions(Path(__file__).resolve().parents[1] / "data")
    print(f"Generated A/B experiment dataset at {out}")
