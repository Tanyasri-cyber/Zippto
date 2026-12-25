-- Zippto Night Owl: All 12 Mandatory Business Questions (PostgreSQL)
-- Definitions:
--   Night = 00:00 to 04:00 IST (hour_ist >= 0 AND hour_ist < 4)
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (Weeks 9-16)
--   Cleaned delivered orders only; refunds linked via parent_order_id; store-night calendar includes zero-order nights.

-- Q1: Number of delivered orders after cleaning across all 16 weeks
-- [Q1]
SELECT COUNT(*) AS delivered_orders_16w
FROM orders_delivered;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
-- [Q2]
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv)::NUMERIC, 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv)::NUMERIC, 2) AS refund_gmv_inr,
    ROUND(SUM(net_gmv)::NUMERIC, 2) AS net_gmv_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: Percentage share of night orders since launch
-- [Q3]
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_share_pct
FROM orders_delivered
WHERE since_launch = TRUE;

-- Q4: Average GMV order value (AOV) for night and day orders since launch
-- [Q4]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv)::NUMERIC, 2) AS avg_gmv_aov_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: On-time delivery percentage (delivered_minutes <= promised_minutes) for night and day since launch
-- [Q5]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 4) AS on_time_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: Contribution margin per order for night and day orders since launch (including zero-order store-nights)
-- [Q6]
WITH unalloc AS (
    SELECT COALESCE(SUM(unallocated_zero_order_cost), 0.0)::DOUBLE PRECISION AS zero_order_store_cost
    FROM store_night_calendar
),
period_agg AS (
    SELECT
        is_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(night_store_cost) AS allocated_store_cost,
        SUM(contribution_margin) AS order_level_cm
    FROM v_orders_unit_economics
    WHERE since_launch = TRUE
    GROUP BY is_night
)
SELECT
    CASE WHEN p.is_night THEN 'Night' ELSE 'Day' END AS period,
    p.orders,
    ROUND(p.total_net_revenue::NUMERIC, 2) AS total_net_revenue_inr,
    ROUND(p.total_rider_cost::NUMERIC, 2) AS total_rider_cost_inr,
    ROUND(p.total_packaging_cost::NUMERIC, 2) AS total_packaging_cost_inr,
    ROUND((p.allocated_store_cost + CASE WHEN p.is_night THEN u.zero_order_store_cost ELSE 0.0 END)::NUMERIC, 2) AS total_night_store_cost_inr,
    ROUND((p.order_level_cm - CASE WHEN p.is_night THEN u.zero_order_store_cost ELSE 0.0 END)::NUMERIC, 2) AS total_contribution_margin_inr,
    ROUND(((p.order_level_cm - CASE WHEN p.is_night THEN u.zero_order_store_cost ELSE 0.0 END) / p.orders)::NUMERIC, 2) AS cm_per_order_inr
FROM period_agg p
CROSS JOIN unalloc u
ORDER BY p.is_night DESC;

-- Q7: City with the most negative contribution margin per night order since launch
-- [Q7]
WITH city_unalloc AS (
    SELECT city, COALESCE(SUM(unallocated_zero_order_cost), 0.0)::DOUBLE PRECISION AS zero_cost
    FROM store_night_calendar
    GROUP BY city
),
city_night AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(contribution_margin) AS order_level_cm
    FROM v_orders_unit_economics
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city
)
SELECT
    cn.city,
    cn.night_orders,
    ROUND((cn.order_level_cm - cu.zero_cost)::NUMERIC, 2) AS total_night_cm_inr,
    ROUND(((cn.order_level_cm - cu.zero_cost) / cn.night_orders)::NUMERIC, 2) AS cm_per_night_order_inr
FROM city_night cn
JOIN city_unalloc cu ON cu.city = cn.city
ORDER BY cm_per_night_order_inr ASC;

-- Q8: Night repeat rate (% of customers with >=1 night order since launch who placed >=2 night orders)
-- [Q8]
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    COUNT(*) AS total_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV / GMV) for night and day orders since launch
-- [Q9]
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
    ROUND(SUM(refund_gmv)::NUMERIC, 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv)::NUMERIC, 2) AS gross_gmv_inr,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 4) AS refund_rate_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: Number of duplicate order rows removed
-- [Q10]
SELECT
    COUNT(*) AS raw_row_count,
    COUNT(DISTINCT order_id) AS unique_order_id_count,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM raw_orders;

-- Q11: Number of raw rows containing UTC timestamps
-- [Q11]
SELECT
    COUNT(*) AS raw_utc_rows
FROM raw_orders
WHERE source_system = 'legacy_pos' OR created_at LIKE '%Z';

-- Q12: Night orders per assigned user for free_delivery vs control since launch and % lift
-- [Q12]
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT
        ea.experiment_group,
        COUNT(o.order_id) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN orders_delivered o
        ON o.customer_id = ea.customer_id
       AND o.since_launch = TRUE
       AND o.is_night = TRUE
    GROUP BY ea.experiment_group
),
rates AS (
    SELECT
        a.experiment_group,
        n.night_orders,
        a.assigned_users,
        (n.night_orders::DOUBLE PRECISION / a.assigned_users) AS orders_per_assigned_user
    FROM assigned a
    JOIN night_orders n ON n.experiment_group = a.experiment_group
)
SELECT
    experiment_group,
    night_orders,
    assigned_users,
    ROUND(orders_per_assigned_user::NUMERIC, 6) AS night_orders_per_assigned_user,
    ROUND((100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN orders_per_assigned_user END) OVER ()
        / MAX(CASE WHEN experiment_group = 'control' THEN orders_per_assigned_user END) OVER ()
        - 1.0
    ))::NUMERIC, 4) AS lift_pct
FROM rates
ORDER BY experiment_group DESC;
