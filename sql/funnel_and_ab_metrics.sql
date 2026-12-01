-- ============================================================================
-- E-Commerce Checkout Funnel & A/B Experimentation SQL Queries
-- ============================================================================

-- Q1: Overall Funnel Progression & Conversion Rate by Variant
SELECT
    variant,
    COUNT(*) AS total_sessions,
    SUM(viewed_product) AS product_views,
    SUM(added_to_cart) AS add_to_carts,
    SUM(initiated_checkout) AS checkouts_initiated,
    SUM(completed_order) AS orders_completed,
    ROUND(SUM(viewed_product) * 100.0 / COUNT(*), 2) AS view_rate_pct,
    ROUND(SUM(added_to_cart) * 100.0 / NULLIF(SUM(viewed_product), 0), 2) AS view_to_cart_pct,
    ROUND(SUM(initiated_checkout) * 100.0 / NULLIF(SUM(added_to_cart), 0), 2) AS cart_to_checkout_pct,
    ROUND(SUM(completed_order) * 100.0 / NULLIF(SUM(initiated_checkout), 0), 2) AS checkout_completion_pct,
    ROUND(SUM(completed_order) * 100.0 / COUNT(*), 2) AS overall_cvr_pct,
    ROUND(AVG(CASE WHEN completed_order = 1 THEN order_value_inr END), 2) AS avg_order_value_inr,
    ROUND(AVG(CASE WHEN initiated_checkout = 1 THEN checkout_duration_sec END), 1) AS avg_checkout_sec
FROM ab_sessions
GROUP BY variant
ORDER BY variant;


-- Q2: Device-Level Conversion Lift Breakdown
WITH device_stats AS (
    SELECT
        device,
        variant,
        COUNT(*) AS sessions,
        SUM(completed_order) AS orders,
        ROUND(SUM(completed_order) * 100.0 / COUNT(*), 2) AS cvr_pct
    FROM ab_sessions
    GROUP BY device, variant
)
SELECT
    c.device,
    c.sessions AS control_sessions,
    t.sessions AS treatment_sessions,
    c.cvr_pct AS control_cvr_pct,
    t.cvr_pct AS treatment_cvr_pct,
    ROUND(t.cvr_pct - c.cvr_pct, 2) AS abs_lift_pp,
    ROUND((t.cvr_pct - c.cvr_pct) * 100.0 / NULLIF(c.cvr_pct, 0), 2) AS rel_lift_pct
FROM device_stats c
JOIN device_stats t ON c.device = t.device AND c.variant = 'control' AND t.variant = 'treatment'
ORDER BY rel_lift_pct DESC;


-- Q3: User Segment Conversion & AOV Comparison
WITH seg_stats AS (
    SELECT
        user_type,
        variant,
        COUNT(*) AS sessions,
        SUM(completed_order) AS orders,
        ROUND(SUM(completed_order) * 100.0 / COUNT(*), 2) AS cvr_pct,
        ROUND(AVG(CASE WHEN completed_order = 1 THEN order_value_inr END), 2) AS aov_inr
    FROM ab_sessions
    GROUP BY user_type, variant
)
SELECT
    c.user_type,
    c.cvr_pct AS control_cvr_pct,
    t.cvr_pct AS treatment_cvr_pct,
    ROUND((t.cvr_pct - c.cvr_pct) * 100.0 / NULLIF(c.cvr_pct, 0), 2) AS rel_lift_pct,
    c.aov_inr AS control_aov_inr,
    t.aov_inr AS treatment_aov_inr
FROM seg_stats c
JOIN seg_stats t ON c.user_type = t.user_type AND c.variant = 'control' AND t.variant = 'treatment'
ORDER BY rel_lift_pct DESC;


-- Q4: Daily Experiment Stability Check (Novelty / Drift Detection)
SELECT
    session_date,
    ROUND(SUM(CASE WHEN variant = 'control' THEN completed_order ELSE 0 END) * 100.0 /
          NULLIF(SUM(CASE WHEN variant = 'control' THEN 1 ELSE 0 END), 0), 2) AS control_cvr_pct,
    ROUND(SUM(CASE WHEN variant = 'treatment' THEN completed_order ELSE 0 END) * 100.0 /
          NULLIF(SUM(CASE WHEN variant = 'treatment' THEN 1 ELSE 0 END), 0), 2) AS treatment_cvr_pct
FROM ab_sessions
GROUP BY session_date
ORDER BY session_date;
