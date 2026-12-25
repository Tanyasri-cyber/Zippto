-- Zippto Night Owl Business Analytics PostgreSQL Schema

DROP VIEW IF EXISTS v_orders_unit_economics CASCADE;
DROP TABLE IF EXISTS store_night_calendar CASCADE;
DROP TABLE IF EXISTS refunds CASCADE;
DROP TABLE IF EXISTS orders_delivered CASCADE;
DROP TABLE IF EXISTS orders_cleaned_all CASCADE;
DROP TABLE IF EXISTS raw_orders CASCADE;
DROP TABLE IF EXISTS experiment_assignment CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS riders CASCADE;
DROP TABLE IF EXISTS stores CASCADE;
DROP TABLE IF EXISTS cost_rider_by_hour CASCADE;
DROP TABLE IF EXISTS cost_parameters CASCADE;

CREATE TABLE stores (
    store_id VARCHAR(16) PRIMARY KEY,
    city VARCHAR(32) NOT NULL,
    night_enabled BOOLEAN NOT NULL
);

CREATE TABLE riders (
    rider_id VARCHAR(16) PRIMARY KEY,
    city VARCHAR(32) NOT NULL
);

CREATE TABLE customers (
    customer_id VARCHAR(16) PRIMARY KEY,
    city VARCHAR(32) NOT NULL,
    signup_date DATE NOT NULL
);

CREATE TABLE experiment_assignment (
    customer_id VARCHAR(16) PRIMARY KEY REFERENCES customers(customer_id),
    experiment_group VARCHAR(32) NOT NULL,
    assigned_at DATE NOT NULL
);

CREATE TABLE cost_rider_by_hour (
    hour_ist INT PRIMARY KEY,
    rider_cost_per_order NUMERIC(10, 2) NOT NULL
);

CREATE TABLE cost_parameters (
    param_key VARCHAR(64) PRIMARY KEY,
    param_value NUMERIC(12, 4) NOT NULL
);

CREATE TABLE raw_orders (
    order_id VARCHAR(32) NOT NULL,
    customer_id VARCHAR(32) NOT NULL,
    store_id VARCHAR(16) NOT NULL,
    rider_id VARCHAR(16) NOT NULL,
    city VARCHAR(64) NOT NULL,
    created_at VARCHAR(64) NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    gmv NUMERIC(12, 2) NOT NULL,
    discount NUMERIC(12, 2) NOT NULL,
    delivery_fee NUMERIC(12, 2) NOT NULL,
    promo_code VARCHAR(32),
    promised_minutes INT NOT NULL,
    delivered_minutes NUMERIC(10, 2),
    is_test BOOLEAN NOT NULL
);

CREATE TABLE orders_cleaned_all (
    order_id VARCHAR(32) PRIMARY KEY,
    customer_id VARCHAR(16) NOT NULL REFERENCES customers(customer_id),
    store_id VARCHAR(16) NOT NULL REFERENCES stores(store_id),
    rider_id VARCHAR(16) NOT NULL REFERENCES riders(rider_id),
    city VARCHAR(32) NOT NULL,
    created_at_ist TIMESTAMP NOT NULL,
    order_date_ist DATE NOT NULL,
    hour_ist INT NOT NULL,
    week_num INT NOT NULL,
    is_night BOOLEAN NOT NULL,
    since_launch BOOLEAN NOT NULL,
    was_utc BOOLEAN NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    gmv NUMERIC(12, 2) NOT NULL,
    discount NUMERIC(12, 2) NOT NULL,
    delivery_fee NUMERIC(12, 2) NOT NULL,
    promo_code VARCHAR(32),
    promised_minutes INT NOT NULL,
    delivered_minutes NUMERIC(10, 2)
);

CREATE TABLE orders_delivered (
    order_id VARCHAR(32) PRIMARY KEY,
    customer_id VARCHAR(16) NOT NULL REFERENCES customers(customer_id),
    store_id VARCHAR(16) NOT NULL REFERENCES stores(store_id),
    rider_id VARCHAR(16) NOT NULL REFERENCES riders(rider_id),
    city VARCHAR(32) NOT NULL,
    created_at_ist TIMESTAMP NOT NULL,
    order_date_ist DATE NOT NULL,
    hour_ist INT NOT NULL,
    week_num INT NOT NULL,
    is_night BOOLEAN NOT NULL,
    since_launch BOOLEAN NOT NULL,
    was_utc BOOLEAN NOT NULL,
    source_system VARCHAR(32) NOT NULL,
    gmv NUMERIC(12, 2) NOT NULL,
    discount NUMERIC(12, 2) NOT NULL,
    delivery_fee NUMERIC(12, 2) NOT NULL,
    refund_gmv NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    net_gmv NUMERIC(12, 2) NOT NULL,
    is_refunded BOOLEAN NOT NULL,
    promo_code VARCHAR(32),
    promised_minutes INT NOT NULL,
    delivered_minutes NUMERIC(10, 2) NOT NULL,
    is_on_time BOOLEAN NOT NULL
);

CREATE TABLE refunds (
    refund_order_id VARCHAR(32) PRIMARY KEY,
    parent_order_id VARCHAR(32) NOT NULL REFERENCES orders_delivered(order_id),
    customer_id VARCHAR(16) NOT NULL REFERENCES customers(customer_id),
    store_id VARCHAR(16) NOT NULL REFERENCES stores(store_id),
    city VARCHAR(32) NOT NULL,
    refunded_at_ist TIMESTAMP NOT NULL,
    refund_gmv NUMERIC(12, 2) NOT NULL
);

CREATE TABLE store_night_calendar (
    store_id VARCHAR(16) NOT NULL REFERENCES stores(store_id),
    order_date_ist DATE NOT NULL,
    city VARCHAR(32) NOT NULL,
    night_order_count INT NOT NULL,
    night_store_cost_inr NUMERIC(12, 2) NOT NULL,
    is_zero_order_night BOOLEAN NOT NULL,
    allocated_cost_per_order DOUBLE PRECISION NOT NULL,
    unallocated_zero_order_cost NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (store_id, order_date_ist)
);

CREATE INDEX idx_delivered_launch_night ON orders_delivered (since_launch, is_night);
CREATE INDEX idx_delivered_city ON orders_delivered (city);
CREATE INDEX idx_delivered_cust ON orders_delivered (customer_id);
CREATE INDEX idx_delivered_store_date ON orders_delivered (store_id, order_date_ist);

CREATE VIEW v_orders_unit_economics AS
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.created_at_ist,
    o.order_date_ist,
    o.hour_ist,
    o.week_num,
    o.is_night,
    o.since_launch,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.refund_gmv,
    o.net_gmv,
    o.is_refunded,
    o.promised_minutes,
    o.delivered_minutes,
    o.is_on_time,
    ea.experiment_group,
    (cp_gm.param_value * (o.gmv - o.discount) + o.delivery_fee)::DOUBLE PRECISION AS net_revenue,
    rc.rider_cost_per_order::DOUBLE PRECISION AS rider_cost,
    cp_pkg.param_value::DOUBLE PRECISION AS packaging_cost,
    CASE
        WHEN o.since_launch AND o.is_night THEN COALESCE(snc.allocated_cost_per_order, 0.0)
        ELSE 0.0
    END AS night_store_cost,
    (
        (cp_gm.param_value * (o.gmv - o.discount) + o.delivery_fee)
        - rc.rider_cost_per_order
        - cp_pkg.param_value
        - CASE WHEN o.since_launch AND o.is_night THEN COALESCE(snc.allocated_cost_per_order, 0.0) ELSE 0.0 END
    )::DOUBLE PRECISION AS contribution_margin
FROM orders_delivered o
JOIN experiment_assignment ea ON ea.customer_id = o.customer_id
JOIN cost_rider_by_hour rc ON rc.hour_ist = o.hour_ist
CROSS JOIN (SELECT param_value FROM cost_parameters WHERE param_key = 'gross_margin_on_goods') cp_gm
CROSS JOIN (SELECT param_value FROM cost_parameters WHERE param_key = 'packaging_cost_per_order') cp_pkg
LEFT JOIN store_night_calendar snc
    ON snc.store_id = o.store_id
   AND snc.order_date_ist = o.order_date_ist;
